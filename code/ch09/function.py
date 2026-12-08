"""A serverless-style handler, written so it can be tested without any cloud.
Run: python code/ch09/function.py"""
import json

PROCESSED: set[str] = set()          # real functions keep this in a database: instances come and go


def summarise(text: str) -> str:
    return text[:40] + ("..." if len(text) > 40 else "")


def handler(event: dict, context=None) -> dict:
    """AWS Lambda style signature for a queue event. Queues deliver at least once."""
    failures = []
    for record in event["Records"]:
        try:
            if record["messageId"] in PROCESSED:
                print("skip duplicate", record["messageId"])
                continue
            ticket = json.loads(record["body"])
            print("summary:", summarise(ticket["text"]))
            PROCESSED.add(record["messageId"])
        except (KeyError, json.JSONDecodeError) as exc:
            print("failed", record["messageId"], type(exc).__name__)
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}     # only the failed ones are retried


if __name__ == "__main__":
    batch = {"Records": [
        {"messageId": "m1", "body": json.dumps({"text": "The VPN disconnects every ten minutes since Monday"})},
        {"messageId": "m2", "body": "not json"},
        {"messageId": "m1", "body": json.dumps({"text": "duplicate delivery"})},
    ]}
    print(handler(batch))
