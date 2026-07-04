from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.deps import current_user, is_admin, require_admin
from db.models.member import Member
from db.session import get_db
from schemas.common import ok
from schemas.project_schemas import BatchChangeOwner, ProjectCreate, ProjectOut, ProjectUpdate
from services import project_service

# 项目管理接口文件
# 对应前端“项目管理”页面。
# 项目是系统最大的业务容器，需求和任务都挂在项目下面。
router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("")
def list_projects(include_deleted: bool = False, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # API 层只做三件事：接参数、调用 service、包装返回。
    # 具体业务规则不要写在这里，放到 service 里更容易测试。
    return ok([ProjectOut.model_validate(item).model_dump() for item in project_service.list_projects(db, include_deleted, user)])


@router.post("")
def create_project(payload: ProjectCreate, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # payload 已经被 ProjectCreate 校验，例如 name 不能为空。
    # 这里不直接写数据库，而是交给 project_service.create_project。
    # 这样 API 层保持薄，业务规则集中在 service 层。
    if not is_admin(user) and payload.owner_id != user.id:
        # 普通用户只能给自己创建项目，不能绕过前端把项目负责人设成别人。
        raise HTTPException(status_code=403, detail="Normal users can only create owned projects.")
    project = project_service.create_project(db, payload, user.id)
    return ok(ProjectOut.model_validate(project).model_dump())


@router.get("/{project_id}")
def get_project(project_id: int, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # GET /api/v1/projects/{project_id}
    # 查询单个项目详情。
    return ok(ProjectOut.model_validate(project_service.get_project(db, project_id, user=user)).model_dump())


@router.put("/{project_id}")
def update_project(project_id: int, payload: ProjectUpdate, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # PUT /api/v1/projects/{project_id}
    # 编辑项目。必须带 version，防止多人同时编辑互相覆盖。
    if not is_admin(user) and payload.owner_id is not None and payload.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Normal users cannot transfer project owner.")
    project_service.get_project(db, project_id, user=user)
    project = project_service.update_project(db, project_id, payload, user.id)
    return ok(ProjectOut.model_validate(project).model_dump())


@router.delete("/{project_id}")
def delete_project(project_id: int, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # DELETE /api/v1/projects/{project_id}
    # 软删除项目，并级联软删除项目下的需求和任务。
    project = project_service.soft_delete_project(db, project_id, user.id)
    return ok(ProjectOut.model_validate(project).model_dump())


@router.post("/{project_id}/restore")
def restore_project(project_id: int, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # POST /api/v1/projects/{project_id}/restore
    # 恢复项目，同时恢复同一批次被级联删除的需求和任务。
    project = project_service.restore_project(db, project_id, user.id)
    return ok(ProjectOut.model_validate(project).model_dump())


@router.post("/{project_id}/batch-change-owner")
def batch_change_owner(project_id: int, payload: BatchChangeOwner, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # POST /api/v1/projects/{project_id}/batch-change-owner
    # 批量修改项目负责人，并可按模式同步下级需求/任务负责人。
    return ok(project_service.batch_change_owner(db, project_id, payload, user.id))
