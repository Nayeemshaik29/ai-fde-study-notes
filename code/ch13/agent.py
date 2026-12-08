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
