from datetime import date

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.session import AuditMixin, Base


class Project(AuditMixin, Base):
    # __tablename__ 对应数据库里的表名。
    __tablename__ = "projects"

    # display_no 是给用户看的编号；真正的数据库主键仍然是 id。
    display_no: Mapped[str | None] = mapped_column(String(20), index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    # run_mode 是早期设计留下的兼容字段，当前版本先不在页面和接口中暴露。
    # 先保留它可以避免本地已有 SQLite 表结构不一致导致启动失败。
    run_mode: Mapped[str] = mapped_column(String(30), default="system", nullable=False, index=True)
    # ForeignKey 表示外键，这里关联 members.id，说明项目负责人必须是一个成员。
    owner_id: Mapped[int] = mapped_column(ForeignKey("members.id"), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    start_date: Mapped[date | None] = mapped_column(nullable=True)
    end_date: Mapped[date | None] = mapped_column(nullable=True)
    # 项目自定义字段值统一存在这里。
    # 管理员新增“项目等级、合同金额、项目说明”等字段时，不再给 projects 表新增真实列。
    custom_field_value: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    # relationship 不是数据库字段，是 SQLAlchemy 帮我们建立的对象关系。
    # 有了它以后可以 project.owner 直接拿到负责人对象。
    owner = relationship("Member", back_populates="owned_projects", foreign_keys=[owner_id])
    requirements = relationship("Requirement", back_populates="project")
    tasks = relationship("Task", back_populates="project")
