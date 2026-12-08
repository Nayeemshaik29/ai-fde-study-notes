# 17. AWS Bedrock: models, Knowledge Bases, Guardrails, AgentCore

[Index](../README.md) · Previous: [16](16-microsoft-foundry.md) · Next: [18 Customer discovery](18-customer-discovery.md)

> Facts from AWS documentation checked on **2026-12-08** ([SOURCES.md](../SOURCES.md)). No AWS account was used. Bedrock calls were checked **offline** with botocore's `Stubber` (request and response **shapes** only). The AgentCore app **ran locally**. Anything against real AWS is **UNTESTED** and costs money.

## 1. Why it matters for an FDE

Many customers run on AWS. This chapter covers the AI layer.

**Customer example (made up):** a fintech on AWS will not send data to a new vendor. Bedrock lets them use several model families through AWS, with their IAM, VPC and logging.

## 2. Concepts: simple words, then the term

| Simple words | Technical term |
|---|---|
| AWS service to call foundation models by API | **Amazon Bedrock** |
| A large pre-trained model | **Foundation model** |
| One API shape for many chat models | **Converse API** |
| Managed RAG | **Knowledge Bases** |
| Managed safety checks | **Guardrails** |
| Services to run and operate agents at scale | **Amazon Bedrock AgentCore** |
| Run a model through a profile that can route across regions | **Inference profile** |

**Important change:** the older "Amazon Bedrock Agents" is now **Amazon Bedrock Agents Classic**. It is **closed to new customers** (from 30 July 2026) and in maintenance mode. New agent work goes to **AgentCore** ([notice](https://docs.aws.amazon.com/bedrock/latest/userguide/agents-classic-maintenance-mode.html)). Many tutorials still teach the old one.

## 3. Diagrams

**Architecture**

```mermaid
flowchart TB
    U[App / users] --> IDP[Identity provider<br/>Cognito, Entra ID, Okta]
    U --> RT[AgentCore Runtime<br/>your agent code, isolated sessions]
    RT --> BR[Bedrock models<br/>Converse API]
    RT --> MEM[AgentCore Memory]
    RT --> GW[AgentCore Gateway<br/>APIs, Lambda, MCP as tools]
    GW --> POL[AgentCore Policy]
    GW --> L[Lambda / business APIs]
    RT --> KB[Knowledge Base] --> S3[(S3, SharePoint, Confluence...)]
    RT --> GR[Guardrails]
    RT -. OpenTelemetry .-> CW[(CloudWatch)]
    IAM[IAM + AgentCore Identity] -.-> RT
    IAM -.-> GW
```

**Flow: Converse with a tool**

```mermaid
sequenceDiagram
    participant A as Your code
    participant B as Bedrock Converse
    participant T as Tool
    A->>B: messages + toolConfig
    B-->>A: stopReason = tool_use
    A->>T: run with validated input
    T-->>A: result
    A->>B: toolResult as a user message
    B-->>A: stopReason = end_turn + text
```

## 4. Key components

### Bedrock

| Component | What it does | When to use |
|---|---|---|
| Model catalog | Models from Amazon and other providers | Check [model cards](https://docs.aws.amazon.com/bedrock/latest/userguide/model-cards.html) per region |
| Converse / ConverseStream | Unified chat, tools, streaming | Default for chat |
| InvokeModel | Model-specific raw body | Embeddings, special features |
| Knowledge Bases | Managed ingestion and retrieval | RAG without building the pipeline |
| Guardrails | Content, topic, word, PII, grounding checks | Safety layer |
| Prompt management, evaluations, batch inference, provisioned throughput | Operate at scale | As needed |

### Knowledge Bases ([docs](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base.html))

| Type | Meaning |
|---|---|
| **Managed** knowledge base (AWS recommends it) | Bedrock manages ingestion, indexing, storage, retrieval. Connectors such as S3, SharePoint, Confluence, Google Drive, OneDrive, web crawler. Document-level permissions and Gateway integration are managed-only. |
| **Customer-managed** | You choose and run the vector store (for example OpenSearch Serverless, Aurora, Neptune) and the pipeline settings |

Other paths exist for structured data (natural language to SQL), Kendra GenAI index and graph (Neptune Analytics).

| API | Returns | Use when |
|---|---|---|
| `Retrieve` | Chunks with score, metadata, location | You want to control the prompt |
| `RetrieveAndGenerate` | Answer with citations and session ID | Quick managed answer |

### Guardrails policy types ([docs](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails.html))

| Policy | Does |
|---|---|
| Content filters | Hate, insults, sexual, violence, misconduct, prompt attack; adjustable strength |
| Denied topics | Block subjects you describe |
| Word filters | Custom words and profanity |
| Sensitive information filters | Block or mask PII; custom regex |
| Contextual grounding checks | Unsupported or irrelevant answers (mainly RAG) |
| Automated Reasoning checks | Validate answers against logical rules |

`ApplyGuardrail` checks text **without** calling a model, so you can use it with any model.

### AgentCore services ([overview](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html))

| Service | What it does | When |
|---|---|---|
| **Runtime** | Serverless hosting for agent code, session isolation | Run your agent |
| **Harness** | Managed agent loop from configuration | No custom loop needed |
| **Memory** | Short- and long-term memory | Multi-turn, returning users |
| **Gateway** | Turns APIs, Lambda and MCP servers into MCP tools | Connect business systems |
| **Identity** | Agent identity and authentication; works with Cognito, Okta, Entra ID, Auth0 | Acting securely |
| **Policy** | Checks tool calls through Gateway (Cedar and Dogwood policy languages) | Deterministic limits |
| **Observability** | OpenTelemetry traces in CloudWatch | Always |
| **Evaluations** | Automated agent assessment | Quality |
| **Optimization** | Recommendations and A/B tests | Tuning |
| **Code Interpreter** | Sandboxed code execution | Data analysis |
| **Browser** | Managed cloud browser | Web tasks |
| **Registry** | Catalog of agents, tools, skills | Many teams |
| **Payments** | Agent payments | Special cases |

You can use services separately, with various frameworks and models.

## 5. How to use it

### 5.1 Set up access (**UNTESTED**)

1. Sign in with a non-root identity (IAM Identity Center). Set an AWS Budget alert.
2. Check that your chosen model is available in your region and your account has access.
3. Give the identity only the needed `bedrock:InvokeModel` (Converse uses this permission) on specific model ARNs.

```bash
aws sts get-caller-identity
```

```bash
aws bedrock list-foundation-models --region ap-south-1 --query "modelSummaries[].modelId"
```

### 5.2 Converse with tool use

File: [`code/ch17/converse_tools.py`](../code/ch17/converse_tools.py)

```python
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
```

**Real output** (`code/ch17/converse_tools.out`):

```text
  tool get_order_status({'order_id': 'A100'}) -> shipped
Order A100 has shipped.
```

Not every model supports tool use, and some support it only without streaming. Check the model card.

### 5.3 Retrieval and guardrails

File: [`code/ch17/kb_and_guardrails.py`](../code/ch17/kb_and_guardrails.py)

```python
"""Bedrock Knowledge Base retrieval and ApplyGuardrail. OFFLINE with botocore Stubber (shapes only).
Run: python code/ch17/kb_and_guardrails.py
For real use: create the clients with your credentials and pass real IDs (UNTESTED)."""
import boto3
from botocore.stub import Stubber

FAKE = {"region_name": "ap-south-1", "aws_access_key_id": "offline", "aws_secret_access_key": "offline"}


def retrieve(client, kb_id: str, question: str) -> list[tuple[float, str]]:
    response = client.retrieve(knowledgeBaseId=kb_id, retrievalQuery={"text": question})
    return [(r.get("score", 0.0), r["content"]["text"]) for r in response["retrievalResults"]]


def check(client, guardrail_id: str, text: str, source: str) -> tuple[bool, str]:
    """source is INPUT (user text) or OUTPUT (model text). Returns (blocked_or_changed, text_to_use)."""
    response = client.apply_guardrail(guardrailIdentifier=guardrail_id, guardrailVersion="1",
                                      source=source, content=[{"text": {"text": text}}])
    if response["action"] == "GUARDRAIL_INTERVENED":
        return True, response["outputs"][0]["text"] if response["outputs"] else ""
    return False, text


if __name__ == "__main__":
    agent_runtime = boto3.client("bedrock-agent-runtime", **FAKE)
    runtime = boto3.client("bedrock-runtime", **FAKE)
    with Stubber(agent_runtime) as stub:
        stub.add_response("retrieve",
                          {"retrievalResults": [{"content": {"text": "Annual leave is 18 days."}, "score": 0.81}]},
                          {"knowledgeBaseId": "KB12345678", "retrievalQuery": {"text": "leave days"}})
        print("retrieved:", retrieve(agent_runtime, "KB12345678", "leave days"))
    usage = {k: 0 for k in ("topicPolicyUnits", "contentPolicyUnits", "wordPolicyUnits",
                            "sensitiveInformationPolicyUnits", "sensitiveInformationPolicyFreeUnits",
                            "contextualGroundingPolicyUnits")}
    with Stubber(runtime) as stub:
        stub.add_response("apply_guardrail",
                          {"usage": usage, "action": "GUARDRAIL_INTERVENED",
                           "outputs": [{"text": "Sorry, I cannot share personal data."}], "assessments": []})
        print("guardrail:", check(runtime, "gr123", "What is Asha's phone number?", "INPUT"))
```

**Real output** (`code/ch17/kb_and_guardrails.out`):

```text
retrieved: [(0.81, 'Annual leave is 18 days.')]
guardrail: (True, 'Sorry, I cannot share personal data.')
```

For **managed** knowledge bases the docs show a `managedSearchConfiguration` inside `retrievalConfiguration`, with managed reranking on by default; managed KBs use hybrid search. Customer-managed ones use `vectorSearchConfiguration`. Check the [Retrieve guide](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-test-retrieve.html) for your type.

Guardrail with Converse: pass `guardrailConfig={"guardrailIdentifier": ..., "guardrailVersion": ...}` to `converse` (**UNTESTED**).

### 5.4 AgentCore Runtime: run locally (**tested**)

File: [`code/ch17/agentcore_app.py`](../code/ch17/agentcore_app.py)

```python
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
```

**Real output** (`code/ch17/agentcore.out`):

```text
$ curl -s http://127.0.0.1:8914/ping
{"status":"Healthy","time_of_last_update":1796745966}
$ curl -s -X POST http://127.0.0.1:8914/invocations -d '{"prompt":"Where is order A100?"}'
{"result": "I don't have any information about an order A100, as I don't have any order data."}
$ empty payload
{"error": "prompt is required"}
```

The contract is simple: `POST /invocations` and `GET /ping`. That is why your agent can use any framework. (`bedrock-agentcore` 1.30.0 used here.)

### 5.5 Deploy with the AgentCore CLI (**UNTESTED**, costs money)

From the [CLI quickstart](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-get-started-cli.html). Needs Node.js 20.12+, Python 3.10+, uv.

```bash
npm install -g @aws/agentcore
```

```bash
agentcore create --name MyProject --template agent-python-strands
```

```bash
cd MyProject && agentcore dev --mode browser
```

```bash
agentcore deploy
```

```bash
agentcore invoke --runtime agent --payload '{"prompt":"Hello, what can you do?"}'
```

```bash
agentcore logs runtime
```

Remove (**destructive**): `agentcore remove all --yes`, then `agentcore deploy --yes`.

Passing only `--name` creates a managed harness; use `--template` for a code project.

### 5.6 Foundry vs Bedrock

| Need | Microsoft Foundry | AWS |
|---|---|---|
| Call models | Responses API, deployments | Converse API, model IDs / inference profiles |
| Managed agent | Prompt agent | AgentCore Harness |
| Your agent code hosted | Hosted agent | AgentCore Runtime |
| Managed RAG | Foundry IQ (AI Search) | Knowledge Bases |
| Safety | Guardrails / Content Safety | Bedrock Guardrails |
| Tools gateway | Tool connections; API Management for MCP | AgentCore Gateway |
| Identity | Entra ID, RBAC | IAM, AgentCore Identity |
| Telemetry | Application Insights | CloudWatch |
| Open-source SDK | Agent Framework | Strands Agents |

**How to choose in an interview:** "Mostly where the customer's data, identity and operations team already are. Then model availability in their region, then features, proven on their eval set."

## 6. Java/Spring comparison

| Java | AWS |
|---|---|
| AWS SDK for Java v2 `BedrockRuntimeClient.converse` | Same Converse shapes |
| Spring AI Bedrock Converse support | `ChatModel` over Bedrock |
| Lambda in Java | A tool behind AgentCore Gateway |
| Your Spring REST services | Register as Gateway targets (OpenAPI) instead of rewriting |
| Spring Security | IAM + your app's authorization |

## 7. Common mistakes, debugging, trade-offs

| Error | Likely cause |
|---|---|
| `AccessDeniedException` | IAM permission, model access not enabled, or an SCP; for old Agents APIs, account not allow-listed |
| `ValidationException` about model ID | Model needs an **inference profile** ID, or is not in this region |
| `ThrottlingException` | Quota: back off, request increase |
| `ResourceNotFoundException` | Wrong region (very common) |
| Empty retrieval | Data source not synced, filter too strict |
| Guardrail blocks good text | Tune filter strength; test with real samples; version guardrails |

| Mistake | Fix |
|---|---|
| Using root or long-lived keys | Roles and temporary credentials |
| Cross-region inference without checking data rules | Check where requests can be processed |
| Following Agents Classic tutorials | AgentCore |
| Publishing a guardrail change without testing | Draft → test → version |

**Trade-offs:** managed Knowledge Bases save weeks but give less control over parsing, chunking and ranking. AgentCore removes hosting work but ties operations to AWS. Check pricing per service: several meters add up.

## 8. Interview questions

### Basic
**Q. What is Bedrock?** AWS's managed service to use foundation models through APIs, with RAG, safety and agent services around it.

**Q. Converse vs InvokeModel?** Converse is a consistent chat interface across models; InvokeModel takes each model's own format.

**Q. What do Guardrails do?** Filter content, topics, words and sensitive data, and check grounding.

### Medium
**Q. Retrieve vs RetrieveAndGenerate?** Chunks only vs a generated, cited answer.

**Q. What is AgentCore Gateway?** It exposes existing APIs and functions as agent tools through MCP, with authentication.

**Q. Where would you put a hard rule such as "no refunds above ₹10,000"?** In code or a deterministic policy layer (the business service, and Gateway policy), not in the prompt.

### Scenario
**Q. A customer has Bedrock Agents Classic.** It keeps working for them, with no new features. I would plan migration: inventory agents, action groups and knowledge bases, rebuild on AgentCore harness or code, compare on the same evals, move traffic gradually.

**Q. Latency is high from India.** Check model region and inference profile, stream responses, shrink context, pick a faster model for simple tasks, and measure with traces.

**Q. Security asks whether prompts are used to train models.** Answer from AWS's current data-protection documentation and the contract, not from memory, and send them the link. Also cover logging: model invocation logging is something the customer turns on, and it stores content, so treat it as sensitive.

## 9. Hands-on task

1. Free: add a second tool to `converse_tools.py` and a stubbed two-tool conversation.
2. Free: put the chapter 13 agent loop inside `agentcore_app.py`; call it with curl.
3. Free: write the IAM policy for "invoke one model only".
4. Paid, optional: with a budget alert, make one live Converse call (`--live`), then check the cost explorer next day.

## Revision sheet

- Converse: `messages`, `system`, `toolConfig`, `inferenceConfig`, `guardrailConfig`; `stopReason`.
- Knowledge Bases: managed vs customer-managed; `Retrieve`, `RetrieveAndGenerate`.
- Guardrails: content, topics, words, PII, grounding, Automated Reasoning; `ApplyGuardrail`.
- AgentCore: Runtime, Harness, Memory, Gateway, Identity, Policy, Observability, Evaluations, tools.
- Agents **Classic**: closed to new customers.
- `/invocations` + `/ping`.

## Key terms

| Term | Meaning |
|---|---|
| ARN | AWS resource identifier |
| Inference profile | Route to a model, possibly across regions |
| Provisioned throughput | Reserved model capacity |
| SCP | Organization-wide permission limit |
| Cedar | Policy language for authorization |
| Strands | AWS's open-source agent SDK |
