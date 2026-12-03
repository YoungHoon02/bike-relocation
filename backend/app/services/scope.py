from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models.app import Delegation, Menu, Role, User
from app.security import SUPER_ADMIN, is_super


def scope_forbidden(message: str = "동급 또는 상위 역할은 관리할 수 없습니다.") -> ApiError:
    return ApiError(403, "SCOPE_FORBIDDEN", message)


def menu_by_code(db: Session, code: str) -> Menu:
    menu = db.scalar(select(Menu).where(Menu.code == code))
    if menu is None:
        raise ApiError(404, "NOT_FOUND", "메뉴를 찾을 수 없습니다.", "menu_code")
    return menu


def is_lower(actor: User, role: Role) -> bool:
    return role.level > actor.role.level


def has_delegation(db: Session, user: User, target_role_id: int, menu_id: int, scope_type: str, action: str | None = None, exact_null: bool = False) -> bool:
    stmt = select(Delegation.id).where(
        Delegation.delegate_user_id == user.id,
        Delegation.target_role_id == target_role_id,
        Delegation.menu_id == menu_id,
        Delegation.scope_type == scope_type,
        Delegation.is_active.is_(True),
    )
    if scope_type == "FUNCTION":
        if exact_null or action is None:
            stmt = stmt.where(Delegation.action.is_(None))
        else:
            stmt = stmt.where(or_(Delegation.action.is_(None), Delegation.action == action))
    return db.scalar(stmt.limit(1)) is not None


def can_edit_permission(db: Session, actor: User, role: Role, menu: Menu, action: str) -> bool:
    if role.code == SUPER_ADMIN:
        return False
    if is_super(actor):
        return True
    if not is_lower(actor, role):
        return False
    scope_type = "MENU" if action == "ACCESS" else "FUNCTION"
    return has_delegation(db, actor, role.id, menu.id, scope_type, None if scope_type == "MENU" else action)


def ensure_member_scope(db: Session, actor: User, target_role: Role, action: str) -> None:
    if is_super(actor):
        return
    if not is_lower(actor, target_role):
        raise scope_forbidden("동급 또는 상위 역할의 회원은 관리할 수 없습니다.")
    if not has_delegation(db, actor, target_role.id, menu_by_code(db, "members").id, "FUNCTION", action):
        raise scope_forbidden("위임받은 범위 밖의 회원 작업입니다.")
