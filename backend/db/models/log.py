from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.session import Base


class OperationLog(Base):
    # 全局操作日志表。
    # 新增、修改、删除、恢复、撤销等操作都会写入这里。
    __tablename__ = "operation_logs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    # table_name + record_id 定位“哪张表的哪条数据被操作了”。
    table_name: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    record_id: Mapped[int] = mapped_column(nullable=False, index=True)
    # operate_type 记录动作类型，例如 create/update/delete/restore/undo。
    operate_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    # before_data / after_data 是撤销功能的核心快照。
    before_data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    after_data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    operate_user_id: Mapped[int | None] = mapped_column(ForeignKey("members.id"), nullable=True, index=True)
    created_at: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    delete_batch_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)

    operate_user = relationship("Member")


class RequirementChangeLog(Base):
    # 需求专项变更日志。
    # 它比全局日志更聚焦需求生命周期，后续需求详情页可以直接展示。
    __tablename__ = "requirement_change_logs"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    requirement_id: Mapped[int] = mapped_column(ForeignKey("requirements.id"), nullable=False, index=True)
    change_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    before_data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    after_data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    operate_user_id: Mapped[int | None] = mapped_column(ForeignKey("members.id"), nullable=True, index=True)
    created_at: Mapped[str] = mapped_column(String(30), nullable=False, index=True)

    requirement = relationship("Requirement")
    operate_user = relationship("Member")
