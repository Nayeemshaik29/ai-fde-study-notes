import os

import psycopg
from fastapi import FastAPI, HTTPException

app = FastAPI()
DSN = os.environ["DATABASE_URL"]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/visits")
def visit():
    try:
        with psycopg.connect(DSN, connect_timeout=3) as db:
            db.execute("CREATE TABLE IF NOT EXISTS visits (id bigserial PRIMARY KEY)")
            db.execute("INSERT INTO visits DEFAULT VALUES")
            return {"visits": db.execute("SELECT count(*) FROM visits").fetchone()[0]}
    except psycopg.OperationalError:
        raise HTTPException(503, "database unavailable")
