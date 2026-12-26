import uuid
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.sqlite import SqliteSaver

from agentlab.chat_agent import create_chat_agent, public_tool_events
from agentlab.graph import namespace
from agentlab.retrieval import FixtureEmbeddings, Retriever
from agentlab.security import Principal
from agentlab.store import Store
from agentlab import live_demo


class ToolCallingModel:
    def __init__(self, tool_name, args):
        self.tool_name = tool_name
        self.args = args

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        if isinstance(messages[-1], ToolMessage):
            return AIMessage(content="The tool returned its result.")
        return AIMessage(content="", tool_calls=[{"id": "call-one", "name": self.tool_name,
                                                 "args": self.args, "type": "tool_call"}])


def run_tool(tmp_path, principal, tool, args):
    store = Store(str(tmp_path / "memory.db"))
    with SqliteSaver.from_conn_string(str(tmp_path / "graph.db")) as saver:
        graph = create_chat_agent(principal, Retriever(FixtureEmbeddings()), store, saver,
                                  ToolCallingModel(tool, args), "request-one")
        result = graph.invoke({"messages": [HumanMessage(content="Please use the requested tool.")]},
                              {"configurable": {"thread_id": namespace(principal, "one")}})
    return result, store


def test_model_can_execute_read_only_tool(tmp_path):
    principal = Principal("demo", "engineer", ("engineer",))
    result, _ = run_tool(tmp_path, principal, "lookup_workload", {"workload": "demo-api"})
    events = public_tool_events(result["messages"])
    assert events[0]["tool"] == "lookup_workload"
    assert "rotation_due" in events[0]["result"]


def test_tool_authorization_blocks_employee(tmp_path):
    principal = Principal("demo", "employee", ("employee",))
    result, _ = run_tool(tmp_path, principal, "lookup_workload", {"workload": "demo-api"})
    assert "outside the caller" in public_tool_events(result["messages"])[0]["result"]


def test_model_memory_tool_saves_preference(tmp_path):
    principal = Principal("demo", "engineer", ("engineer",))
    _, store = run_tool(tmp_path, principal, "remember_response_style", {"style": "detailed"})
    assert store.recall(principal) == "detailed"


def test_demo_api_requires_page_token():
    response = TestClient(live_demo.app).get("/api/requests?profile=engineer")
    assert response.status_code == 403


def test_demo_api_rejects_cross_origin():
    response = TestClient(live_demo.app).get("/api/requests?profile=engineer",
        headers={"X-Demo-Token": live_demo.TOKEN, "Origin": "https://untrusted.example"})
    assert response.status_code == 403


def test_chat_history_is_scoped_to_profile(tmp_path, monkeypatch):
    monkeypatch.setattr(live_demo, "DATA_DIR", tmp_path)
    principal = live_demo.PROFILES["engineer"]
    thread = uuid.uuid4()
    store = Store(str(tmp_path / "memory.db"))
    with SqliteSaver.from_conn_string(str(tmp_path / "checkpoints.db")) as saver:
        graph = create_chat_agent(principal, Retriever(FixtureEmbeddings()), store, saver,
                                  ToolCallingModel("lookup_workload", {"workload": "demo-api"}), "one")
        graph.invoke({"messages": [HumanMessage(content="Check demo-api.")]},
                     {"configurable": {"thread_id": namespace(principal, str(thread))}})
    client = TestClient(live_demo.app)
    headers = {"X-Demo-Token": live_demo.TOKEN}
    own = client.get(f"/api/history?profile=engineer&thread={thread}", headers=headers).json()
    other = client.get(f"/api/history?profile=employee&thread={thread}", headers=headers).json()
    assert own["messages"][0]["text"] == "Check demo-api."
    assert other["messages"] == []
