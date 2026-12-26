import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.sqlite import SqliteSaver
from agentlab.api import app
from agentlab.graph import ask, build_graph
from agentlab.pr_review import review_graph
from agentlab.retrieval import FixtureEmbeddings, Retriever
from agentlab.security import Principal
from agentlab.store import Store


def test_api_rejects_unauthenticated_calls():
    response = TestClient(app).post("/chat", json={"thread": "one", "question": "access"})
    assert response.status_code in {401, 403}


def test_client_cannot_supply_its_own_roles():
    from agentlab.api import Question
    with pytest.raises(ValueError):
        Question(thread="one", question="access", roles=["approver"])


def test_generated_response_requires_known_citation(tmp_path):
    class BadCitation:
        def invoke(self, messages):
            return SimpleNamespace(content="Claim [invented-source]")
    principal = Principal("demo", "engineer", ("engineer",))
    with SqliteSaver.from_conn_string(str(tmp_path / "graph.db")) as saver:
        graph = build_graph(principal, Retriever(FixtureEmbeddings()),
                            Store(str(tmp_path / "store.db")), saver, BadCitation())
        result = ask(graph, principal, "one", "SVID rotation")
    assert "lacked valid source citations" in result["answer"]


def test_pr_build_failure_is_in_review_draft():
    fixture = Path(__file__).parents[1] / "data" / "pull_request.json"
    result = review_graph().invoke({"pr": json.loads(fixture.read_text())})
    assert "CI requires attention" in result["slack_draft"]
    assert "Human reviewer decides" in result["slack_draft"]


def test_pr_secrets_are_rejected_before_drafting():
    with pytest.raises(ValueError):
        review_graph().invoke({"pr": {"diff_summary": "Bearer synthetic.jwt.value"}})
