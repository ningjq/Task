from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.session import AuditMixin, Base


class Feedback(AuditMixin, Base):
    # 反馈表。
    # 当前 MVP 先建表预留，后续“反馈管理”页面会使用它。
    __tablename__ = "feedback"

    # 反馈可以挂在需求上，也可以挂在任务上，所以两个外键都允许为空。
    requirement_id: Mapped[int | None] = mapped_column(ForeignKey("requirements.id"), nullable=True, index=True)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id"), nullable=True, index=True)
    # content 是用户提交的反馈正文。
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # status 用来标记反馈是否已处理，例如 open / resolved。
    status: Mapped[str] = mapped_column(String(30), default="open", nullable=False, index=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("members.id"), nullable=True, index=True)

    requirement = relationship("Requirement")
    task = relationship("Task")
    owner = relationship("Member")
