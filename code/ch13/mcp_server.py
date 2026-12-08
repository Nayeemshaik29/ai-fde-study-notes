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
