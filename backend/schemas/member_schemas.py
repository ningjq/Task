from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from schemas.common import VersionedUpdate


class MemberCreate(BaseModel):
    # 新增成员时的入参。
    # 密码只在创建时传入，返回给前端时不会返回 password/password_hash。
    username: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=6, max_length=128)
    real_name: str = Field(min_length=1, max_length=50)
    email: EmailStr | None = None
    role: str = "user"
    status: str = "enabled"


class MemberUpdate(VersionedUpdate):
    # 编辑成员时的入参。
    # 当前 MVP 支持改姓名、邮箱、角色和状态。
    real_name: str | None = Field(default=None, min_length=1, max_length=50)
    email: EmailStr | None = None
    role: str | None = None
    status: str | None = None


class MemberOut(BaseModel):
    # 成员列表和成员详情返回结构。
    # 注意这里故意不包含 password_hash，避免密码哈希泄露到前端。
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    real_name: str
    email: str | None
    role: str
    status: str
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    version: int
