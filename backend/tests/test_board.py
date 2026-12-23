from fastapi.testclient import TestClient


def test_rbac_wip_and_audit(tmp_path, monkeypatch):
    monkeypatch.setenv("SPRINTBOARD_DB", str(tmp_path / "board.sqlite3"))
    from app.main import app, init_db
    init_db()
    c = TestClient(app)

    assert c.post("/tasks", json={"title": "Blocked viewer"}, headers={"X-Role": "viewer"}).status_code == 403
    r = c.post("/tasks", json={"title": "Ship API docs", "assignee": "Priya"}, headers={"X-Role": "member"})
    assert r.status_code == 201
    tid = r.json()["id"]

    assert c.patch(f"/tasks/{tid}/move", json={"status": "in_progress"}, headers={"X-Role": "member"}).status_code == 200
    assert c.get("/audit", headers={"X-Role": "member"}).status_code == 403
    aud = c.get("/audit", headers={"X-Role": "admin"})
    assert aud.status_code == 200 and len(aud.json()["events"]) == 2
