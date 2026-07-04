import os
from contextlib import contextmanager
from datetime import datetime
from typing import Generator

from passlib.context import CryptContext
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from utils.time import utc_now


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./pm_mvp.db")
# SQLite 只用于新手本地快速体验。文档要求的正式开发库是 PostgreSQL。
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

# engine 是 SQLAlchemy 连接数据库的核心对象。
# 后面的 SessionLocal 会基于 engine 创建每一次请求使用的数据库会话。
engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
# 使用 passlib 内置的 pbkdf2_sha256，避免本地 Python/bcrypt 版本不兼容导致启动失败。
password_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


class Base(DeclarativeBase):
    # 所有数据库模型都继承 Base。
    # SQLAlchemy 通过 Base.metadata 知道有哪些表需要创建。
    pass


class AuditMixin:
    # 公共审计字段：业务表统一继承，保证软删除和乐观锁不会漏表。
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now, nullable=False)
    # deleted_at 有值代表“已删除”。这种删除方式叫软删除，数据还在库里，可以恢复。
    deleted_at: Mapped[datetime | None] = mapped_column(nullable=True, index=True)
    # delete_batch_id 用来标记一次级联删除。例如删除项目时，项目、需求、任务共用同一个批次号。
    delete_batch_id: Mapped[str | None] = mapped_column(nullable=True, index=True)
    # version 是乐观锁版本号。每次更新 +1，避免多人同时编辑互相覆盖。
    version: Mapped[int] = mapped_column(default=1, nullable=False)


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    # 用上下文统一管理事务：成功 commit，异常 rollback。
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Generator[Session, None, None]:
    # FastAPI 的依赖注入函数。
    # 在接口函数里写 db: Session = Depends(get_db)，就能拿到一个数据库会话。
    with session_scope() as session:
        yield session


def seed_defaults() -> None:
    # 首次启动写入一个管理员账号，方便直接进入系统联调。
    # 账号：admin，密码：admin123。正式部署时请立刻修改。
    from db.models.field_definition import FieldDefinition
    from db.models.member import Member

    _ensure_local_schema_compat()

    with SessionLocal() as session:
        existing = session.scalar(select(Member).where(Member.username == "admin"))
        if existing is None:
            session.add(
                Member(
                    username="admin",
                    password_hash=password_context.hash("admin123"),
                    real_name="系统管理员",
                    email="admin@example.com",
                    role="super_admin",
                    status="enabled",
                )
            )
        if session.scalar(select(FieldDefinition).where(FieldDefinition.field_key == "business_value")) is None:
            session.add(
                FieldDefinition(
                    table_key="requirements",
                    field_key="business_value",
                    label="业务价值",
                    field_source_type="system_custom",
                    type="select",
                    options=["高", "中", "低"],
                    sort_order=10,
                )
            )
        session.commit()


def _ensure_local_schema_compat() -> None:
    # 入门版当前还没有接 Alembic 迁移。
    # create_all() 只能创建新表，不能给已有表自动补新列，所以这里专门处理本地 SQLite 的小版本兼容。
    # 正式上线 PostgreSQL 时，应把这类改动迁移到 Alembic 脚本里。
    if engine.dialect.name != "sqlite":
        return
    inspector = inspect(engine)
    if "projects" not in inspector.get_table_names():
        return
    project_columns = {column["name"] for column in inspector.get_columns("projects")}
    if "custom_field_value" not in project_columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE projects ADD COLUMN custom_field_value JSON NOT NULL DEFAULT '{}'"))


# 导入所有模型，让 Base.metadata.create_all() 能发现这些表。
# noqa 是告诉代码检查工具：这里的通配导入是有意为之。
from db.models import *  # noqa: E402,F401,F403
