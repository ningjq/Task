from dataclasses import dataclass


# 一期 MVP 使用固定状态机；二期可把这个配置迁移到 lifecycle_config 表。
REQUIREMENT_TRANSITIONS: dict[str, set[str]] = {
    "unassigned": {"scheduled", "canceled"},
    "scheduled": {"in_progress", "paused", "canceled"},
    "in_progress": {"submitted", "paused", "canceled"},
    "submitted": {"completed", "reworking"},
    "reworking": {"in_progress", "submitted", "canceled"},
    "paused": {"in_progress", "canceled"},
    "completed": set(),
    "canceled": set(),
}

TASK_TRANSITIONS: dict[str, set[str]] = {
    "todo": {"in_progress", "canceled"},
    "in_progress": {"done", "paused", "canceled"},
    "paused": {"in_progress", "canceled"},
    "done": set(),
    "canceled": set(),
}

PROJECT_BLOCKED_STATUSES = {"completed", "canceled"}


@dataclass(frozen=True)
class TransitionResult:
    allowed: bool
    message: str = ""


def validate_requirement_transition(current: str, target: str) -> TransitionResult:
    if current == target:
        return TransitionResult(True)
    if target in REQUIREMENT_TRANSITIONS.get(current, set()):
        return TransitionResult(True)
    return TransitionResult(False, f"Requirement status cannot change from {current} to {target}.")


def validate_task_transition(current: str, target: str) -> TransitionResult:
    if current == target:
        return TransitionResult(True)
    if target in TASK_TRANSITIONS.get(current, set()):
        return TransitionResult(True)
    return TransitionResult(False, f"Task status cannot change from {current} to {target}.")


def ensure_project_editable(project_status: str) -> None:
    if project_status in PROJECT_BLOCKED_STATUSES:
        raise ValueError("Completed or canceled projects cannot be edited.")
