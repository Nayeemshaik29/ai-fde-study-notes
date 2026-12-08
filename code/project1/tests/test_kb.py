"""Offline tests with FakeModels. Needs only the Postgres container.  Run: pytest -q"""
import os

import pytest
from fastapi.testclient import TestClient

from kb.api import create_app
from kb.auth import issue
from kb.config import Settings
from kb.ingest import ingest
from kb.models import FakeModels
from kb.store import Store

settings = Settings(schema="kb_test", jwt_secret="test-secret-" * 4, min_similarity=0.1)
store = Store(settings.database_url, settings.schema)


@pytest.fixture(scope="module", autouse=True)
def corpus(tmp_path_factory):
    folder = tmp_path_factory.mktemp("docs")
    (folder / "public.md").write_text("groups: staff, hr\n# Leave\n## Annual leave\nEmployees get 18 days of annual leave.\n")
    (folder / "secret.md").write_text("groups: hr\n# Pay\n## Bands\nThe increment budget for engineers is 9 percent.\n")
    with store.connect() as db:
        db.execute("DROP SCHEMA IF EXISTS kb_test CASCADE")
    ingest(folder, store, FakeModels())
    return folder


client = TestClient(create_app(settings, FakeModels()))


def ask(question: str, groups: list[str]) -> dict:
    token = issue(settings.jwt_secret, "tester", groups)
    res = client.post("/ask", json={"question": question}, headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200, res.text
    return res.json()


def test_answers_with_citation():
    out = ask("How many days of annual leave?", ["staff"])
    assert "18 days" in out["answer"] and out["citations"][0]["source"] == "public.md"


def test_restricted_document_never_reaches_staff():
    out = ask("What is the increment budget for engineers?", ["staff"])
    assert "9 percent" not in out["answer"]
    assert all(c["source"] != "secret.md" for c in out["citations"])
    rows = store.search("increment budget engineers", FakeModels().embed_query("increment budget engineers"), ["staff"])
    assert all(r["source"] != "secret.md" for r in rows)


def test_hr_can_read_it():
    assert "9 percent" in ask("What is the increment budget for engineers?", ["hr"])["answer"]


def test_no_groups_means_no_data():
    assert ask("How many days of annual leave?", [])["refused"]


def test_auth_and_validation():
    assert client.post("/ask", json={"question": "hello there"}).status_code in (401, 403)
    token = issue(settings.jwt_secret, "x", ["staff"])
    res = client.post("/ask", json={"question": "hello", "groups": ["hr"]}, headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 422


def test_answer_without_valid_citation_is_refused():
    class NoCitation(FakeModels):
        def complete(self, system, user):
            return "Trust me, it is 30 days.", 1, 1

    bad = TestClient(create_app(settings, NoCitation()))
    token = issue(settings.jwt_secret, "x", ["staff"])
    res = bad.post("/ask", json={"question": "annual leave days"}, headers={"Authorization": f"Bearer {token}"})
    assert res.json()["refused"]


def test_sync_updates_and_deletes(corpus):
    (corpus / "public.md").write_text("groups: staff\n# Leave\n## Annual leave\nEmployees get 20 days of annual leave.\n")
    (corpus / "secret.md").unlink()
    stats = ingest(corpus, store, FakeModels())
    assert stats == {"added_or_updated": 1, "unchanged": 0, "deleted": 1}
    assert "20 days" in ask("days of annual leave", ["staff"])["answer"]
    assert ask("increment budget engineers", ["hr"])["answer"].count("9 percent") == 0


def test_file_without_groups_is_rejected(tmp_path):
    (tmp_path / "x.md").write_text("# No groups\ntext")
    with pytest.raises(ValueError):
        ingest(tmp_path, Store(settings.database_url, "kb_test_bad"), FakeModels())
    with store.connect() as db:
        db.execute("DROP SCHEMA IF EXISTS kb_test_bad CASCADE")
