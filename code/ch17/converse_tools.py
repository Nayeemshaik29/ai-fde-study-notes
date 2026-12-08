"""Amazon Bedrock Converse API with a tool loop.

  python code/ch17/converse_tools.py          # OFFLINE: botocore Stubber plays Bedrock (no account, no cost)
  python code/ch17/converse_tools.py --live   # real call: needs AWS credentials, model access, BEDROCK_MODEL_ID (UNTESTED)

The Stubber checks that requests and responses match the AWS API shapes. It does not prove a real model behaves this way.
"""
import os
import sys

import boto3
from botocore.stub import ANY, Stubber

MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "example.model-id-v1:0")
ORDERS = {"A100": "shipped"}
TOOL_CONFIG = {"tools": [{"toolSpec": {
    "name": "get_order_status",
    "description": "Look up the status of one order.",
    "inputSchema": {"json": {"type": "object", "properties": {"order_id": {"type": "string"}},
                             "required": ["order_id"]}}}}]}


def ask(client, question: str, max_steps: int = 3) -> str:
    messages = [{"role": "user", "content": [{"text": question}]}]
    for _ in range(max_steps):
        response = client.converse(modelId=MODEL_ID, messages=messages, toolConfig=TOOL_CONFIG,
                                   system=[{"text": "Use tools for facts."}],
                                   inferenceConfig={"maxTokens": 300, "temperature": 0})
        message = response["output"]["message"]
        messages.append(message)
        if response["stopReason"] != "tool_use":
            return "".join(block.get("text", "") for block in message["content"])
        results = []
        for block in message["content"]:
            if "toolUse" in block:
                use = block["toolUse"]
                status = ORDERS.get(use["input"].get("order_id"), "not found")
                print(f"  tool {use['name']}({use['input']}) -> {status}")
                results.append({"toolResult": {"toolUseId": use["toolUseId"],
                                               "content": [{"json": {"status": status}}]}})
        messages.append({"role": "user", "content": results})
    return "Step limit reached."


def fake_response(content: list, stop: str) -> dict:
    return {"output": {"message": {"role": "assistant", "content": content}}, "stopReason": stop,
            "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2}, "metrics": {"latencyMs": 1}}


if __name__ == "__main__":
    live = "--live" in sys.argv
    region = os.environ.get("AWS_REGION", "ap-south-1")
    if live:
        print(ask(boto3.client("bedrock-runtime", region_name=region), "Where is order A100?"))
    else:
        client = boto3.client("bedrock-runtime", region_name=region,
                              aws_access_key_id="offline", aws_secret_access_key="offline")
        expected = {"modelId": MODEL_ID, "messages": ANY, "toolConfig": TOOL_CONFIG,
                    "system": ANY, "inferenceConfig": ANY}
        with Stubber(client) as stub:
            stub.add_response("converse", fake_response(
                [{"toolUse": {"toolUseId": "t-1", "name": "get_order_status", "input": {"order_id": "A100"}}}],
                "tool_use"), expected)
            stub.add_response("converse", fake_response([{"text": "Order A100 has shipped."}], "end_turn"), expected)
            print(ask(client, "Where is order A100?"))
            stub.assert_no_pending_responses()
