from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, ForeignKey, Numeric, String, Table, Column
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.session import AuditMixin, Base


task_collaborator_rel = Table(
    # 多对多中间表：一个任务可以有多个协作人，一个成员也可以协作多个任务。
    "task_collaborator_rel",
    Base.metadata,
    Column("task_id", ForeignKey("tasks.id"), primary_key=True),
    Column("member_id", ForeignKey("members.id"), primary_key=True),
)


class TaskCollaborator(Base):
    __table__ = task_collaborator_rel


class Task(AuditMixin, Base):
    __tablename__ = "tasks"

    # 任务同时保存 project_id 和 requirement_id。
    # project_id 是冗余字段，用来更快查询某项目下所有任务。
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False, index=True)
    requirement_id: Mapped[int] = mapped_column(ForeignKey("requirements.id"), nullable=False, index=True)
    display_no: Mapped[str | None] = mapped_column(String(30), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("members.id"), nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(20), default="normal", nullable=False, index=True)
    # 任务状态和需求状态分开，任务一般是 todo / in_progress / done。
    status: Mapped[str] = mapped_column(String(30), default="todo", nullable=False, index=True)
    due_at: Mapped[datetime | None] = mapped_column(nullable=True, index=True)
    progress: Mapped[int] = mapped_column(default=0, nullable=False)
    estimated_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    actual_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    custom_field_value: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    project = relationship("Project", back_populates="tasks")
    requirement = relationship("Requirement", back_populates="tasks")
    owner = relationship("Member", foreign_keys=[owner_id])
    # collaborators 通过上面的中间表关联成员。
    collaborators = relationship("Member", secondary=task_collaborator_rel)
