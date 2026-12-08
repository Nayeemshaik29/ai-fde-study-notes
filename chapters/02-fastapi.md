# 02. FastAPI

[Index](../README.md) · Previous: [01](01-python.md) · Next: [03 SQL](03-sql-postgresql.md)

## 1. Why it matters for an FDE

Almost every AI solution needs an API in front of it: the customer's app calls you, you call the model and their systems. **FastAPI** is a very common Python framework for this.

**Customer example (made up):** a logistics company wants "an AI that classifies support emails". Their ticket tool can send a webhook. You build one FastAPI endpoint that receives the email, calls the model, validates the answer and returns a category. It needs authentication, validation and tests from day one, or their security team will stop it.

## 2. Concepts: simple words, then the term

| Simple words | Technical term |
|---|---|
| A menu of actions other programs can call | **API** |
| An API that uses web addresses and HTTP verbs on "things" | **REST API** |
| One address plus one verb | **Endpoint** / route |
| Create, read, update, delete | **CRUD** |
| Proving who you are | **Authentication** (401 when it fails) |
| Checking what you may do | **Authorization** (403 when it fails) |
| Checking input is acceptable | **Validation** (422 in FastAPI) |
| A signed pass with an expiry | **JWT** (JSON Web Token) |
| Asking the framework to hand you what you need | **Dependency injection** |
| Code that wraps every request | **Middleware** |

### HTTP verbs and status codes

| Verb | Use | Safe? | Idempotent? |
|---|---|---|---|
| GET | Read | Yes | Yes |
| POST | Create / run an action | No | **No** |
| PUT | Replace | No | Yes |
| PATCH | Change part | No | Not guaranteed |
| DELETE | Remove | No | Yes |

**Idempotent** means doing it twice has the same effect as once. Mention idempotency keys when asked about POST retries.

| Code | Meaning |
|---|---|
| 200 / 201 / 204 | OK / created / done, no body |
| 400 / 401 / 403 / 404 | Bad request / not authenticated / not allowed / not found |
| 409 / 422 / 429 | Conflict / invalid data / too many requests |
| 500 / 502 / 503 / 504 | Server bug / bad upstream / unavailable / upstream timeout |

## 3. Diagrams

**Architecture**

```mermaid
flowchart LR
    C[Client] -->|HTTPS| P[Reverse proxy / API gateway<br/>TLS, rate limit]
    P --> U[Uvicorn<br/>ASGI server]
    U --> M[Middleware<br/>request id, headers]
    M --> R[Router]
    R --> D[Dependencies<br/>auth, role, tenant]
    D --> H[Endpoint function]
    H --> V[Pydantic response model]
    H --> DB[(Database)]
    H --> LLM[Model API]
```

**Flow of one request**

```mermaid
sequenceDiagram
    participant C as Client
    participant A as FastAPI
    participant S as Store
    C->>A: POST /token (username, password)
    A->>A: verify password hash
    A-->>C: JWT (15 min)
    C->>A: PATCH /tickets/{id} + Bearer JWT
    A->>A: verify signature and expiry
    alt token bad
        A-->>C: 401
    else body invalid
        A-->>C: 422
    else ticket not in your company
        A-->>C: 404
    else ok
        A->>S: update
        A-->>C: 200 TicketOut
    end
```

## 4. Key components

| Component | What it does | When to use |
|---|---|---|
| `FastAPI()` | The application | Once |
| Path operation (`@app.get`) | Maps verb + path to a function | Every endpoint |
| `APIRouter` | Groups routes | When one file gets big |
| Pydantic `BaseModel` | Validates and serialises data | All bodies and responses |
| `Path`, `Query`, `Header`, `Field` | Extra rules | Limits, patterns |
| `Depends` | Dependency injection | Auth, database session, config |
| `HTTPException` | Return an error status | Expected failures |
| Exception handler | One place to map errors | Custom errors, safe 500s |
| Middleware | Runs around every request | Request IDs, headers, logging |
| `response_model` | Filters output | Always, to avoid leaking fields |
| `lifespan` | Start-up and shutdown code | Opening pools, loading indexes |
| `BackgroundTasks` | Small work after the response | Not for important jobs; use a queue |
| `StreamingResponse` | Sends data in pieces | Streaming model answers |
| `TestClient` | Calls the app in tests | Every endpoint |
| Uvicorn | The server that runs the app | Local and in containers |

## 5. How to use it

### 5.1 Setup

```bash
uv pip install "fastapi" "uvicorn[standard]" pyjwt "pwdlib[argon2]" python-multipart pytest httpx
```

### 5.2 A complete API

File: [`code/ch02/app.py`](../code/ch02/app.py)

```python
"""A small ticket API: REST + CRUD + auth + roles + validation + errors + basic security.

Run:  cd code/ch02 && JWT_SECRET=$(openssl rand -hex 32) uvicorn app:app --reload
Docs: http://127.0.0.1:8000/docs
"""
import logging
import os
import secrets
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from enum import StrEnum
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, Field

log = logging.getLogger("tickets")

# ---------- settings: secrets come from the environment, never from code ----------
JWT_SECRET = os.environ.get("JWT_SECRET") or secrets.token_hex(32)  # random per start if unset
JWT_ALG = "HS256"
TOKEN_MINUTES = 15
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "demo-only-password")  # local demo only

hasher = PasswordHash.recommended()            # Argon2: slow on purpose, salted

# ---------- in-memory "database" (replace with PostgreSQL, see chapter 03) ----------
USERS = {
    "asha": {"password": hasher.hash(DEMO_PASSWORD), "role": "agent", "tenant": "acme"},
    "ravi": {"password": hasher.hash(DEMO_PASSWORD), "role": "admin", "tenant": "acme"},
    "meera": {"password": hasher.hash(DEMO_PASSWORD), "role": "agent", "tenant": "globex"},
}
TICKETS: dict[str, dict] = {}


# ---------- schemas (DTOs) ----------
class Priority(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class TicketCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")          # reject unknown fields
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=4000)
    priority: Priority = Priority.medium


class TicketUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=4000)
    priority: Priority | None = None


class TicketOut(BaseModel):                            # what we allow out of the API
    id: str
    title: str
    description: str
    priority: Priority
    created_by: str
    created_at: datetime


class User(BaseModel):
    username: str
    role: str
    tenant: str


# ---------- app and middleware ----------
app = FastAPI(title="Ticket API", version="1.0.0")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    request_id = request.headers.get("x-request-id", str(uuid.uuid4()))[:64]
    response = await call_next(request)
    response.headers["x-request-id"] = request_id
    response.headers["x-content-type-options"] = "nosniff"
    response.headers["cache-control"] = "no-store"
    return response


class TicketNotFound(Exception):
    pass


@app.exception_handler(TicketNotFound)
async def not_found(_: Request, exc: TicketNotFound):
    return JSONResponse(status_code=404, content={"error": "ticket_not_found"})


@app.exception_handler(Exception)
async def unexpected(_: Request, exc: Exception):
    log.exception("unhandled error")                   # details go to logs only
    return JSONResponse(status_code=500, content={"error": "internal_error"})


# ---------- rate limit for login (one process only; use Redis or a gateway in production) ----------
LOGIN_ATTEMPTS: dict[str, deque] = defaultdict(deque)


def limit_login(request: Request) -> None:
    now = time.monotonic()
    window = LOGIN_ATTEMPTS[request.client.host if request.client else "unknown"]
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= 10:
        raise HTTPException(429, "too many attempts", headers={"Retry-After": "60"})
    window.append(now)


# ---------- authentication: who are you? ----------
oauth2 = OAuth2PasswordBearer(tokenUrl="token")
DUMMY_HASH = hasher.hash("not-a-real-password")


@app.post("/token", dependencies=[Depends(limit_login)])
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    user = USERS.get(form.username)
    # Always verify something, so response time does not reveal which usernames exist.
    ok = hasher.verify(form.password, user["password"] if user else DUMMY_HASH)
    if not user or not ok:
        raise HTTPException(401, "bad credentials", headers={"WWW-Authenticate": "Bearer"})
    expires = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    token = jwt.encode({"sub": form.username, "exp": expires}, JWT_SECRET, algorithm=JWT_ALG)
    return {"access_token": token, "token_type": "bearer"}


def current_user(token: Annotated[str, Depends(oauth2)]) -> User:
    try:
        claims = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG],      # pin the algorithm
                            options={"require": ["exp", "sub"]})
    except jwt.PyJWTError:
        raise HTTPException(401, "invalid token", headers={"WWW-Authenticate": "Bearer"})
    record = USERS.get(claims["sub"])
    if not record:
        raise HTTPException(401, "unknown user", headers={"WWW-Authenticate": "Bearer"})
    return User(username=claims["sub"], role=record["role"], tenant=record["tenant"])


CurrentUser = Annotated[User, Depends(current_user)]


# ---------- authorization: what may you do? ----------
def require_role(*roles: str):
    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(403, "not allowed")
        return user
    return check


def owned_ticket(ticket_id: str, user: CurrentUser) -> dict:
    ticket = TICKETS.get(ticket_id)
    # Same answer for "missing" and "belongs to another company": do not leak existence.
    if not ticket or ticket["tenant"] != user.tenant:
        raise TicketNotFound()
    return ticket


# ---------- CRUD ----------
@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tickets", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
def create_ticket(body: TicketCreate, user: CurrentUser, response: Response):
    ticket_id = str(uuid.uuid4())
    TICKETS[ticket_id] = {"id": ticket_id, **body.model_dump(), "tenant": user.tenant,
                          "created_by": user.username, "created_at": datetime.now(timezone.utc)}
    response.headers["Location"] = f"/tickets/{ticket_id}"
    return TICKETS[ticket_id]


@app.get("/tickets", response_model=list[TicketOut])
def list_tickets(user: CurrentUser, priority: Priority | None = None,
                 limit: Annotated[int, Query(ge=1, le=100)] = 20,
                 offset: Annotated[int, Query(ge=0)] = 0):
    rows = [t for t in TICKETS.values() if t["tenant"] == user.tenant
            and (priority is None or t["priority"] == priority)]
    return rows[offset: offset + limit]


@app.get("/tickets/{ticket_id}", response_model=TicketOut)
def get_ticket(ticket: Annotated[dict, Depends(owned_ticket)]):
    return ticket


@app.patch("/tickets/{ticket_id}", response_model=TicketOut)
def update_ticket(body: TicketUpdate, ticket: Annotated[dict, Depends(owned_ticket)]):
    ticket.update(body.model_dump(exclude_unset=True, exclude_none=True))
    return ticket


@app.delete("/tickets/{ticket_id}", status_code=204,
            dependencies=[Depends(require_role("admin"))])
def delete_ticket(ticket: Annotated[dict, Depends(owned_ticket)]):
    del TICKETS[ticket["id"]]
```

Start it:

```bash
cd code/ch02 && JWT_SECRET=$(openssl rand -hex 32) uvicorn app:app --reload
```

Open `http://127.0.0.1:8000/docs`. FastAPI builds interactive **OpenAPI** documentation from your types. Customers love this: it is their integration contract.

Real calls against the running server (port 8911 during my test):

**Real output** (`code/ch02/curl.out`):

```text
$ curl -s http://127.0.0.1:8911/health
{"status":"ok"}
$ curl -s -i http://127.0.0.1:8911/tickets | head -3
HTTP/1.1 401 Unauthorized
date: Tue, 08 Dec 2026 15:46:44 GMT
server: uvicorn
$ create with an unknown field
{"detail":[{"type":"extra_forbidden","loc":["body","is_admin"],"msg":"Extra inputs are not permitted","input":true}]}
```

### 5.3 `def` or `async def`?

| You call | Write |
|---|---|
| An async library (`await client.get`) | `async def` |
| A blocking library (many database drivers, `requests`) | plain `def`. FastAPI runs it in a thread pool. |
| Nothing slow | Either |

The worst choice is a blocking call inside `async def`.

### 5.4 Testing

File: [`code/ch02/tests/test_app.py`](../code/ch02/tests/test_app.py)

```python
"""Run: cd code/ch02 && pytest -q"""
import jwt
import pytest
from fastapi.testclient import TestClient

import app as ticket_app

client = TestClient(ticket_app.app)


@pytest.fixture(autouse=True)
def clean_state():
    ticket_app.TICKETS.clear()
    ticket_app.LOGIN_ATTEMPTS.clear()


def auth(user: str) -> dict:
    res = client.post("/token", data={"username": user, "password": ticket_app.DEMO_PASSWORD})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def make(user: str = "asha", **extra) -> dict:
    res = client.post("/tickets", json={"title": "VPN down", **extra}, headers=auth(user))
    assert res.status_code == 201, res.text
    return res.json()


def test_crud_happy_path():
    ticket = make(priority="high")
    url = f"/tickets/{ticket['id']}"
    assert client.get(url, headers=auth("asha")).json()["title"] == "VPN down"
    patched = client.patch(url, json={"title": "VPN still down"}, headers=auth("asha")).json()
    assert (patched["title"], patched["priority"]) == ("VPN still down", "high")
    assert client.delete(url, headers=auth("ravi")).status_code == 204
    assert client.get(url, headers=auth("asha")).status_code == 404


def test_requires_token():
    assert client.get("/tickets").status_code == 401


def test_wrong_password():
    res = client.post("/token", data={"username": "asha", "password": "nope"})
    assert res.status_code == 401


def test_agent_cannot_delete():
    ticket = make()
    assert client.delete(f"/tickets/{ticket['id']}", headers=auth("asha")).status_code == 403


def test_other_tenant_cannot_see_ticket():
    ticket = make("asha")
    assert client.get(f"/tickets/{ticket['id']}", headers=auth("meera")).status_code == 404
    assert client.get("/tickets", headers=auth("meera")).json() == []


@pytest.mark.parametrize("body", [
    {"title": "ab"},                                  # too short
    {"title": "fine title", "priority": "urgent"},    # not in the enum
    {"title": "fine title", "tenant": "globex"},      # mass-assignment attempt
])
def test_validation(body):
    assert client.post("/tickets", json=body, headers=auth("asha")).status_code == 422


def test_page_size_is_capped():
    assert client.get("/tickets?limit=1000", headers=auth("asha")).status_code == 422


def test_forged_token_is_rejected():
    forged = jwt.encode({"sub": "ravi", "exp": 9999999999}, "wrong-key-" * 4, algorithm="HS256")
    res = client.get("/tickets", headers={"Authorization": f"Bearer {forged}"})
    assert res.status_code == 401


def test_login_rate_limit():
    codes = [client.post("/token", data={"username": "asha", "password": "x"}).status_code
             for _ in range(11)]
    assert codes[-1] == 429
```

```bash
cd code/ch02 && pytest -q
```

**Real output** (`code/ch02/pytest.out`):

```text
...........                                                              [100%]
11 passed in 3.04s
```

Notice what is tested: not only success. Missing token, wrong role, **another company's data**, bad input, forged token, rate limit. Those are the tests a security reviewer asks about.

### 5.5 Streaming a model answer (pattern)

```python
from fastapi.responses import StreamingResponse

@app.get("/answer")
def answer(q: str):
    def tokens():
        for piece in model_stream(q):      # your model client's streaming call
            yield f"data: {piece}\n\n"     # Server-Sent Events format
    return StreamingResponse(tokens(), media_type="text/event-stream")
```

This is a fragment: `model_stream` is not defined here. A runnable streaming call is in [chapter 11](11-llm-basics.md).

### 5.6 Basic security checklist

| Risk | What the code does | Production addition |
|---|---|---|
| Stolen passwords | Argon2 hashing | Use the company identity provider (SSO), do not store passwords |
| Forged tokens | Signature check, algorithm pinned, expiry required | Asymmetric keys, check `iss` and `aud` |
| Broken object-level authorization (**BOLA**) | `owned_ticket` checks tenant | Also filter in SQL; row-level security |
| Mass assignment | `extra="forbid"` | Separate input and output models |
| Data leakage | `response_model`, generic 500 | No secrets or PII in logs |
| Brute force | Login rate limit | Limit at gateway; lockout and alerts (send to Sentinel) |
| Injection | Typed input | **Parameterised queries** always |
| Browser abuse | No CORS opened | If needed, allow exact origins, never `*` with credentials |
| Transport | n/a locally | TLS only |

## 6. Spring Boot comparison

| Spring Boot | FastAPI |
|---|---|
| `@RestController`, `@GetMapping` | `@app.get` |
| DTO + `@Valid` + Bean Validation | Pydantic model (validates automatically) |
| `@Autowired` / constructor injection | `Depends` (per request, function based; no container of singletons) |
| `@ControllerAdvice` | `@app.exception_handler` |
| Filter / `OncePerRequestFilter` | Middleware |
| Spring Security filter chain | Dependencies you write; **nothing is protected by default** |
| `@PreAuthorize("hasRole('ADMIN')")` | `Depends(require_role("admin"))` |
| springdoc OpenAPI | Built in |
| `MockMvc` / `WebTestClient` | `TestClient` |
| Embedded Tomcat | Uvicorn |
| Actuator | Add your own `/health`, plus metrics libraries |
| `application.yml` profiles | `pydantic-settings` + environment variables |

The biggest habit change: Spring gives you much by default. FastAPI is small, so **you** must add security, transactions and health checks.

## 7. Common mistakes, debugging, trade-offs

| Mistake | Result | Fix |
|---|---|---|
| Auth on some routes only | Open endpoint | Put a dependency on the router; test every route |
| Authentication without ownership checks | Users read others' data | Check tenant/owner on every object |
| Returning database objects directly | Password hashes leak | `response_model` |
| In-memory state with several workers | Data "disappears" randomly | Database or Redis |
| Blocking in `async def` | Latency spikes | `def` or async client |
| No timeout on model calls | Threads pile up | Set timeouts and retries |
| `allow_origins=["*"]` everywhere | Browser data exposure | Exact origins |

**Debugging:** a 422 response body tells you the field (`loc`) and reason. Run `uvicorn --log-level debug`. Add the request ID to every log line.

**Trade-offs**

| Option | Good | Weak |
|---|---|---|
| FastAPI | Quick, typed, AI ecosystem | You assemble the enterprise parts |
| Spring Boot | Mature security and transactions | More code for quick prototypes |
| Serverless function | No server to run | Cold starts, time limits ([chapter 09](09-containers-and-serverless.md)) |

If the customer is a Java shop, do not force Python. Spring AI can do much of this.

## 8. Interview questions

### Basic
**Q. What does Pydantic do in FastAPI?** It validates incoming data against types, converts it, and filters outgoing data.

**Q. 401 vs 403?** 401: I do not know who you are. 403: I know, and you may not.

**Q. PUT vs PATCH?** Replace the whole resource vs change some fields.

### Medium
**Q. How does dependency injection work?** You declare `Depends(fn)` as a parameter. FastAPI calls `fn` for that request, resolving its own dependencies first, and caches it within the request. A `yield` dependency can clean up afterwards, for example closing a database session.

**Q. Is a JWT encrypted?** A normal signed JWT is **not**. Anyone can read the payload. The signature only stops changes. Never put secrets in it.

**Q. How do you revoke a JWT?** Hard by design. Use short expiry plus refresh tokens, or a revocation list checked on each request.

**Q. How do you version an API?** A path prefix (`/v1`) or a header. Add fields without breaking; never silently change meaning.

### Scenario
**Q. A customer's pen test shows user A can read user B's ticket by changing the ID.** That is broken object-level authorization. Check ownership on every read and write, filter by tenant in the query itself, add a test per endpoint, then review logs to learn whether it was abused and tell the customer.

**Q. Your AI endpoint takes 40 seconds and the gateway cuts it off.** Options: stream the answer; or accept the job, return 202 with a job ID, process in a worker, and let the client poll or receive a webhook. Also find where the time goes.

**Q. The same POST created two orders after a client retry.** Require an `Idempotency-Key` header, store it with a unique constraint, and return the first result for repeats.

## 9. Hands-on task

1. Replace the in-memory dict with PostgreSQL ([chapter 03](03-sql-postgresql.md)).
2. Add `Idempotency-Key` support to `POST /tickets`.
3. Add `POST /tickets/{id}/suggest-reply` that returns a fake suggestion. Keep the model behind a `Protocol` so tests use a fake.
4. Add tests for each. All earlier tests must still pass.

## Revision sheet

- Verbs: GET, POST, PUT, PATCH, DELETE. Codes: 200 201 204 400 401 403 404 409 422 429 500 502 503 504.
- Pydantic in, `response_model` out, `extra="forbid"`.
- `Depends` for auth, role, tenant, DB.
- Hash passwords (Argon2/bcrypt). JWT: signed, short, pinned algorithm.
- Authorization = role **and** ownership.
- Generic error to client, details to log.
- `def` for blocking, `async def` for awaitable.
- Test the failures, not only success.

## Key terms

| Term | Meaning |
|---|---|
| ASGI | Standard interface between async Python apps and servers |
| OpenAPI | Machine-readable API description |
| DTO / schema | Shape of data crossing the API |
| Bearer token | "Whoever holds this is allowed" credential |
| BOLA / IDOR | Accessing another user's object by changing an ID |
| CORS | Browser rule about which web origins may call you |
| Idempotency key | Client-chosen ID that makes retries safe |
