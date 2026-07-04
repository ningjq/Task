# 通用项目需求工时管理系统

基于开发文档落地的一期 MVP 项目骨架，包含 FastAPI 后端和 React + TypeScript 前端。

## 当前范围

- 成员、项目、需求、任务基础 CRUD
- 软删除与恢复
- 乐观锁版本校验
- 写接口幂等请求头校验与响应缓存
- 操作日志、需求变更日志与单步撤销
- 基础权限控制：管理员看全部，普通用户只看自己相关数据，高风险操作仅管理员可用
- 固定生命周期状态流转
- 基础风险、延期、工时计算
- 项目管理自定义字段：字段配置存在 `field_definitions`，项目填写值存在 `projects.custom_field_value`
- 工作台、项目、需求、任务、成员、日志、报表页面入口
- 基础 pytest 自动化测试

表格导入、在线表格同步和系统模式相关能力先暂缓，等需求确定后再接入。

## 目录

```text
backend/     FastAPI 后端
frontend/    React 前端
docker-compose.yml
```

## 后端启动

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

默认使用 `sqlite:///./pm_mvp.db` 方便本地快速启动。要切换 PostgreSQL，设置 `DATABASE_URL`：

```powershell
$env:DATABASE_URL="postgresql+psycopg://pm_user:pm_password@localhost:5432/pm_system"
```

接口文档：`http://localhost:8000/docs`

## 跑测试

```powershell
cd backend
pytest -q
```

新手阅读代码可以先看：[docs/新手开发说明.md](docs/新手开发说明.md)

## 前端启动

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

默认请求 `http://localhost:8000`，可通过 `VITE_API_BASE_URL` 覆盖。
