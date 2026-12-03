from sqlalchemy import update

from app.models.app import User
from helpers import PASSWORD

SIGNUP = {
    "login_id": "new_user",
    "display_name": " 홍길동 ",
    "email": " New.User@Example.com ",
    "phone": "010-1234-5678",
    "password": PASSWORD,
    "password_confirm": PASSWORD,
}


def test_signup_success_normalizes_fields(client, db):
    resp = client.post("/api/auth/signup", json=SIGNUP)
    assert resp.status_code == 200, resp.text
    user = db.get(User, resp.json()["id"])
    assert (user.email, user.phone, user.display_name, user.role.code, user.signup_source) == ("new.user@example.com", "01012345678", "홍길동", "USER", "SELF")


def test_signup_validation_returns_400_with_field(client):
    cases = [
        ({"login_id": "AB"}, "login_id"),
        ({"email": "not-an-email"}, "email"),
        ({"phone": "12-34"}, "phone"),
        ({"password": "short", "password_confirm": "short"}, "password"),
        ({"display_name": "   "}, "display_name"),
    ]
    for override, field in cases:
        resp = client.post("/api/auth/signup", json={**SIGNUP, **override})
        assert resp.status_code == 400, (override, resp.text)
        body = resp.json()
        assert body["code"] == "VALIDATION_ERROR" and body["field"] == field
        assert "short" not in resp.text and PASSWORD not in resp.text


def test_signup_password_mismatch(client):
    resp = client.post("/api/auth/signup", json={**SIGNUP, "password_confirm": PASSWORD + "x"})
    assert resp.status_code == 400
    assert resp.json()["code"] == "PASSWORD_MISMATCH" and resp.json()["field"] == "password_confirm"


def test_signup_duplicates_return_409(client):
    assert client.post("/api/auth/signup", json=SIGNUP).status_code == 200
    resp = client.post("/api/auth/signup", json={**SIGNUP, "email": "other@example.com"})
    assert resp.status_code == 409 and resp.json()["code"] == "DUPLICATE_LOGIN_ID"
    resp = client.post("/api/auth/signup", json={**SIGNUP, "login_id": "another_user", "email": "NEW.USER@EXAMPLE.COM"})
    assert resp.status_code == 409 and resp.json() == {"code": "DUPLICATE_EMAIL", "message": "이미 사용 중인 이메일입니다.", "field": "email"}


def test_validation_error_is_400_not_422(client):
    resp = client.post("/api/auth/signup", json={})
    assert resp.status_code == 400
    assert resp.json()["code"] == "VALIDATION_ERROR"
    resp = client.post("/api/auth/login", content=b"{broken", headers={"Content-Type": "application/json"})
    assert resp.status_code == 400


def test_login_sets_cookie_and_me_logout(client, make_user):
    make_user("alice")
    resp = client.post("/api/auth/login", json={"login_id": "alice", "password": PASSWORD, "area": "USER"})
    assert resp.status_code == 200
    cookie = resp.headers["set-cookie"]
    for attr in ("session_token=", "HttpOnly", "Path=/api", "Max-Age=28800", "SameSite=lax"):
        assert attr in cookie
    assert "Secure" not in cookie and "Domain" not in cookie
    body = resp.json()
    assert "password" not in str(body) and "session_token" not in str(body)
    assert body["user"]["role"]["code"] == "USER"
    assert [m["code"] for m in body["menus"]] == ["dashboard", "stations", "favorites", "my_requests", "faq"]
    assert body["permissions"]["favorites"] == ["ACCESS", "VIEW", "CREATE", "UPDATE"]

    token = client.cookies.get("session_token")
    assert client.post("/api/auth/me", json={}).status_code == 200
    out = client.post("/api/auth/logout", json={})
    assert out.status_code == 200 and 'session_token=""' in out.headers["set-cookie"] and "Path=/api" in out.headers["set-cookie"]
    assert client.post("/api/auth/me", json={}).status_code == 401
    client.cookies.set("session_token", token, path="/api")
    resp = client.post("/api/auth/me", json={})
    assert resp.status_code == 401 and resp.json()["code"] == "UNAUTHORIZED"


def test_login_failure_is_generic(client, make_user):
    make_user("alice")
    make_user("sleepy", active=False)
    for login_id, password in (("alice", "wrong-password-123"), ("nobody", PASSWORD), ("sleepy", PASSWORD)):
        resp = client.post("/api/auth/login", json={"login_id": login_id, "password": password, "area": "USER"})
        assert resp.status_code == 401
        assert resp.json()["code"] == "LOGIN_FAILED" and resp.json()["message"] == "아이디 또는 비밀번호를 확인하세요."


def test_user_cannot_login_to_admin_area(client, make_user):
    make_user("alice")
    resp = client.post("/api/auth/login", json={"login_id": "alice", "password": PASSWORD, "area": "ADMIN"})
    assert resp.status_code == 403 and resp.json()["code"] == "MENU_FORBIDDEN"
    assert "set-cookie" not in resp.headers


def test_deactivated_user_gets_401_with_existing_session(make_user, login, superadmin, db):
    user = make_user("alice")
    alice = login("alice")
    assert alice.post("/api/me/detail", json={}).status_code == 200
    db.execute(update(User).where(User.id == user.id).values(is_active=False))
    db.commit()
    assert alice.post("/api/me/detail", json={}).status_code == 401

    make_user("bob")
    bob = login("bob")
    resp = superadmin.post("/api/admin/members/status", json={"id": db.query(User).filter_by(login_id="bob").one().id, "is_active": False})
    assert resp.status_code == 200 and resp.json()["is_active"] is False
    assert bob.post("/api/favorites/list", json={"period_start": "2026-06-01 07:00:00"}).status_code == 401


def test_me_update_rejects_extra_fields_and_duplicate_email(make_user, login):
    make_user("alice")
    make_user("bob")
    alice = login("alice")
    resp = alice.post("/api/me/update", json={"display_name": "앨리스", "email": "alice@example.com", "role": "SUPER_ADMIN"})
    assert resp.status_code == 400 and resp.json()["field"] == "role"
    resp = alice.post("/api/me/update", json={"display_name": "앨리스", "email": "BOB@example.com"})
    assert resp.status_code == 409 and resp.json()["code"] == "DUPLICATE_EMAIL"
    resp = alice.post("/api/me/update", json={"display_name": "앨리스", "email": "ALICE@example.com", "phone": ""})
    assert resp.status_code == 200 and resp.json()["display_name"] == "앨리스" and resp.json()["phone"] is None


def test_password_change(make_user, login):
    make_user("alice")
    alice = login("alice")
    resp = alice.post("/api/me/password", json={"current_password": "wrong-password-1", "new_password": "another-password-1", "new_password_confirm": "another-password-1"})
    assert resp.status_code == 400 and resp.json()["code"] == "WRONG_PASSWORD"
    resp = alice.post("/api/me/password", json={"current_password": PASSWORD, "new_password": "another-password-1", "new_password_confirm": "nope-nope-nope"})
    assert resp.status_code == 400 and resp.json()["code"] == "PASSWORD_MISMATCH"
    resp = alice.post("/api/me/password", json={"current_password": PASSWORD, "new_password": "another-password-1", "new_password_confirm": "another-password-1"})
    assert resp.status_code == 200
    login("alice", password="another-password-1")
