import hashlib
import secrets
from collections import defaultdict
from datetime import timedelta

from fastapi import Depends, Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_app_db
from app.errors import ApiError
from app.models.app import LoginSession, Menu, RolePermission, User
from app.schemas import ACTIONS
from app.timeutil import now_kst

COOKIE_NAME = "session_token"
COOKIE_PATH = "/api"
SUPER_ADMIN = "SUPER_ADMIN"


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def unauthorized() -> ApiError:
    return ApiError(401, "UNAUTHORIZED", "로그인이 필요합니다. 다시 로그인하세요.")


def is_super(user: User) -> bool:
    return user.role.code == SUPER_ADMIN


def create_session(db: Session, user: User, response: Response) -> None:
    settings = get_settings()
    token = secrets.token_urlsafe(32)
    now = now_kst()
    db.add(LoginSession(token_hash=hash_token(token), user_id=user.id, created_at=now, expires_at=now + timedelta(hours=settings.session_hours)))
    db.commit()
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=settings.session_hours * 3600,
        path=COOKIE_PATH,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH, httponly=True, samesite="lax", secure=get_settings().cookie_secure)


def revoke_session(db: Session, token: str | None) -> None:
    if token:
        db.execute(update(LoginSession).where(LoginSession.token_hash == hash_token(token), LoginSession.revoked_at.is_(None)).values(revoked_at=now_kst()))
        db.commit()


def revoke_user_sessions(db: Session, user_id: int, keep_token: str | None = None) -> None:
    stmt = update(LoginSession).where(LoginSession.user_id == user_id, LoginSession.revoked_at.is_(None))
    if keep_token:
        stmt = stmt.where(LoginSession.token_hash != hash_token(keep_token))
    db.execute(stmt.values(revoked_at=now_kst()))


def get_current_user(request: Request, db: Session = Depends(get_app_db)) -> User:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise unauthorized()
    user = db.scalar(
        select(User).join(LoginSession, LoginSession.user_id == User.id).where(LoginSession.token_hash == hash_token(token), LoginSession.revoked_at.is_(None), LoginSession.expires_at > now_kst())
    )
    if user is None or not user.is_active:
        raise unauthorized()
    return user


def effective_permissions(db: Session, user: User) -> tuple[list[Menu], dict[str, list[str]]]:
    menus = db.scalars(select(Menu).where(Menu.is_active.is_(True)).order_by(Menu.sort_order, Menu.id)).all()
    if is_super(user):
        perms = {m.code: list(ACTIONS) for m in menus}
    else:
        rows = db.execute(
            select(Menu.code, RolePermission.action)
            .join(RolePermission, RolePermission.menu_id == Menu.id)
            .where(RolePermission.role_id == user.role_id, RolePermission.granted.is_(True), Menu.is_active.is_(True))
        ).all()
        granted: dict[str, set[str]] = defaultdict(set)
        for code, action in rows:
            granted[code].add(action)
        perms = {code: [a for a in ACTIONS if a in acts] for code, acts in granted.items() if "ACCESS" in acts}
    return [m for m in menus if m.code in perms], perms


def check_permission(db: Session, user: User, menu_code: str, action: str) -> None:
    menu = db.scalar(select(Menu).where(Menu.code == menu_code))
    if menu is None or not menu.is_active:
        raise ApiError(403, "MENU_FORBIDDEN", "메뉴에 접근할 권한이 없습니다.")
    if is_super(user):
        return
    granted = set(
        db.scalars(
            select(RolePermission.action).where(
                RolePermission.role_id == user.role_id,
                RolePermission.menu_id == menu.id,
                RolePermission.granted.is_(True),
                RolePermission.action.in_(("ACCESS", action)),
            )
        )
    )
    if "ACCESS" not in granted:
        raise ApiError(403, "MENU_FORBIDDEN", "메뉴에 접근할 권한이 없습니다.")
    if action not in granted:
        raise ApiError(403, "ACTION_FORBIDDEN", "이 기능을 실행할 권한이 없습니다.")


def require_permission(menu_code: str, action: str):
    def dependency(user: User = Depends(get_current_user), db: Session = Depends(get_app_db)) -> User:
        check_permission(db, user, menu_code, action)
        return user

    return dependency


def require_any_permission(*specs: tuple[str, str]):
    def dependency(user: User = Depends(get_current_user), db: Session = Depends(get_app_db)) -> User:
        first_error: ApiError | None = None
        for menu_code, action in specs:
            try:
                check_permission(db, user, menu_code, action)
                return user
            except ApiError as exc:
                first_error = first_error or exc
        raise first_error

    return dependency
