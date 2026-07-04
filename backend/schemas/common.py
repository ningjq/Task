from datetime import date, datetime
from decimal import Decimal
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field


T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    # 后端统一响应格式。
    # 所有接口最后都会返回 { code, message, data }，前端只要按一种格式解析即可。
    code: int = 0
    message: str = "success"
    data: T


class VersionedUpdate(BaseModel):
    # 所有“编辑接口”都要带 version，用来做乐观锁校验。
    # 如果前端传来的 version 不是数据库最新值，后端会拒绝覆盖。
    version: int = Field(ge=1)


class AuditOut(BaseModel):
    # 通用审计输出字段。
    # 大多数业务表都有 id、创建时间、更新时间、软删除时间和版本号。
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None
    version: int


class DateRange(BaseModel):
    # 日期范围参数，后续报表筛选会用到。
    start_date: date | None = None
    end_date: date | None = None


class MoneyHours(BaseModel):
    # 工时字段复用结构。
    # estimated_hours 是预估工时，actual_hours 是实际工时。
    estimated_hours: Decimal = Decimal("0")
    actual_hours: Decimal = Decimal("0")


class MessageOut(BaseModel):
    # 简单结果返回结构，适合删除、恢复等只需要提示成功的接口。
    id: int | None = None
    ok: bool = True
    detail: str = "success"


def ok(data: Any) -> dict[str, Any]:
    # API 层统一用 ok() 包装返回，保持前后端协议一致。
    return {"code": 0, "message": "success", "data": data}
