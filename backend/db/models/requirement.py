from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.session import AuditMixin, Base


class Requirement(AuditMixin, Base):
    __tablename__ = "requirements"

    # 需求属于某个项目，所以保存 project_id。
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable=False, index=True)
    display_no: Mapped[str | None] = mapped_column(String(20), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    # 生命周期状态，例如 unassigned、scheduled、in_progress、completed。
    # 一期 MVP 用固定状态机，二期可改成配置表驱动。
    life_cycle_status: Mapped[str] = mapped_column(String(30), default="unassigned", nullable=False, index=True)
    # 来源：system 表示系统内录入，excel/sheet 表示外部表格导入。
    source_type: Mapped[str] = mapped_column(String(20), default="system", nullable=False, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("members.id"), nullable=False, index=True)
    requester_id: Mapped[int | None] = mapped_column(ForeignKey("members.id"), nullable=True, index=True)
    priority: Mapped[str] = mapped_column(String(20), default="normal", nullable=False, index=True)
    due_at: Mapped[datetime | None] = mapped_column(nullable=True, index=True)
    progress: Mapped[int] = mapped_column(default=0, nullable=False)
    estimated_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    actual_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    is_split_task: Mapped[bool] = mapped_column(default=False, nullable=False)
    # custom_field_value 存所有自定义字段。
    # 好处是不需要每加一个字段就改数据库表结构。
    custom_field_value: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    # 这些时间字段用于追踪需求流转节点。
    submitted_at: Mapped[datetime | None] = mapped_column(nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(nullable=True)
    paused_at: Mapped[datetime | None] = mapped_column(nullable=True)
    canceled_at: Mapped[datetime | None] = mapped_column(nullable=True)

    project = relationship("Project", back_populates="requirements")
    owner = relationship("Member", foreign_keys=[owner_id])
    requester = relationship("Member", foreign_keys=[requester_id])
    tasks = relationship("Task", back_populates="requirement")
