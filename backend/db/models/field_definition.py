from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from db.session import AuditMixin, Base


class FieldDefinition(AuditMixin, Base):
    # 动态字段定义表。
    # 例如给需求新增“业务价值”字段，就会在这里保存字段配置。
    __tablename__ = "field_definitions"

    # table_key 表示字段挂在哪张业务表上，例如 requirements 或 tasks。
    table_key: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    # field_key 是程序内部使用的字段名，保存到 custom_field_value JSON 里。
    field_key: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    # label 是给用户看的中文字段名。
    label: Mapped[str] = mapped_column(String(50), nullable=False)
    # field_source_type 区分系统内配置字段和外部表格导入字段。
    field_source_type: Mapped[str] = mapped_column(String(30), default="system_custom", nullable=False)
    # type 决定前端渲染成文本框、下拉框等控件。
    type: Mapped[str] = mapped_column(String(20), default="text", nullable=False)
    required: Mapped[bool] = mapped_column(default=False, nullable=False)
    visible: Mapped[bool] = mapped_column(default=True, nullable=False)
    editable: Mapped[bool] = mapped_column(default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(default=100, nullable=False)
    # options 保存 select 这类字段的候选值。
    options: Mapped[list | None] = mapped_column(JSON, nullable=True)
    # view_role_ids/edit_role_ids 用来做字段级权限控制。
    view_role_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)
    edit_role_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)
    # linked_rule 预留给字段联动规则，例如选择 A 后显示 B。
    linked_rule: Mapped[dict | None] = mapped_column(JSON, nullable=True)
