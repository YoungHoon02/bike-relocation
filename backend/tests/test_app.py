from fastapi.testclient import TestClient

from app.services import analytics
from main import app


def test_unhandled_error_returns_500_with_trace_id(superadmin, monkeypatch):
    def boom(_db):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(analytics, "periods_list", boom)
    client = TestClient(app, raise_server_exceptions=False)
    client.cookies = superadmin.cookies
    resp = client.post("/api/periods/list", json={})
    assert resp.status_code == 500
    body = resp.json()
    assert body["code"] == "INTERNAL_ERROR" and len(body["trace_id"]) == 32 and "secret" not in resp.text


def test_cors_preflight_allows_frontend_origin(client):
    resp = client.options(
        "/api/auth/login",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "Content-Type"},
    )
    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert resp.headers["access-control-allow-credentials"] == "true"
    bad = client.options("/api/auth/login", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in bad.headers


def test_unknown_route_and_get_method(client):
    assert client.post("/api/nope", json={}).json()["code"] == "NOT_FOUND"
    assert client.get("/api/auth/me").status_code == 405


def test_openapi_has_400_and_no_422(client):
    schema = client.get("/openapi.json").json()
    for path, item in schema["paths"].items():
        assert list(item) == ["post"], path
        assert "422" not in item["post"]["responses"] and "400" in item["post"]["responses"]
