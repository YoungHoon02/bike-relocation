from app.models.app import User
from helpers import P


def _set(client, role, menu, action, granted):
    return client.post("/api/admin/permissions/set", json={"role_code": role, "menu_code": menu, "action": action, "granted": granted})


def test_revoke_update_keeps_view_but_blocks_update(superadmin, make_user, login):
    make_user("alice")
    alice = login("alice")
    assert _set(superadmin, "USER", "favorites", "UPDATE", False).json() == {"ok": True}
    assert alice.post("/api/favorites/list", json={"period_start": P}).status_code == 200
    resp = alice.post("/api/favorites/remove", json={"station_id": "01167"})
    assert resp.status_code == 403 and resp.json()["code"] == "ACTION_FORBIDDEN"
    logs = superadmin.post("/api/admin/permission-logs/list", json={}).json()
    assert logs["items"][0]["change_type"] == "REVOKE" and logs["items"][0]["action"] == "UPDATE"


def test_revoke_access_blocks_view_api(superadmin, make_user, login):
    make_user("alice")
    alice = login("alice")
    _set(superadmin, "USER", "favorites", "ACCESS", False)
    resp = alice.post("/api/favorites/list", json={"period_start": P})
    assert resp.status_code == 403 and resp.json()["code"] == "MENU_FORBIDDEN"
    assert "favorites" not in alice.post("/api/auth/me", json={}).json()["permissions"]


def test_inactive_menu_blocks_api_even_for_super_admin(superadmin):
    resp = superadmin.post("/api/admin/menus/update", json={"menu_code": "faq", "is_active": False})
    assert resp.status_code == 200 and resp.json()["is_active"] is False
    assert superadmin.post("/api/faq/questions", json={}).json()["code"] == "MENU_FORBIDDEN"
    resp = superadmin.post("/api/admin/menus/update", json={"menu_code": "permissions", "is_active": False})
    assert resp.status_code == 400


def test_scope_same_or_higher_role_forbidden(superadmin, make_user, login, db):
    make_user("admin1", "ADMIN")
    make_user("admin2", "ADMIN")
    make_user("mid1", "MID_ADMIN")
    target_user = make_user("alice")
    admin = login("admin1", "ADMIN")
    for role in ("ADMIN", "MID_ADMIN", "SUPER_ADMIN"):
        resp = _set(admin, role, "favorites", "VIEW", False)
        assert resp.status_code == 403 and resp.json()["code"] == "SCOPE_FORBIDDEN", role
    for login_id in ("admin2", "mid1"):
        uid = db.query(User).filter_by(login_id=login_id).one().id
        resp = admin.post("/api/admin/members/update", json={"id": uid, "display_name": "x", "email": f"{login_id}@example.com"})
        assert resp.status_code == 403 and resp.json()["code"] == "SCOPE_FORBIDDEN"

    resp = admin.post("/api/admin/members/update", json={"id": target_user.id, "display_name": "앨리스", "email": "alice@example.com"})
    assert resp.status_code == 403 and resp.json()["code"] == "SCOPE_FORBIDDEN"
    admin1_id = db.query(User).filter_by(login_id="admin1").one().id
    resp = superadmin.post("/api/admin/delegations/create", json={"delegate_user_id": admin1_id, "target_role_code": "USER", "menu_code": "members", "scope_type": "FUNCTION", "action": None})
    assert resp.status_code == 200, resp.text
    resp = admin.post("/api/admin/members/update", json={"id": target_user.id, "display_name": "앨리스", "email": "alice@example.com"})
    assert resp.status_code == 200 and resp.json()["display_name"] == "앨리스"
    assert _set(admin, "USER", "favorites", "VIEW", False).json()["code"] == "SCOPE_FORBIDDEN"


def test_last_super_admin_is_protected(superadmin, make_user, db):
    me = db.query(User).filter_by(login_id="superadmin").one()
    resp = superadmin.post("/api/admin/members/status", json={"id": me.id, "is_active": False})
    assert resp.status_code == 409 and resp.json()["code"] == "LAST_SUPER_ADMIN"
    resp = superadmin.post("/api/admin/members/role", json={"id": me.id, "role_code": "USER"})
    assert resp.status_code == 409 and resp.json()["code"] == "LAST_SUPER_ADMIN"
    other = make_user("super2", "SUPER_ADMIN")
    resp = superadmin.post("/api/admin/members/status", json={"id": other.id, "is_active": False})
    assert resp.status_code == 200


def test_matrix_and_roles(superadmin):
    roles = superadmin.post("/api/admin/roles/list", json={}).json()["items"]
    assert {r["code"]: r["manageable"] for r in roles} == {"SUPER_ADMIN": False, "MID_ADMIN": True, "ADMIN": True, "USER": True}
    matrix = superadmin.post("/api/admin/permissions/matrix", json={"role_code": "USER"}).json()
    fav = next(r for r in matrix["rows"] if r["menu"]["code"] == "favorites")
    assert fav["grants"]["UPDATE"] is True and fav["grants"]["APPLY"] is False and fav["editable"]["UPDATE"] is True
    sup = superadmin.post("/api/admin/permissions/matrix", json={"role_code": "SUPER_ADMIN"}).json()
    assert all(not any(r["editable"].values()) for r in sup["rows"])


def test_admin_member_create(superadmin):
    body = {"login_id": "made_by_admin", "display_name": "등록", "email": "Made@Example.com", "password": "abcdefghijkl", "password_confirm": "abcdefghijkl"}
    resp = superadmin.post("/api/admin/members/create", json=body)
    assert resp.status_code == 200 and resp.json()["signup_source"] == "ADMIN" and resp.json()["email"] == "made@example.com"
    assert superadmin.post("/api/admin/members/create", json=body).status_code == 409
    listed = superadmin.post("/api/admin/members/list", json={"q": "made", "role_code": "USER"}).json()
    assert listed["total"] == 1
    detail = superadmin.post("/api/admin/members/detail", json={"id": resp.json()["id"]}).json()
    assert detail["logs"][0]["action"] == "CREATE"


def test_member_list_accepts_blank_filters(superadmin):
    res = superadmin.post("/api/admin/members/list", json={"q": "", "role_code": None, "is_active": None})
    assert res.status_code == 200
