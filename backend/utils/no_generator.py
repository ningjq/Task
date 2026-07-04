def requirement_no(project_id: int, seq: int) -> str:
    # 需求展示编号：项目 id + 项目内顺序号。
    # 例如 3-00001 表示项目 3 下的第 1 个需求。
    return f"{project_id}-{seq:05d}"


def task_no(requirement_display_no: str, seq: int) -> str:
    # 任务展示编号：需求编号 + 需求内任务顺序号。
    # 例如 3-00001-001 表示某需求下的第 1 个任务。
    return f"{requirement_display_no}-{seq:03d}"
