from fastapi import HTTPException
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.orm import Session

from db.models.member import Member
from schemas.member_schemas import MemberCreate, MemberUpdate
from services.log_service import write_operation_log
from services.serialization import model_to_dict
from utils.time import utc_now

# 和 seed_defaults 保持同一种密码哈希算法。
password_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


def list_members(db: Session, include_deleted: bool = False) -> list[Member]:
    stmt = select(Member).order_by(Member.id.desc())
    if not include_deleted:
        stmt = stmt.where(Member.deleted_at.is_(None))
    return list(db.scalars(stmt).all())


def get_member(db: Session, member_id: int, include_deleted: bool = False) -> Member:
    stmt = select(Member).where(Member.id == member_id)
    if not include_deleted:
        stmt = stmt.where(Member.deleted_at.is_(None))
    member = db.scalar(stmt)
    if not member:
        raise HTTPException(status_code=404, detail="Member not found.")
    return member


def create_member(db: Session, payload: MemberCreate, user_id: int | None) -> Member:
    if db.scalar(select(Member).where(Member.username == payload.username, Member.deleted_at.is_(None))):
        raise HTTPException(status_code=409, detail="Username already exists.")
    member = Member(
        username=payload.username,
        password_hash=password_context.hash(payload.password),
        real_name=payload.real_name,
        email=str(payload.email) if payload.email else None,
        role=payload.role,
        status=payload.status,
    )
    db.add(member)
    db.flush()
    write_operation_log(db, "members", member.id, "create", {}, model_to_dict(member), user_id)
    return member


def update_member(db: Session, member_id: int, payload: MemberUpdate, user_id: int | None) -> Member:
    member = get_member(db, member_id)
    if member.version != payload.version:
        raise HTTPException(status_code=409, detail="Data was modified by another user. Refresh and retry.")
    before = model_to_dict(member)
    for key, value in payload.model_dump(exclude={"version"}, exclude_unset=True).items():
        setattr(member, key, str(value) if key == "email" and value else value)
    member.version += 1
    db.flush()
    write_operation_log(db, "members", member.id, "update", before, model_to_dict(member), user_id)
    return member


def soft_delete_member(db: Session, member_id: int, user_id: int | None) -> Member:
    member = get_member(db, member_id)
    before = model_to_dict(member)
    now = utc_now()
    member.deleted_at = now
    member.delete_batch_id = f"member-{member_id}-{int(now.timestamp())}"
    member.version += 1
    db.flush()
    write_operation_log(db, "members", member.id, "delete", before, model_to_dict(member), user_id, member.delete_batch_id)
    return member
