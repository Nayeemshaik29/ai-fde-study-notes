"""HTTP API.  Run: JWT_SECRET=... uvicorn kb.api:app --port 8000"""
import logging
from typing import Annotated

import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from kb.answer import answer
from kb.auth import verify
from kb.config import Settings
from kb.models import Models, OpenAICompatibleModels
from kb.store import Store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")        # a caller cannot smuggle in "groups"
    question: str = Field(min_length=3, max_length=500)


def create_app(settings: Settings | None = None, models: Models | None = None) -> FastAPI:
    settings = settings or Settings()
    models = models or OpenAICompatibleModels(settings)
    store = Store(settings.database_url, settings.schema)
    app = FastAPI(title="Knowledge assistant")
    bearer = HTTPBearer()

    def user(credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]) -> dict:
        try:
            return verify(settings.jwt_secret, credentials.credentials)
        except jwt.PyJWTError:
            raise HTTPException(401, "invalid token")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/ask")
    def ask(body: Ask, claims: Annotated[dict, Depends(user)]):
        try:
            return answer(body.question, claims.get("groups", []), store, models, settings.min_similarity)
        except Exception:
            logging.getLogger("kb").exception("ask failed")
            raise HTTPException(503, "assistant temporarily unavailable")

    return app


app = create_app()
