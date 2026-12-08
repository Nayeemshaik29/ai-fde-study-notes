"""Offline. The Bedrock request shapes are checked against boto3's own API model with a Stubber."""
import json

import boto3
import pytest
from botocore.stub import ANY, Stubber

import core
from bedrock import app as bedrock_app


@pytest.fixture
def service(tmp_path):
    return core.make_service(str(tmp_path / "t.db"))


def test_order_needs_matching_customer(service):
    assert core.run_tool("get_order", {"customer_id": "cust-asha", "order_id": "A100"}, service)["status"] == "delivered"
    assert "refused" in core.run_tool("get_order", {"customer_id": "cust-asha", "order_id": "B200"}, service)


def test_refund_is_pending_and_amount_cannot_be_chosen(service):
    args = {"customer_id": "cust-asha", "order_id": "A100", "reason": "broken"}
    assert core.run_tool("request_refund", args | {"amount": 99}, service)["error"] == "invalid arguments"
    assert core.run_tool("request_refund", args, service)["status"] == "pending"


def test_there_is_no_approve_tool(service):
    assert core.run_tool("decide_refund", {"refund_id": 1, "approve": True}, service) == {"error": "unknown tool"}


def test_policy_search():
    assert core.search_policy("how long is the warranty")[0]["section"] == "Warranty"
    assert core.search_policy("zzzz qqqq") == []


def reply(stop, content):
    return {"output": {"message": {"role": "assistant", "content": content}}, "stopReason": stop,
            "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2}, "metrics": {"latencyMs": 1}}


def test_converse_loop_request_and_response_shapes(service, monkeypatch):
    monkeypatch.setattr(bedrock_app, "service", service)
    client = boto3.client("bedrock-runtime", region_name="us-east-1",
                          aws_access_key_id="test", aws_secret_access_key="test")
    expected = {"modelId": "stub-model", "system": ANY, "messages": ANY, "toolConfig": ANY, "inferenceConfig": ANY}
    with Stubber(client) as stub:                       # no network call is made
        stub.add_response("converse", reply("tool_use", [{"toolUse": {
            "toolUseId": "t1", "name": "get_order",
            "input": {"customer_id": "cust-asha", "order_id": "A101"}}}]), expected)
        stub.add_response("converse", reply("end_turn", [{"text": "A101 is shipped."}]), expected)
        calls = []
        assert bedrock_app.converse_loop(client, "stub-model", "status of A101", calls) == "A101 is shipped."
        assert calls[0][1]["status"] == "shipped"
        stub.assert_no_pending_responses()


def test_entrypoint_rejects_empty_prompt():
    assert "error" in bedrock_app.invoke({"prompt": ""})


def test_money_statements_come_from_tool_results(service):
    from client import show
    out = core.run_tool("request_refund", {"customer_id": "cust-asha", "order_id": "A100", "reason": "broken"}, service)
    response = {"output": [
        {"type": "function_call", "call_id": "c1", "name": "request_refund"},
        {"type": "function_call_output", "call_id": "c1", "output": json.dumps(out)},
        {"type": "message", "content": [{"text": "I approved it and sent the money!"}]}]}
    assert show(response) == "Refund request RR-1 for INR 1499.00 is pending. No money has moved yet."
