from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from schemas.common import VersionedUpdate


class ProjectCreate(BaseModel):
    # 新增项目时前端需要提交的字段。
    # 这里会先做基础校验，例如项目名不能为空、长度不能超过 100。
    name: str = Field(min_length=1, max_length=100)
    owner_id: int
    status: str = "pending"
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    custom_field_value: dict[str, Any] = Field(default_factory=dict)


class ProjectUpdate(VersionedUpdate):
    # 编辑项目时使用的入参。
    # 继承 VersionedUpdate，所以必须带 version，避免多人同时修改互相覆盖。
    name: str | None = Field(default=None, min_length=1, max_length=100)
    owner_id: int | None = None
    status: str | None = None
    description: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    custom_field_value: dict[str, Any] | None = None


class BatchChangeOwner(BaseModel):
    # 批量修改负责人接口的入参。
    # mode 决定是否同步修改下级需求和任务的负责人。
    owner_id: int
    mode: str = "unfinished_children"
    version: int = Field(ge=1)


class ProjectOut(BaseModel):
    # 项目接口返回给前端的结构。
    # from_attributes=True 允许 Pydantic 直接从 SQLAlchemy 模型对象读取字段。
    model_config = ConfigDict(from_attributes=True)

    id: int
    display_no: str | None
    name: str
    owner_id: int
    status: str
    description: str | None
    start_date: date | None
    end_date: date | None
    custom_field_value: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    version: int
