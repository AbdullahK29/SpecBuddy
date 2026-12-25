import pytest
from fastapi.testclient import TestClient

from api.main import app

SID = "apitest001"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_chat_page_is_served(client):
    r = client.get("/")
    assert r.status_code == 200 and "SpecBuddy" in r.text


def test_chat_round_trip_and_profile(client):
    r = client.post("/chat", json={"session_id": SID, "message": "My specs are Ryzen 5 5600, RTX 3060 and 16GB RAM"})
    assert r.status_code == 200 and r.json()["chips"]
    client.post("/chat", json={"session_id": SID, "message": "yes"})
    p = client.get(f"/profile/{SID}").json()
    assert p["has_profile"] and p["profile"]["gpu"] == "GeForce RTX 3060"
    assert client.delete(f"/profile/{SID}").json()["has_profile"] is False


@pytest.mark.parametrize("body", [
    {"session_id": "bad id!", "message": "hi"},
    {"session_id": SID, "message": ""},
    {"session_id": SID, "message": "x" * 501},
])
def test_invalid_requests_rejected(client, body):
    assert client.post("/chat", json=body).status_code == 422


def test_feedback(client):
    r = client.post("/feedback", json={"session_id": SID, "game": "Hogwarts Legacy", "verdict": "below_min", "helpful": True})
    assert r.json() == {"status": "saved"}
