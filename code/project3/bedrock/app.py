"""Amazon Bedrock AgentCore Runtime app. The tool loop uses the Bedrock Converse API.

Cloud:  BEDROCK_MODEL_ID is set -> Converse API.
Local:  not set -> an OpenAI-compatible local model (Ollama), same tools and rules.
"""
import json
import logging
import os
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE if (HERE / "core.py").exists() else HERE.parent))

from bedrock_agentcore.runtime import BedrockAgentCoreApp   # noqa: E402

import core                                                 # noqa: E402

MAX_STEPS = 4
service = core.make_service()
app = BedrockAgentCoreApp()


def converse_loop(client, model_id: str, prompt: str, calls: list, guardrail: dict | None = None) -> str:
    tool_config = {"tools": [{"toolSpec": {"name": name, "description": text,
                                           "inputSchema": {"json": model.model_json_schema()}}}
                             for name, (model, text) in core.TOOLS.items()]}
    messages = [{"role": "user", "content": [{"text": prompt}]}]
    extra = {"guardrailConfig": guardrail} if guardrail else {}
    for _ in range(MAX_STEPS):
        res = client.converse(modelId=model_id, system=[{"text": core.INSTRUCTIONS}], messages=list(messages),
                              toolConfig=tool_config, inferenceConfig={"maxTokens": 400, "temperature": 0},
                              **extra)
        message = res["output"]["message"]
        messages.append(message)
        if res["stopReason"] != "tool_use":
            return "".join(block.get("text", "") for block in message["content"])
        results = []
        for block in message["content"]:
            if "toolUse" in block:
                use = block["toolUse"]
                out = core.run_tool(use["name"], use["input"], service)
                calls.append((use["name"], out))
                results.append({"toolResult": {"toolUseId": use["toolUseId"], "content": [{"json": out}],
                                               "status": "error" if "error" in out else "success"}})
        messages.append({"role": "user", "content": results})
    return "I could not finish. Please do this by hand."


def local_loop(prompt: str, calls: list) -> str:
    from openai import OpenAI
    client = OpenAI(base_url=os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1"),
                    api_key=os.environ.get("LLM_API_KEY", "ollama"), timeout=60)
    tools = [{"type": "function", "function": {"name": name, "description": text,
                                              "parameters": model.model_json_schema()}}
             for name, (model, text) in core.TOOLS.items()]
    messages = [{"role": "system", "content": core.INSTRUCTIONS}, {"role": "user", "content": prompt}]
    for _ in range(MAX_STEPS):
        msg = client.chat.completions.create(model=os.environ.get("CHAT_MODEL", "llama3.2:3b"),
                                             messages=messages, tools=tools, temperature=0).choices[0].message
        if not msg.tool_calls:
            return msg.content or ""
        messages.append(msg.model_dump(exclude_none=True))
        for call in msg.tool_calls:
            try:
                arguments = json.loads(call.function.arguments)
            except json.JSONDecodeError:
                arguments = {}
            out = core.run_tool(call.function.name, arguments, service)
            calls.append((call.function.name, out))
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(out)})
    return "I could not finish. Please do this by hand."


@app.entrypoint
def invoke(payload: dict) -> dict:
    prompt = str(payload.get("prompt", "")).strip()
    if not prompt or len(prompt) > 1000:
        return {"error": "send {'prompt': '...'} with 1 to 1000 characters"}
    calls: list = []                                    # what the tools really did
    model_id = os.environ.get("BEDROCK_MODEL_ID")
    if not model_id:
        text = local_loop(prompt, calls)
    else:
        import boto3
        guardrail = None
        if os.environ.get("GUARDRAIL_ID"):
            guardrail = {"guardrailIdentifier": os.environ["GUARDRAIL_ID"],
                         "guardrailVersion": os.environ.get("GUARDRAIL_VERSION", "1")}
        text = converse_loop(boto3.client("bedrock-runtime"), model_id, prompt, calls, guardrail)
    facts = core.notices(calls)
    return {"result": " ".join(facts) if facts else text, "notices": facts}


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    logging.getLogger("audit").setLevel(logging.INFO)
    app.run(port=int(os.environ.get("PORT", "8080")))
