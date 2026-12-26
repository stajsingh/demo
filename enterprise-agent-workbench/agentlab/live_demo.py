"""Loopback-only interactive demonstration over synthetic identities and documents."""
import json
import os
from pathlib import Path
import secrets
import threading
from typing import Annotated, Literal
import uuid

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from langchain_core.messages import AIMessage, HumanMessage
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langgraph.checkpoint.sqlite import SqliteSaver
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .chat_agent import create_chat_agent, public_tool_events
from .graph import namespace
from .retrieval import Retriever
from .security import Principal, allowed, require_safe, sanitize
from .store import Store

app = FastAPI(title="Local enterprise agent demonstration")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
TOKEN = secrets.token_urlsafe(32)
MODEL = os.getenv("DEMO_MODEL", "qwen3:1.7b")
EMBED_MODEL = os.getenv("DEMO_EMBED_MODEL", "nomic-embed-text")
BASE_URL = "http://127.0.0.1:11434"
DATA_DIR = Path(os.getenv("DEMO_DATA_DIR", ".demo-state"))
PROFILES = {
    "employee": Principal("demo", "alex-employee", ("employee",)),
    "engineer": Principal("demo", "jordan-engineer", ("employee", "engineer")),
    "approver": Principal("demo", "sam-approver", ("employee", "approver")),
}
LOCK = threading.Lock()


class ChatInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    profile: Literal["employee", "engineer", "approver"]
    thread: uuid.UUID
    message_id: uuid.UUID
    question: str = Field(min_length=1, max_length=3000)


def authorize(request: Request, token: str | None):
    if not token or not secrets.compare_digest(token, TOKEN):
        raise HTTPException(403, "Open the local demo page first.")
    origin = request.headers.get("origin")
    if origin and origin not in {"http://127.0.0.1:8001", "http://localhost:8001", "http://testserver"}:
        raise HTTPException(403, "The demo accepts same-origin requests only.")


def store() -> Store:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return Store(str(DATA_DIR / "memory.db"))


@app.get("/", response_class=HTMLResponse)
def index():
    page = (Path(__file__).parent / "web" / "index.html").read_text()
    return HTMLResponse(page.replace("__DEMO_TOKEN__", TOKEN),
                        headers={"Cache-Control": "no-store",
                                 "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"})


@app.get("/api/info")
def info():
    return {"model": MODEL, "embedding_model": EMBED_MODEL,
            "scope": "Local demo with synthetic profiles and simulated external actions"}


@app.post("/api/chat")
def chat(body: ChatInput, request: Request,
         x_demo_token: Annotated[str | None, Header()] = None):
    authorize(request, x_demo_token)
    try:
        require_safe(body.question)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    if not LOCK.acquire(blocking=False):
        raise HTTPException(409, "Another response is being generated. Try again when it completes.")
    try:
        principal = PROFILES[body.profile]
        memory = store()
        retriever = Retriever(OllamaEmbeddings(model=EMBED_MODEL, base_url=BASE_URL))
        model = ChatOllama(model=MODEL, base_url=BASE_URL, temperature=0, reasoning=False,
                           num_ctx=8192, num_predict=700, client_kwargs={"timeout": 120})
        with SqliteSaver.from_conn_string(str(DATA_DIR / "checkpoints.db")) as saver:
            graph = create_chat_agent(principal, retriever, memory, saver, model, str(body.message_id))
            result = graph.invoke({"messages": [HumanMessage(content=body.question, id=str(body.message_id))]},
                                  {"configurable": {"thread_id": namespace(principal, str(body.thread))},
                                   "recursion_limit": 12})
        return {"answer": sanitize(str(result["messages"][-1].content)),
                "sources": result["evidence"], "tools": public_tool_events(result["messages"]),
                "response_style": memory.recall(principal)}
    except Exception as error:
        raise HTTPException(503, "The local model could not complete this turn. Confirm Ollama is running and both models are downloaded. "
                            + type(error).__name__) from error
    finally:
        LOCK.release()


@app.get("/api/requests")
def requests_list(profile: Literal["employee", "engineer", "approver"], request: Request,
                  x_demo_token: Annotated[str | None, Header()] = None):
    authorize(request, x_demo_token)
    principal = PROFILES[profile]
    query = "SELECT id,subject,payload,status,approver FROM requests WHERE tenant=?"
    args = [principal.tenant]
    if "approver" not in principal.roles:
        query += " AND subject=?"
        args.append(principal.subject)
    with store().connect() as db:
        rows = db.execute(query, args).fetchall()
    return {"requests": [{"id": r[0], "requester": r[1], "action": json.loads(r[2]),
                          "status": r[3], "approver": r[4]} for r in rows],
            "response_style": store().recall(principal)}


@app.get("/api/history")
def history(profile: Literal["employee", "engineer", "approver"], thread: uuid.UUID,
            request: Request, x_demo_token: Annotated[str | None, Header()] = None):
    authorize(request, x_demo_token)
    store()
    config = {"configurable": {"thread_id": namespace(PROFILES[profile], str(thread))}}
    with SqliteSaver.from_conn_string(str(DATA_DIR / "checkpoints.db")) as saver:
        saved = saver.get_tuple(config)
    messages = saved.checkpoint["channel_values"].get("messages", []) if saved else []
    return {"messages": [{"author": "You" if isinstance(m, HumanMessage) else "Agent",
                          "text": sanitize(str(m.content))}
                         for m in messages if isinstance(m, (AIMessage, HumanMessage)) and m.content]}


@app.post("/api/requests/{request_id}/approve")
def approve(request_id: str, profile: Literal["employee", "engineer", "approver"], request: Request,
            x_demo_token: Annotated[str | None, Header()] = None):
    authorize(request, x_demo_token)
    try:
        return store().approve(PROFILES[profile], request_id)
    except PermissionError as error:
        raise HTTPException(403, str(error)) from error


def main():
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8001)


if __name__ == "__main__":
    main()
