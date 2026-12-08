# 16. Microsoft Foundry

[Index](../README.md) · Previous: [15](15-ai-security.md) · Next: [17 AWS Bedrock](17-aws-bedrock.md)

> Facts here come from Microsoft Learn pages checked on **2026-12-08** (links and their update dates in [SOURCES.md](../SOURCES.md)). Foundry changes fast: confirm before a customer meeting. Everything that needs Azure is **UNTESTED**. The Agent Framework examples that use a local model **were run**.

## 1. Why it matters for an FDE

Many enterprises already live in Microsoft: Entra ID, Microsoft 365, Azure. **Microsoft Foundry** is where they build and run AI there. If you know Microsoft security you can talk to their security team in their own words.

**Customer example (made up):** a manufacturer wants a maintenance assistant. Their rules: sign-in with company accounts, data in approved regions, content filtering, and logs in Azure Monitor. Foundry plus Azure services covers these in one platform their IT team already governs.

## 2. Concepts: simple words, then the term

| Simple words | Technical term |
|---|---|
| Microsoft's platform for models, agents, evaluation and operations | **Microsoft Foundry** (earlier Azure AI Foundry / Azure AI Studio) |
| The Azure resource that holds it | **Foundry resource** |
| A workspace for one solution inside it | **Foundry project** |
| A model you have made callable under a name | **Model deployment** |
| The managed service that hosts agents | **Foundry Agent Service** |
| Agent defined only by configuration | **Prompt agent** |
| Agent that is your code, run by the platform | **Hosted agent** |
| Microsoft's open-source SDK to write agents and workflows | **Microsoft Agent Framework** |
| A named set of safety controls | **Guardrail** |

Newer structure: one **Foundry resource with projects**. The older **hub-based** projects are now under "Foundry (classic)". The API vocabulary also changed: threads, runs and assistants became **conversations, items, responses and agent versions** (the Responses API). Old tutorials use the old words ([What is Foundry](https://learn.microsoft.com/en-us/azure/foundry/what-is-foundry)).

## 3. Diagrams

**Architecture**

```mermaid
flowchart TB
    U[Users / Teams / app] --> EP[Agent endpoint]
    subgraph FR[Foundry resource]
        subgraph PR[Project]
            EP --> AG[Agent Service<br/>prompt or hosted agents]
            AG --> MD[Model deployments]
            AG --> TL[Tools: search, functions, MCP]
            GR[Guardrails] -.-> AG
            EV[Evaluations] -.-> AG
        end
    end
    TL --> SRCH[(Foundry IQ / Azure AI Search)]
    TL --> API[Business APIs]
    AG -. OpenTelemetry .-> AI[(Application Insights / Azure Monitor)]
    AI --> SEN[Microsoft Sentinel]
    ID[Entra ID + RBAC] -.-> EP
    ID -.-> TL
```

**Flow: from idea to production**

```mermaid
flowchart LR
    A[Create project] --> B[Deploy a model]
    B --> C{Config enough?}
    C -->|yes| P[Prompt agent]
    C -->|no, need my code| H[Hosted agent with Agent Framework]
    P --> T[Test and trace]
    H --> T
    T --> E[Evaluate on golden set]
    E -->|fail| T
    E -->|pass| G[Add guardrails, RBAC, alerts]
    G --> D[Publish / deploy]
    D --> M[Monitor and re-evaluate]
```

## 4. Key components

| Component | What it does | When to use |
|---|---|---|
| Model catalog and deployments | Choose and deploy models | Always. Deployment type affects where data is processed and how you pay |
| Prompt agent | Instructions + model + tools as configuration | Standard assistant, little custom logic |
| Voice-based prompt agent | Prompt agent for speech | Voice scenarios |
| Hosted agent | Your code (Agent Framework, LangGraph, OpenAI Agents SDK, Claude Agent SDK or custom) as container or zip | Custom orchestration |
| Responses API | Call models and agents | Application code |
| Agent Framework agents | Model + instructions + tools + sessions | Code-first |
| Agent Framework workflows | Graph or functional steps joining agents and functions | Predictable multi-step processes |
| Foundry IQ (Azure AI Search) | Managed retrieval, hybrid and agentic | RAG over company content |
| Guardrails | Controls at input, tool call, tool response, output | Before any real user |
| Evaluators | Built-in and custom quality and safety scores | Release gate and monitoring |
| Tracing and monitoring | OpenTelemetry into Application Insights | Always |
| Entra ID and Foundry roles | Who can build and who can call | Always |

Note: the Agent Service overview lists **prompt, voice and hosted** agents. "Workflows" in code are an Agent Framework concept. Older material mentions other agent types.

### Roles

Built-in roles were renamed from "Azure AI …" to "Foundry …" ([RBAC](https://learn.microsoft.com/en-us/azure/foundry/concepts/rbac-foundry), updated 2026-12-07):

| Role | For |
|---|---|
| **Foundry User** | Developers; least privilege for building |
| **Foundry Agent Consumer** | Callers that only invoke agent endpoints |
| **Foundry Project Manager** | Manage projects, publish agents |
| **Foundry Account Owner** | Manage resources and models, not build in projects |
| **Foundry Owner** | Full management and building |

## 5. How to use it

### 5.1 Learn Agent Framework locally first (free, **tested**)

```bash
uv pip install agent-framework-core agent-framework-foundry
```

File: [`code/ch16/local_agent.py`](../code/ch16/local_agent.py)

```python
"""Microsoft Agent Framework running against a LOCAL model, so you can learn it with no Azure bill.
Run: python code/ch16/local_agent.py"""
import asyncio
import os
from typing import Annotated

from agent_framework import Agent, tool
from agent_framework.openai import OpenAIChatCompletionClient
from pydantic import Field

ORDERS = {"A100": "shipped, arriving 11 December", "B200": "processing"}


@tool(name="get_order_status", description="Look up the status of one order id such as A100.")
def get_order_status(order_id: Annotated[str, Field(description="Order id")]) -> str:
    print(f"  [tool] get_order_status({order_id})")
    return ORDERS.get(order_id, "order not found")


def build_agent() -> Agent:
    client = OpenAIChatCompletionClient(
        base_url=os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1"),
        api_key=os.environ.get("LLM_API_KEY", "ollama"),
        model=os.environ.get("CHAT_MODEL", "llama3.2:3b"),
    )
    return Agent(client=client, name="OrderAgent", tools=[get_order_status],
                 instructions="You help with orders. Use the tool for facts. Answer in one sentence.")


async def main() -> None:
    agent = build_agent()
    session = agent.create_session()                       # keeps history between turns
    for question in ("Where is order A100?", "And what about B200?"):
        print("Q:", question)
        print("A:", await agent.run(question, session=session))


if __name__ == "__main__":
    asyncio.run(main())
```

**Real output** (`code/ch16/local_agent.out`):

```text
Q: Where is order A100?
  [tool] get_order_status(A100)
A: Order A100 is currently being shipped and is expected to arrive on December 11.
Q: And what about B200?
  [tool] get_order_status(B200)
A: Order B200 is currently in processing and its status has not been updated yet.
```

A workflow: steps you control, no model needed to understand it:

File: [`code/ch16/workflow.py`](../code/ch16/workflow.py)

```python
"""Agent Framework workflow: fixed steps you control (here without any model).
Run: python code/ch16/workflow.py"""
import asyncio

from agent_framework import WorkflowBuilder, WorkflowContext, executor


@executor(id="redact")
async def redact(text: str, ctx: WorkflowContext[str]) -> None:
    await ctx.send_message(text.replace("9000000000", "[phone]"))


@executor(id="route")
async def route(text: str, ctx: WorkflowContext[None, str]) -> None:
    queue = "billing" if "invoice" in text.lower() else "general"
    await ctx.yield_output(f"{queue}: {text}")


async def main() -> None:
    workflow = WorkflowBuilder(start_executor=redact).add_edge(redact, route).build()
    result = await workflow.run("Invoice question, call me on 9000000000")
    print(result.get_outputs())


asyncio.run(main())
```

**Real output** (`code/ch16/workflow.out`):

```text
['billing: Invoice question, call me on [phone]']
```

Versions run here: `agent-framework-core` 1.27.0, `agent-framework-foundry` 2.0.0. Docs: [Agent Framework](https://learn.microsoft.com/en-us/agent-framework/overview/).

### 5.2 The same agent on Foundry (**UNTESTED**: needs a project, a model deployment, `az login`)

Only the client changes:

```python
from agent_framework import Agent
from agent_framework.foundry import FoundryChatClient
from azure.identity import AzureCliCredential   # in Azure, use ManagedIdentityCredential

client = FoundryChatClient(
    project_endpoint="https://YOUR-RESOURCE.services.ai.azure.com/api/projects/YOUR-PROJECT",
    model="YOUR-DEPLOYMENT-NAME",
    credential=AzureCliCredential(),
)
agent = Agent(client=client, name="OrderAgent", instructions="...", tools=[get_order_status])
```

The class and these parameter names exist in the installed package. The call itself was not run.

A prompt agent with the project SDK (**UNTESTED**; `azure-ai-projects` 2.x; imports checked against 2.11.0):

```python
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition
from azure.identity import AzureCliCredential

project = AIProjectClient(endpoint=PROJECT_ENDPOINT, credential=AzureCliCredential())
agent = project.agents.create_version(
    agent_name="policy-assistant",
    definition=PromptAgentDefinition(model="YOUR-DEPLOYMENT-NAME",
                                     instructions="Answer only from the company policy."),
)
openai = project.get_openai_client()
response = openai.responses.create(
    input="How much annual leave do we get?",
    extra_body={"agent_reference": {"name": agent.name, "type": "agent_reference"}},
)
print(response.output_text)
```

The shape of `extra_body` is from my background knowledge and was **not** confirmed on the pages I read: check the current Agent Service quickstart.

### 5.3 Deploy a hosted agent (**UNTESTED**, costs money)

Commands from the [hosted agent quickstart](https://learn.microsoft.com/en-us/azure/foundry/agents/quickstarts/quickstart-hosted-agent) (updated 2026-12-05). It needs a recent Azure Developer CLI (`azd`); the page gave two different minimum versions, so install the latest.

```bash
azd auth login
```

```bash
azd ai agent init --template "https://github.com/microsoft-foundry/foundry-samples/blob/main/samples/python/hosted-agents/agent-framework/responses/01-basic/azure.yaml" --deploy-mode code --src .
```

```bash
azd provision
```

```bash
azd ai agent run
```

```bash
curl -sS -H "Content-Type: application/json" -X POST http://localhost:8088/responses -d '{"input": "Hello", "stream": false}'
```

```bash
azd deploy
```

```bash
azd ai agent invoke "Where is order A100?"
```

```bash
azd ai agent monitor --follow
```

Clean up when done (**destructive**, removes what `azd` provisioned):

```bash
azd down
```

Hosted agents need an Application Insights connection and permission to read traces before the first remote call.

### 5.4 Evaluation

Built-in evaluator families ([list](https://learn.microsoft.com/en-us/azure/foundry/concepts/built-in-evaluators), updated 2026-11-24; several are preview):

| Family | Examples |
|---|---|
| General | Coherence, Fluency |
| RAG | Retrieval, Document Retrieval, Groundedness, Relevance, Response Completeness |
| Similarity | Similarity, F1, BLEU, ROUGE, METEOR |
| Agent | Task Adherence, Task Completion, Intent Resolution, Tool Call Accuracy, Tool Selection, Tool Input Accuracy |
| Risk and safety | Violence, Hate and Unfairness, Self-Harm, Sexual, Protected Materials, Indirect Attack, Sensitive Data Leakage |
| Custom | Your own code or rubric |

Suggested sets from the page: for RAG, Retrieval + Groundedness + Relevance + content safety.

Local SDK shape (**UNTESTED** run; imports checked with `azure-ai-evaluation` 1.18.12; judge model costs money):

```python
from azure.ai.evaluation import GroundednessEvaluator, RelevanceEvaluator, evaluate

model_config = {"azure_endpoint": "https://YOUR.openai.azure.com",
                "azure_deployment": "YOUR-JUDGE-DEPLOYMENT"}   # sign in with Entra ID where supported
result = evaluate(
    data="golden_with_answers.jsonl",                 # query, response, context per line
    evaluators={"groundedness": GroundednessEvaluator(model_config),
                "relevance": RelevanceEvaluator(model_config)},
)
print(result["metrics"])
```

With the CLI (preview): `azd ai eval init`, `azd ai eval create`, `azd ai eval run start`.

Remember [chapter 14](14-eval-observability-cost.md): check any judge against human labels.

### 5.5 Observability and monitoring

Tracing is built on OpenTelemetry and stored in Application Insights; dashboards and Azure Monitor alerts sit on top ([observability](https://learn.microsoft.com/en-us/azure/foundry/concepts/observability), updated 2026-11-24). Plan: connect App Insights at project creation, turn on tracing, decide whether message content is recorded (privacy), add alerts on errors, latency, token use and safety blocks, and run scheduled evaluations on sampled traffic.

### 5.6 Safety: guardrails

From [guardrails overview](https://learn.microsoft.com/en-us/azure/foundry/guardrails/guardrails-overview) (updated 2026-11-30):

- A guardrail is a named set of **controls**: a risk, **intervention points** (user input, tool call, tool response, output; the tool points are preview and for agents), and an **action** (annotate, or annotate and block).
- Severity-based filters for hate, sexual, self-harm and violence.
- Risks also include user prompt attacks, indirect attacks, protected material, PII (preview) and task adherence (preview).
- Model deployments have a default guardrail (`Microsoft.DefaultV2`). An agent without its own inherits the model's; a custom agent guardrail **replaces** it, so check you did not lose protections.
- Groundedness detection (preview) in Azure OpenAI is announced to retire on 30 April 2027: do not build on it.

Guardrails do not replace authorization or approval ([chapter 15](15-ai-security.md)).

### 5.7 Prompt Flow (legacy only)

**Prompt Flow is being retired on 20 April 2027.** It gets only security and critical fixes until then, and Microsoft points users to Agent Framework ([announcement](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/prompt-flow-is-being-retired/4513587), [migration guide](https://learn.microsoft.com/en-us/azure/machine-learning/prompt-flow/migrate-prompt-flow-to-agent-framework?view=azureml-api-2)).

| You may meet | Say |
|---|---|
| "Our flow is in Prompt Flow" | "It still runs, but plan the move now. I would inventory flows, rebuild as Agent Framework workflows, compare on the same eval data, cut over, then remove the old endpoints." |
| Prompt Flow concept: node, connection, flow | Maps roughly to executor, client/identity, workflow |

Never start new work in it.

## 6. Java/Spring comparison

| Need | Java path |
|---|---|
| Call Foundry models from Spring | Spring AI's Azure OpenAI / OpenAI-compatible support, or the Azure SDK for Java. Check current Spring AI docs for the recommended starter. |
| Identity | `azure-identity` `DefaultAzureCredential` |
| Hosted agent in Java | Hosted agents accept a container with your own code; Agent Framework itself targets Python and .NET (check docs for other languages) |
| Keep business logic in Spring | Expose it as REST or an MCP server; let the agent call it |

The last row is usually the best FDE advice for a Java customer: **do not rewrite; expose**.

## 7. Common mistakes, debugging, trade-offs

| Symptom | Check |
|---|---|
| 401 / 403 | `az login` account and tenant; Foundry role at the right scope; role propagation delay |
| 404 model | Use the **deployment name**, and the **project** endpoint |
| 429 | Deployment quota (tokens per minute); back off; request quota |
| Old SDK errors with "thread"/"assistant" | You are following classic docs |
| Region or model missing | Check availability before promising |
| Content filtered unexpectedly | Read guardrail annotations; tune with evidence |
| No traces | App Insights connection and read permission |

| Trade-off | Prompt agent | Hosted agent |
|---|---|---|
| Effort | Low | Higher |
| Control of logic | Limited | Full |
| Testing | Mostly end to end | Unit tests too |
| Portability | Lower | Better (your code) |

## 8. Interview questions

### Basic
**Q. What is Microsoft Foundry?** Azure's platform to deploy models, build and host agents, ground them in data, apply guardrails, evaluate and monitor.

**Q. Prompt agent vs hosted agent?** Configuration only vs my own code run by the platform.

**Q. What replaces Prompt Flow?** Microsoft Agent Framework. Prompt Flow retires on 20 April 2027.

### Medium
**Q. How do you secure an agent in Foundry?** Entra ID with least-privilege roles (callers get Agent Consumer), managed identity for tools, private networking where required, guardrails at the intervention points, approval for risky actions, tracing and alerts.

**Q. Agent vs workflow in Agent Framework?** An agent lets the model decide steps. A workflow is a graph I define; agents can be nodes.

**Q. How do you evaluate before release?** Golden set, built-in evaluators for retrieval, groundedness, relevance and safety, plus code checks, with a gate; then sampled evaluation in production.

### Scenario
**Q. A customer wants the assistant inside Microsoft Teams with their permissions respected.** Agent in Foundry published through the supported channel, sign-in with Entra, retrieval that trims by the user's permissions, approval for actions, and a pilot group first. Verify current publishing options in the docs before committing.

**Q. Their policy: data stays in India.** Check which models and **deployment types** process data in the required geography (global types may not), plus storage, search, logs and evaluation regions. Put it in writing and enforce with Azure Policy.

**Q. They run Java and fear a Python rewrite.** Keep the Java system. Expose operations as APIs or MCP tools; a thin agent layer calls them. Identity and audit stay in their services.

## 9. Hands-on task

1. Free: add a second tool and an approval step to `local_agent.py`. Rebuild the chapter 13 refund flow as a workflow.
2. Free: read the hosted-agent quickstart and write, in your own words, what each `azd` command does.
3. Paid, optional: with a budget alert set, create a project, deploy one small model, run the `FoundryChatClient` version, view the trace, then `azd down` or delete the resource group.

## Revision sheet

- Foundry resource → projects → deployments, agents.
- Agent types: prompt, voice, hosted.
- Agent Framework: `Agent`, `@tool`, session, `WorkflowBuilder`.
- Deploy: `azd ai agent init → provision → run → deploy → invoke → monitor`.
- Evaluators: RAG, agent, safety, general, custom.
- Tracing: OpenTelemetry → Application Insights.
- Guardrails: input, tool call, tool response, output.
- Roles: Foundry User, Agent Consumer, Project Manager, Account Owner, Owner.
- Prompt Flow: legacy, retires 20 April 2027.

## Key terms

| Term | Meaning |
|---|---|
| Responses API | API for model and agent interactions |
| Agent version | An immutable-style saved definition of an agent |
| Intervention point | Where a guardrail checks |
| azd | Azure Developer CLI |
| Foundry IQ | Knowledge and retrieval layer (Azure AI Search) |
| Foundry (classic) | The older experience and docs |
