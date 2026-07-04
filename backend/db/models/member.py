from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db.session import AuditMixin, Base


class Member(AuditMixin, Base):
    # 成员用户表。
    # 当前 MVP 用 X-User-Id 模拟登录，后续接真实登录后仍会使用这张表。
    __tablename__ = "members"
    # 软删除后 deleted_at 不为空，因此同一个 username 在删除后可以重新创建。
    __table_args__ = (UniqueConstraint("username", "deleted_at", name="uq_members_username_active"),)

    # username 是登录账号；password_hash 保存哈希后的密码，不保存明文密码。
    username: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    # real_name 是页面上展示的成员姓名。
    real_name: Mapped[str] = mapped_column(String(50), nullable=False)
    email: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # role 决定权限：super_admin/admin/user。
    role: Mapped[str] = mapped_column(String(30), default="user", nullable=False, index=True)
    # status 控制账号是否启用，禁用后 current_user 会拒绝访问。
    status: Mapped[str] = mapped_column(String(20), default="enabled", nullable=False, index=True)

    # 一个成员可以负责多个项目。
    owned_projects = relationship("Project", back_populates="owner", foreign_keys="Project.owner_id")
