"""Four coding exercises with solutions and tests. Cover the solution, solve, then compare.
Run: python coding_mock.py
"""
import json
import random
import sqlite3
from collections import defaultdict, deque


# 1. Retry a flaky call with exponential backoff and jitter. Do not retry client errors.
class HttpError(Exception):
    def __init__(self, status: int):
        super().__init__(status)
        self.status = status


def with_retry(call, attempts=4, base=0.5, sleep=lambda s: None):
    for n in range(attempts):
        try:
            return call()
        except HttpError as err:
            if err.status not in (429, 500, 502, 503, 504) or n == attempts - 1:
                raise
            sleep(random.uniform(0, base * 2 ** n))      # "full jitter"


# 2. Allow at most `limit` requests per user in any `window` seconds (sliding window).
class RateLimiter:
    def __init__(self, limit: int, window: float):
        self.limit, self.window = limit, window
        self.hits: dict[str, deque] = defaultdict(deque)

    def allow(self, user: str, now: float) -> bool:
        q = self.hits[user]
        while q and now - q[0] >= self.window:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True


# 3. Get a JSON object out of a model reply and check it. Return None if it cannot be trusted.
def parse_ticket(reply: str) -> dict | None:
    start = reply.find("{")
    if start < 0:
        return None
    try:
        data, _ = json.JSONDecoder().raw_decode(reply[start:])   # handles nested braces
    except json.JSONDecodeError:
        return None
    if data.get("priority") not in ("low", "medium", "high"):
        return None
    if not isinstance(data.get("summary"), str) or not data["summary"].strip():
        return None
    return {"priority": data["priority"], "summary": data["summary"].strip()}


# 4. SQL: for each customer, the latest order and the total spent.
LATEST_SQL = """
SELECT customer, order_id, amount, total FROM (
  SELECT customer, id AS order_id, amount,
         SUM(amount) OVER (PARTITION BY customer) AS total,
         ROW_NUMBER() OVER (PARTITION BY customer ORDER BY created_at DESC, id DESC) AS rn
  FROM orders
) ranked WHERE rn = 1 ORDER BY customer
"""


if __name__ == "__main__":
    outcomes = iter([HttpError(503), HttpError(429), "ok"])

    def flaky():
        value = next(outcomes)
        if isinstance(value, Exception):
            raise value
        return value

    assert with_retry(flaky) == "ok"

    calls = []

    def bad_request():
        calls.append(1)
        raise HttpError(400)

    try:
        with_retry(bad_request)
    except HttpError:
        pass
    assert len(calls) == 1
    print("1 retry: ok")

    limiter = RateLimiter(limit=2, window=10)
    assert [limiter.allow("a", t) for t in (0, 1, 2, 10, 10.5)] == [True, True, False, True, False]
    assert limiter.allow("b", 2)
    print("2 rate limiter: ok")

    assert parse_ticket('Sure! {"priority": "high", "summary": " VPN down "} Bye') == \
        {"priority": "high", "summary": "VPN down"}
    assert parse_ticket('{"priority": "urgent", "summary": "x"}') is None
    assert parse_ticket("no json here") is None
    assert parse_ticket('{"priority": "low", "summary": ') is None
    print("3 parse model output: ok")

    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE orders (id INTEGER, customer TEXT, amount INTEGER, created_at TEXT)")
    db.executemany("INSERT INTO orders VALUES (?,?,?,?)",
                   [(1, "asha", 100, "2026-01-01"), (2, "asha", 250, "2026-03-01"), (3, "ravi", 75, "2026-02-01")])
    rows = db.execute(LATEST_SQL).fetchall()
    assert rows == [("asha", 2, 250, 350), ("ravi", 3, 75, 75)]
    print("4 SQL window functions: ok", rows)
