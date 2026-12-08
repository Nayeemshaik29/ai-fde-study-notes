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
