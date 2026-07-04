from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import require_admin
from db.models.member import Member
from db.session import get_db
from schemas.common import ok
from schemas.log_schemas import OperationLogOut
from services import log_service

# 操作日志接口文件
# 对应后续“操作日志 / 审计日志”页面。
# 日志用于追踪谁新增、修改、删除了哪些数据。
router = APIRouter(prefix="/logs", tags=["logs"])


@router.get("/operations")
def list_operation_logs(table_name: str | None = None, db: Session = Depends(get_db), _: Member = Depends(require_admin)):
    # GET /api/v1/logs/operations
    # 查询全局操作日志。
    # table_name 可选，用于只看某张表的日志，例如 projects。
    # 只有管理员能看日志，避免普通用户看到过多审计信息。
    return ok([OperationLogOut.model_validate(item).model_dump() for item in log_service.list_operation_logs(db, table_name)])


@router.post("/operations/{log_id}/undo")
def undo_operation(log_id: int, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # POST /api/v1/logs/operations/{log_id}/undo
    # 根据日志快照撤销单步操作。
    # 撤销逻辑在 service 层完成，接口层只负责收日志 ID 和返回结果。
    undo_log = log_service.undo_operation_log(db, log_id, user.id)
    return ok(OperationLogOut.model_validate(undo_log).model_dump())
