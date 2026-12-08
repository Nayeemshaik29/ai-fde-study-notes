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
