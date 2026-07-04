from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from api.deps import is_admin
from db.models.member import Member
from db.models.project import Project
from db.models.requirement import Requirement
from db.models.task import Task


def _visible_project_ids(user: Member):
    # 普通用户可见的项目：自己负责的项目。
    return select(Project.id).where(Project.owner_id == user.id)


def _visible_task_filter(user: Member):
    # 普通用户可见的任务：自己负责、自己协作、或自己负责项目下的任务。
    return or_(
        Task.owner_id == user.id,
        Task.project_id.in_(_visible_project_ids(user)),
        Task.collaborators.any(Member.id == user.id),
    )


def _visible_requirement_filter(user: Member):
    # 普通用户可见的需求：自己负责、自己提出、或自己负责项目下的需求。
    return or_(
        Requirement.owner_id == user.id,
        Requirement.requester_id == user.id,
        Requirement.project_id.in_(_visible_project_ids(user)),
    )


def dashboard(db: Session, user: Member | None = None) -> dict:
    # 工作台汇总数据。
    # 前端首页顶部的项目数、需求数、任务数、延期数和实际工时都来自这里。
    project_stmt = select(func.count(Project.id)).where(Project.deleted_at.is_(None))
    requirement_stmt = select(func.count(Requirement.id)).where(Requirement.deleted_at.is_(None))
    task_stmt = select(func.count(Task.id)).where(Task.deleted_at.is_(None))
    overdue_requirement_stmt = select(func.count(Requirement.id)).where(
        Requirement.deleted_at.is_(None),
        Requirement.due_at < func.current_timestamp(),
        Requirement.life_cycle_status.notin_(["completed", "canceled"]),
    )
    overdue_task_stmt = select(func.count(Task.id)).where(
        Task.deleted_at.is_(None),
        Task.due_at < func.current_timestamp(),
        Task.status.notin_(["done", "canceled"]),
    )
    hours_stmt = select(func.coalesce(func.sum(Task.actual_hours), 0)).where(Task.deleted_at.is_(None))

    if user and not is_admin(user):
        project_stmt = project_stmt.where(Project.id.in_(_visible_project_ids(user)))
        requirement_stmt = requirement_stmt.where(_visible_requirement_filter(user))
        task_stmt = task_stmt.where(_visible_task_filter(user))
        overdue_requirement_stmt = overdue_requirement_stmt.where(_visible_requirement_filter(user))
        overdue_task_stmt = overdue_task_stmt.where(_visible_task_filter(user))
        hours_stmt = hours_stmt.where(_visible_task_filter(user))

    project_count = db.scalar(project_stmt) or 0
    requirement_count = db.scalar(requirement_stmt) or 0
    task_count = db.scalar(task_stmt) or 0
    overdue_requirements = db.scalar(overdue_requirement_stmt) or 0
    overdue_tasks = db.scalar(overdue_task_stmt) or 0
    total_hours = db.scalar(hours_stmt) or Decimal("0")
    return {
        "project_count": project_count,
        "requirement_count": requirement_count,
        "task_count": task_count,
        "overdue_count": overdue_requirements + overdue_tasks,
        "actual_hours": str(total_hours),
    }


def member_report(db: Session, user: Member | None = None) -> list[dict]:
    # 成员工时报表。
    # 按成员汇总任务数量和实际工时，用于查看每个人的工作量。
    stmt = (
        select(Member.id, Member.real_name, func.coalesce(func.sum(Task.actual_hours), 0), func.count(Task.id))
        .join(Task, Task.owner_id == Member.id, isouter=True)
        .where(Member.deleted_at.is_(None))
    )
    if user and not is_admin(user):
        stmt = stmt.where(Member.id == user.id)
    rows = db.execute(stmt.group_by(Member.id, Member.real_name).order_by(Member.id)).all()
    return [
        {"member_id": row[0], "real_name": row[1], "actual_hours": str(row[2]), "task_count": row[3]}
        for row in rows
    ]


def project_report(db: Session, user: Member | None = None) -> list[dict]:
    # 项目工时报表。
    # 按项目汇总任务数量和实际工时，用于查看每个项目消耗了多少工作量。
    stmt = (
        select(Project.id, Project.name, func.coalesce(func.sum(Task.actual_hours), 0), func.count(Task.id))
        .join(Task, Task.project_id == Project.id, isouter=True)
        .where(Project.deleted_at.is_(None))
    )
    if user and not is_admin(user):
        stmt = stmt.where(Project.id.in_(_visible_project_ids(user)))
    rows = db.execute(stmt.group_by(Project.id, Project.name).order_by(Project.id)).all()
    return [
        {"project_id": row[0], "name": row[1], "actual_hours": str(row[2]), "task_count": row[3]}
        for row in rows
    ]
