"""Webhooks (signed, idempotent), retries with backoff, rate limiting, OAuth client credentials.
Everything runs in one process: no real third party is called.
Run: python code/ch04/integrations.py"""
import asyncio
import base64
import hashlib
import hmac
import json
import random
import secrets
import time

import httpx
from fastapi import FastAPI, Form, Header, HTTPException, Request

WEBHOOK_SECRET = secrets.token_bytes(32)          # shared with the sender, stored in a secret manager
CLIENT_ID, CLIENT_SECRET = "report-job", secrets.token_urlsafe(24)
SEEN_EVENTS: set[str] = set()                     # production: a table with a UNIQUE event_id
TOKENS: dict[str, float] = {}
FLAKY = {"calls": 0}
vendor = FastAPI()                                # plays the third-party side AND our receiver


# ---------- 1. Webhook receiver: verify, reject old, de-duplicate, answer fast ----------
def sign(body: bytes, timestamp: str) -> str:
    return hmac.new(WEBHOOK_SECRET, timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()


@vendor.post("/webhooks/orders", status_code=202)
async def receive(request: Request, x_signature: str = Header(), x_timestamp: str = Header()):
    body = await request.body()                   # verify the RAW bytes, before parsing
    if abs(time.time() - int(x_timestamp)) > 300:
        raise HTTPException(401, "stale")
    if not hmac.compare_digest(sign(body, x_timestamp), x_signature):   # constant-time compare
        raise HTTPException(401, "bad signature")
    event = json.loads(body)
    if event["event_id"] in SEEN_EVENTS:
        return {"status": "duplicate_ignored"}
    SEEN_EVENTS.add(event["event_id"])            # then put it on a queue; do slow work later
    return {"status": "accepted"}


# ---------- 2. OAuth 2.0 client credentials: a machine logs in as itself ----------
@vendor.post("/oauth/token")
def token(grant_type: str = Form(), scope: str = Form(""), authorization: str = Header()):
    expected = "Basic " + base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
    if grant_type != "client_credentials" or not hmac.compare_digest(authorization, expected):
        raise HTTPException(401, "invalid_client")
    value = secrets.token_urlsafe(24)
    TOKENS[value] = time.time() + 3600
    return {"access_token": value, "token_type": "Bearer", "expires_in": 3600, "scope": scope}


@vendor.get("/api/orders")
def orders(authorization: str = Header()):
    value = authorization.removeprefix("Bearer ")
    if TOKENS.get(value, 0) < time.time():
        raise HTTPException(401, "expired")
    FLAKY["calls"] += 1
    if FLAKY["calls"] == 1:
        raise HTTPException(429, "slow down", headers={"Retry-After": "1"})
    if FLAKY["calls"] == 2:
        raise HTTPException(503, "temporary")
    return [{"id": 1, "total": 4999}]


# ---------- 3. Retries: only for temporary errors, with backoff, jitter and a limit ----------
RETRYABLE = {429, 500, 502, 503, 504}


async def get_with_retry(client: httpx.AsyncClient, url: str, headers: dict,
                         attempts: int = 5, base: float = 0.2) -> httpx.Response:
    for attempt in range(1, attempts + 1):
        response = await client.get(url, headers=headers)
        if response.status_code not in RETRYABLE or attempt == attempts:
            response.raise_for_status()
            return response
        retry_after = response.headers.get("retry-after")
        delay = float(retry_after) if retry_after else random.uniform(0, base * 2 ** attempt)
        print(f"  attempt {attempt}: {response.status_code}, waiting {delay:.2f}s")
        await asyncio.sleep(delay)
    raise AssertionError("unreachable")


# ---------- 4. Client-side rate limit: token bucket ----------
class TokenBucket:
    def __init__(self, rate: float, capacity: int):
        self.rate, self.capacity = rate, capacity
        self.tokens, self.updated = float(capacity), time.monotonic()
        self.lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self.lock:
            while True:
                now = time.monotonic()
                self.tokens = min(self.capacity, self.tokens + (now - self.updated) * self.rate)
                self.updated = now
                if self.tokens >= 1:
                    self.tokens -= 1
                    return
                await asyncio.sleep((1 - self.tokens) / self.rate)


async def main():
    transport = httpx.ASGITransport(app=vendor)
    async with httpx.AsyncClient(transport=transport, base_url="https://vendor.example") as http:
        print("--- webhook")
        body = json.dumps({"event_id": "evt_1", "type": "order.paid"}).encode()
        now = str(int(time.time()))
        good = {"x-signature": sign(body, now), "x-timestamp": now}
        for label, payload, headers in [
            ("valid", body, good),
            ("replayed", body, good),
            ("tampered", body.replace(b"paid", b"void"), good),
            ("old", body, {"x-signature": sign(body, "1000"), "x-timestamp": "1000"}),
        ]:
            r = await http.post("/webhooks/orders", content=payload, headers=headers)
            print(f"{label:9} {r.status_code} {r.json()}")

        print("--- oauth client credentials, then retries")
        r = await http.post("/oauth/token", auth=(CLIENT_ID, CLIENT_SECRET),
                            data={"grant_type": "client_credentials", "scope": "orders.read"})
        bearer = {"authorization": f"Bearer {r.json()['access_token']}"}
        r = await get_with_retry(http, "/api/orders", bearer)
        print("final", r.status_code, r.json())

    print("--- token bucket: 10 per second, burst 3")
    bucket, start = TokenBucket(rate=10, capacity=3), time.monotonic()
    for _ in range(8):
        await bucket.acquire()
    print(f"8 calls took {time.monotonic() - start:.1f}s")


asyncio.run(main())
