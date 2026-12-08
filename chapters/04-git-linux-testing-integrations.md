# 04. Git, Linux, testing and integrations

[Index](../README.md) · Previous: [03](03-sql-postgresql.md) · Next: [05 Docker](05-docker.md)

## 1. Why it matters for an FDE

You work on **their** servers, with **their** repository rules, connecting **their** systems.

**Customer example (made up):** an assistant should create a ticket when a payment fails. The payment vendor sends a webhook. It sometimes arrives twice, and their ticket API allows 60 calls a minute. Without idempotency and rate limiting you create duplicate tickets and get blocked.

## 2. Concepts: simple words, then the term

| Simple words | Technical term |
|---|---|
| A history of snapshots of your code | **Git repository** |
| A separate line of work | **Branch** |
| Ask others to review and merge | **Pull request** (PR) |
| The program you type commands into | **Shell** |
| The core of the operating system | **Kernel** |
| A running program | **Process** |
| Code that checks code | **Automated test** |
| "Call me when something happens" | **Webhook** |
| "Let this app act for me, without my password" | **OAuth 2.0** |
| "At most N calls per period" | **Rate limit** |
| Try again after a temporary failure | **Retry** with **exponential backoff** and **jitter** |

## 3. Diagrams

**Architecture of a reliable integration**

```mermaid
flowchart LR
    V[Vendor system] -->|signed webhook| R[Receiver<br/>verify, de-duplicate]
    R -->|202 fast| V
    R --> Q[(Queue)]
    Q --> W[Worker]
    W -->|OAuth token| A[Authorization server]
    W -->|rate-limited, retried| T[Ticket API]
    W -->|gave up| D[(Dead-letter queue)]
```

It is the same shape as a producer and consumer with Kafka.

**Flow: OAuth 2.0 authorization code with PKCE (a user connects their account)**

```mermaid
sequenceDiagram
    participant U as User browser
    participant C as Your app
    participant AS as Authorization server
    participant API as Resource API
    C->>C: make code_verifier and its hash (challenge)
    C->>U: redirect with challenge, scopes, state
    U->>AS: sign in and consent
    AS->>U: redirect back with code and state
    U->>C: code
    C->>C: check state matches
    C->>AS: code + code_verifier
    AS-->>C: access token (+ refresh token)
    C->>API: request with Bearer access token
    API-->>C: data
```

**Git flow**

```mermaid
gitGraph
    commit id: "v1"
    branch feature/retry
    commit id: "add retry"
    commit id: "add tests"
    checkout main
    commit id: "hotfix"
    merge feature/retry
    commit id: "release"
```

## 4. Key components

| Component | What it does | When to use |
|---|---|---|
| `git add` / `commit` | Stage / save a snapshot | Small, logical commits |
| `git switch -c` | New branch | Every change |
| `git merge` | Join histories, keeps both | Shared branches |
| `git rebase` | Replay commits on a new base | Tidy **your own** unpushed work |
| `git revert` | New commit that undoes | Undo something already shared |
| `git reset` | Move branch pointer | Local only |
| `git stash` | Park uncommitted work | Quick context switch |
| `git bisect` | Binary search for the breaking commit | "It worked last week" |
| `.gitignore` | Files never tracked | `.env`, `.venv`, build output |
| `ssh` | Secure remote shell | Customer servers |
| `systemctl`, `journalctl` | Manage services, read logs | Linux services |
| Unit test | One piece, no network | Most tests |
| Integration test | Real database or service | Boundaries |
| End-to-end test | Whole flow | A few critical paths |
| Eval | Scores quality of AI output | [Chapter 14](14-eval-observability-cost.md) |
| Client credentials grant | App acts as itself | Server to server |
| Authorization code + PKCE | App acts for a user | User connects Gmail, CRM |
| API key | Simple shared secret | Simple APIs; rotate it |
| HMAC signature | Proves a message is genuine and unchanged | Webhooks |
| Idempotency key / event ID | Makes repeats harmless | All retries |
| Circuit breaker | Stop calling a broken service for a while | Protect both sides |
| Dead-letter queue | Holds messages that keep failing | Later repair |

## 5. How to use it

### 5.1 Git lab

File: [`code/ch04/git_lab.sh`](../code/ch04/git_lab.sh)

```bash
#!/usr/bin/env bash
# Git practice in a throwaway folder: branch, conflict, resolve, revert, bisect.
# Run: bash code/ch04/git_lab.sh
set -euo pipefail
dir=$(mktemp -d); cd "$dir"
git init -q -b main
git config user.name "Lab User"; git config user.email "lab@example.com"; git config commit.gpgsign false

echo "timeout=30" > app.conf; git add app.conf; git commit -qm "Add config"
git switch -qc feature/faster
echo "timeout=10" > app.conf; git commit -qam "Lower timeout"
git switch -q main
echo "timeout=60" > app.conf; git commit -qam "Raise timeout for slow vendor"

echo "--- merge makes a conflict"
git merge feature/faster >/dev/null 2>&1 || true
cat app.conf
echo "timeout=20" > app.conf; git add app.conf; git commit -qm "Merge feature/faster, agree on 20"

echo "--- history"
git log --oneline --graph | sed 's/[0-9a-f]\{7\}/<sha>/'

echo "--- undo a shared commit safely with revert"
git revert --no-edit -m 1 HEAD >/dev/null; cat app.conf

echo "--- bisect finds the commit that broke a check"
for i in 1 2 3 4 5 6; do
  if [ "$i" -ge 4 ]; then echo "bug" > flag; else echo "ok-$i" > flag; fi
  git add flag; git commit -qm "change $i" --allow-empty
done
git bisect start >/dev/null 2>&1
git bisect bad >/dev/null
git bisect good HEAD~5 >/dev/null
git bisect run sh -c '! grep -q bug flag' 2>/dev/null | grep "is the first bad commit" | sed 's/^[0-9a-f]*/<sha>/'
git show -s --format='first bad: %s' refs/bisect/bad
git bisect reset >/dev/null 2>&1
rm -rf "$dir"
```

**Real output** (`code/ch04/git_lab.out`):

```text
--- merge makes a conflict
<<<<<<< HEAD
timeout=60
=======
timeout=10
>>>>>>> feature/faster
--- history
*   <sha> Merge feature/faster, agree on 20
|\  
| * <sha> Lower timeout
* | <sha> Raise timeout for slow vendor
|/  
* <sha> Add config
--- undo a shared commit safely with revert
timeout=60
--- bisect finds the commit that broke a check
<sha> is the first bad commit
first bad: change 4
```

Daily team flow:

```bash
git switch -c feature/webhook-retry
```

```bash
git add -p
```

```bash
git commit -m "Retry 429 and 503 with backoff"
```

```bash
git fetch origin && git rebase origin/main
```

```bash
git push -u origin feature/webhook-retry
```

**A secret was committed:** removing the file is not enough, it stays in history. **Rotate the secret first.** Then clean history if needed, and add secret scanning (for example gitleaks).

### 5.2 Linux

| Task | Command |
|---|---|
| Where am I, list | `pwd`, `ls -la` |
| Find files / text | `find . -name '*.log'`, `grep -rn "ERROR" .` |
| Read logs live | `tail -f app.log` |
| Processes | `ps aux`, `top`, `kill PID` (then `kill -9` only if needed) |
| Ports (Linux) | `ss -tlnp` (macOS: `lsof -iTCP -sTCP:LISTEN`) |
| Disk / memory (Linux) | `df -h`, `du -sh *`, `free -h` |
| Permissions | `chmod 600 file`, `chown user:group file` |
| Services (systemd) | `systemctl status api`, `journalctl -u api -f` |
| Network checks | `curl -v URL`, `dig host`, `nc -vz host 443` |
| Environment | `env`, `export NAME=value` |

Permissions `-rwxr-x---`: owner can read, write, run; group can read, run; others nothing. Numbers: r=4, w=2, x=1, so this is `750`.

File: [`code/ch04/linux_lab.sh`](../code/ch04/linux_lab.sh)

```bash
#!/usr/bin/env bash
# Log investigation with standard tools. Works on Linux and macOS.
# Run: bash code/ch04/linux_lab.sh
set -euo pipefail
dir=$(mktemp -d); cd "$dir"
cat > access.log <<'LOG'
10.0.0.5 GET /api/orders 200 35
10.0.0.5 GET /api/orders 200 41
10.0.0.9 POST /token 401 12
10.0.0.9 POST /token 401 11
10.0.0.9 POST /token 401 13
10.0.0.7 GET /api/orders 500 2900
10.0.0.7 GET /api/answer 504 30000
LOG
echo "--- errors";            grep -E ' (4|5)[0-9]{2} ' access.log
echo "--- status counts";     awk '{print $4}' access.log | sort | uniq -c | sort -rn
echo "--- failed logins by IP"; awk '$4==401 {print $1}' access.log | sort | uniq -c
echo "--- slowest";           sort -k5 -n -r access.log | head -2
echo "--- permissions";       touch secret.env; chmod 600 secret.env; ls -l secret.env | awk '{print $1, $NF}'
rm -rf "$dir"
```

**Real output** (`code/ch04/linux_lab.out`):

```text
--- errors
10.0.0.9 POST /token 401 12
10.0.0.9 POST /token 401 11
10.0.0.9 POST /token 401 13
10.0.0.7 GET /api/orders 500 2900
10.0.0.7 GET /api/answer 504 30000
--- status counts
   3 401
   2 200
   1 504
   1 500
--- failed logins by IP
   3 10.0.0.9
--- slowest
10.0.0.7 GET /api/answer 504 30000
10.0.0.7 GET /api/orders 500 2900
--- permissions
-rw-------@ secret.env
```

The same "failed logins by IP" in KQL, the query language of Microsoft Sentinel (**UNTESTED**, adjust table and column names to the workspace):

```kusto
SigninLogs
| where TimeGenerated > ago(1h)
| where ResultType != "0"
| summarize failures = count() by IPAddress
| where failures >= 3
| order by failures desc
```

### 5.3 Testing with pytest

File: [`code/ch04/pricing.py`](../code/ch04/pricing.py)

```python
"""Code under test."""
from typing import Protocol


class RateProvider(Protocol):
    def usd_to_inr(self) -> float: ...


def quote_inr(usd_cents: int, provider: RateProvider) -> int:
    if usd_cents < 0:
        raise ValueError("amount cannot be negative")
    return round(usd_cents * provider.usd_to_inr())      # result in paise
```

File: [`code/ch04/tests/test_pricing.py`](../code/ch04/tests/test_pricing.py)

```python
"""Run: cd code/ch04 && pytest -q"""
from unittest.mock import Mock

import pytest

from pricing import quote_inr


class FixedRate:                       # a fake: simple working stand-in
    def usd_to_inr(self) -> float:
        return 80.0


@pytest.fixture
def rate():
    return FixedRate()


@pytest.mark.parametrize("cents, paise", [(0, 0), (100, 8000), (1, 80)])
def test_quote(rate, cents, paise):                      # Arrange / Act / Assert
    assert quote_inr(cents, rate) == paise


def test_negative_amount_rejected(rate):
    with pytest.raises(ValueError, match="negative"):
        quote_inr(-1, rate)


def test_provider_is_called_once():
    provider = Mock()                  # a mock: records calls so we can check them
    provider.usd_to_inr.return_value = 80.0
    quote_inr(100, provider)
    provider.usd_to_inr.assert_called_once_with()
```

**Real output** (`code/ch04/pytest.out`):

```text
.....                                                                    [100%]
5 passed in 0.02s
```

| Double | Meaning |
|---|---|
| Stub | Returns fixed answers |
| Fake | Small working version (in-memory store) |
| Mock | Records calls so you can assert them |

The `RateProvider` protocol is why testing is easy: the code depends on a shape, not on a vendor. Do the same with model clients.

### 5.4 Integrations: webhooks, OAuth, rate limits, retries

File: [`code/ch04/integrations.py`](../code/ch04/integrations.py)

```python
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
```

**Real output** (`code/ch04/integrations.out`):

```text
--- webhook
valid     202 {'status': 'accepted'}
replayed  202 {'status': 'duplicate_ignored'}
tampered  401 {'detail': 'bad signature'}
old       401 {'detail': 'stale'}
--- oauth client credentials, then retries
  attempt 1: 429, waiting 1.00s
  attempt 2: 503, waiting 0.50s
final 200 [{'id': 1, 'total': 4999}]
--- token bucket: 10 per second, burst 3
8 calls took 0.5s
```

**Webhook rules**

1. Verify the signature on the **raw body**, with constant-time comparison.
2. Reject old timestamps (limits replay).
3. De-duplicate by event ID. Delivery is usually **at least once**.
4. Answer quickly with 2xx; process later.
5. Do not trust order. Fetch the current state if order matters.

Each vendor signs differently. Follow their documentation, and prefer their SDK's verification function.

**OAuth words**

| Word | Meaning |
|---|---|
| Resource owner | The user |
| Client | Your app |
| Authorization server | Issues tokens (for example Microsoft Entra ID) |
| Resource server | The API that holds the data |
| Scope | What the token permits |
| Access token | Short-lived key |
| Refresh token | Gets new access tokens; protect it like a password (encrypt it if you store it) |
| `state` | Random value that blocks cross-site request forgery |
| PKCE | Proves the one exchanging the code is the one who started |

OAuth gives **authorization**. **OpenID Connect** adds **authentication** (an ID token saying who signed in). Specs: [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749), [PKCE RFC 7636](https://www.rfc-editor.org/rfc/rfc7636).

**Rate limit algorithms**

| Algorithm | Idea | Note |
|---|---|---|
| Fixed window | Count per minute | Bursts at the boundary |
| Sliding window | Count over the last 60 s | Smoother, more memory |
| Token bucket | Tokens refill; each call spends one | Allows controlled bursts |
| Leaky bucket | Constant outflow | Very smooth |

**Retry rules:** retry 429, 502, 503, 504 and network timeouts (500 sometimes). Do **not** retry 400, 401, 403, 404, 422: the same request will fail again. Retry a write only if it is idempotent. Cap attempts and total time. Add jitter so many clients do not retry together. Honour `Retry-After` (it can also be an HTTP date; the demo handles only seconds).

## 6. Java/Spring comparison

| Spring world | Python world here |
|---|---|
| JUnit 5 `@Test` | `test_` function |
| `@ParameterizedTest` | `@pytest.mark.parametrize` |
| `@BeforeEach`, extensions | Fixtures |
| Mockito | `unittest.mock` |
| `assertThrows` | `pytest.raises` |
| Testcontainers | `testcontainers` for Python, same idea |
| Resilience4j retry, circuit breaker | `tenacity` for retries; breaker libraries or the gateway |
| Bucket4j | Token bucket (above) |
| Spring Security OAuth2 client | `authlib` or `msal` |
| `@KafkaListener` + DLT | Same patterns, different client |

## 7. Common mistakes, debugging, trade-offs

| Mistake | Fix |
|---|---|
| `git push --force` on a shared branch | `--force-with-lease` on your own branch only |
| Huge PR | Small PRs |
| `chmod 777` | Least permission |
| Tests that call real third parties | Fake them; keep a few contract tests |
| Retrying everything immediately | Backoff, jitter, limits, only temporary errors |
| No timeout (many HTTP libraries wait very long) | Always set one |
| Verifying signature after re-serialising JSON | Use raw bytes |

**Debugging an integration:** capture request ID, status, headers and timing (never the token). Reproduce with `curl -v`. Check clock skew when signatures or tokens fail. Check proxy and firewall rules in customer networks.

**Trade-offs**

| Choice | Gain | Cost |
|---|---|---|
| Webhook | Near real time, little traffic | Needs a public endpoint; delivery can fail |
| Polling | Simple, works behind firewalls | Delay and wasted calls |
| Queue between receiver and worker | Survives bursts and outages | One more system |
| Merge vs rebase | True history vs tidy history | Rebase rewrites commits |

## 8. Interview questions

### Basic
**Q. Merge vs rebase?** Merge joins two histories with a merge commit. Rebase replays my commits on top, giving a straight line but new commit IDs.

**Q. What is a webhook?** An HTTP call a system makes to you when an event happens.

**Q. Unit vs integration test?** One part in isolation vs parts working with real dependencies.

### Medium
**Q. Why PKCE?** Apps that cannot keep a secret could have the authorization code stolen. PKCE binds the code to the original requester.

**Q. How do you make a webhook consumer idempotent?** Store the event ID with a unique constraint in the same transaction as the effect.

**Q. A process uses 100% CPU. What do you do?** `top` to find it, check logs and recent changes, take a thread dump or profile, then decide to restart or scale while keeping the evidence.

### Scenario
**Q. The vendor was down for 2 hours. Now we have 50,000 queued messages and their limit is 100 per minute.** That needs 500 minutes at the limit. Tell the customer the catch-up time. Prioritise urgent events, drain with a token bucket under the limit, leave room for new traffic, ask the vendor for a bulk endpoint or temporary raise.

**Q. Works on your laptop, fails on the customer's server with a TLS error.** Check the certificate chain, a TLS-inspecting proxy with a private root certificate, system time and the CA bundle. Install their root certificate properly. Never disable verification.

**Q. Tests pass locally and fail in CI randomly.** Look for shared state, test order, real time or network use, and race conditions. Fix the cause; do not just rerun.

## 9. Hands-on task

1. Turn the webhook receiver into a FastAPI service that stores event IDs in Postgres with a unique constraint.
2. Add a worker that retries with backoff and moves failures to a `dead_letters` table after 5 tries.
3. Write tests for: bad signature, duplicate, retry then success, give up.
4. Put it on a branch and write a PR description a reviewer can follow in two minutes.

## Revision sheet

- Git: switch, add -p, commit, fetch, rebase own work, merge, revert shared, bisect. Rotate leaked secrets.
- Linux: ls, grep, find, tail, ps, ss, df, chmod, systemctl, journalctl, curl, dig.
- Tests: Arrange, Act, Assert; fixtures; parametrize; fake vs mock; pyramid.
- Webhook: raw-body HMAC, timestamp, de-dupe, fast 2xx, queue.
- OAuth: client credentials (machine), code + PKCE (user); OIDC = identity.
- Rate limit: token bucket. Retry: temporary only, backoff + jitter + cap + Retry-After.

## Key terms

| Term | Meaning |
|---|---|
| HEAD | The commit you are on |
| CI/CD | Automatic build and test / delivery |
| Daemon | Background service |
| HMAC | Keyed hash that proves integrity and origin |
| Replay attack | Re-sending a captured valid message |
| Backpressure | Slowing producers when consumers fall behind |
| Circuit breaker | Fails fast after repeated errors |
