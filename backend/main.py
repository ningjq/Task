from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from api.middlewares.idempotent_mid import IdempotentMiddleware
from api.v1 import fields, logs, members, projects, reports, requirements, tasks
from db.session import Base, engine, seed_defaults


def create_app() -> FastAPI:
    # FastAPI 项目的“工厂函数”。
    # 把创建 app、注册中间件、注册路由集中在这里，后续写测试时也可以直接复用。

    # 入门版先直接在启动时建表，方便本地快速跑起来。
    # 正式项目建议改成 Alembic 迁移，不要依赖 create_all 管生产库结构。
    Base.metadata.create_all(bind=engine)
    seed_defaults()

    app = FastAPI(title="Project Requirement Workhour Management API", version="0.1.0")

    # CORS 是“跨域资源共享”。
    # 前端运行在 localhost:5173，后端运行在 localhost:8000，端口不同就算跨域。
    # 这里先全部放开，方便本地开发；正式环境要改成只允许你的前端域名。
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # 写接口必须带 X-Idempotent-Key，避免用户重复点击导致重复创建数据。
    app.add_middleware(IdempotentMiddleware)

    # 所有业务 API 统一挂到 /api/v1 下，后续升级 v2 时不会破坏旧接口。
    # 每个 router 对应一个业务模块，例如 projects.py 管项目接口。
    app.include_router(members.router, prefix="/api/v1")
    app.include_router(projects.router, prefix="/api/v1")
    app.include_router(requirements.router, prefix="/api/v1")
    app.include_router(tasks.router, prefix="/api/v1")
    app.include_router(fields.router, prefix="/api/v1")
    app.include_router(logs.router, prefix="/api/v1")
    app.include_router(reports.router, prefix="/api/v1")
    return app


app = create_app()


if __name__ == "__main__":
    # 允许直接运行：python main.py
    # reload=True 表示代码改动后自动重启，适合开发环境。
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
