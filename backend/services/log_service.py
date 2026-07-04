from datetime import date, datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from db.models.member import Member
from db.models.project import Project
from db.models.requirement import Requirement
from db.models.task import Task
from db.models.log import OperationLog, RequirementChangeLog
from services.serialization import model_to_dict
from utils.time import utc_now


# 操作日志里的 table_name 是字符串，撤销时需要把它映射回真正的 SQLAlchemy 模型。
# 这里只放一期 MVP 已经有完整日志快照的业务表，避免误撤销尚未支持的表。
UNDO_MODEL_MAP = {
    "members": Member,
    "projects": Project,
    "requirements": Requirement,
    "tasks": Task,
}


def write_operation_log(
    db: Session,
    table_name: str,
    record_id: int,
    operate_type: str,
    before_data: dict[str, Any],
    after_data: dict[str, Any],
    user_id: int | None,
    delete_batch_id: str | None = None,
) -> OperationLog:
    log = OperationLog(
        table_name=table_name,
        record_id=record_id,
        operate_type=operate_type,
        before_data=before_data,
        after_data=after_data,
        operate_user_id=user_id,
        created_at=utc_now().isoformat(timespec="seconds"),
        delete_batch_id=delete_batch_id,
    )
    db.add(log)
    return log


def write_requirement_change_log(
    db: Session,
    requirement_id: int,
    change_type: str,
    before_data: dict[str, Any],
    after_data: dict[str, Any],
    user_id: int | None,
) -> RequirementChangeLog:
    log = RequirementChangeLog(
        requirement_id=requirement_id,
        change_type=change_type,
        before_data=before_data,
        after_data=after_data,
        operate_user_id=user_id,
        created_at=utc_now().isoformat(timespec="seconds"),
    )
    db.add(log)
    return log


def list_operation_logs(db: Session, table_name: str | None = None) -> list[OperationLog]:
    stmt = select(OperationLog).order_by(OperationLog.id.desc())
    if table_name:
        stmt = stmt.where(OperationLog.table_name == table_name)
    return list(db.scalars(stmt).all())


def list_requirement_logs(db: Session, requirement_id: int) -> list[RequirementChangeLog]:
    stmt = (
        select(RequirementChangeLog)
        .where(RequirementChangeLog.requirement_id == requirement_id)
        .order_by(RequirementChangeLog.id.desc())
    )
    return list(db.scalars(stmt).all())


def undo_operation_log(db: Session, log_id: int, user_id: int | None) -> OperationLog:
    # 单步撤销入口。
    # 前端只传日志 ID，具体能不能撤、怎么恢复快照，都在后端统一判断。
    log = db.get(OperationLog, log_id)
    if not log:
        raise HTTPException(status_code=404, detail="Operation log not found.")
    if log.operate_type == "undo":
        raise HTTPException(status_code=400, detail="Undo log cannot be undone again.")

    model = UNDO_MODEL_MAP.get(log.table_name)
    if model is None:
        raise HTTPException(status_code=400, detail=f"Undo is not supported for {log.table_name}.")

    record = db.get(model, log.record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Target record not found.")

    before_undo = model_to_dict(record)
    if log.operate_type == "create":
        # 撤销新增：不物理删除，只把这条新增数据软删除，仍然保留审计链路。
        record.deleted_at = utc_now()
        record.delete_batch_id = f"undo-create-{log.table_name}-{log.record_id}-{int(utc_now().timestamp())}"
        record.version += 1
    elif log.before_data:
        # 撤销修改/删除/恢复/状态流转：把记录恢复到日志保存的 before_data。
        _apply_snapshot(record, log.before_data)
        record.version = int(before_undo.get("version") or 0) + 1
    else:
        raise HTTPException(status_code=400, detail="This operation has no snapshot to restore.")

    # 级联删除的撤销需要额外恢复同批次下级数据。
    # 例如删除项目会连带删除需求和任务，撤销项目删除时也要把同批次下级恢复。
    if log.operate_type == "delete" and log.delete_batch_id:
        _restore_delete_batch(db, log.table_name, log.delete_batch_id)

    _sync_parent_after_undo(db, log.table_name, record)
    db.flush()
    undo_log = write_operation_log(db, log.table_name, log.record_id, "undo", before_undo, model_to_dict(record), user_id, log.delete_batch_id)
    # 路由会马上把 undo_log 转成响应；flush 后自增 id 才会写回对象。
    db.flush()
    return undo_log


def _apply_snapshot(record: Any, snapshot: dict[str, Any]) -> None:
    # JSON 日志里日期、时间、Decimal 都会变成字符串。
    # 写回模型前要按数据库列类型转回 Python 对象。
    for column in record.__table__.columns:
        if column.name not in snapshot:
            continue
        setattr(record, column.name, _coerce_value(column.type.python_type, snapshot[column.name]))


def _coerce_value(python_type: type, value: Any) -> Any:
    if value is None:
        return None
    if python_type is datetime and isinstance(value, str):
        return datetime.fromisoformat(value)
    if python_type is date and isinstance(value, str):
        return date.fromisoformat(value)
    if python_type is Decimal:
        return Decimal(str(value))
    return value


def _restore_delete_batch(db: Session, table_name: str, batch_id: str) -> None:
    if table_name == "projects":
        for requirement in db.scalars(select(Requirement).where(Requirement.delete_batch_id == batch_id)):
            requirement.deleted_at = None
            requirement.delete_batch_id = None
            requirement.version += 1
        for task in db.scalars(select(Task).where(Task.delete_batch_id == batch_id)):
            task.deleted_at = None
            task.delete_batch_id = None
            task.version += 1
    elif table_name == "requirements":
        for task in db.scalars(select(Task).where(Task.delete_batch_id == batch_id)):
            task.deleted_at = None
            task.delete_batch_id = None
            task.version += 1


def _sync_parent_after_undo(db: Session, table_name: str, record: Any) -> None:
    # 任务撤销可能改变删除状态或工时，需要重新汇总上层需求的实际工时。
    if table_name != "tasks":
        return
    requirement = db.get(Requirement, record.requirement_id)
    if not requirement:
        return
    active_tasks = db.scalars(select(Task).where(Task.requirement_id == requirement.id, Task.deleted_at.is_(None))).all()
    requirement.actual_hours = sum((task.actual_hours for task in active_tasks), Decimal("0"))
    requirement.is_split_task = bool(active_tasks)
    requirement.version += 1
