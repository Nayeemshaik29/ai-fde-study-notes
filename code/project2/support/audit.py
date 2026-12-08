"""One JSON line per security-relevant event. IDs and decisions only: no message text.

Column names match the Sentinel queries in chapter 15.
"""
import datetime as dt
import json
import logging

log = logging.getLogger("audit")


def event(user_id: str, tool: str, decision: str, tokens: int = 0) -> None:
    log.info(json.dumps({"TimeGenerated": dt.datetime.now(dt.timezone.utc).isoformat(),
                         "UserId": user_id, "Tool": tool, "Decision": decision, "Tokens": tokens}))
