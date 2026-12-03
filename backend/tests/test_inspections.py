from helpers import P, make_xlsx, result_rows, upload_and_apply


def _setup(superadmin, make_user, login):
    upload_and_apply(superadmin, make_xlsx(result_rows()))
    make_user("alice")
    make_user("bob")
    make_user("admin1", "ADMIN")
    return login("alice"), login("bob"), login("admin1", "ADMIN")


def test_request_flow_and_ownership(superadmin, make_user, login):
    alice, bob, admin = _setup(superadmin, make_user, login)
    resp = alice.post("/api/inspections/create", json={"station_id": "01167", "period_start": P, "reason": "  "})
    assert resp.status_code == 400 and resp.json()["code"] == "REASON_REQUIRED" and resp.json()["field"] == "reason"
    resp = alice.post("/api/inspections/create", json={"station_id": "99999", "period_start": P, "reason": "점검 필요"})
    assert resp.status_code == 404
    created = alice.post("/api/inspections/create", json={"station_id": "01167", "period_start": P, "reason": "자전거가 부족합니다"}).json()
    assert created["status"] == "RECEIVED" and created["station_name"] == "마곡역" and created["net_outflow_count"] == 159 and created["version"] == 1

    resp = bob.post("/api/inspections/my-detail", json={"id": created["id"]})
    assert resp.status_code == 403 and resp.json()["code"] == "FORBIDDEN"
    assert bob.post("/api/inspections/my-list", json={}).json()["total"] == 0
    detail = alice.post("/api/inspections/my-detail", json={"id": created["id"]}).json()
    assert detail["logs"][0]["to_status"] == "RECEIVED"
    station = alice.post("/api/stations/detail", json={"period_start": P, "station_id": "01167"}).json()
    assert station["my_requests"][0]["id"] == created["id"]


def test_transition_rules_and_version_conflict(superadmin, make_user, login):
    alice, _bob, admin = _setup(superadmin, make_user, login)
    req = alice.post("/api/inspections/create", json={"station_id": "01167", "period_start": P, "reason": "부족"}).json()
    resp = admin.post("/api/admin/inspections/transition", json={"id": req["id"], "version": 1, "to_status": "DONE", "reason": "완료"})
    assert resp.status_code == 409 and resp.json()["code"] == "INVALID_TRANSITION" and resp.json()["current"]["status"] == "RECEIVED"
    moved = admin.post("/api/admin/inspections/transition", json={"id": req["id"], "version": 1, "to_status": "REVIEWING"}).json()
    assert moved["status"] == "REVIEWING" and moved["version"] == 2 and moved["handled_by_name"] == "admin1"
    resp = superadmin.post("/api/admin/inspections/transition", json={"id": req["id"], "version": 1, "to_status": "ON_HOLD", "reason": "보류"})
    assert resp.status_code == 409 and resp.json()["code"] == "VERSION_CONFLICT" and resp.json()["current"]["version"] == 2
    resp = admin.post("/api/admin/inspections/transition", json={"id": req["id"], "version": 2, "to_status": "DONE"})
    assert resp.status_code == 400 and resp.json()["code"] == "REASON_REQUIRED"
    done = admin.post("/api/admin/inspections/transition", json={"id": req["id"], "version": 2, "to_status": "DONE", "reason": "3대 재배치", "relocation_qty": 3}).json()
    assert (done["status"], done["relocation_qty"], done["result_note"], done["version"]) == ("DONE", 3, "3대 재배치", 3)
    detail = admin.post("/api/admin/inspections/detail", json={"id": req["id"]}).json()
    assert detail["allowed_transitions"] == [] and len(detail["logs"]) == 3
    assert admin.post("/api/admin/inspections/list", json={"q": "alice"}).json()["total"] == 1
