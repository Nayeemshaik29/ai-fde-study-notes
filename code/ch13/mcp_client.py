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
