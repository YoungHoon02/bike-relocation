from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.app import Menu, Role, RolePermission
from app.schemas import ACTIONS
from app.timeutil import now_kst

ROLES = [("SUPER_ADMIN", "최고관리자", 1), ("MID_ADMIN", "중간관리자", 2), ("ADMIN", "일반 관리자", 3), ("USER", "사용자", 4)]

MENUS = [
    ("dashboard", "USER", "대시보드", "/", 10),
    ("stations", "USER", "대여소 목록", "/stations", 20),
    ("favorites", "USER", "관심 대여소", "/favorites", 30),
    ("my_requests", "USER", "내 점검 요청", "/my-requests", 40),
    ("faq", "USER", "FAQ 챗봇", "/faq", 50),
    ("members", "ADMIN", "회원 관리", "/admin/members", 110),
    ("permissions", "ADMIN", "권한·메뉴 관리", "/admin/permissions", 120),
    ("results", "ADMIN", "전처리 결과 관리", "/admin/results", 130),
    ("raw_data", "ADMIN", "별도 데이터 관리", "/admin/raw-data", 140),
    ("inspections", "ADMIN", "조치 요청 관리", "/admin/inspections", 150),
]

_USER_MENUS = {
    "dashboard": {"ACCESS", "VIEW"},
    "stations": {"ACCESS", "VIEW"},
    "favorites": {"ACCESS", "VIEW", "CREATE", "UPDATE"},
    "my_requests": {"ACCESS", "VIEW", "CREATE"},
    "faq": {"ACCESS", "VIEW"},
}
_ADMIN_MENUS = {
    "members": {"ACCESS", "VIEW", "CREATE", "UPDATE"},
    "permissions": {"ACCESS", "VIEW", "UPDATE"},
    "results": {"ACCESS", "VIEW", "DOWNLOAD"},
    "raw_data": {"ACCESS", "VIEW"},
    "inspections": {"ACCESS", "VIEW", "UPDATE"},
}
DEFAULT_GRANTS = {
    "USER": _USER_MENUS,
    "ADMIN": {**_USER_MENUS, **_ADMIN_MENUS},
    "MID_ADMIN": {
        **_USER_MENUS,
        **_ADMIN_MENUS,
        "results": {"ACCESS", "VIEW", "DOWNLOAD", "APPLY"},
        "raw_data": {"ACCESS", "VIEW", "DOWNLOAD"},
    },
    "SUPER_ADMIN": {code: set(ACTIONS) for code, *_ in MENUS},
}


def seed(db: Session) -> dict:
    """없는 행만 추가한다. 관리자가 바꾼 메뉴 이름·순서·권한은 덮어쓰지 않는다."""
    now = now_kst()
    added = {"roles": 0, "menus": 0, "role_permissions": 0}
    roles = {r.code: r for r in db.scalars(select(Role))}
    for code, name, level in ROLES:
        if code not in roles:
            roles[code] = Role(code=code, name=name, level=level)
            db.add(roles[code])
            added["roles"] += 1
    menus = {m.code: m for m in db.scalars(select(Menu))}
    for code, area, name, path, order in MENUS:
        if code not in menus:
            menus[code] = Menu(code=code, area=area, name=name, path=path, sort_order=order, is_active=True, updated_at=now)
            db.add(menus[code])
            added["menus"] += 1
    db.flush()
    existing = set(db.execute(select(RolePermission.role_id, RolePermission.menu_id, RolePermission.action)).all())
    for role_code, role in roles.items():
        grants = DEFAULT_GRANTS.get(role_code, {})
        for menu_code, menu in menus.items():
            for action in ACTIONS:
                if (role.id, menu.id, action) not in existing:
                    db.add(RolePermission(role_id=role.id, menu_id=menu.id, action=action, granted=action in grants.get(menu_code, set()), updated_at=now))
                    added["role_permissions"] += 1
    db.commit()
    return added
