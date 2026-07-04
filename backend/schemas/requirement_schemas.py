from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from schemas.common import VersionedUpdate


class RequirementCreate(BaseModel):
    # 新增需求时的入参。
    # 需求必须属于某个项目，并且必须指定负责人。
    project_id: int
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    life_cycle_status: str = "unassigned"
    source_type: str = "system"
    owner_id: int
    requester_id: int | None = None
    priority: str = "normal"
    due_at: datetime | None = None
    progress: int = Field(default=0, ge=0, le=100)
    estimated_hours: Decimal = Decimal("0")
    actual_hours: Decimal = Decimal("0")
    custom_field_value: dict[str, Any] = Field(default_factory=dict)


class RequirementUpdate(VersionedUpdate):
    # 编辑需求基础信息的入参。
    # 生命周期状态不在这里改，状态流转走 RequirementStatusChange 专用接口。
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    owner_id: int | None = None
    requester_id: int | None = None
    priority: str | None = None
    due_at: datetime | None = None
    progress: int | None = Field(default=None, ge=0, le=100)
    estimated_hours: Decimal | None = None
    actual_hours: Decimal | None = None
    custom_field_value: dict[str, Any] | None = None


class RequirementStatusChange(BaseModel):
    # 需求状态流转接口的入参。
    # target_status 是目标状态，version 用来做并发控制。
    target_status: str
    version: int = Field(ge=1)


class RequirementOut(BaseModel):
    # 需求返回给前端的完整结构。
    # is_overdue 和 risk_reasons 是后端计算出来的展示字段，不一定直接存库。
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    display_no: str | None
    title: str
    description: str | None
    life_cycle_status: str
    source_type: str
    owner_id: int
    requester_id: int | None
    priority: str
    due_at: datetime | None
    progress: int
    estimated_hours: Decimal
    actual_hours: Decimal
    is_split_task: bool
    custom_field_value: dict[str, Any]
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    version: int
    is_overdue: bool = False
    risk_reasons: list[str] = Field(default_factory=list)
