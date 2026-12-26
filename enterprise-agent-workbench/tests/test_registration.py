import uuid
from fastapi.testclient import TestClient

from agentlab import live_demo


def test_delegated_repair_and_audit(tmp_path, monkeypatch):
    monkeypatch.setattr(live_demo, "DATA_DIR", tmp_path)
    client = TestClient(live_demo.app, headers={"X-Demo-Token":live_demo.TOKEN})
    thread = str(uuid.uuid4())

    def chat(text, profile="engineer", turn=None):
        response = client.post("/api/chat", json=dict(profile=profile, thread=thread,
                               message_id=turn or str(uuid.uuid4()),question=text))
        response.raise_for_status()
        return response.json()

    lookup = chat("Use the lookup_workload tool to check the current certificate status for demo-api.")
    turn = str(uuid.uuid4())
    fixed = chat("fix registration entry",turn=turn)
    assert "from k8s:sa:demo-api-v1 to k8s:sa:demo-api" in fixed["answer"]
    assert fixed["actor"] == lookup["actor"]
    assert fixed["receipts"][0]["outcome"] == "repaired"
    assert chat("fix registration entry",turn=turn)["answer"] == fixed["answer"]
    assert "already matches" in chat("fix it")["answer"]
    assert "matches workload inventory" in chat("Check status of demo-api")["answer"]
    assert "Access denied" in chat("repair registration entry for production-api")["answer"]
    assert "Access denied" in chat("fix registration entry for demo-api",profile="employee")["answer"]
    assert client.get("/api/activity?profile=engineer").status_code == 403
    records = client.get("/api/activity?profile=approver").json()["events"]
    repaired = [e for e in records if e["outcome"]=="repaired"]
    assert len(repaired)==1
    event=repaired[0]
    assert event["turn"]==turn and event["thread"]==thread and event["human"]=="jordan-engineer"
    assert event["agent"]==fixed["actor"]["agent"] and event["details"]["after"]=="k8s:sa:demo-api"
    assert len([e for e in records if e["outcome"]=="denied"])==2
