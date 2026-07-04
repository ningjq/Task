from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from api.deps import require_admin
from db.models.member import Member
from db.session import get_db
from schemas.common import ok
from schemas.field_schemas import FieldDefinitionCreate, FieldDefinitionOut, FieldDefinitionUpdate, FieldDefinitionUpdateOut
from services import field_service

# 动态字段配置接口文件
# 对应后续“系统设置 -> 动态字段配置”页面。
# 一期 MVP 先提供基础接口，二期可以扩展成完整可视化配置。
router = APIRouter(prefix="/fields", tags=["fields"])


@router.get("/{table_key}")
def list_fields(table_key: str, db: Session = Depends(get_db), _: Member = Depends(require_admin)):
    # GET /api/v1/fields/{table_key}
    # 查询某张业务表的动态字段定义。
    # table_key 示例：projects / requirements / tasks。
    return ok([FieldDefinitionOut.model_validate(item).model_dump() for item in field_service.list_fields(db, table_key)])


@router.post("")
def create_field(payload: FieldDefinitionCreate, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # POST /api/v1/fields
    # 新增一个动态字段定义。
    # 只有管理员能配置字段，否则普通用户可以绕过字段权限规则。
    field = field_service.create_field(db, payload, user.id)
    return ok(FieldDefinitionOut.model_validate(field).model_dump())


@router.put("/{field_id}")
def update_field(field_id: int, payload: FieldDefinitionUpdate, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # PUT /api/v1/fields/{field_id}
    # 修改字段定义，比如展示名、字段类型、是否必填、下拉选项、排序等。
    # 如果字段类型变化影响已有数据，service 会返回 warning，前端后续可以弹窗提示管理员。
    result = field_service.update_field(db, field_id, payload, user.id)
    return ok(
        FieldDefinitionUpdateOut(
            field=FieldDefinitionOut.model_validate(result["field"]),
            warning=result["warning"],
        ).model_dump()
    )


@router.delete("/{field_id}")
def delete_field(field_id: int, db: Session = Depends(get_db), user: Member = Depends(require_admin)):
    # DELETE /api/v1/fields/{field_id}
    # 删除字段配置使用软删除，不物理删除历史项目数据里的 custom_field_value。
    field = field_service.soft_delete_field(db, field_id, user.id)
    return ok(FieldDefinitionOut.model_validate(field).model_dump())
