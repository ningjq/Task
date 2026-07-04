from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import current_user, require_admin
from db.models.member import Member
from db.session import get_db
from schemas.common import ok
from schemas.member_schemas import MemberCreate, MemberOut, MemberUpdate
from services import member_service

# 成员管理接口文件
# 对应前端“成员管理”页面。
# 这里负责成员列表、新增成员、编辑成员、删除成员这些 HTTP 接口。
# 注意：真正的业务逻辑在 services/member_service.py，接口层只负责收参和返回。
router = APIRouter(prefix="/members", tags=["members"])


@router.get("")
def list_members(db: Session = Depends(get_db), _: Member = Depends(current_user)):
    # GET /api/v1/members
    # 查询成员列表。
    # current_user 表示必须是已启用用户才能访问；MVP 里用 X-User-Id 模拟登录。
    return ok([MemberOut.model_validate(item).model_dump() for item in member_service.list_members(db)])


@router.get("/me")
def get_me(user: Member = Depends(current_user)):
    # GET /api/v1/members/me
    # 返回当前登录用户信息。前端用它判断是否显示删除、恢复、日志等管理员功能。
    return ok(MemberOut.model_validate(user).model_dump())


@router.post("")
def create_member(payload: MemberCreate, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # POST /api/v1/members
    # 新增成员。
    # require_admin 表示只有管理员/超级管理员能新增成员。
    # payload 会先经过 MemberCreate 校验，例如密码至少 6 位。
    member = member_service.create_member(db, payload, user.id)
    return ok(MemberOut.model_validate(member).model_dump())


@router.put("/{member_id}")
def update_member(member_id: int, payload: MemberUpdate, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # PUT /api/v1/members/{member_id}
    # 编辑成员信息。
    # payload 里必须带 version，后端用它做乐观锁校验。
    member = member_service.update_member(db, member_id, payload, user.id)
    return ok(MemberOut.model_validate(member).model_dump())


@router.delete("/{member_id}")
def delete_member(member_id: int, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # DELETE /api/v1/members/{member_id}
    # 删除成员。这里的删除是软删除，不会从数据库物理移除。
    member = member_service.soft_delete_member(db, member_id, user.id)
    return ok(MemberOut.model_validate(member).model_dump())
