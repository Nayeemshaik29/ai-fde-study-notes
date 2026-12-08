"""What the model may ask for. The customer ID is NEVER an argument: it comes from the login."""
import json

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from support import audit
from support.policy import PolicyIndex
from support.service import Refused, SupportService


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")          # an invented "amount" or "customer_id" is rejected


class SearchPolicy(Args):
    query: str = Field(min_length=2, max_length=300, description="What to look up")


class GetOrder(Args):
    order_id: str = Field(pattern=r"^[A-Za-z]\d{3}$", description="Order number such as A100")


class RequestRefund(Args):
    order_id: str = Field(pattern=r"^[A-Za-z]\d{3}$", description="Order number such as A100")
    reason: str = Field(min_length=3, max_length=300, description="The customer's reason")


class CreateTicket(Args):
    summary: str = Field(min_length=5, max_length=500, description="Short summary for a human agent")


TOOLS = {
    "search_policy": (SearchPolicy, "Look up return, refund, shipping and warranty rules."),
    "get_order": (GetOrder, "Get the status of one of this customer's orders."),
    "request_refund": (RequestRefund, "Ask for a refund. Use ONLY when the customer asks for their money back. "
                                      "A human supervisor must approve it."),
    "create_ticket": (CreateTicket, "Hand over to a human agent."),
}

SPECS = [{"type": "function", "function": {"name": name, "description": text,
                                          "parameters": model.model_json_schema()}}
         for name, (model, text) in TOOLS.items()]


def run_tool(name: str, raw_args: str, customer_id: str, service: SupportService,
             policy: PolicyIndex) -> tuple[dict, dict]:
    """Returns (result for the model, record of what really happened)."""
    def record(decision: str, **extra) -> dict:
        audit.event(customer_id, name, decision)
        return {"tool": name, "decision": decision, **extra}

    if name not in TOOLS:
        return {"error": "unknown tool"}, record("blocked")
    try:
        args = TOOLS[name][0].model_validate(json.loads(raw_args or "{}"))
    except (ValidationError, json.JSONDecodeError):
        return {"error": "invalid arguments"}, record("blocked")
    try:
        if name == "search_policy":
            hits = policy.search(args.query)
            return {"passages": hits}, record("allowed", sources=[f"{h['source']}#{h['section']}" for h in hits])
        if name == "get_order":
            return service.get_order(customer_id, args.order_id), record("allowed")
        if name == "request_refund":
            result = service.request_refund(customer_id, args.order_id, args.reason)
            return result, record(result["status"], refund_id=result["refund_id"], amount=result["amount"])
        result = service.create_ticket(customer_id, args.summary)
        return result, record("allowed", ticket_id=result["ticket_id"])
    except Refused as reason:
        return {"refused": str(reason)}, record("blocked", why=str(reason))
