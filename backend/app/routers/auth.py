import secrets
from typing import Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_app_db
from app.errors import ApiError
from app.models.app import User
from app.schemas import DisplayName, Email, MemberCreateReq, Password, Phone, Strict
from app.security import (
    COOKIE_NAME,
    clear_session_cookie,
    create_session,
    effective_permissions,
    get_current_user,
    revoke_session,
    revoke_user_sessions,
)
from app.services.users import raise_duplicate, update_profile, user_out, create_member

router = APIRouter(prefix="/api/auth", tags=["인증"])
me_router = APIRouter(prefix="/api/me", tags=["내 정보"])


class LoginReq(BaseModel):
    login_id: str = Field(max_length=200)
    password: str = Field(max_length=500)
    area: Literal["USER", "ADMIN"]


def session_payload(db: Session, user: User) -> dict:
    menus, perms = effective_permissions(db, user)
    return {
        "user": user_out(user),
        "menus": [{"code": m.code, "area": m.area, "name": m.name, "path": m.path, "sort_order": m.sort_order} for m in menus],
        "permissions": perms,
    }


@router.post("/signup")
def signup(body: MemberCreateReq, db: Session = Depends(get_app_db)):
    user = create_member(db, body, "SELF")
    return {"id": user.id, "login_id": user.login_id}


@router.post("/login")
def login(body: LoginReq, response: Response, db: Session = Depends(get_app_db)):
    user = db.scalar(select(User).where(User.login_id == body.login_id.strip()))
    if user is None or not user.is_active or not secrets.compare_digest(user.password.encode(), body.password.encode()):
        raise ApiError(401, "LOGIN_FAILED", "아이디 또는 비밀번호를 확인하세요.")
    payload = session_payload(db, user)
    if not any(m["area"] == body.area for m in payload["menus"]):
        raise ApiError(403, "MENU_FORBIDDEN", "이 화면에 접근할 수 있는 메뉴 권한이 없습니다.")
    create_session(db, user, response)
    return payload


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_app_db)):
    revoke_session(db, request.cookies.get(COOKIE_NAME))
    clear_session_cookie(response)
    return {"ok": True}


@router.post("/me")
def auth_me(user: User = Depends(get_current_user), db: Session = Depends(get_app_db)):
    return session_payload(db, user)


class MeUpdateReq(Strict):
    display_name: DisplayName
    email: Email
    phone: Phone = None


class PasswordReq(BaseModel):
    current_password: str = Field(max_length=500)
    new_password: Password
    new_password_confirm: str


@me_router.post("/detail")
def me_detail(user: User = Depends(get_current_user)):
    return user_out(user)


@me_router.post("/update")
def me_update(body: MeUpdateReq, user: User = Depends(get_current_user), db: Session = Depends(get_app_db)):
    update_profile(db, user, body.display_name, body.email, body.phone)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise_duplicate(exc)
    db.refresh(user)
    return user_out(user)


@me_router.post("/password")
def me_password(body: PasswordReq, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_app_db)):
    if not secrets.compare_digest(user.password.encode(), body.current_password.encode()):
        raise ApiError(400, "WRONG_PASSWORD", "현재 비밀번호가 올바르지 않습니다.", "current_password")
    if body.new_password != body.new_password_confirm:
        raise ApiError(400, "PASSWORD_MISMATCH", "새 비밀번호 확인이 일치하지 않습니다.", "new_password_confirm")
    user.password = body.new_password
    revoke_user_sessions(db, user.id, keep_token=request.cookies.get(COOKIE_NAME))
    db.commit()
    return {"ok": True}
