"""Tool calling: the model ASKS to run a function; YOUR code decides and runs it.
Run: python code/ch11/tool_calling.py"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from pydantic import BaseModel, Field, ValidationError

from common.llm import chat

ORDERS = {"A100": {"owner": "asha", "status": "shipped", "eta": "2026-12-11"},
          "B200": {"owner": "ravi", "status": "processing", "eta": "2026-12-15"}}


class OrderArgs(BaseModel):
    order_id: str = Field(pattern=r"^[A-Z]\d{3}$", description="Order id such as A100")


def get_order(args: OrderArgs, user: str) -> dict:
    order = ORDERS.get(args.order_id)
    if not order or order["owner"] != user:          # authorization uses the REAL user, not the model
        return {"error": "order not found"}
    return {"status": order["status"], "eta": order["eta"]}


TOOLS = {"get_order": (OrderArgs, get_order)}
TOOL_SPECS = [{"type": "function", "function": {
    "name": "get_order", "description": "Look up status and delivery date of one order.",
    "parameters": OrderArgs.model_json_schema()}}]


def run_tool(name: str, raw_args: str, user: str) -> dict:
    if name not in TOOLS:
        return {"error": f"unknown tool {name}"}
    schema, function = TOOLS[name]
    try:
        return function(schema.model_validate_json(raw_args), user)
    except ValidationError:
        return {"error": "invalid arguments"}


def ask(question: str, user: str, max_steps: int = 3) -> str:
    messages = [
        {"role": "system", "content": "You help with orders. Use get_order for facts. "
                                      "If the tool returns an error, say you could not find the order."},
        {"role": "user", "content": question},
    ]
    for _ in range(max_steps):                        # always bound the loop
        message = chat(messages, tools=TOOL_SPECS).choices[0].message
        if not message.tool_calls:
            return message.content
        messages.append(message.model_dump(exclude_none=True))
        for call in message.tool_calls:
            result = run_tool(call.function.name, call.function.arguments, user)
            print(f"  tool {call.function.name}({call.function.arguments}) -> {result}")
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})
    return "I could not finish. A human will follow up."


for user, question in [("asha", "Where is my order A100?"),
                       ("asha", "What is the status of order B200?")]:   # belongs to ravi
    print(f"[{user}] {question}")
    print(" ", ask(question, user).strip())
