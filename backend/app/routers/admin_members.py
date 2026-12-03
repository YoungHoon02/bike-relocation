from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_app_db
from app.errors import ApiError, not_found
from app.models.app import MemberLog, Role, User
from app.schemas import DisplayName, Email, IdReq, MemberCreateReq, OptStr, PageReq, Phone, RoleCode, Strict
from app.security import SUPER_ADMIN, is_super, require_permission, revoke_user_sessions
from app.services.analytics import escape_like
from app.services.scope import ensure_member_scope, is_lower, scope_forbidden
from app.services.users import create_member, raise_duplicate, role_by_code, update_profile, user_brief, user_out
from app.timeutil import fmt, now_kst

router = APIRouter(prefix="/api/admin/members", tags=["관리자 · 회원 관리"])


class ListReq(PageReq):
    q: OptStr = None
    role_code: RoleCode | None = None
    is_active: bool | None = None


class UpdateReq(Strict):
    id: int
    display_name: DisplayName
    email: Email
    phone: Phone = None


class StatusReq(BaseModel):
    id: int
    is_active: bool


class RoleReq(BaseModel):
    id: int
    role_code: RoleCode


def _target(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise not_found("회원을 찾을 수 없습니다. 목록을 다시 조회하세요.")
    return user


def _log(db: Session, actor: User, target: User, action: str, detail: str | None) -> None:
    db.add(MemberLog(actor_user_id=actor.id, target_user_id=target.id, action=action, detail=detail, created_at=now_kst()))


def guard_last_super_admin(db: Session, target: User) -> None:
    super_role = role_by_code(db, SUPER_ADMIN)
    # 활성 최고관리자 행을 잠근 뒤 인원을 세어 동시 요청에서도 최소 한 명이 남도록 직렬화한다.
    active_ids = db.scalars(select(User.id).where(User.role_id == super_role.id, User.is_active.is_(True)).with_for_update()).all()
    if target.id in active_ids and len(active_ids) <= 1:
        db.rollback()
        raise ApiError(409, "LAST_SUPER_ADMIN", "마지막 활성 최고관리자는 비활성화하거나 역할을 바꿀 수 없습니다.")


@router.post("/list")
def list_members(body: ListReq, _: User = Depends(require_permission("members", "VIEW")), db: Session = Depends(get_app_db)):
    filters = []
    if body.q:
        pattern = escape_like(body.q)
        filters.append(or_(User.login_id.like(pattern), User.display_name.like(pattern)))
    if body.role_code:
        filters.append(User.role_id == role_by_code(db, body.role_code).id)
    if body.is_active is not None:
        filters.append(User.is_active == body.is_active)
    total = db.scalar(select(func.count(User.id)).where(*filters))
    users = db.scalars(select(User).where(*filters).order_by(User.id.desc()).offset((body.page - 1) * body.size).limit(body.size)).all()
    return {"total": total, "page": body.page, "size": body.size, "items": [user_out(u) for u in users]}


@router.post("/detail")
def member_detail(body: IdReq, _: User = Depends(require_permission("members", "VIEW")), db: Session = Depends(get_app_db)):
    user = _target(db, body.id)
    logs = db.scalars(select(MemberLog).where(MemberLog.target_user_id == user.id).order_by(MemberLog.id.desc()).limit(50)).all()
    return {
        **user_out(user),
        "logs": [{"id": log.id, "action": log.action, "detail": log.detail, "actor": user_brief(log.actor), "created_at": fmt(log.created_at)} for log in logs],
    }


@router.post("/create")
def create(body: MemberCreateReq, actor: User = Depends(require_permission("members", "CREATE")), db: Session = Depends(get_app_db)):
    ensure_member_scope(db, actor, role_by_code(db, "USER"), "CREATE")
    return user_out(create_member(db, body, "ADMIN", actor))


@router.post("/update")
def update(body: UpdateReq, actor: User = Depends(require_permission("members", "UPDATE")), db: Session = Depends(get_app_db)):
    target = _target(db, body.id)
    ensure_member_scope(db, actor, target.role, "UPDATE")
    changed = update_profile(db, target, body.display_name, body.email, body.phone)
    if changed:
        _log(db, actor, target, "UPDATE", "변경: " + ", ".join(changed))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_duplicate(exc)
    db.refresh(target)
    return user_out(target)


@router.post("/status")
def change_status(body: StatusReq, actor: User = Depends(require_permission("members", "UPDATE")), db: Session = Depends(get_app_db)):
    target = _target(db, body.id)
    ensure_member_scope(db, actor, target.role, "UPDATE")
    if target.is_active == body.is_active:
        return user_out(target)
    if not body.is_active:
        if target.role.code == SUPER_ADMIN:
            guard_last_super_admin(db, target)
        revoke_user_sessions(db, target.id)
    target.is_active = body.is_active
    _log(db, actor, target, "ACTIVATE" if body.is_active else "DEACTIVATE", None)
    db.commit()
    db.refresh(target)
    return user_out(target)


@router.post("/role")
def change_role(body: RoleReq, actor: User = Depends(require_permission("permissions", "UPDATE")), db: Session = Depends(get_app_db)):
    target = _target(db, body.id)
    new_role: Role = role_by_code(db, body.role_code)
    if not is_super(actor) and not (is_lower(actor, target.role) and is_lower(actor, new_role)):
        raise scope_forbidden("대상 회원과 새 역할 모두 본인보다 하위여야 합니다.")
    if target.role_id == new_role.id:
        return user_out(target)
    if target.role.code == SUPER_ADMIN and target.is_active:
        guard_last_super_admin(db, target)
    old_name = target.role.name
    target.role_id = new_role.id
    _log(db, actor, target, "ROLE_CHANGE", f"{old_name} → {new_role.name}")
    db.commit()
    db.expire(target)
    return user_out(db.get(User, target.id))
