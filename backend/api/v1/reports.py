from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import current_user
from db.models.member import Member
from db.session import get_db
from schemas.common import ok
from services import report_service

# 报表接口文件
# 对应前端“工作台”和“统计报表”页面。
# 这里提供汇总数据，不负责复杂图表渲染；图表渲染留给前端。
router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # GET /api/v1/reports/dashboard
    # 工作台顶部指标：项目数、需求数、任务数、延期数、实际工时。
    return ok(report_service.dashboard(db, user))


@router.get("/member")
def member_report(db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # GET /api/v1/reports/member
    # 按成员汇总任务数和实际工时。
    return ok(report_service.member_report(db, user))


@router.get("/project")
def project_report(db: Session = Depends(get_db), user: Member = Depends(current_user)):
    # GET /api/v1/reports/project
    # 按项目汇总任务数和实际工时。
    return ok(report_service.project_report(db, user))
