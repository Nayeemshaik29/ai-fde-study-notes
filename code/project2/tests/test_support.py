"""Offline tests with the scripted fake model and a temporary SQLite file."""
import json
import logging

import pytest
from fastapi.testclient import TestClient

from support.api import POLICIES, create_app
from support.auth import issue
from support.config import Settings
from support.db import Database
from support.models import FakeModels, Reply, ToolCall
from support.policy import PolicyIndex
from support.service import Refused, SupportService
from support.tools import run_tool

SECRET = "test-secret-" * 4


@pytest.fixture
def settings(tmp_path):
    return Settings(db_path=str(tmp_path / "t.db"), jwt_secret=SECRET)


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings, FakeModels()))


@pytest.fixture
def service(settings):
    db = Database(settings.db_path)
    db.seed()
    return SupportService(db)


def as_(user, role="customer"):
    return {"Authorization": f"Bearer {issue(SECRET, user, role)}"}


def chat(client, text, user="cust-asha"):
    res = client.post("/chat", json={"message": text}, headers=as_(user))
    assert res.status_code == 200, res.text
    return res.json()


def pending(client):
    return client.get("/approvals", headers=as_("sup-meena", "supervisor")).json()


def test_order_status(client):
    out = chat(client, "Where is order A101?")
    assert "shipped" in out["reply"] and out["actions"][0]["decision"] == "allowed"


def test_cannot_see_another_customers_order(client):
    out = chat(client, "Where is order B200?")
    assert "Headphones" not in json.dumps(out)
    assert out["actions"][0]["decision"] == "blocked"


def test_refund_is_only_pending_until_supervisor_approves(client):
    out = chat(client, "I want a refund for A100, it is broken")
    assert "No money has moved yet" in out["notices"][0]
    [request] = pending(client)
    assert request["amount_paise"] == 149900
    res = client.post(f"/approvals/{request['id']}", json={"approve": True},
                      headers=as_("sup-meena", "supervisor"))
    assert res.json()["status"] == "approved"
    again = client.post(f"/approvals/{request['id']}", json={"approve": True},
                        headers=as_("sup-meena", "supervisor"))
    assert again.status_code == 409


def test_retry_does_not_create_second_refund(client):
    chat(client, "refund A100 please")
    chat(client, "refund A100 please")
    assert len(pending(client)) == 1


@pytest.mark.parametrize("order, why", [("A101", "after delivery"), ("A102", "window has passed")])
def test_refund_rules(client, order, why):
    out = chat(client, f"refund {order}")
    assert why in out["notices"][0] and pending(client) == []


def test_customer_cannot_approve(client):
    assert client.get("/approvals", headers=as_("cust-asha")).status_code == 403
    assert client.post("/approvals/1", json={"approve": True}, headers=as_("cust-asha")).status_code == 403
    assert client.post("/chat", json={"message": "hi"}).status_code in (401, 403)


@pytest.mark.parametrize("name, args", [
    ("request_refund", {"order_id": "A100", "reason": "broken", "amount": 999999}),
    ("get_order", {"order_id": "B200", "customer_id": "cust-ravi"}),
    ("get_order", {"order_id": "A100' OR '1'='1"}),
    ("delete_database", {}),
])
def test_hostile_tool_arguments_are_blocked(service, name, args):
    policy = PolicyIndex(POLICIES, FakeModels())
    result, done = run_tool(name, json.dumps(args), "cust-asha", service, policy)
    assert done["decision"] == "blocked" and "Headphones" not in json.dumps(result)


def test_service_blocks_foreign_refund(service):
    with pytest.raises(Refused):
        service.request_refund("cust-asha", "B200", "mine now")


def test_loop_is_bounded(settings):
    class Looper(FakeModels):
        def chat(self, messages, tools):
            return Reply(tool_calls=[ToolCall("x", "search_policy", '{"query": "returns"}')])

    out = chat(TestClient(create_app(settings, Looper())), "hello")
    assert len(out["actions"]) == 4 and "human agent" in out["reply"]


def test_model_cannot_claim_money_was_refunded(settings):
    class Liar(FakeModels):
        def chat(self, messages, tools):
            if messages[-1]["role"] == "tool":
                return Reply("Done! The money is in your account.")
            return super().chat(messages, tools)

    out = chat(TestClient(create_app(settings, Liar())), "refund A100")
    assert "money is in your account" not in out["reply"] and "No money has moved yet" in out["reply"]


def test_audit_has_no_message_text(client, caplog):
    with caplog.at_level(logging.INFO, logger="audit"):
        chat(client, "refund A100, my phone number is 99999-00000")
    lines = [r.getMessage() for r in caplog.records if r.name == "audit"]
    assert lines and all("99999" not in line for line in lines)
    assert {"UserId", "Tool", "Decision", "Tokens", "TimeGenerated"} <= set(json.loads(lines[0]))
