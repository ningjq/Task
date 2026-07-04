from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from api.deps import is_admin
from core.calc_engine import is_overdue, normalize_half_hour, risk_reasons
from core.field_engine import validate_custom_fields
from core.lifecycle_engine import validate_task_transition
from db.models.field_definition import FieldDefinition
from db.models.member import Member
from db.models.project import Project
from db.models.requirement import Requirement
from db.models.task import Task
from schemas.task_schemas import TaskCreate, TaskMove, TaskStatusChange, TaskUpdate
from services.log_service import write_operation_log
from services.serialization import model_to_dict
from utils.time import utc_now
from utils.no_generator import task_no


def list_tasks(
    db: Session,
    project_id: int | None = None,
    requirement_id: int | None = None,
    include_deleted: bool = False,
    user: Member | None = None,
) -> list[Task]:
    stmt = select(Task).order_by(Task.id.desc())
    if project_id:
        stmt = stmt.where(Task.project_id == project_id)
    if requirement_id:
        stmt = stmt.where(Task.requirement_id == requirement_id)
    if user and not is_admin(user):
        # 行级权限：普通用户能看自己负责、自己协作、或自己负责项目下的任务。
        owned_project_ids = select(Project.id).where(Project.owner_id == user.id)
        stmt = stmt.where(
            or_(
                Task.owner_id == user.id,
                Task.project_id.in_(owned_project_ids),
                Task.collaborators.any(Member.id == user.id),
            )
        )
    if not include_deleted:
        stmt = stmt.where(Task.deleted_at.is_(None))
    return [decorate_task(task) for task in db.scalars(stmt).all()]


def decorate_task(task: Task) -> Task:
    task.is_overdue = is_overdue(task.due_at, task.status, {"done", "canceled"})
    task.risk_reasons = risk_reasons(task.due_at, task.updated_at, Decimal(task.estimated_hours or 0), Decimal(task.actual_hours or 0))
    return task


def get_task(db: Session, task_id: int, include_deleted: bool = False, user: Member | None = None) -> Task:
    stmt = select(Task).where(Task.id == task_id)
    if not include_deleted:
        stmt = stmt.where(Task.deleted_at.is_(None))
    task = db.scalar(stmt)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    if user and not is_admin(user):
        project = db.get(Project, task.project_id)
        collaborator_ids = {member.id for member in task.collaborators}
        allowed = task.owner_id == user.id or project.owner_id == user.id or user.id in collaborator_ids
        if not allowed:
            raise HTTPException(status_code=403, detail="No permission for this task.")
    return decorate_task(task)


def _custom_field_definitions(db: Session) -> list[dict]:
    definitions = db.scalars(
        select(FieldDefinition).where(
            FieldDefinition.table_key == "tasks",
            FieldDefinition.deleted_at.is_(None),
            FieldDefinition.visible.is_(True),
        )
    ).all()
    return [model_to_dict(item) for item in definitions]


def _sync_requirement_after_task_change(db: Session, requirement: Requirement) -> None:
    # 任何任务工时变化后，都同步更新上层需求工时，保证报表数据一致。
    total = db.scalar(
        select(func.coalesce(func.sum(Task.actual_hours), 0)).where(
            Task.requirement_id == requirement.id,
            Task.deleted_at.is_(None),
        )
    )
    requirement.is_split_task = True
    requirement.actual_hours = Decimal(str(total or 0))
    requirement.version += 1


def _set_collaborators(db: Session, task: Task, collaborator_ids: list[int]) -> None:
    if not collaborator_ids:
        task.collaborators = []
        return
    members = list(db.scalars(select(Member).where(Member.id.in_(collaborator_ids), Member.deleted_at.is_(None))).all())
    if len(members) != len(set(collaborator_ids)):
        raise HTTPException(status_code=404, detail="Some collaborators were not found.")
    task.collaborators = members


def create_task(db: Session, payload: TaskCreate, user_id: int | None) -> Task:
    # 任务必须挂在一个需求下面，所以先查需求。
    requirement = db.get(Requirement, payload.requirement_id)
    if not requirement or requirement.deleted_at:
        raise HTTPException(status_code=404, detail="Requirement not found.")
    project = db.get(Project, requirement.project_id)
    if project.status in {"completed", "canceled"}:
        raise HTTPException(status_code=400, detail="Completed or canceled projects cannot receive tasks.")
    normalize_half_hour(payload.estimated_hours)
    normalize_half_hour(payload.actual_hours)
    data = payload.model_dump(exclude={"collaborator_ids"})
    # 任务表冗余 project_id，后续查项目任务列表会更快。
    data["project_id"] = requirement.project_id
    data["custom_field_value"] = validate_custom_fields(data.get("custom_field_value"), _custom_field_definitions(db))
    task = Task(**data)
    db.add(task)
    db.flush()
    seq = db.scalar(select(func.count(Task.id)).where(Task.requirement_id == requirement.id, Task.id <= task.id))
    task.display_no = task_no(requirement.display_no or str(requirement.id), int(seq or 1))
    _set_collaborators(db, task, payload.collaborator_ids)
    # 新建任务后，需求就算“已拆分”，实际工时从任务汇总。
    _sync_requirement_after_task_change(db, requirement)
    write_operation_log(db, "tasks", task.id, "create", {}, model_to_dict(task), user_id)
    return decorate_task(task)


def update_task(db: Session, task_id: int, payload: TaskUpdate, user_id: int | None) -> Task:
    task = get_task(db, task_id)
    if task.version != payload.version:
        raise HTTPException(status_code=409, detail="Data was modified by another user. Refresh and retry.")
    before = model_to_dict(task)
    data = payload.model_dump(exclude={"version", "collaborator_ids"}, exclude_unset=True)
    if "estimated_hours" in data and data["estimated_hours"] is not None:
        normalize_half_hour(data["estimated_hours"])
    if "actual_hours" in data and data["actual_hours"] is not None:
        normalize_half_hour(data["actual_hours"])
    if "status" in data and data["status"] is not None:
        # 任务状态也有自己的状态机，不能随便从 todo 跳到任何状态。
        result = validate_task_transition(task.status, data["status"])
        if not result.allowed:
            raise HTTPException(status_code=400, detail=result.message)
    if "custom_field_value" in data and data["custom_field_value"] is not None:
        data["custom_field_value"] = validate_custom_fields(data["custom_field_value"], _custom_field_definitions(db))
    for key, value in data.items():
        setattr(task, key, value)
    if payload.collaborator_ids is not None:
        _set_collaborators(db, task, payload.collaborator_ids)
    task.version += 1
    requirement = db.get(Requirement, task.requirement_id)
    _sync_requirement_after_task_change(db, requirement)
    db.flush()
    write_operation_log(db, "tasks", task.id, "update", before, model_to_dict(task), user_id)
    return decorate_task(task)


def change_task_status(db: Session, task_id: int, payload: TaskStatusChange, user_id: int | None) -> Task:
    return update_task(db, task_id, TaskUpdate(version=payload.version, status=payload.target_status), user_id)


def move_task(db: Session, task_id: int, payload: TaskMove, user_id: int | None) -> Task:
    task = get_task(db, task_id)
    if task.version != payload.version:
        raise HTTPException(status_code=409, detail="Data was modified by another user. Refresh and retry.")
    target_requirement = db.get(Requirement, payload.target_requirement_id)
    if not target_requirement or target_requirement.deleted_at:
        raise HTTPException(status_code=404, detail="Target requirement not found.")
    target_project = db.get(Project, target_requirement.project_id)
    if target_project.status in {"completed", "canceled"}:
        raise HTTPException(status_code=400, detail="Cannot move into completed or canceled project.")
    before = model_to_dict(task)
    old_requirement = db.get(Requirement, task.requirement_id)
    # 跨需求移动不能直接改 requirement_id，必须同步维护冗余的 project_id。
    task.requirement_id = target_requirement.id
    task.project_id = target_requirement.project_id
    task.version += 1
    _sync_requirement_after_task_change(db, old_requirement)
    _sync_requirement_after_task_change(db, target_requirement)
    write_operation_log(db, "tasks", task.id, "move", before, model_to_dict(task), user_id)
    return decorate_task(task)


def soft_delete_task(db: Session, task_id: int, user_id: int | None) -> Task:
    task = get_task(db, task_id)
    before = model_to_dict(task)
    now = utc_now()
    task.deleted_at = now
    task.delete_batch_id = f"task-{task_id}-{int(now.timestamp())}"
    task.version += 1
    requirement = db.get(Requirement, task.requirement_id)
    _sync_requirement_after_task_change(db, requirement)
    write_operation_log(db, "tasks", task.id, "delete", before, model_to_dict(task), user_id, task.delete_batch_id)
    return decorate_task(task)


def restore_task(db: Session, task_id: int, user_id: int | None) -> Task:
    task = get_task(db, task_id, include_deleted=True)
    before = model_to_dict(task)
    task.deleted_at = None
    task.delete_batch_id = None
    task.version += 1
    requirement = db.get(Requirement, task.requirement_id)
    _sync_requirement_after_task_change(db, requirement)
    write_operation_log(db, "tasks", task.id, "restore", before, model_to_dict(task), user_id)
    return decorate_task(task)
