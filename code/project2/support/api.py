"""Run: JWT_SECRET=... uvicorn support.api:create_app --factory --port 8000"""
import logging
import pathlib
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from support import audit
from support.agent import run_agent
from support.auth import verify
from support.config import Settings
from support.db import Database
from support.models import Models, OpenAICompatibleModels
from support.policy import PolicyIndex
from support.service import Refused, SupportService

POLICIES = pathlib.Path(__file__).parent.parent / "policies"


class Chat(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=1000)
    conversation_id: str = Field(default="main", pattern=r"^[A-Za-z0-9-]{1,40}$")


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approve: bool


def create_app(settings: Settings | None = None, models: Models | None = None) -> FastAPI:
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    audit.log.setLevel(logging.INFO)
    settings = settings or Settings()
    models = models or OpenAICompatibleModels(settings)
    db = Database(settings.db_path)
    db.seed()                                          # sample data only
    service, policy = SupportService(db), PolicyIndex(POLICIES, models)
    app = FastAPI(title="Support agent")
    bearer = HTTPBearer()

    def user(credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]) -> dict:
        try:
            return verify(settings.jwt_secret, credentials.credentials)
        except jwt.PyJWTError:
            raise HTTPException(401, "invalid token")

    def only(role: str):
        def check(claims: Annotated[dict, Depends(user)]) -> dict:
            if claims["role"] != role:
                audit.event(claims["sub"], f"endpoint:{role}", "blocked")
                raise HTTPException(403, "not allowed")
            return claims
        return check

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/chat")
    def chat(body: Chat, claims: Annotated[dict, Depends(only("customer"))]):
        me, conversation = claims["sub"], body.conversation_id
        with db.connect() as con:                      # history is kept by the server, per customer
            rows = con.execute("SELECT role, content FROM messages WHERE customer_id = ? AND conversation_id = ? "
                               "ORDER BY id DESC LIMIT 6", (me, conversation)).fetchall()
        history = [dict(r) for r in reversed(rows)]
        try:
            result = run_agent(me, body.message, history, service, policy, models)
        except Exception:
            logging.getLogger("support").exception("chat failed")
            raise HTTPException(503, "assistant temporarily unavailable")
        with db.connect() as con:
            con.executemany("INSERT INTO messages (customer_id, conversation_id, role, content) VALUES (?,?,?,?)",
                            [(me, conversation, "user", body.message),
                             (me, conversation, "assistant", result["reply"])])
        return result

    @app.get("/approvals")
    def approvals(claims: Annotated[dict, Depends(only("supervisor"))]):
        return service.pending_refunds()

    @app.post("/approvals/{refund_id}")
    def decide(refund_id: int, body: Decision, claims: Annotated[dict, Depends(only("supervisor"))]):
        try:
            result = service.decide_refund(claims["sub"], refund_id, body.approve)
        except Refused as reason:
            raise HTTPException(409, str(reason))
        audit.event(claims["sub"], "decide_refund", result["status"])
        return result

    return app
