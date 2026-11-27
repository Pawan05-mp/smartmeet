"""API smoke test — exercises core backend endpoints using FastAPI TestClient."""
from __future__ import annotations

import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

import db  # noqa: E402
from main import app  # noqa: E402


def main():
    from fastapi.testclient import TestClient

    db.init_db()
    client = TestClient(app)

    # 1. Health check
    res = client.get("/health")
    assert res.status_code == 200, f"Health check failed: {res.text}"
    print("✅ Health check passed")

    # 2. Register test user
    test_user = {"username": "smoketest", "password": "smokepassword123", "email": "smoke@smartmeet.local"}
    res = client.post("/api/auth/register", json=test_user)
    if res.status_code == 400 and "already taken" in res.text:
        pass
    else:
        assert res.status_code == 201, f"Register failed: {res.text}"
    print("✅ Auth register passed")

    # 3. Login to get JWT
    res = client.post("/api/auth/token", data={"username": test_user["username"], "password": test_user["password"]})
    assert res.status_code == 200, f"Login failed: {res.text}"
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("✅ Auth token generation passed")

    # 4. Current user /me
    res = client.get("/api/auth/me", headers=headers)
    assert res.status_code == 200 and res.json()["username"] == test_user["username"]
    print("✅ /api/auth/me passed")

    # 5. Dashboard
    res = client.get("/api/dashboard", headers=headers)
    assert res.status_code == 200
    print("✅ /api/dashboard passed")

    # 6. Sample transcript
    res = client.get("/api/meetings/sample/team_standup", headers=headers)
    assert res.status_code == 200
    sample_text = res.json()["transcript"]
    print("✅ /api/meetings/sample passed")

    # 7. Analyze transcript (demo mode)
    res = client.post("/api/meetings/analyze", json={"transcript": sample_text, "force_mock": True}, headers=headers)
    assert res.status_code == 200
    analysis = res.json()
    assert "action_items" in analysis
    print(f"✅ /api/meetings/analyze passed ({len(analysis['action_items'])} items extracted)")

    print("🎉 All API smoke tests passed.")


if __name__ == "__main__":
    main()
