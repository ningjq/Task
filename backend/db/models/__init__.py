# 模型聚合入口。
# session.py 里会导入这个文件，让 SQLAlchemy 一次性发现所有数据库表。
from db.models.feedback import Feedback
from db.models.field_definition import FieldDefinition
from db.models.log import OperationLog, RequirementChangeLog
from db.models.member import Member
from db.models.project import Project
from db.models.requirement import Requirement
from db.models.task import Task, TaskCollaborator

__all__ = [
    # __all__ 明确声明“从 db.models 导出哪些模型”，方便其他文件统一导入。
    "Feedback",
    "FieldDefinition",
    "Member",
    "OperationLog",
    "Project",
    "Requirement",
    "RequirementChangeLog",
    "Task",
    "TaskCollaborator",
]
