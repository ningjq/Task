from pydantic import BaseModel, ConfigDict


class OperationLogOut(BaseModel):
    # 全局操作日志返回结构。
    # before_data / after_data 是撤销功能依赖的数据快照。
    model_config = ConfigDict(from_attributes=True)

    id: int
    table_name: str
    record_id: int
    operate_type: str
    before_data: dict
    after_data: dict
    operate_user_id: int | None
    created_at: str
    delete_batch_id: str | None


class RequirementChangeLogOut(BaseModel):
    # 需求专项变更日志返回结构。
    # 它只记录需求相关变更，用于需求详情页追溯历史。
    model_config = ConfigDict(from_attributes=True)

    id: int
    requirement_id: int
    change_type: str
    before_data: dict
    after_data: dict
    operate_user_id: int | None
    created_at: str
