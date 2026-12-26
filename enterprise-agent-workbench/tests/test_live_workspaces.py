import uuid

from fastapi.testclient import TestClient
from agentlab import live_demo
from agentlab.tools import propose_rotation


def test_status_and_project_memory_across_sessions(tmp_path, monkeypatch):
    monkeypatch.setattr(live_demo, "DATA_DIR", tmp_path)
    client = TestClient(live_demo.app, headers={"X-Demo-Token":live_demo.TOKEN})
    thread = str(uuid.uuid4())

    def chat(q, profile="engineer", project="GKE", session=None):
        response = client.post("/api/chat", json={"question":q,"profile":profile,"project":project,
                               "thread":session or thread,"message_id":str(uuid.uuid4())})
        response.raise_for_status()
        return response.json()

    request_id = propose_rotation(live_demo.PROFILES["engineer"],live_demo.store(),"demo-api","sample")
    assert "pending" in chat("Has the request been approved?")["answer"]
    assert client.post(f"/api/requests/{request_id}/approve?profile=approver").is_success
    reply = chat("Has the request been approved?")
    assert "approved by sam-approver" in reply["answer"] and not reply["sources"]
    assert request_id not in chat("Has the request been approved?",profile="employee")["answer"]
    chat("Remember for this project: Check dev-a first.")
    assert "dev-a" in chat("What is my project note?",session=str(uuid.uuid4()))["answer"]
    assert "dev-a" not in chat("What is my project note?",project="Payments",session=str(uuid.uuid4()))["answer"]
    assert "dev-a" not in chat("What is my project note?",profile="employee")["answer"]
    data = client.get("/api/workspace?profile=engineer&project=GKE").json()
    assert thread in [c["thread"] for c in data["chats"]]
    history = client.get(f"/api/history?profile=engineer&thread={thread}").json()
    assert any("approved by sam-approver" in m["text"] for m in history["messages"])


def test_hook_auth_and_duplicate_delivery(tmp_path, monkeypatch):
    monkeypatch.setattr(live_demo,"DATA_DIR",tmp_path)
    monkeypatch.setenv("DEMO_HOOK_TOKEN","fixture")
    client = TestClient(live_demo.app)
    event = dict(event_id=str(uuid.uuid4()),workload="demo-api",state="issuance_failed",detail="Synthetic selector mismatch")
    assert client.post("/api/hooks/svid",json=event).status_code == 403
    headers = {"Authorization":"Bearer fixture"}
    for _ in range(2):
        assert client.post("/api/hooks/svid",json=event,headers=headers).is_success
    assert client.post("/api/hooks/svid",json={**event,"state":"healthy"},headers=headers).status_code == 409
