"""Run: cd code/ch02 && pytest -q"""
import jwt
import pytest
from fastapi.testclient import TestClient

import app as ticket_app

client = TestClient(ticket_app.app)


@pytest.fixture(autouse=True)
def clean_state():
    ticket_app.TICKETS.clear()
    ticket_app.LOGIN_ATTEMPTS.clear()


def auth(user: str) -> dict:
    res = client.post("/token", data={"username": user, "password": ticket_app.DEMO_PASSWORD})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def make(user: str = "asha", **extra) -> dict:
    res = client.post("/tickets", json={"title": "VPN down", **extra}, headers=auth(user))
    assert res.status_code == 201, res.text
    return res.json()


def test_crud_happy_path():
    ticket = make(priority="high")
    url = f"/tickets/{ticket['id']}"
    assert client.get(url, headers=auth("asha")).json()["title"] == "VPN down"
    patched = client.patch(url, json={"title": "VPN still down"}, headers=auth("asha")).json()
    assert (patched["title"], patched["priority"]) == ("VPN still down", "high")
    assert client.delete(url, headers=auth("ravi")).status_code == 204
    assert client.get(url, headers=auth("asha")).status_code == 404


def test_requires_token():
    assert client.get("/tickets").status_code == 401


def test_wrong_password():
    res = client.post("/token", data={"username": "asha", "password": "nope"})
    assert res.status_code == 401


def test_agent_cannot_delete():
    ticket = make()
    assert client.delete(f"/tickets/{ticket['id']}", headers=auth("asha")).status_code == 403


def test_other_tenant_cannot_see_ticket():
    ticket = make("asha")
    assert client.get(f"/tickets/{ticket['id']}", headers=auth("meera")).status_code == 404
    assert client.get("/tickets", headers=auth("meera")).json() == []


@pytest.mark.parametrize("body", [
    {"title": "ab"},                                  # too short
    {"title": "fine title", "priority": "urgent"},    # not in the enum
    {"title": "fine title", "tenant": "globex"},      # mass-assignment attempt
])
def test_validation(body):
    assert client.post("/tickets", json=body, headers=auth("asha")).status_code == 422


def test_page_size_is_capped():
    assert client.get("/tickets?limit=1000", headers=auth("asha")).status_code == 422


def test_forged_token_is_rejected():
    forged = jwt.encode({"sub": "ravi", "exp": 9999999999}, "wrong-key-" * 4, algorithm="HS256")
    res = client.get("/tickets", headers={"Authorization": f"Bearer {forged}"})
    assert res.status_code == 401


def test_login_rate_limit():
    codes = [client.post("/token", data={"username": "asha", "password": "x"}).status_code
             for _ in range(11)]
    assert codes[-1] == 429
