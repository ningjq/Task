from datetime import date, datetime
from decimal import Decimal
from typing import Any


def model_to_dict(model: Any) -> dict[str, Any]:
    # SQLAlchemy 模型不能直接安全地写进 JSON 日志。
    # 这个函数把模型按列转成普通 dict，并把日期、Decimal 转成字符串。
    result: dict[str, Any] = {}
    for column in model.__table__.columns:
        value = getattr(model, column.name)
        if isinstance(value, (datetime, date)):
            result[column.name] = value.isoformat()
        elif isinstance(value, Decimal):
            result[column.name] = str(value)
        else:
            result[column.name] = value
    return result
