from datetime import date, datetime, time, timedelta
from decimal import Decimal


WORK_START = time(9, 30)
WORK_MID_END = time(12, 0)
WORK_MID_START = time(13, 30)
WORK_END = time(18, 30)


def normalize_half_hour(value: Decimal | float | int | None) -> Decimal:
    # 后端强制校验最小工时单位，避免绕过前端直接提交 0.3 小时之类的脏数据。
    if value is None:
        return Decimal("0")
    hours = Decimal(str(value))
    if hours < 0:
        raise ValueError("Hours cannot be negative.")
    if hours % Decimal("0.5") != 0:
        raise ValueError("Hours must use 0.5 as the minimum unit.")
    return hours


def is_workday(day: date, holidays: set[date] | None = None) -> bool:
    return day.weekday() < 5 and day not in (holidays or set())


def working_hours_between(start: datetime, end: datetime, holidays: set[date] | None = None) -> Decimal:
    if end <= start:
        return Decimal("0")
    holidays = holidays or set()
    current = start
    total_minutes = 0
    while current.date() <= end.date():
        if is_workday(current.date(), holidays):
            for period_start, period_end in ((WORK_START, WORK_MID_END), (WORK_MID_START, WORK_END)):
                begin = datetime.combine(current.date(), period_start)
                finish = datetime.combine(current.date(), period_end)
                window_start = max(begin, start)
                window_end = min(finish, end)
                if window_end > window_start:
                    total_minutes += int((window_end - window_start).total_seconds() // 60)
        current = datetime.combine(current.date() + timedelta(days=1), time.min)
    return Decimal(total_minutes) / Decimal(60)


def is_overdue(due_at: datetime | None, status: str, done_statuses: set[str]) -> bool:
    return bool(due_at and status not in done_statuses and utc_now() > due_at)


def risk_reasons(
    due_at: datetime | None,
    updated_at: datetime | None,
    estimated_hours: Decimal | None,
    actual_hours: Decimal | None,
    pending_feedback_days: int = 0,
    due_threshold_days: int = 3,
    stale_days: int = 7,
) -> list[str]:
    now = utc_now()
    reasons: list[str] = []
    # 返回风险原因编码，前端负责把编码渲染成标签和颜色。
    if due_at and due_at >= now and (due_at - now).days < due_threshold_days:
        reasons.append("near_due")
    if updated_at and (now - updated_at).days > stale_days:
        reasons.append("stale")
    if pending_feedback_days > 3:
        reasons.append("feedback_waiting")
    if estimated_hours is not None and actual_hours is not None and actual_hours > estimated_hours:
        reasons.append("hours_exceeded")
    return reasons
from utils.time import utc_now
