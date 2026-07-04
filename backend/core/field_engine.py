from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any


ALLOWED_FIELD_TYPES = {"text", "textarea", "number", "boolean", "date", "select", "multi_select", "member"}


def validate_custom_fields(values: dict[str, Any] | None, definitions: list[dict[str, Any]]) -> dict[str, Any]:
    # 自定义字段统一从这里校验。
    # 前端传来的 custom_field_value 不能直接入库，必须按字段定义检查必填、类型和候选项。
    values = values or {}
    normalized: dict[str, Any] = {}
    for definition in definitions:
        key = definition["field_key"]
        raw = values.get(key)
        if definition.get("required") and raw in (None, ""):
            raise ValueError(f"Custom field {key} is required.")
        if raw in (None, ""):
            continue
        normalized[key] = coerce_value(key, raw, definition.get("type", "text"), definition.get("options"))
    return normalized


def coerce_value(key: str, value: Any, field_type: str, options: list[str] | None = None) -> Any:
    # 把前端传来的字符串/数字转换成字段定义要求的类型。
    # 如果转换失败，就抛出错误，接口会返回给前端提示用户修改。
    if field_type not in ALLOWED_FIELD_TYPES:
        raise ValueError(f"Unsupported custom field type: {field_type}.")
    if field_type in {"text", "textarea"}:
        return str(value)
    if field_type == "number":
        try:
            return float(Decimal(str(value)))
        except InvalidOperation as exc:
            raise ValueError(f"Custom field {key} must be a number.") from exc
    if field_type == "boolean":
        if isinstance(value, bool):
            return value
        if str(value).lower() in {"true", "1", "yes"}:
            return True
        if str(value).lower() in {"false", "0", "no"}:
            return False
        raise ValueError(f"Custom field {key} must be boolean.")
    if field_type == "date":
        try:
            return date.fromisoformat(str(value)).isoformat()
        except ValueError as exc:
            raise ValueError(f"Custom field {key} must be ISO date.") from exc
    if field_type == "select":
        if options and value not in options:
            raise ValueError(f"Custom field {key} is not in allowed options.")
        return value
    if field_type == "multi_select":
        values = value if isinstance(value, list) else [value]
        normalized = [str(item) for item in values]
        if options:
            invalid = [item for item in normalized if item not in options]
            if invalid:
                raise ValueError(f"Custom field {key} has values outside allowed options.")
        return normalized
    if field_type == "member":
        return int(value)
    return value


def default_value_for_type(field_type: str, options: list[str] | None = None) -> Any:
    # 字段类型修改后，如果旧数据无法转换，就用新类型的默认值替代。
    # 这个行为接近多维表格：字段结构继续可用，但要提示管理员有数据被替代。
    if field_type in {"text", "textarea"}:
        return ""
    if field_type == "number":
        return 0
    if field_type == "boolean":
        return False
    if field_type == "date":
        return None
    if field_type == "select":
        return options[0] if options else None
    if field_type == "multi_select":
        return []
    if field_type == "member":
        return None
    return None


def coerce_or_default(key: str, value: Any, field_type: str, options: list[str] | None = None) -> tuple[Any, bool]:
    # 返回值第二项表示是否发生了“替代”。
    # True = 旧值无法按新类型保存，已经替换成默认值，需要给管理员提示。
    if value in (None, ""):
        return default_value_for_type(field_type, options), False
    try:
        return coerce_value(key, value, field_type, options), False
    except (ValueError, TypeError, InvalidOperation):
        return default_value_for_type(field_type, options), True
