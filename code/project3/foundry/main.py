"""Microsoft Foundry hosted agent: Microsoft Agent Framework behind the Responses protocol.

Cloud:  FOUNDRY_PROJECT_ENDPOINT and AZURE_AI_MODEL_DEPLOYMENT_NAME are set -> Foundry model.
Local:  they are not set -> an OpenAI-compatible local model (Ollama).
"""
import logging
import os
import pathlib
import sys
from typing import Annotated

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE if (HERE / "core.py").exists() else HERE.parent))

from agent_framework import Agent, tool                      # noqa: E402
from agent_framework_foundry_hosting import ResponsesHostServer  # noqa: E402
from pydantic import Field                                   # noqa: E402

import core                                                  # noqa: E402

service = core.make_service()


@tool(name="search_policy", description=core.TOOLS["search_policy"][1])
def search_policy(query: Annotated[str, Field(description="What to look up")]) -> dict:
    return core.run_tool("search_policy", {"query": query}, service)


@tool(name="get_order", description=core.TOOLS["get_order"][1])
def get_order(customer_id: Annotated[str, Field(description="For example cust-asha")],
              order_id: Annotated[str, Field(description="For example A100")]) -> dict:
    return core.run_tool("get_order", {"customer_id": customer_id, "order_id": order_id}, service)


@tool(name="request_refund", description=core.TOOLS["request_refund"][1])
def request_refund(customer_id: Annotated[str, Field(description="For example cust-asha")],
                   order_id: Annotated[str, Field(description="For example A100")],
                   reason: Annotated[str, Field(description="Why")]) -> dict:
    return core.run_tool("request_refund", {"customer_id": customer_id, "order_id": order_id,
                                            "reason": reason}, service)


def make_client():
    if os.environ.get("FOUNDRY_PROJECT_ENDPOINT"):
        from agent_framework.foundry import FoundryChatClient
        from azure.identity import DefaultAzureCredential
        return FoundryChatClient(project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
                                 model=os.environ["AZURE_AI_MODEL_DEPLOYMENT_NAME"],
                                 credential=DefaultAzureCredential())
    from agent_framework.openai import OpenAIChatCompletionClient
    return OpenAIChatCompletionClient(base_url=os.environ.get("LLM_BASE_URL", "http://127.0.0.1:11434/v1"),
                                      api_key=os.environ.get("LLM_API_KEY", "ollama"),
                                      model=os.environ.get("CHAT_MODEL", "llama3.2:3b"))


agent = Agent(client=make_client(), name="support-staff-assistant", instructions=core.INSTRUCTIONS,
              tools=[search_policy, get_order, request_refund],
              default_options={"store": False, "temperature": 0})

if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    logging.getLogger("audit").setLevel(logging.INFO)
    ResponsesHostServer(agent).run(port=int(os.environ.get("PORT", "8088")))
