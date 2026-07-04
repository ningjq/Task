from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from db.models.member import Member
from db.session import get_db
from services.member_service import get_member


ADMIN_ROLES = {"super_admin", "admin"}


def is_admin(member: Member) -> bool:
    # 后端统一用这个函数判断管理员角色。
    # 这样以后新增角色时，只需要改这里，不用到处搜索 role 字符串。
    return member.role in ADMIN_ROLES


def current_user(
    db: Session = Depends(get_db),
    x_user_id: int | None = Header(default=1, alias="X-User-Id"),
) -> Member:
    # 当前项目还没接登录系统，所以用请求头 X-User-Id 模拟“当前登录用户”。
    # 默认值是 1，也就是 seed_defaults 里创建的系统管理员。
    member = get_member(db, x_user_id or 1)
    if member.status != "enabled":
        raise HTTPException(status_code=403, detail="User is disabled.")
    return member


def require_admin(member: Member = Depends(current_user)) -> Member:
    # 管理员权限依赖。
    # 哪个接口参数里写 Depends(require_admin)，就表示只有 admin/super_admin 能调用。
    if not is_admin(member):
        raise HTTPException(status_code=403, detail="Admin permission required.")
    return member
