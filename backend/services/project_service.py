from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.deps import is_admin
from core.field_engine import validate_custom_fields
from core.lifecycle_engine import ensure_project_editable
from db.models.field_definition import FieldDefinition
from db.models.member import Member
from db.models.project import Project
from db.models.requirement import Requirement
from db.models.task import Task
from schemas.project_schemas import BatchChangeOwner, ProjectCreate, ProjectUpdate
from services.log_service import write_operation_log
from services.serialization import model_to_dict
from utils.time import utc_now


def _custom_field_definitions(db: Session) -> list[dict]:
    # 项目管理的自定义字段配置来自 field_definitions。
    # table_key 固定用 projects，前端新增项目字段时也要写这个值。
    definitions = db.scalars(
        select(FieldDefinition).where(
            FieldDefinition.table_key == "projects",
            FieldDefinition.deleted_at.is_(None),
            FieldDefinition.visible.is_(True),
        )
    ).all()
    return [model_to_dict(item) for item in definitions]


def _validate_project_custom_fields(db: Session, values: dict | None) -> dict:
    # 把字段校验错误统一转成 HTTP 400，前端就能给用户明确提示。
    try:
        return validate_custom_fields(values, _custom_field_definitions(db))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def list_projects(db: Session, include_deleted: bool = False, user: Member | None = None) -> list[Project]:
    # select(Project) 等价于 SQL: SELECT * FROM projects
    stmt = select(Project).order_by(Project.id.desc())
    if user and not is_admin(user):
        # 行级权限：普通用户只能看到自己负责的项目。
        stmt = stmt.where(Project.owner_id == user.id)
    if not include_deleted:
        # 默认不返回软删除数据。归档/回收站页面才会传 include_deleted=true。
        stmt = stmt.where(Project.deleted_at.is_(None))
    return list(db.scalars(stmt).all())


def get_project(db: Session, project_id: int, include_deleted: bool = False, user: Member | None = None) -> Project:
    stmt = select(Project).where(Project.id == project_id)
    if not include_deleted:
        stmt = stmt.where(Project.deleted_at.is_(None))
    project = db.scalar(stmt)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    if user and not is_admin(user) and project.owner_id != user.id:
        # 不返回 404，而返回 403，让调用者知道是权限问题。
        raise HTTPException(status_code=403, detail="No permission for this project.")
    return project


def create_project(db: Session, payload: ProjectCreate, user_id: int | None) -> Project:
    # payload 是 Pydantic 已经校验过的入参。
    # model_dump() 会把它转成普通 dict，方便直接传给 SQLAlchemy 模型。
    data = payload.model_dump()
    data["custom_field_value"] = _validate_project_custom_fields(db, data.get("custom_field_value"))
    project = Project(**data)
    db.add(project)
    # flush 会把 INSERT 发到数据库，但还不提交事务。
    # 这样可以提前拿到自增 id，用来生成 display_no。
    db.flush()
    project.display_no = str(project.id)
    write_operation_log(db, "projects", project.id, "create", {}, model_to_dict(project), user_id)
    return project


def update_project(db: Session, project_id: int, payload: ProjectUpdate, user_id: int | None) -> Project:
    project = get_project(db, project_id)
    if project.version != payload.version:
        raise HTTPException(status_code=409, detail="Data was modified by another user. Refresh and retry.")
    before = model_to_dict(project)
    # exclude_unset=True 表示只更新前端传了的字段，不传的字段保持原样。
    data = payload.model_dump(exclude={"version"}, exclude_unset=True)
    if "custom_field_value" in data and data["custom_field_value"] is not None:
        data["custom_field_value"] = _validate_project_custom_fields(db, data["custom_field_value"])
    for key, value in data.items():
        setattr(project, key, value)
    project.version += 1
    db.flush()
    write_operation_log(db, "projects", project.id, "update", before, model_to_dict(project), user_id)
    return project


def soft_delete_project(db: Session, project_id: int, user_id: int | None) -> Project:
    project = get_project(db, project_id)
    # 删除项目时生成同一个批次号，恢复时只恢复这次一起删除的下级数据。
    now = utc_now()
    batch_id = f"project-{project_id}-{int(now.timestamp())}"
    before = model_to_dict(project)
    project.deleted_at = now
    project.delete_batch_id = batch_id
    project.version += 1
    for requirement in db.scalars(select(Requirement).where(Requirement.project_id == project.id, Requirement.deleted_at.is_(None))):
        requirement.deleted_at = now
        requirement.delete_batch_id = batch_id
        requirement.version += 1
    for task in db.scalars(select(Task).where(Task.project_id == project.id, Task.deleted_at.is_(None))):
        task.deleted_at = now
        task.delete_batch_id = batch_id
        task.version += 1
    write_operation_log(db, "projects", project.id, "delete", before, model_to_dict(project), user_id, batch_id)
    return project


def restore_project(db: Session, project_id: int, user_id: int | None) -> Project:
    # 恢复要允许查到已删除的数据，所以 include_deleted=True。
    project = get_project(db, project_id, include_deleted=True)
    if not project.deleted_at:
        return project
    before = model_to_dict(project)
    batch_id = project.delete_batch_id
    project.deleted_at = None
    project.delete_batch_id = None
    project.version += 1
    if batch_id:
        # 只恢复同一批次被级联删除的数据，避免误恢复更早之前单独删除的需求/任务。
        for requirement in db.scalars(select(Requirement).where(Requirement.delete_batch_id == batch_id)):
            requirement.deleted_at = None
            requirement.delete_batch_id = None
            requirement.version += 1
        for task in db.scalars(select(Task).where(Task.delete_batch_id == batch_id)):
            task.deleted_at = None
            task.delete_batch_id = None
            task.version += 1
    write_operation_log(db, "projects", project.id, "restore", before, model_to_dict(project), user_id)
    return project


def batch_change_owner(db: Session, project_id: int, payload: BatchChangeOwner, user_id: int | None) -> dict:
    project = get_project(db, project_id)
    ensure_project_editable(project.status)
    # 乐观锁：前端传来的 version 必须和数据库当前 version 一致。
    # 如果别人已经改过这条数据，就拒绝覆盖，让用户刷新后再决定。
    if project.version != payload.version:
        raise HTTPException(status_code=409, detail="Data was modified by another user. Refresh and retry.")
    before = model_to_dict(project)
    project.owner_id = payload.owner_id
    project.version += 1
    changed_requirements = 0
    changed_tasks = 0
    if payload.mode in {"unfinished_children", "all_children"}:
        req_stmt = select(Requirement).where(Requirement.project_id == project.id, Requirement.deleted_at.is_(None))
        task_stmt = select(Task).where(Task.project_id == project.id, Task.deleted_at.is_(None))
        if payload.mode == "unfinished_children":
            req_stmt = req_stmt.where(Requirement.life_cycle_status.notin_(["completed", "canceled"]))
            task_stmt = task_stmt.where(Task.status.notin_(["done", "canceled"]))
        for requirement in db.scalars(req_stmt):
            requirement.owner_id = payload.owner_id
            requirement.version += 1
            changed_requirements += 1
        for task in db.scalars(task_stmt):
            task.owner_id = payload.owner_id
            task.version += 1
            changed_tasks += 1
    write_operation_log(db, "projects", project.id, "batch_change_owner", before, model_to_dict(project), user_id)
    return {"project_id": project.id, "changed_requirements": changed_requirements, "changed_tasks": changed_tasks}
