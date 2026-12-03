from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models.app import MemberLog, Role, User
from app.schemas import MemberCreateReq
from app.timeutil import fmt, now_kst

DUP_LOGIN = ApiError(409, "DUPLICATE_LOGIN_ID", "이미 사용 중인 아이디입니다.", "login_id")
DUP_EMAIL = ApiError(409, "DUPLICATE_EMAIL", "이미 사용 중인 이메일입니다.", "email")


def role_out(role: Role) -> dict:
    return {"code": role.code, "name": role.name, "level": role.level}


def user_out(user: User) -> dict:
    return {
        "id": user.id,
        "login_id": user.login_id,
        "display_name": user.display_name,
        "email": user.email,
        "phone": user.phone,
        "role": role_out(user.role),
        "is_active": user.is_active,
        "signup_source": user.signup_source,
        "created_at": fmt(user.created_at),
    }


def user_brief(user: User | None) -> dict | None:
    return {"id": user.id, "login_id": user.login_id, "display_name": user.display_name} if user else None


def role_by_code(db: Session, code: str) -> Role:
    role = db.scalar(select(Role).where(Role.code == code))
    if role is None:
        raise ApiError(404, "NOT_FOUND", "역할을 찾을 수 없습니다.", "role_code")
    return role


def ensure_email_free(db: Session, email: str, exclude_user_id: int | None = None) -> None:
    stmt = select(User.id).where(func.lower(User.email) == email.lower())
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    if db.scalar(stmt) is not None:
        raise DUP_EMAIL


def raise_duplicate(exc: IntegrityError) -> None:
    text = str(exc.orig)
    if "uq_users_login_id" in text:
        raise DUP_LOGIN from exc
    if "uq_users_email" in text:
        raise DUP_EMAIL from exc
    raise exc


def create_member(db: Session, body: MemberCreateReq, source: str, actor: User | None = None) -> User:
    if body.password != body.password_confirm:
        raise ApiError(400, "PASSWORD_MISMATCH", "비밀번호 확인이 일치하지 않습니다.", "password_confirm")
    if db.scalar(select(User.id).where(User.login_id == body.login_id)) is not None:
        raise DUP_LOGIN
    ensure_email_free(db, body.email)
    now = now_kst()
    user = User(
        login_id=body.login_id,
        display_name=body.display_name,
        email=body.email,
        phone=body.phone,
        password=body.password,
        role_id=role_by_code(db, "USER").id,
        is_active=True,
        signup_source=source,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    try:
        db.flush()
        if actor is not None:
            db.add(MemberLog(actor_user_id=actor.id, target_user_id=user.id, action="CREATE", detail="관리자 등록(사용자)", created_at=now))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_duplicate(exc)
    db.refresh(user)
    return user


def update_profile(db: Session, user: User, display_name: str, email: str, phone: str | None) -> list[str]:
    ensure_email_free(db, email, exclude_user_id=user.id)
    changed = [label for label, old, new in (("표시 이름", user.display_name, display_name), ("이메일", user.email, email), ("휴대전화", user.phone, phone)) if old != new]
    user.display_name, user.email, user.phone = display_name, email, phone
    return changed
