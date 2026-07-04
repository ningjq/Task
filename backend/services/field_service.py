from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.field_engine import ALLOWED_FIELD_TYPES, coerce_or_default
from db.models.field_definition import FieldDefinition
from db.models.project import Project
from db.models.requirement import Requirement
from db.models.task import Task
from schemas.field_schemas import FieldDefinitionCreate, FieldDefinitionUpdate
from services.log_service import write_operation_log
from services.serialization import model_to_dict
from utils.time import utc_now


FIELD_TABLE_MODEL_MAP = {
    # 目前自定义字段只开放给这三块核心业务。
    # projects 是本次先落地的项目管理自定义字段。
    "projects": Project,
    "requirements": Requirement,
    "tasks": Task,
}


def list_fields(db: Session, table_key: str) -> list[FieldDefinition]:
    # 查询某张表的动态字段配置。
    # table_key 通常是 requirements 或 tasks。
    stmt = (
        select(FieldDefinition)
        .where(FieldDefinition.table_key == table_key, FieldDefinition.deleted_at.is_(None))
        .order_by(FieldDefinition.sort_order.asc(), FieldDefinition.id.asc())
    )
    return list(db.scalars(stmt).all())


def create_field(db: Session, payload: FieldDefinitionCreate, user_id: int | None) -> FieldDefinition:
    # 创建动态字段前先检查同一张表里 field_key 是否重复。
    # field_key 重复会导致 custom_field_value JSON 里的值互相覆盖。
    if payload.table_key not in FIELD_TABLE_MODEL_MAP:
        raise HTTPException(status_code=400, detail="Field table_key must be projects, requirements or tasks.")
    if payload.type not in ALLOWED_FIELD_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported field type.")
    existing = db.scalar(
        select(FieldDefinition).where(
            FieldDefinition.table_key == payload.table_key,
            FieldDefinition.field_key == payload.field_key,
            FieldDefinition.deleted_at.is_(None),
        )
    )
    if existing:
        raise HTTPException(status_code=409, detail="Field key already exists in this table.")
    field = FieldDefinition(**payload.model_dump())
    db.add(field)
    db.flush()
    write_operation_log(db, "field_definitions", field.id, "create", {}, model_to_dict(field), user_id)
    return field


def update_field(db: Session, field_id: int, payload: FieldDefinitionUpdate, user_id: int | None) -> dict:
    # 编辑动态字段配置。
    # 这里也做乐观锁校验，避免管理员 A 和管理员 B 同时改配置时互相覆盖。
    field = db.get(FieldDefinition, field_id)
    if not field or field.deleted_at:
        raise HTTPException(status_code=404, detail="Field definition not found.")
    if field.version != payload.version:
        raise HTTPException(status_code=409, detail="Data was modified by another user. Refresh and retry.")
    if payload.type is not None and payload.type not in ALLOWED_FIELD_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported field type.")
    before = model_to_dict(field)
    data = payload.model_dump(exclude={"version"}, exclude_unset=True)
    warning = _convert_existing_custom_values_if_needed(db, field, data)
    for key, value in data.items():
        setattr(field, key, value)
    field.version += 1
    write_operation_log(db, "field_definitions", field.id, "update", before, model_to_dict(field), user_id)
    return {"field": field, "warning": warning}


def soft_delete_field(db: Session, field_id: int, user_id: int | None) -> FieldDefinition:
    # 软删除字段配置。
    # 注意：这里不删除 projects.custom_field_value 里的历史值，避免误删业务数据。
    # 字段配置删除后，项目表单和项目列表不会再显示这个字段。
    field = db.get(FieldDefinition, field_id)
    if not field or field.deleted_at:
        raise HTTPException(status_code=404, detail="Field definition not found.")
    before = model_to_dict(field)
    field.deleted_at = utc_now()
    field.version += 1
    write_operation_log(db, "field_definitions", field.id, "delete", before, model_to_dict(field), user_id)
    return field


def _convert_existing_custom_values_if_needed(db: Session, field: FieldDefinition, data: dict) -> str | None:
    # 当字段类型或下拉选项发生变化时，需要同步处理已有项目/需求/任务里的 JSON 值。
    # 如果没有任何记录填写过这个字段，就完全没有风险，不返回 warning。
    if "type" not in data and "options" not in data:
        return None
    model = FIELD_TABLE_MODEL_MAP.get(field.table_key)
    if model is None:
        return None

    next_type = data.get("type", field.type)
    next_options = data.get("options", field.options)
    checked_count = 0
    replaced_count = 0
    for record in db.scalars(select(model).where(model.deleted_at.is_(None))):
        current_values = dict(record.custom_field_value or {})
        if field.field_key not in current_values:
            continue
        checked_count += 1
        next_value, replaced = coerce_or_default(field.field_key, current_values[field.field_key], next_type, next_options)
        current_values[field.field_key] = next_value
        record.custom_field_value = current_values
        record.version += 1
        if replaced:
            replaced_count += 1

    if checked_count == 0:
        return None
    if replaced_count == 0:
        return f"字段类型/选项已更新，已有 {checked_count} 条数据已成功转换。"
    return f"字段类型/选项已更新，已有 {checked_count} 条数据被检查，其中 {replaced_count} 条无法转换，已替换为新类型默认值。"
