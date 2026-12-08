"""An agent wrapped for Amazon Bedrock AgentCore Runtime. It also runs locally.

Local:  python code/ch17/agentcore_app.py
        (set PORT=... if 8080 is busy)
        curl -s -X POST http://127.0.0.1:8080/invocations -H 'content-type: application/json' -d '{"prompt":"Where is order A100?"}'
The model here is whatever common/llm.py points to (a local model by default). Deploying is UNTESTED.
"""
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from bedrock_agentcore.runtime import BedrockAgentCoreApp

from common.llm import chat

app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload: dict) -> dict:
    prompt = str(payload.get("prompt", ""))[:2000]
    if not prompt:
        return {"error": "prompt is required"}
    reply = chat([{"role": "system", "content": "Answer in one sentence. You have no order data."},
                  {"role": "user", "content": prompt}], max_tokens=120)
    return {"result": reply.choices[0].message.content}


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", "8080")))   # POST /invocations and GET /ping
