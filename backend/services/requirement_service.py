from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from api.deps import is_admin
from core.calc_engine import is_overdue, normalize_half_hour, risk_reasons
from core.field_engine import validate_custom_fields
from core.lifecycle_engine import ensure_project_editable, validate_requirement_transition
from db.models.field_definition import FieldDefinition
from db.models.member import Member
from db.models.project import Project
from db.models.requirement import Requirement
from db.models.task import Task
from schemas.requirement_schemas import RequirementCreate, RequirementStatusChange, RequirementUpdate
from services.log_service import write_operation_log, write_requirement_change_log
from services.serialization import model_to_dict
from utils.time import utc_now
from utils.no_generator import requirement_no


def list_requirements(
    db: Session,
    project_id: int | None = None,
    include_deleted: bool = False,
    user: Member | None = None,
) -> list[Requirement]:
    stmt = select(Requirement).order_by(Requirement.id.desc())
    if project_id:
        stmt = stmt.where(Requirement.project_id == project_id)
    if user and not is_admin(user):
        # 行级权限：普通用户能看自己负责、自己提出、或自己负责项目下的需求。
        owned_project_ids = select(Project.id).where(Project.owner_id == user.id)
        stmt = stmt.where(
            or_(
                Requirement.owner_id == user.id,
                Requirement.requester_id == user.id,
                Requirement.project_id.in_(owned_project_ids),
            )
        )
    if not include_deleted:
        stmt = stmt.where(Requirement.deleted_at.is_(None))
    return list(db.scalars(stmt).all())


def decorate_requirement(requirement: Requirement) -> Requirement:
    # decorate 的意思是“给对象补充展示用字段”。
    # is_overdue 和 risk_reasons 不一定存数据库，可以根据当前时间实时算。
    requirement.is_overdue = is_overdue(requirement.due_at, requirement.life_cycle_status, {"completed", "canceled"})
    requirement.risk_reasons = risk_reasons(
        requirement.due_at,
        requirement.updated_at,
        Decimal(requirement.estimated_hours or 0),
        Decimal(requirement.actual_hours or 0),
    )
    return requirement


def get_requirement(
    db: Session,
    requirement_id: int,
    include_deleted: bool = False,
    user: Member | None = None,
) -> Requirement:
    stmt = select(Requirement).where(Requirement.id == requirement_id)
    if not include_deleted:
        stmt = stmt.where(Requirement.deleted_at.is_(None))
    requirement = db.scalar(stmt)
    if not requirement:
        raise HTTPException(status_code=404, detail="Requirement not found.")
    if user and not is_admin(user):
        project = db.get(Project, requirement.project_id)
        allowed = requirement.owner_id == user.id or requirement.requester_id == user.id or project.owner_id == user.id
        if not allowed:
            raise HTTPException(status_code=403, detail="No permission for this requirement.")
    return decorate_requirement(requirement)


def _custom_field_definitions(db: Session) -> list[dict]:
    # 动态字段值都存在 custom_field_value JSON 中，但校验规则来自字段定义表。
    definitions = db.scalars(
        select(FieldDefinition).where(
            FieldDefinition.table_key == "requirements",
            FieldDefinition.deleted_at.is_(None),
            FieldDefinition.visible.is_(True),
        )
    ).all()
    return [model_to_dict(item) for item in definitions]


def _sync_requirement_hours(db: Session, requirement: Requirement) -> None:
    # 需求拆分成任务后，需求实际工时由子任务汇总，不再手填。
    total = db.scalar(
        select(func.coalesce(func.sum(Task.actual_hours), 0)).where(
            Task.requirement_id == requirement.id,
            Task.deleted_at.is_(None),
        )
    )
    if requirement.is_split_task:
        requirement.actual_hours = Decimal(str(total or 0))


def create_requirement(db: Session, payload: RequirementCreate, user_id: int | None) -> Requirement:
    # 创建需求前先检查所属项目存在，并且项目状态允许编辑。
    project = db.get(Project, payload.project_id)
    if not project or project.deleted_at:
        raise HTTPException(status_code=404, detail="Project not found.")
    ensure_project_editable(project.status)
    normalize_half_hour(payload.estimated_hours)
    normalize_half_hour(payload.actual_hours)
    data = payload.model_dump()
    # 自定义字段虽然存在 JSON 里，但仍然必须走后端校验。
    data["custom_field_value"] = validate_custom_fields(data.get("custom_field_value"), _custom_field_definitions(db))
    requirement = Requirement(**data)
    db.add(requirement)
    db.flush()
    # display_no 是给人看的编号，数据库内部仍然用 id 做主键。
    seq = db.scalar(
        select(func.count(Requirement.id)).where(
            Requirement.project_id == payload.project_id,
            Requirement.id <= requirement.id,
        )
    )
    requirement.display_no = requirement_no(payload.project_id, int(seq or 1))
    write_operation_log(db, "requirements", requirement.id, "create", {}, model_to_dict(requirement), user_id)
    write_requirement_change_log(db, requirement.id, "normal_edit", {}, model_to_dict(requirement), user_id)
    return decorate_requirement(requirement)


def update_requirement(db: Session, requirement_id: int, payload: RequirementUpdate, user_id: int | None) -> Requirement:
    requirement = get_requirement(db, requirement_id)
    if requirement.version != payload.version:
        raise HTTPException(status_code=409, detail="Data was modified by another user. Refresh and retry.")
    project = db.get(Project, requirement.project_id)
    ensure_project_editable(project.status)
    before = model_to_dict(requirement)
    data = payload.model_dump(exclude={"version"}, exclude_unset=True)
    if "estimated_hours" in data and data["estimated_hours"] is not None:
        normalize_half_hour(data["estimated_hours"])
    if "actual_hours" in data and data["actual_hours"] is not None:
        normalize_half_hour(data["actual_hours"])
    if "custom_field_value" in data and data["custom_field_value"] is not None:
        # 防止用户绕过前端，直接调用 API 写入不符合配置的自定义字段。
        data["custom_field_value"] = validate_custom_fields(data["custom_field_value"], _custom_field_definitions(db))
    for key, value in data.items():
        setattr(requirement, key, value)
    requirement.version += 1
    db.flush()
    write_operation_log(db, "requirements", requirement.id, "update", before, model_to_dict(requirement), user_id)
    write_requirement_change_log(db, requirement.id, "normal_edit", before, model_to_dict(requirement), user_id)
    return decorate_requirement(requirement)


def change_requirement_status(
    db: Session,
    requirement_id: int,
    payload: RequirementStatusChange,
    user_id: int | None,
) -> Requirement:
    requirement = get_requirement(db, requirement_id)
    # 所有状态流转都在后端校验，前端按钮只是“建议操作”，不能作为安全边界。
    if requirement.version != payload.version:
        raise HTTPException(status_code=409, detail="Data was modified by another user. Refresh and retry.")
    result = validate_requirement_transition(requirement.life_cycle_status, payload.target_status)
    if not result.allowed:
        raise HTTPException(status_code=400, detail=result.message)
    before = model_to_dict(requirement)
    # 状态流转的副作用集中放在后端，前端不能自己决定 completed_at 等关键字段。
    requirement.life_cycle_status = payload.target_status
    now = utc_now()
    if payload.target_status == "submitted":
        requirement.submitted_at = now
    elif payload.target_status == "completed":
        requirement.completed_at = now
        requirement.progress = 100
    elif payload.target_status == "paused":
        requirement.paused_at = now
    elif payload.target_status == "canceled":
        requirement.canceled_at = now
    requirement.version += 1
    db.flush()
    write_operation_log(db, "requirements", requirement.id, "change_status", before, model_to_dict(requirement), user_id)
    write_requirement_change_log(db, requirement.id, "status_change", before, model_to_dict(requirement), user_id)
    return decorate_requirement(requirement)


def soft_delete_requirement(db: Session, requirement_id: int, user_id: int | None) -> Requirement:
    requirement = get_requirement(db, requirement_id)
    now = utc_now()
    batch_id = f"requirement-{requirement_id}-{int(now.timestamp())}"
    before = model_to_dict(requirement)
    requirement.deleted_at = now
    requirement.delete_batch_id = batch_id
    requirement.version += 1
    for task in db.scalars(select(Task).where(Task.requirement_id == requirement.id, Task.deleted_at.is_(None))):
        task.deleted_at = now
        task.delete_batch_id = batch_id
        task.version += 1
    write_operation_log(db, "requirements", requirement.id, "delete", before, model_to_dict(requirement), user_id, batch_id)
    write_requirement_change_log(db, requirement.id, "delete", before, model_to_dict(requirement), user_id)
    return decorate_requirement(requirement)


def restore_requirement(db: Session, requirement_id: int, user_id: int | None) -> Requirement:
    requirement = get_requirement(db, requirement_id, include_deleted=True)
    before = model_to_dict(requirement)
    batch_id = requirement.delete_batch_id
    requirement.deleted_at = None
    requirement.delete_batch_id = None
    requirement.version += 1
    if batch_id:
        for task in db.scalars(select(Task).where(Task.delete_batch_id == batch_id)):
            task.deleted_at = None
            task.delete_batch_id = None
            task.version += 1
    write_operation_log(db, "requirements", requirement.id, "restore", before, model_to_dict(requirement), user_id)
    return decorate_requirement(requirement)
