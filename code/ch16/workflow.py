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
