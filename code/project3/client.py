"""Client for the Foundry agent. It reads tool results from the response and does not trust the prose
about money.   Usage: python client.py http://127.0.0.1:8088 "your question"
"""
import ast
import json
import sys
import urllib.request

import core


def tool_results(response: dict) -> list[tuple[str, dict]]:
    names, results = {}, []
    for item in response.get("output", []):
        if item["type"] == "function_call":
            names[item["call_id"]] = item["name"]
        elif item["type"] == "function_call_output":
            raw = item["output"]
            try:
                value = json.loads(raw)
            except json.JSONDecodeError:
                value = ast.literal_eval(raw)           # literals only; never runs code
            results.append((names.get(item["call_id"], ""), value))
    return results


def show(response: dict) -> str:
    facts = core.notices(tool_results(response))
    if facts:
        return " ".join(facts)
    return " ".join(part.get("text", "") for item in response.get("output", []) if item["type"] == "message"
                    for part in item["content"])


if __name__ == "__main__":
    request = urllib.request.Request(f"{sys.argv[1]}/responses",
                                     data=json.dumps({"input": sys.argv[2], "stream": False}).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as reply:
        print(show(json.load(reply)))
