from typing import Any


def diff_dict(before: dict[str, Any], after: dict[str, Any], ignored: set[str] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    # 对比两个 dict，只返回发生变化的字段。
    # before_diff 保存旧值，after_diff 保存新值，方便变更日志展示“改了什么”。
    ignored = ignored or set()
    before_diff: dict[str, Any] = {}
    after_diff: dict[str, Any] = {}
    for key in sorted(set(before) | set(after)):
        if key in ignored:
            continue
        if before.get(key) != after.get(key):
            before_diff[key] = before.get(key)
            after_diff[key] = after.get(key)
    return before_diff, after_diff
