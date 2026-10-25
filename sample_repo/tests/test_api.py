
from fastapi.testclient import TestClient

from src.api import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_rejects_short_issue():
    response = client.post(
        "/tasks",
        json={"issue": "bug"},
    )
    assert response.status_code == 422
