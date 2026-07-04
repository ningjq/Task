from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from schemas.common import VersionedUpdate


class FieldDefinitionCreate(BaseModel):
    # 新增动态字段定义时的入参。
    # 动态字段用于给项目/需求/任务扩展自定义字段，不需要频繁改数据库表结构。
    table_key: str = Field(min_length=1, max_length=50)
    field_key: str = Field(min_length=1, max_length=50)
    label: str = Field(min_length=1, max_length=50)
    field_source_type: str = "system_custom"
    type: str = "text"
    required: bool = False
    visible: bool = True
    editable: bool = True
    sort_order: int = 100
    options: list[str] | None = None
    view_role_ids: list[str] | None = None
    edit_role_ids: list[str] | None = None
    linked_rule: dict[str, Any] | None = None


class FieldDefinitionUpdate(VersionedUpdate):
    # 编辑动态字段定义时的入参。
    # 字段 key 不允许随便改，避免旧数据里的 custom_field_value 对不上。
    label: str | None = None
    # type 可以像多维表格一样修改。
    # 如果已有业务数据，后端会尝试转换，不能转换的值会替换成新类型默认值并返回提示。
    type: str | None = None
    required: bool | None = None
    visible: bool | None = None
    editable: bool | None = None
    sort_order: int | None = None
    options: list[str] | None = None
    view_role_ids: list[str] | None = None
    edit_role_ids: list[str] | None = None
    linked_rule: dict[str, Any] | None = None


class FieldDefinitionOut(BaseModel):
    # 动态字段定义返回结构。
    # 前端会根据这些配置决定表单上显示哪些额外字段。
    model_config = ConfigDict(from_attributes=True)

    id: int
    table_key: str
    field_key: str
    label: str
    field_source_type: str
    type: str
    required: bool
    visible: bool
    editable: bool
    sort_order: int
    options: list[str] | None
    view_role_ids: list[str] | None
    edit_role_ids: list[str] | None
    linked_rule: dict[str, Any] | None
    deleted_at: datetime | None
    version: int


class FieldDefinitionUpdateOut(BaseModel):
    # 修改字段配置后的返回结构。
    # warning 用来提示“已有数据被替换”等风险信息，前端后续可以弹窗展示。
    field: FieldDefinitionOut
    warning: str | None = None
