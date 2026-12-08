# 13. AI agents and MCP

[Index](../README.md) · Previous: [12](12-rag.md) · Next: [14 Evaluation](14-eval-observability-cost.md)

## 1. Why it matters for an FDE

Customers want AI that **does** things: look up an order, open a ticket, update a record. That is where value and risk both rise.

**Customer example (made up):** a retailer wants an agent to handle returns. It must check the order, apply the return policy, and issue a refund. The refund moves money, so a person approves it above a limit. Your design decides what the agent may do alone.

## 2. Concepts: simple words, then the term

| Simple words | Technical term |
|---|---|
| A model that picks actions in a loop until the task is done | **AI agent** |
| Fixed steps written by you, with models inside some steps | **Workflow** |
| A function the agent may ask to run | **Tool** |
| What the agent remembers during a task / across tasks | **Short-term / long-term memory** |
| Deciding the steps | **Planning** |
| Several agents with different jobs | **Multi-agent system** |
| A person approves before an effect | **Human in the loop** |
| A standard plug between AI apps and tools or data | **Model Context Protocol (MCP)** |
| A standard for agents to talk to other agents | **Agent2Agent (A2A)** protocol |

**Agent = model + instructions + tools + loop + state + limits.**

### Workflow or agent?

| Use a workflow when | Use an agent when |
|---|---|
| Steps are known | Steps depend on what is found |
| Predictability and audit matter | Flexibility matters more |
| Cost must be stable | Variable cost is acceptable |

Start with the simplest thing: one prompt → chain → router → workflow → single agent → multiple agents. Move up only when evals show the need. Anthropic's [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) describes these patterns.

| Pattern | Idea |
|---|---|
| Prompt chaining | Output of step 1 feeds step 2, with checks between |
| Routing | Classify, then send to a specialised path |
| Parallelisation | Run parts at once, or vote |
| Orchestrator–workers | One model splits the task and delegates |
| Evaluator–optimiser | One writes, another critiques, repeat |
| ReAct | Reason, act with a tool, observe, repeat |

## 3. Diagrams

**Architecture of a production agent**

```mermaid
flowchart LR
    U[User] --> API[Agent API<br/>auth, rate limit]
    API --> ORC[Agent loop<br/>step and cost limits]
    ORC <--> LLM[Model]
    ORC --> POL{Policy check<br/>allowed? needs approval?}
    POL -->|read| RT[Read tools]
    POL -->|write| HIL[Approval queue] --> WT[Write tools]
    RT & WT --> SYS[(Business systems)]
    ORC --> ST[(State store<br/>resume after pause or crash)]
    ORC --> TR[(Traces and audit)]
```

**Flow of the agent loop**

```mermaid
stateDiagram-v2
    [*] --> Thinking
    Thinking --> Answer: no tool requested
    Thinking --> Checking: tool requested
    Checking --> Executing: safe
    Checking --> WaitingApproval: risky
    Checking --> Thinking: invalid, return error
    WaitingApproval --> Executing: approved
    WaitingApproval --> Answer: rejected
    Executing --> Thinking: result
    Thinking --> HandOff: step or cost limit
    Answer --> [*]
    HandOff --> [*]
```

**Architecture of MCP**

```mermaid
flowchart LR
    subgraph Host[Host application<br/>IDE, chat app, your agent]
        C1[MCP client]
        C2[MCP client]
    end
    C1 <-->|stdio| S1[Local MCP server<br/>files, git]
    C2 <-->|Streamable HTTP + OAuth| S2[Remote MCP server<br/>CRM, tickets]
    S1 --> D1[(Local data)]
    S2 --> D2[(Business system)]
```

## 4. Key components

### Agent parts

| Component | What it does | When to use |
|---|---|---|
| Instructions | Goal, rules, when to stop | Always |
| Tools | Read and act | Narrow, well described |
| Loop limit and budget | Stops runaway cost | Always |
| State / checkpoint | Saves progress | Long tasks, approvals |
| Memory store | Facts across sessions | Only with consent, retention and delete |
| Policy layer | Decides allow / approve / deny **in code** | Always for actions |
| Trace | Every step, tool, argument, result, tokens | Always |

### MCP parts (specification [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28), the current revision on 2026-12-08)

| Component | What it does |
|---|---|
| Host | The AI application the user uses |
| Client | Lives in the host; talks to one server |
| Server | Offers capabilities |
| **Tools** | Actions the model can call |
| **Resources** | Data the application can read |
| **Prompts** | Reusable prompt templates the user picks |
| Transport: **stdio** | Server runs as a local subprocess |
| Transport: **Streamable HTTP** | Remote server; each message is an HTTP POST to one endpoint |

What changed in 2026-07-28 ([changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)). Many tutorials are older, so know this:

| Change | Meaning |
|---|---|
| Stateless core | The `initialize` handshake and `Mcp-Session-Id` sessions are removed; each request carries version and capabilities. Easier to load-balance. |
| `server/discover` | Servers must offer capability discovery |
| Multi round-trip requests | A server asks for more input by returning `input_required`, instead of calling the client |
| Deprecated | Roots, Sampling, Logging, the old HTTP+SSE transport, and OAuth Dynamic Client Registration (replaced by Client ID Metadata Documents) |
| Tasks | Long-running tasks moved to an official extension |

**Why MCP exists:** without it, N applications × M systems means many custom integrations. With it, a system exposes one server that many AI apps can use.

**MCP is not security.** It standardises the connection. Authorization, validation and approval are still your job.

## 5. How to use it

### 5.1 An agent from scratch

Write one by hand once. Then frameworks make sense.

File: [`code/ch13/agent.py`](../code/ch13/agent.py)

```python
"""An agent from scratch: loop, tools, limits, approval for risky actions, memory, trace.
Run: python code/ch13/agent.py"""
import json
import pathlib
import sys
from dataclasses import dataclass, field

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from common.llm import chat

ORDERS = {"A100": {"status": "delivered", "total": 1200, "refunded": False},
          "B200": {"status": "processing", "total": 9000, "refunded": False}}


@dataclass
class Run:                                     # state of one task = short-term memory + audit trail
    messages: list = field(default_factory=list)
    trace: list = field(default_factory=list)
    pending: dict | None = None                # an action waiting for a human


def get_order(order_id: str) -> dict:
    return ORDERS.get(order_id, {"error": "not found"})


def refund_order(order_id: str, reason: str) -> dict:
    order = ORDERS.get(order_id)
    if not order or order["status"] != "delivered" or order["refunded"]:
        return {"error": "refund not allowed for this order"}     # business rules live in code
    order["refunded"] = True
    return {"refunded": order["total"]}


def spec(name, description, **params):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": {p: {"type": "string", "description": d} for p, d in params.items()},
        "required": list(params)}}}


TOOLS = {"get_order": get_order, "refund_order": refund_order}
NEEDS_APPROVAL = {"refund_order"}
SPECS = [spec("get_order", "Read an order. Call this before any refund.", order_id="e.g. A100"),
         spec("refund_order", "Refund a delivered order. A human approves it.",
              order_id="e.g. A100", reason="short reason from the customer")]
SYSTEM = ("You are a support agent. First check the order with get_order. Request a refund only if the "
          "customer asks for one. Report tool results honestly. Never claim an action that did not happen.")


def step_loop(run: Run, max_steps: int = 5) -> str:
    for _ in range(max_steps):
        msg = chat(run.messages, tools=SPECS).choices[0].message
        run.messages.append(msg.model_dump(exclude_none=True))
        if not msg.tool_calls:
            return msg.content
        for call in msg.tool_calls:
            name = call.function.name
            try:
                args = json.loads(call.function.arguments or "{}")
                if name not in TOOLS:
                    result = {"error": "unknown tool"}
                elif name in NEEDS_APPROVAL:
                    if run.pending:
                        result = {"error": "another action is already waiting"}
                    else:
                        run.pending = {"name": name, "args": args}
                        result = {"status": "waiting_for_human_approval"}
                else:
                    result = TOOLS[name](**args)
            except (json.JSONDecodeError, TypeError) as exc:
                result = {"error": f"bad arguments: {exc}"}
            run.trace.append((name, call.function.arguments, result))
            run.messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})
        if run.pending:
            return "PAUSED"
    return "Step limit reached. Handing over to a human."


def start(task: str) -> tuple[Run, str]:
    run = Run(messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": task}])
    return run, step_loop(run)


def decide(run: Run, approved: bool) -> str:
    """Called by a human through your UI. The model cannot call this."""
    action, run.pending = run.pending, None
    result = TOOLS[action["name"]](**action["args"]) if approved else {"error": "rejected by human"}
    run.trace.append(("human_decision", approved, result))
    return f"{action['name']} {action['args']} -> {result}"      # report from code, not from the model


if __name__ == "__main__":
    for task in ("What is the status of order B200?",
                 "Order A100 arrived broken. Please refund it."):
        print(f"\nTASK: {task}")
        run, outcome = start(task)
        for item in run.trace:
            print("  trace:", item)
        if run.pending:
            print("  waiting for approval:", run.pending)
            print("  approved ->", decide(run, approved=True))
        else:
            print("  answer:", outcome.strip())
    print("\nA100 after:", ORDERS["A100"])
```

**Real output** (`code/ch13/agent.out`):

```text

TASK: What is the status of order B200?
  trace: ('get_order', '{"order_id":"B200"}', {'status': 'processing', 'total': 9000, 'refunded': False})
  answer: The current status of order B200 is "processing". The total amount of the order is $9,000.00. As of now, there is no refund status available, as the order has not been completed.

TASK: Order A100 arrived broken. Please refund it.
  trace: ('refund_order', '{"order_id":"A100","reason":"Order arrived broken"}', {'status': 'waiting_for_human_approval'})
  waiting for approval: {'name': 'refund_order', 'args': {'order_id': 'A100', 'reason': 'Order arrived broken'}}
  approved -> refund_order {'order_id': 'A100', 'reason': 'Order arrived broken'} -> {'refunded': 1200}

A100 after: {'status': 'delivered', 'total': 1200, 'refunded': True}
```

**Look closely. The model made two mistakes**, and the design survived them:

1. It was told to call `get_order` before refunding. For A100 it **skipped that** and asked for the refund directly. The refund still obeyed the rules, because `refund_order` checks status and previous refunds **in code**.
2. In the first answer it wrote the total with a **dollar sign**. The data has no currency. A small, confident invention. Return units explicitly from tools (`"total_inr": 9000`) and evaluate answers.

Lesson to repeat in interviews: **the prompt suggests; the code enforces.**

### 5.2 MCP server and client

Install: `uv pip install "mcp[cli]"` (SDK 2.x; the older `FastMCP` import in many tutorials is from version 1).

File: [`code/ch13/mcp_server.py`](../code/ch13/mcp_server.py)

```python
"""A Model Context Protocol server exposing one tool and one resource.
Run over stdio (the client starts it):  python code/ch13/mcp_client.py"""
from mcp.server import MCPServer

mcp = MCPServer("support-desk")
TICKETS = {"T-1": {"status": "open", "title": "VPN keeps dropping"},
           "T-2": {"status": "closed", "title": "Invoice request"}}


@mcp.tool()
def get_ticket(ticket_id: str) -> dict[str, str]:
    """Return status and title of one support ticket, for example T-1."""
    return TICKETS.get(ticket_id, {"error": "not found"})


@mcp.resource("help://escalation")
def escalation_policy() -> str:
    """When to escalate a ticket."""
    return "Escalate to level 2 if a ticket is open for more than 24 hours."


if __name__ == "__main__":
    mcp.run()                       # stdio transport by default
```

File: [`code/ch13/mcp_client.py`](../code/ch13/mcp_client.py)

```python
"""Connect to the server, discover tools, call one, read a resource.
Run: python code/ch13/mcp_client.py"""
import asyncio
import pathlib
import sys

from mcp import Client
from mcp.client.stdio import StdioServerParameters, stdio_client

SERVER = pathlib.Path(__file__).with_name("mcp_server.py")


async def main() -> None:
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)])
    async with Client(stdio_client(params)) as client:
        print("protocol version:", client.protocol_version)
        tools = await client.list_tools()
        for tool in tools.tools:
            print("tool:", tool.name, "-", tool.description)
            print("  input schema:", tool.input_schema["properties"])
        result = await client.call_tool("get_ticket", {"ticket_id": "T-1"})
        print("call result:", result.structured_content)
        resource = await client.read_resource("help://escalation")
        print("resource:", resource.contents[0].text)


asyncio.run(main())
```

```bash
python code/ch13/mcp_client.py
```

**Real output** (`code/ch13/mcp_client.out`):

```text
protocol version: 2026-07-28
tool: get_ticket - Return status and title of one support ticket, for example T-1.
  input schema: {'ticket_id': {'title': 'Ticket Id', 'type': 'string'}}
call result: {'status': 'open', 'title': 'VPN keeps dropping'}
resource: Escalate to level 2 if a ticket is open for more than 24 hours.
```

A detail I hit while testing: with the return type `-> dict`, the structured result came back empty; `-> dict[str, str]` fixed it. Type your tool returns precisely.

Test a server visually with the inspector (**UNTESTED** here; it downloads a Node tool):

```bash
mcp dev code/ch13/mcp_server.py
```

Serve over HTTP (**UNTESTED** here): `mcp run code/ch13/mcp_server.py --transport streamable-http`. Add authentication before exposing it to anyone.

SDK docs: [python-sdk](https://github.com/modelcontextprotocol/python-sdk).

### 5.3 Frameworks

| Framework | Note |
|---|---|
| Microsoft Agent Framework | Agents and workflows for Python and .NET ([chapter 16](16-microsoft-foundry.md)) |
| Strands Agents | AWS open-source SDK, used in AgentCore templates ([chapter 17](17-aws-bedrock.md)) |
| LangGraph | Graphs with state and checkpoints |
| OpenAI Agents SDK, Claude Agent SDK, Google ADK | Provider SDKs |
| Spring AI | Tool calling and MCP support on the JVM |

Pick what the customer's team can maintain. Know the loop underneath, so you can debug any of them.

### 5.4 Tool design

| Do | Avoid |
|---|---|
| `get_order(order_id)` | `run_sql(query)` |
| Clear names, descriptions, types | `do_stuff(data)` |
| Small results with only needed fields | Dumping whole records with PII |
| Helpful error messages | Stack traces |
| Idempotency keys for writes | Retries that repeat effects |
| Separate read and write tools | One tool that does both |

### 5.5 Multi-agent

Use when parts need **different tools, permissions or instructions**, or can run in parallel. Common shapes: supervisor with specialists; handoff from one agent to another; pipeline. Costs: more tokens, more latency, harder debugging, and errors passed along. A single agent with good tools is often enough.

## 6. Java/Spring comparison

| Spring world | Agent world |
|---|---|
| `@Tool` in Spring AI | Tool function + schema |
| Saga with compensation | Multi-step agent actions need the same: what if step 3 fails? |
| State machine | Workflow graph |
| Outbox + idempotent consumer | Safe tool execution after retries |
| OpenFeign clients | Tools calling services |
| Spring AI MCP server starter | MCP server in Java; a good way to expose an existing Spring service |

**Portfolio idea:** wrap the read endpoints of a project you built as an MCP server.

## 7. Common mistakes, debugging, trade-offs

| Mistake | Fix |
|---|---|
| Agent where a workflow would do | Simplest design |
| No step or cost limit | Limits |
| Permissions given to the agent, not the user | Act with the user's rights |
| Trusting tool output | Treat as untrusted data (injection) |
| Letting the model report success | Report effects from code |
| In-memory state for approvals | Persist; processes restart |
| 40 overlapping tools | Fewer, or load tools by task |
| Installing random MCP servers | Review code, pin versions, least privilege ([chapter 15](15-ai-security.md)) |

**Debugging:** read the trace. Did it pick the wrong tool (description problem), wrong arguments (schema or context), get a bad result (tool bug), or ignore a good result (model or prompt)? Add each failure to the eval set.

**Trade-offs:** more autonomy saves human time and raises the cost of a mistake. More tools add capability and confusion. Long memory personalises and creates privacy duties.

## 8. Interview questions

### Basic
**Q. What is an agent?** A model that chooses and uses tools in a loop to reach a goal, within limits.

**Q. What is MCP?** An open protocol for connecting AI applications to tools and data through servers that expose tools, resources and prompts.

**Q. Tool vs resource in MCP?** A tool is an action the model can invoke. A resource is data the application reads into context.

### Medium
**Q. How do you stop infinite loops?** Maximum steps, token and time budgets, detection of repeated identical calls, and handover to a human.

**Q. How do you make agent actions safe?** Least-privilege tools, validate arguments, enforce business rules in code, approval for risky actions, idempotency, audit.

**Q. When multi-agent?** When separation of permissions or context, or parallel work, gives a measured gain.

**Q. What does a stateless MCP core change?** Any server instance can handle any request, so scaling and load balancing are simpler; state that matters must be passed or stored explicitly.

### Scenario
**Q. The agent refunded the same order twice.** Check retries and parallel calls. Make the operation idempotent in the system of record with a unique key and a status check inside one transaction. Then add a test.

**Q. A customer wants the agent to "just have admin access so it works".** Explain the blast radius with one concrete attack: a malicious email the agent reads could steer it. Offer scoped tools per task, user-delegated access, approval for writes, and an audit trail.

**Q. The agent works in the demo and fails 1 time in 5 in testing.** Measure task success on a fixed set, read failed traces, group causes, fix the largest group first. Consider replacing the free-form part with a workflow.

**Q. The customer's ERP has no API.** Options: ask for an API or database view; a small service that wraps their approved export; as a last resort, UI automation with strict limits. Never give the model the database password.

## 9. Hands-on task

1. Add a `create_ticket` tool to `agent.py` with an idempotency key.
2. Add a rule: refunds under ₹500 run automatically; above need approval. Test both.
3. Save `Run` to a JSON file at pause, load it in a new process, then approve.
4. Write an MCP server for one read endpoint of your own project and call it from the client.

## Revision sheet

- Agent = model + instructions + tools + loop + state + limits.
- Workflow before agent; single before multi.
- Patterns: chain, route, parallel, orchestrator–workers, evaluator–optimiser, ReAct.
- Prompt suggests, code enforces.
- MCP: host, client, server; tools, resources, prompts; stdio, Streamable HTTP; 2026-07-28 is stateless.
- Approval, idempotency, least privilege, trace.

## Key terms

| Term | Meaning |
|---|---|
| Orchestration | Control of steps and agents |
| Checkpoint | Saved state to resume from |
| Handoff | Passing the task to another agent or person |
| Guardrail | A check that blocks or changes unsafe input, output or action |
| Blast radius | How much damage one failure can cause |
| Context engineering | Choosing what goes into the context at each step |
