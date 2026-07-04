from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from schemas.common import VersionedUpdate


class TaskCreate(BaseModel):
    # 新增任务时的入参。
    # 任务必须挂在某个需求下，后端会自动补 project_id。
    requirement_id: int
    title: str = Field(min_length=1, max_length=200)
    owner_id: int
    priority: str = "normal"
    status: str = "todo"
    due_at: datetime | None = None
    progress: int = Field(default=0, ge=0, le=100)
    estimated_hours: Decimal = Decimal("0")
    actual_hours: Decimal = Decimal("0")
    custom_field_value: dict[str, Any] = Field(default_factory=dict)
    collaborator_ids: list[int] = Field(default_factory=list)


class TaskUpdate(VersionedUpdate):
    # 编辑任务时的入参。
    # collaborator_ids 为空表示不改协作人，传列表表示重设协作人。
    title: str | None = Field(default=None, min_length=1, max_length=200)
    owner_id: int | None = None
    priority: str | None = None
    status: str | None = None
    due_at: datetime | None = None
    progress: int | None = Field(default=None, ge=0, le=100)
    estimated_hours: Decimal | None = None
    actual_hours: Decimal | None = None
    custom_field_value: dict[str, Any] | None = None
    collaborator_ids: list[int] | None = None


class TaskMove(BaseModel):
    # 移动任务到其他需求时的入参。
    # 需要 version，防止把别人刚改过的任务移动走。
    target_requirement_id: int
    version: int = Field(ge=1)


class TaskStatusChange(BaseModel):
    # 任务状态流转接口的入参。
    # 状态规则由后端状态机校验。
    target_status: str
    version: int = Field(ge=1)


class TaskOut(BaseModel):
    # 任务返回给前端的完整结构。
    # is_overdue 和 risk_reasons 是后端实时计算的辅助展示字段。
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    requirement_id: int
    display_no: str | None
    title: str
    owner_id: int
    priority: str
    status: str
    due_at: datetime | None
    progress: int
    estimated_hours: Decimal
    actual_hours: Decimal
    custom_field_value: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    version: int
    is_overdue: bool = False
    risk_reasons: list[str] = Field(default_factory=list)
