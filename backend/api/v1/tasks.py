from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.deps import current_user, is_admin, require_admin
from db.models.member import Member
from db.session import get_db
from schemas.common import ok
from schemas.task_schemas import TaskCreate, TaskMove, TaskOut, TaskStatusChange, TaskUpdate
from services import task_service

# 任务管理接口文件
# 对应前端“任务管理”页面。
# 任务属于需求，用于拆分工作、填写工时、计算需求和项目工作量。
router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("")
def list_tasks(
    project_id: int | None = None,
    requirement_id: int | None = None,
    include_deleted: bool = False,
    db: Session = Depends(get_db),
    user: Member = Depends(current_user),
):
    # GET /api/v1/tasks
    # 查询任务列表。
    # project_id / requirement_id 是可选筛选条件。
    # include_deleted=true 时可以查到已软删除任务。
    return ok([TaskOut.model_validate(item).model_dump() for item in task_service.list_tasks(db, project_id, requirement_id, include_deleted, user)])


@router.post("")
def create_task(payload: TaskCreate, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # POST /api/v1/tasks
    # 新增任务。
    # 后端会自动把任务的 project_id 设置成所属需求的 project_id。
    from services import requirement_service
    requirement_service.get_requirement(db, payload.requirement_id, user=user)
    task = task_service.create_task(db, payload, user.id)
    return ok(TaskOut.model_validate(task).model_dump())


@router.get("/{task_id}")
def get_task(task_id: int, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # GET /api/v1/tasks/{task_id}
    # 查询单个任务详情。
    return ok(TaskOut.model_validate(task_service.get_task(db, task_id, user=user)).model_dump())


@router.put("/{task_id}")
def update_task(task_id: int, payload: TaskUpdate, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # PUT /api/v1/tasks/{task_id}
    # 编辑任务。工时、负责人、进度、自定义字段都可以在这里更新。
    if not is_admin(user) and payload.owner_id is not None and payload.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Normal users cannot transfer task owner.")
    task_service.get_task(db, task_id, user=user)
    task = task_service.update_task(db, task_id, payload, user.id)
    return ok(TaskOut.model_validate(task).model_dump())


@router.post("/{task_id}/change-status")
def change_status(task_id: int, payload: TaskStatusChange, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # POST /api/v1/tasks/{task_id}/change-status
    # 任务状态流转专用接口。
    # 后端会校验 todo -> in_progress -> done 等状态规则。
    task_service.get_task(db, task_id, user=user)
    task = task_service.change_task_status(db, task_id, payload, user.id)
    return ok(TaskOut.model_validate(task).model_dump())


@router.post("/{task_id}/move")
def move_task(task_id: int, payload: TaskMove, db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # POST /api/v1/tasks/{task_id}/move
    # 跨需求移动任务。
    # 不能直接改 requirement_id，因为还要同步维护冗余的 project_id 和工时汇总。
    from services import requirement_service
    task_service.get_task(db, task_id, user=user)
    requirement_service.get_requirement(db, payload.target_requirement_id, user=user)
    task = task_service.move_task(db, task_id, payload, user.id)
    return ok(TaskOut.model_validate(task).model_dump())


@router.delete("/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # DELETE /api/v1/tasks/{task_id}
    # 软删除任务。删除后后端会重新汇总上层需求工时。
    task = task_service.soft_delete_task(db, task_id, user.id)
    return ok(TaskOut.model_validate(task).model_dump())


@router.post("/{task_id}/restore")
def restore_task(task_id: int, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # POST /api/v1/tasks/{task_id}/restore
    # 恢复任务。恢复后后端会重新汇总上层需求工时。
    task = task_service.restore_task(db, task_id, user.id)
    return ok(TaskOut.model_validate(task).model_dump())
