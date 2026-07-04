from pathlib import Path
import os
import sys
from uuid import uuid4

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite:///./pm_test.db")

from main import app


client = TestClient(app)


def headers(name: str) -> dict[str, str]:
    # 测试里也模拟真实写接口：带用户 ID 和幂等号。
    return {"X-User-Id": "1", "X-Idempotent-Key": f"test-{name}-{uuid4()}"}


def test_project_requirement_task_flow():
    project = client.post(
        "/api/v1/projects",
        headers=headers("project"),
        json={"name": "项目测试", "owner_id": 1, "status": "pending"},
    )
    assert project.status_code == 200
    project_id = project.json()["data"]["id"]

    requirement = client.post(
        "/api/v1/requirements",
        headers=headers("requirement"),
        json={
            "project_id": project_id,
            "title": "需求测试",
            "owner_id": 1,
            "requester_id": 1,
            "estimated_hours": 1,
            "actual_hours": 0,
            "custom_field_value": {},
        },
    )
    assert requirement.status_code == 200
    requirement_id = requirement.json()["data"]["id"]

    task = client.post(
        "/api/v1/tasks",
        headers=headers("task"),
        json={
            "requirement_id": requirement_id,
            "title": "任务测试",
            "owner_id": 1,
            "estimated_hours": 1,
            "actual_hours": 0.5,
            "custom_field_value": {},
            "collaborator_ids": [],
        },
    )
    assert task.status_code == 200
    assert task.json()["data"]["actual_hours"] == 0.5


def test_display_no_format_for_project_requirement_and_task():
    # 编号规则固定为：
    # 项目：1、2、3...
    # 需求：项目编号-项目内需求序号，例如 1-00001、1-00002、2-00001。
    # 任务：需求编号-需求内任务序号，例如 1-00001-001、1-00001-002。
    project = client.post(
        "/api/v1/projects",
        headers=headers("display-project"),
        json={"name": "编号项目测试", "owner_id": 1, "status": "pending"},
    )
    assert project.status_code == 200
    project_data = project.json()["data"]
    project_id = project_data["id"]
    assert project_data["display_no"] == str(project_id)

    first_requirement = client.post(
        "/api/v1/requirements",
        headers=headers("display-requirement-1"),
        json={
            "project_id": project_id,
            "title": "编号需求一",
            "owner_id": 1,
            "requester_id": 1,
            "estimated_hours": 1,
            "actual_hours": 0,
            "custom_field_value": {},
        },
    )
    second_requirement = client.post(
        "/api/v1/requirements",
        headers=headers("display-requirement-2"),
        json={
            "project_id": project_id,
            "title": "编号需求二",
            "owner_id": 1,
            "requester_id": 1,
            "estimated_hours": 1,
            "actual_hours": 0,
            "custom_field_value": {},
        },
    )
    assert first_requirement.status_code == 200
    assert second_requirement.status_code == 200
    first_requirement_data = first_requirement.json()["data"]
    second_requirement_data = second_requirement.json()["data"]
    assert first_requirement_data["display_no"].startswith(f"{project_id}-")
    assert second_requirement_data["display_no"].startswith(f"{project_id}-")
    assert first_requirement_data["display_no"].endswith("00001")
    assert second_requirement_data["display_no"].endswith("00002")

    first_task = client.post(
        "/api/v1/tasks",
        headers=headers("display-task-1"),
        json={
            "requirement_id": first_requirement_data["id"],
            "title": "编号任务一",
            "owner_id": 1,
            "estimated_hours": 1,
            "actual_hours": 0,
            "custom_field_value": {},
            "collaborator_ids": [],
        },
    )
    second_task = client.post(
        "/api/v1/tasks",
        headers=headers("display-task-2"),
        json={
            "requirement_id": first_requirement_data["id"],
            "title": "编号任务二",
            "owner_id": 1,
            "estimated_hours": 1,
            "actual_hours": 0,
            "custom_field_value": {},
            "collaborator_ids": [],
        },
    )
    assert first_task.status_code == 200
    assert second_task.status_code == 200
    assert first_task.json()["data"]["display_no"] == f"{first_requirement_data['display_no']}-001"
    assert second_task.json()["data"]["display_no"] == f"{first_requirement_data['display_no']}-002"


def test_project_custom_field_type_change_replaces_incompatible_values():
    # 项目管理自定义字段像多维表格一样：
    # 1. 管理员先配置字段；
    # 2. 项目数据把字段值存在 custom_field_value；
    # 3. 字段类型改变时，已有数据会按新类型转换，不能转换的替换成默认值并返回提示。
    field_key = f"project_level_{uuid4().hex[:8]}"
    field = client.post(
        "/api/v1/fields",
        headers=headers("project-field-create"),
        json={
            "table_key": "projects",
            "field_key": field_key,
            "label": "项目等级",
            "type": "select",
            "options": ["A", "B", "C"],
            "sort_order": 10,
        },
    )
    assert field.status_code == 200
    field_data = field.json()["data"]

    project = client.post(
        "/api/v1/projects",
        headers=headers("project-custom-value"),
        json={
            "name": "项目自定义字段测试",
            "owner_id": 1,
            "status": "pending",
            "custom_field_value": {field_key: "A"},
        },
    )
    assert project.status_code == 200
    project_data = project.json()["data"]
    assert project_data["custom_field_value"][field_key] == "A"

    updated_field = client.put(
        f"/api/v1/fields/{field_data['id']}",
        headers=headers("project-field-type-change"),
        json={"version": field_data["version"], "type": "number"},
    )
    assert updated_field.status_code == 200
    assert "无法转换" in updated_field.json()["data"]["warning"]

    refreshed_project = client.get(f"/api/v1/projects/{project_data['id']}", headers={"X-User-Id": "1"})
    assert refreshed_project.status_code == 200
    assert refreshed_project.json()["data"]["custom_field_value"][field_key] == 0

    cleanup = client.delete(f"/api/v1/fields/{field_data['id']}", headers=headers("project-field-type-cleanup"))
    assert cleanup.status_code == 200


def test_project_custom_field_can_be_soft_deleted():
    # 字段删除采用软删除。
    # 删除字段定义后，字段配置列表不再返回它，但历史项目 JSON 值不会被物理清掉。
    field_key = f"delete_field_{uuid4().hex[:8]}"
    field = client.post(
        "/api/v1/fields",
        headers=headers("project-field-delete-create"),
        json={
            "table_key": "projects",
            "field_key": field_key,
            "label": "待删除字段",
            "type": "text",
            "sort_order": 20,
        },
    )
    assert field.status_code == 200
    field_id = field.json()["data"]["id"]

    deleted = client.delete(f"/api/v1/fields/{field_id}", headers=headers("project-field-delete"))
    assert deleted.status_code == 200
    assert deleted.json()["data"]["deleted_at"] is not None

    fields = client.get("/api/v1/fields/projects", headers={"X-User-Id": "1"})
    assert fields.status_code == 200
    field_keys = {item["field_key"] for item in fields.json()["data"]}
    assert field_key not in field_keys


def test_operation_log_undo_restores_project_status():
    # 这条测试覆盖“日志撤销”：
    # 1. 先创建项目；
    # 2. 再把项目状态从 pending 改成 active；
    # 3. 找到这条 update 日志并撤销；
    # 4. 最后确认项目状态回到 pending。
    project = client.post(
        "/api/v1/projects",
        headers=headers("undo-project"),
        json={"name": "撤销项目测试", "owner_id": 1, "status": "pending"},
    )
    assert project.status_code == 200
    project_data = project.json()["data"]

    updated = client.put(
        f"/api/v1/projects/{project_data['id']}",
        headers=headers("undo-update"),
        json={"version": project_data["version"], "status": "active"},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["status"] == "active"

    logs = client.get("/api/v1/logs/operations?table_name=projects", headers={"X-User-Id": "1"})
    assert logs.status_code == 200
    update_log = next(
        item
        for item in logs.json()["data"]
        if item["record_id"] == project_data["id"] and item["operate_type"] == "update"
    )

    undo = client.post(f"/api/v1/logs/operations/{update_log['id']}/undo", headers=headers("undo-log"), json={})
    assert undo.status_code == 200
    assert undo.json()["data"]["operate_type"] == "undo"

    restored = client.get(f"/api/v1/projects/{project_data['id']}", headers={"X-User-Id": "1"})
    assert restored.status_code == 200
    assert restored.json()["data"]["status"] == "pending"


def test_normal_user_only_sees_owned_projects_and_cannot_delete():
    # 这条测试覆盖基础权限：
    # - 管理员能创建成员和项目；
    # - 普通用户只能看到自己负责的项目；
    # - 普通用户不能删除项目，也不能查看操作日志。
    username = f"user_{uuid4().hex[:12]}"
    member = client.post(
        "/api/v1/members",
        headers=headers("permission-member"),
        json={
            "username": username,
            "password": "password123",
            "real_name": "权限测试用户",
            "role": "user",
            "status": "enabled",
        },
    )
    assert member.status_code == 200
    member_id = member.json()["data"]["id"]

    owned_project = client.post(
        "/api/v1/projects",
        headers=headers("permission-owned-project"),
        json={"name": "普通用户项目", "owner_id": member_id, "status": "pending"},
    )
    assert owned_project.status_code == 200
    owned_project_id = owned_project.json()["data"]["id"]

    admin_project = client.post(
        "/api/v1/projects",
        headers=headers("permission-admin-project"),
        json={"name": "管理员项目", "owner_id": 1, "status": "pending"},
    )
    assert admin_project.status_code == 200
    admin_project_id = admin_project.json()["data"]["id"]

    normal_headers = {"X-User-Id": str(member_id)}
    visible_projects = client.get("/api/v1/projects?include_deleted=true", headers=normal_headers)
    assert visible_projects.status_code == 200
    visible_ids = {item["id"] for item in visible_projects.json()["data"]}
    assert owned_project_id in visible_ids
    assert admin_project_id not in visible_ids

    forbidden_detail = client.get(f"/api/v1/projects/{admin_project_id}", headers=normal_headers)
    assert forbidden_detail.status_code == 403

    forbidden_delete = client.delete(f"/api/v1/projects/{owned_project_id}", headers=headers(f"permission-delete-{member_id}") | {"X-User-Id": str(member_id)})
    assert forbidden_delete.status_code == 403

    forbidden_logs = client.get("/api/v1/logs/operations", headers=normal_headers)
    assert forbidden_logs.status_code == 403
