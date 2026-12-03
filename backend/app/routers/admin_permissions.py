from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_app_db
from app.errors import ApiError, not_found
from app.models.app import Delegation, Menu, PermissionLog, Role, RolePermission, User
from app.schemas import ACTIONS, Action, PageReq, RoleCode
from app.security import SUPER_ADMIN, is_super, require_permission
from app.services.scope import can_edit_permission, has_delegation, is_lower, menu_by_code, scope_forbidden
from app.services.users import role_by_code, role_out, user_brief
from app.timeutil import fmt, now_kst

router = APIRouter(prefix="/api/admin", tags=["관리자 · 권한·메뉴 관리"])

ScopeType = Literal["MENU", "FUNCTION"]
FunctionAction = Literal["VIEW", "CREATE", "UPDATE", "DOWNLOAD", "APPLY"]


def menu_out(menu: Menu) -> dict:
    return {
        "id": menu.id,
        "code": menu.code,
        "area": menu.area,
        "name": menu.name,
        "path": menu.path,
        "sort_order": menu.sort_order,
        "is_active": menu.is_active,
        "updated_at": fmt(menu.updated_at),
    }


def delegation_out(d: Delegation) -> dict:
    return {
        "id": d.id,
        "delegate": {**user_brief(d.delegate), "role": role_out(d.delegate.role)},
        "target_role": role_out(d.target_role),
        "menu": {"id": d.menu.id, "code": d.menu.code, "name": d.menu.name},
        "scope_type": d.scope_type,
        "action": d.action,
        "is_active": d.is_active,
        "created_by": user_brief(d.creator),
        "created_at": fmt(d.created_at),
    }


def _log(db: Session, actor: User, log_type: str, change_type: str, role_id=None, menu_id=None, action=None, detail=None) -> None:
    db.add(PermissionLog(actor_user_id=actor.id, log_type=log_type, change_type=change_type, target_role_id=role_id, menu_id=menu_id, action=action, detail=detail, created_at=now_kst()))


class RoleReq(BaseModel):
    role_code: RoleCode


class SetReq(BaseModel):
    role_code: RoleCode
    menu_code: str = Field(max_length=30)
    action: Action
    granted: bool


class MenuUpdateReq(BaseModel):
    menu_code: str = Field(max_length=30)
    name: str | None = Field(None, max_length=50)
    sort_order: int | None = Field(None, ge=0, le=100000)
    is_active: bool | None = None


class DelegationListReq(BaseModel):
    delegate_user_id: int | None = None


class DelegationCreateReq(BaseModel):
    delegate_user_id: int
    target_role_code: RoleCode
    menu_code: str = Field(max_length=30)
    scope_type: ScopeType
    action: FunctionAction | None = None


class IdReq(BaseModel):
    id: int


class LogListReq(PageReq):
    log_type: Literal["PERMISSION", "MENU", "DELEGATION"] | None = None
    role_code: RoleCode | None = None


@router.post("/roles/list")
def roles_list(actor: User = Depends(require_permission("permissions", "VIEW")), db: Session = Depends(get_app_db)):
    roles = db.scalars(select(Role).order_by(Role.level)).all()
    return {"items": [{"id": r.id, **role_out(r), "manageable": r.code != SUPER_ADMIN and (is_super(actor) or is_lower(actor, r))} for r in roles]}


@router.post("/permissions/matrix")
def permissions_matrix(body: RoleReq, actor: User = Depends(require_permission("permissions", "VIEW")), db: Session = Depends(get_app_db)):
    role = role_by_code(db, body.role_code)
    menus = db.scalars(select(Menu).order_by(Menu.sort_order, Menu.id)).all()
    granted = {(p.menu_id, p.action): p.granted for p in db.scalars(select(RolePermission).where(RolePermission.role_id == role.id))}
    rows = []
    for menu in menus:
        rows.append(
            {
                "menu": {"id": menu.id, "code": menu.code, "name": menu.name, "area": menu.area, "is_active": menu.is_active},
                "grants": {a: role.code == SUPER_ADMIN or granted.get((menu.id, a), False) for a in ACTIONS},
                "editable": {a: can_edit_permission(db, actor, role, menu, a) for a in ACTIONS},
            }
        )
    return {"role": role_out(role), "actions": list(ACTIONS), "rows": rows}


@router.post("/permissions/set")
def permissions_set(body: SetReq, actor: User = Depends(require_permission("permissions", "UPDATE")), db: Session = Depends(get_app_db)):
    role = role_by_code(db, body.role_code)
    menu = menu_by_code(db, body.menu_code)
    if role.code == SUPER_ADMIN:
        raise scope_forbidden("최고관리자 권한은 고정되어 변경할 수 없습니다.")
    if not is_super(actor) and not is_lower(actor, role):
        raise scope_forbidden()
    if not can_edit_permission(db, actor, role, menu, body.action):
        raise scope_forbidden("위임받은 범위 밖의 권한입니다.")
    perm = db.get(RolePermission, (role.id, menu.id, body.action))
    if perm is not None and perm.granted == body.granted:
        return {"ok": True}
    if perm is None:
        perm = RolePermission(role_id=role.id, menu_id=menu.id, action=body.action)
        db.add(perm)
    perm.granted = body.granted
    perm.updated_by = actor.id
    perm.updated_at = now_kst()
    _log(db, actor, "PERMISSION", "GRANT" if body.granted else "REVOKE", role.id, menu.id, body.action, f"{role.name} · {menu.name} · {body.action}")
    db.commit()
    return {"ok": True}


@router.post("/menus/list")
def menus_list(_: User = Depends(require_permission("permissions", "VIEW")), db: Session = Depends(get_app_db)):
    return {"items": [menu_out(m) for m in db.scalars(select(Menu).order_by(Menu.sort_order, Menu.id))]}


@router.post("/menus/update")
def menus_update(body: MenuUpdateReq, actor: User = Depends(require_permission("permissions", "UPDATE")), db: Session = Depends(get_app_db)):
    if not is_super(actor):
        raise scope_forbidden("메뉴 설정은 최고관리자만 변경할 수 있습니다.")
    menu = menu_by_code(db, body.menu_code)
    if body.is_active is False and menu.code == "permissions":
        raise ApiError(400, "VALIDATION_ERROR", "권한·메뉴 관리 메뉴는 비활성화할 수 없습니다.", "is_active")
    changes = []
    if body.name is not None:
        name = body.name.strip()
        if not name:
            raise ApiError(400, "VALIDATION_ERROR", "메뉴 이름을 입력하세요.", "name")
        if name != menu.name:
            changes.append(f"이름 {menu.name}→{name}")
            menu.name = name
    if body.sort_order is not None and body.sort_order != menu.sort_order:
        changes.append(f"순서 {menu.sort_order}→{body.sort_order}")
        menu.sort_order = body.sort_order
    if body.is_active is not None and body.is_active != menu.is_active:
        changes.append(f"활성 {menu.is_active}→{body.is_active}".replace("True", "true").replace("False", "false"))
        menu.is_active = body.is_active
    if changes:
        menu.updated_by = actor.id
        menu.updated_at = now_kst()
        _log(db, actor, "MENU", "UPDATE", menu_id=menu.id, detail="; ".join(changes))
        db.commit()
    return menu_out(menu)


@router.post("/delegations/list")
def delegations_list(body: DelegationListReq, _: User = Depends(require_permission("permissions", "VIEW")), db: Session = Depends(get_app_db)):
    stmt = select(Delegation).order_by(Delegation.id.desc())
    if body.delegate_user_id is not None:
        stmt = stmt.where(Delegation.delegate_user_id == body.delegate_user_id)
    return {"items": [delegation_out(d) for d in db.scalars(stmt)]}


@router.post("/delegations/create")
def delegations_create(body: DelegationCreateReq, actor: User = Depends(require_permission("permissions", "UPDATE")), db: Session = Depends(get_app_db)):
    delegate = db.get(User, body.delegate_user_id)
    if delegate is None:
        raise not_found("위임받을 회원을 찾을 수 없습니다.")
    target_role = role_by_code(db, body.target_role_code)
    menu = menu_by_code(db, body.menu_code)
    if body.scope_type == "MENU" and body.action is not None:
        raise ApiError(400, "VALIDATION_ERROR", "메뉴 접근 위임에는 기능을 지정하지 않습니다.", "action")
    if delegate.role.code not in ("MID_ADMIN", "ADMIN"):
        raise ApiError(400, "VALIDATION_ERROR", "중간관리자 또는 일반 관리자에게만 위임할 수 있습니다.", "delegate_user_id")
    if not is_super(actor) and not is_lower(actor, delegate.role):
        raise scope_forbidden("본인보다 하위 역할의 관리자에게만 위임할 수 있습니다.")
    if target_role.level <= delegate.role.level:
        raise scope_forbidden("대상 역할은 위임받는 관리자보다 하위여야 합니다.")
    if not is_super(actor) and not has_delegation(db, actor, target_role.id, menu.id, body.scope_type, body.action, exact_null=body.action is None):
        raise scope_forbidden("본인이 위임받은 범위 안에서만 위임할 수 있습니다.")
    existing = db.scalar(
        select(Delegation).where(
            Delegation.delegate_user_id == delegate.id,
            Delegation.target_role_id == target_role.id,
            Delegation.menu_id == menu.id,
            Delegation.scope_type == body.scope_type,
            Delegation.action.is_(None) if body.action is None else Delegation.action == body.action,
            Delegation.is_active.is_(True),
        )
    )
    if existing:
        return delegation_out(existing)
    now = now_kst()
    delegation = Delegation(
        delegate_user_id=delegate.id,
        target_role_id=target_role.id,
        menu_id=menu.id,
        scope_type=body.scope_type,
        action=body.action,
        is_active=True,
        created_by=actor.id,
        created_at=now,
        updated_at=now,
    )
    db.add(delegation)
    db.flush()
    _log(db, actor, "DELEGATION", "CREATE", target_role.id, menu.id, body.action, f"{delegate.login_id}에게 {target_role.name} · {menu.name} · {body.scope_type} 위임")
    db.commit()
    db.refresh(delegation)
    return delegation_out(delegation)


@router.post("/delegations/deactivate")
def delegations_deactivate(body: IdReq, actor: User = Depends(require_permission("permissions", "UPDATE")), db: Session = Depends(get_app_db)):
    delegation = db.get(Delegation, body.id)
    if delegation is None:
        raise not_found("위임 내역을 찾을 수 없습니다.")
    if not is_super(actor):
        allowed = is_lower(actor, delegation.delegate.role) and (
            delegation.created_by == actor.id
            or has_delegation(db, actor, delegation.target_role_id, delegation.menu_id, delegation.scope_type, delegation.action, exact_null=delegation.action is None)
        )
        if not allowed:
            raise scope_forbidden("위임받은 범위 밖의 위임은 해제할 수 없습니다.")
    if delegation.is_active:
        delegation.is_active = False
        delegation.updated_by = actor.id
        delegation.updated_at = now_kst()
        _log(db, actor, "DELEGATION", "DEACTIVATE", delegation.target_role_id, delegation.menu_id, delegation.action, f"{delegation.delegate.login_id} 위임 해제")
        db.commit()
    return {"ok": True}


@router.post("/permission-logs/list")
def permission_logs(body: LogListReq, _: User = Depends(require_permission("permissions", "VIEW")), db: Session = Depends(get_app_db)):
    filters = []
    if body.log_type:
        filters.append(PermissionLog.log_type == body.log_type)
    if body.role_code:
        filters.append(PermissionLog.target_role_id == role_by_code(db, body.role_code).id)
    total = db.scalar(select(func.count(PermissionLog.id)).where(*filters))
    logs = db.scalars(select(PermissionLog).where(*filters).order_by(PermissionLog.id.desc()).offset((body.page - 1) * body.size).limit(body.size)).all()
    return {
        "total": total,
        "page": body.page,
        "size": body.size,
        "items": [
            {
                "id": log.id,
                "actor": user_brief(log.actor),
                "log_type": log.log_type,
                "target_role": role_out(log.target_role) if log.target_role else None,
                "menu": {"code": log.menu.code, "name": log.menu.name} if log.menu else None,
                "action": log.action,
                "change_type": log.change_type,
                "detail": log.detail,
                "created_at": fmt(log.created_at),
            }
            for log in logs
        ],
    }
