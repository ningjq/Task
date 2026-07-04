from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.deps import current_user, is_admin, require_admin
from db.models.member import Member
from db.session import get_db
from schemas.common import ok
from schemas.log_schemas import RequirementChangeLogOut
from schemas.requirement_schemas import RequirementCreate, RequirementOut, RequirementStatusChange, RequirementUpdate
from services import log_service, requirement_service

# 需求管理接口文件
# 对应前端“需求管理”页面。
# 需求是生命周期管理的核心对象，支持状态流转、变更日志、软删除和恢复。
router = APIRouter(prefix="/requirements", tags=["requirements"])


@router.get("")
def list_requirements(
    project_id: int | None = None,
    include_deleted: bool = False,
    db: Session = Depends(get_db),
    user: Member = Depends(current_user),
):
    # include_deleted=true 时用于“归档/回收站”场景。
    items = [
        requirement_service.decorate_requirement(item)
        for item in requirement_service.list_requirements(db, project_id, include_deleted, user)
    ]
    return ok([RequirementOut.model_validate(item).model_dump() for item in items])


@router.post("")
def create_requirement(payload: RequirementCreate, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # POST /api/v1/requirements
    # 新增需求。
    # 后端会校验所属项目是否存在、项目状态是否允许新增需求、自定义字段是否合法。
    if not is_admin(user) and payload.owner_id != user.id and payload.requester_id != user.id:
        # 普通用户不能替别人提交/负责需求，避免绕过前端伪造 owner_id。
        raise HTTPException(status_code=403, detail="Normal users can only create related requirements.")
    requirement = requirement_service.create_requirement(db, payload, user.id)
    return ok(RequirementOut.model_validate(requirement).model_dump())


@router.get("/{requirement_id}")
def get_requirement(requirement_id: int, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # GET /api/v1/requirements/{requirement_id}
    # 查询单个需求详情。
    return ok(RequirementOut.model_validate(requirement_service.get_requirement(db, requirement_id, user=user)).model_dump())


@router.put("/{requirement_id}")
def update_requirement(requirement_id: int, payload: RequirementUpdate, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # PUT /api/v1/requirements/{requirement_id}
    # 编辑需求基础信息。
    # 注意：生命周期状态流转不走这个接口，而是走 change-status 专用接口。
    if not is_admin(user) and payload.owner_id is not None and payload.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Normal users cannot transfer requirement owner.")
    requirement_service.get_requirement(db, requirement_id, user=user)
    requirement = requirement_service.update_requirement(db, requirement_id, payload, user.id)
    return ok(RequirementOut.model_validate(requirement).model_dump())


@router.post("/{requirement_id}/change-status")
def change_status(requirement_id: int, payload: RequirementStatusChange, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # 状态流转是独立接口，不混在普通编辑里，方便做权限和日志追踪。
    requirement_service.get_requirement(db, requirement_id, user=user)
    requirement = requirement_service.change_requirement_status(db, requirement_id, payload, user.id)
    return ok(RequirementOut.model_validate(requirement).model_dump())


@router.delete("/{requirement_id}")
def delete_requirement(requirement_id: int, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # DELETE /api/v1/requirements/{requirement_id}
    # 软删除需求，并级联软删除需求下的任务。
    requirement = requirement_service.soft_delete_requirement(db, requirement_id, user.id)
    return ok(RequirementOut.model_validate(requirement).model_dump())


@router.post("/{requirement_id}/restore")
def restore_requirement(requirement_id: int, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # POST /api/v1/requirements/{requirement_id}/restore
    # 恢复需求，并恢复同一删除批次下的任务。
    requirement = requirement_service.restore_requirement(db, requirement_id, user.id)
    return ok(RequirementOut.model_validate(requirement).model_dump())


@router.get("/{requirement_id}/change-logs")
def change_logs(requirement_id: int, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # GET /api/v1/requirements/{requirement_id}/change-logs
    # 查看某个需求的变更历史。
    # 变更日志用于追溯谁在什么时候改了什么。
    requirement_service.get_requirement(db, requirement_id, user=user)
    return ok([RequirementChangeLogOut.model_validate(item).model_dump() for item in log_service.list_requirement_logs(db, requirement_id)])
