"""Loopback-only interactive demonstration over synthetic identities and documents."""
from functools import lru_cache
import time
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
from .registration import Delegation, record

app = FastAPI(title="Local enterprise agent demonstration")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
TOKEN = secrets.token_urlsafe(32)
PROVIDER = os.getenv("DEMO_PROVIDER", "ollama")
MODEL = os.getenv("DEMO_MODEL", "gpt-5-mini" if PROVIDER == "openai" else "qwen3:1.7b")
EMBED_MODEL = os.getenv("DEMO_EMBED_MODEL", "nomic-embed-text")
BASE_URL = "http://127.0.0.1:11434"
DATA_DIR = Path(os.getenv("DEMO_DATA_DIR", ".demo-state"))
PROFILES = {
    "employee": Principal("demo", "alex-employee", ("employee",)),
    "engineer": Principal("demo", "jordan-engineer", ("employee", "engineer")),
    "approver": Principal("demo", "sam-approver", ("employee", "approver", "audit_reader")),
}
LOCK = threading.Lock()


class ChatInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    profile: Literal["employee", "engineer", "approver"]
    project: str = Field(default="General", min_length=1, max_length=60, pattern=r"^[A-Za-z0-9 _.-]+$")
    thread: uuid.UUID
    message_id: uuid.UUID
    question: str = Field(min_length=1, max_length=3000)


def authorize(request: Request, token: str | None):
    if not token or not secrets.compare_digest(token, TOKEN):
        raise HTTPException(403, "Open the local demo page first.")
    origin = request.headers.get("origin")
    if origin and origin != str(request.base_url).rstrip("/"):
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


@lru_cache(maxsize=1)
def live_retriever():
    return Retriever(OllamaEmbeddings(model=EMBED_MODEL, base_url=BASE_URL))


@app.get("/api/info")
def info():
    return {"provider": PROVIDER, "model": MODEL, "embedding_model": EMBED_MODEL,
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
        try:
            memory.register_chat(principal, body.thread, body.project, body.question)
        except ValueError as error:
            raise HTTPException(409, str(error)) from error
        key = (principal.tenant, principal.subject, str(body.thread), str(body.message_id))
        with memory.connect() as db:
            cached = db.execute("SELECT question,response FROM turn_receipts WHERE tenant=? AND human=? AND thread=? AND turn=?", key).fetchone()
        if cached:
            if cached[0] != body.question:
                raise HTTPException(409, "Turn ID already used for a different message.")
            return json.loads(cached[1])
        retriever = live_retriever()
        if PROVIDER == "openai":
            from langchain_openai import ChatOpenAI
            model = ChatOpenAI(model=MODEL, timeout=90, max_retries=1)
        elif PROVIDER == "ollama":
            model = ChatOllama(model=MODEL, base_url=BASE_URL, temperature=0, reasoning=False,
                           num_ctx=8192, num_predict=700, client_kwargs={"timeout": 120})
        else:
            raise HTTPException(503, "Unknown DEMO_PROVIDER. Choose ollama or openai.")
        delegation = Delegation.issue(principal,body.project,str(body.thread),str(body.message_id))
        with SqliteSaver.from_conn_string(str(DATA_DIR / "checkpoints.db")) as saver:
            graph = create_chat_agent(principal, retriever, memory, saver, model, str(body.message_id), memory.project_note(principal, body.project), body.project, delegation)
            result = graph.invoke({"messages": [HumanMessage(content=body.question, id=str(body.message_id))]},
                                  {"configurable": {"thread_id": namespace(principal, str(body.thread))},
                                   "recursion_limit": 12})
        events = public_tool_events(result["messages"])
        with memory.connect() as db:
            receipts = db.execute("SELECT operation,outcome,workload FROM activity WHERE tenant=? AND human=? AND thread=? AND turn=? ORDER BY id",
                                  (principal.tenant,principal.subject,str(body.thread),str(body.message_id))).fetchall()
            record(db,delegation.claims(),"chat.response","","completed",{"model_tools":[e["tool"] for e in events]})
            response = {"actor": {"agent":delegation.agent,"human":principal.subject}, "receipts":[dict(operation=r[0],outcome=r[1],workload=r[2]) for r in receipts], "answer": sanitize(str(result["messages"][-1].content)),
                "sources": result["evidence"], "tools": public_tool_events(result["messages"]),
                "response_style": memory.recall(principal)}
            db.execute("INSERT INTO turn_receipts VALUES (?,?,?,?,?,?)", (*key,body.question,json.dumps(response)))
        return response
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(503, "The agent could not complete this turn. Check the selected provider and local embedding service. "
                            + type(error).__name__) from error
    finally:
        LOCK.release()


@app.get("/api/requests")
def requests_list(profile: Literal["employee", "engineer", "approver"], request: Request,
                  x_demo_token: Annotated[str | None, Header()] = None):
    authorize(request, x_demo_token)
    principal = PROFILES[profile]
    return {"requests": store().visible_requests(principal), "response_style": store().recall(principal)}


Profile = Literal["employee", "engineer", "approver"]


@app.get("/api/activity")
def activity(profile: Profile, request: Request, before: int | None = None,
             x_demo_token: Annotated[str | None, Header()] = None):
    authorize(request, x_demo_token)
    viewer = PROFILES[profile]
    if "audit_reader" not in viewer.roles:
        raise HTTPException(403, "Audit reader role required.")
    import sqlite3
    with store().connect() as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("SELECT * FROM activity WHERE tenant=? AND (? IS NULL OR id<?) ORDER BY id DESC LIMIT 50",
                          (viewer.tenant,before,before)).fetchall()
    return {"events":[{**dict(row),"details":json.loads(row["details"])} for row in rows]}


@app.get("/api/workspace")
def workspace(profile: Profile, project: str, request: Request, x_demo_token: Annotated[str | None, Header()] = None):
    authorize(request, x_demo_token)
    user = PROFILES[profile]
    data = store()
    with data.connect() as db:
        rows = db.execute("SELECT thread,title,project FROM chats WHERE tenant=? AND subject=? ORDER BY updated DESC",
                          (user.tenant, user.subject)).fetchall()
        projects = db.execute("SELECT project FROM project_notes WHERE tenant=? AND subject=?",
                              (user.tenant,user.subject)).fetchall()
    return {"chats": [dict(thread=r[0],title=r[1],project=r[2]) for r in rows],
            "projects": sorted({r[2] for r in rows} | {r[0] for r in projects} | {"General"}),
            "note": data.project_note(user, project)}


class Note(BaseModel):
    profile: Profile
    project: str = Field(min_length=1,max_length=60,pattern=r"^[A-Za-z0-9 _.-]+$")
    note: str = Field(max_length=600)


@app.put("/api/project-note")
def save_note(body: Note, request: Request, x_demo_token: Annotated[str | None, Header()] = None):
    authorize(request, x_demo_token)
    try:
        require_safe(body.note)
    except ValueError as error:
        raise HTTPException(422,str(error)) from error
    user = PROFILES[body.profile]
    store().save_note(user,body.project,body.note)
    return {"saved": True}


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: uuid.UUID
    workload: Literal["demo-api", "production-api"]
    state: Literal["healthy", "rotation_due", "issuance_failed"]
    detail: str = Field(min_length=1,max_length=240)


@app.post("/api/hooks/svid")
def observe(body: Observation, authorization: Annotated[str | None, Header()] = None):
    key = os.getenv("DEMO_HOOK_TOKEN")
    if not key or not secrets.compare_digest(authorization or "", "Bearer " + key):
        raise HTTPException(403, "A configured hook credential is required.")
    try:
        require_safe(body.detail)
    except ValueError as error:
        raise HTTPException(422,str(error)) from error
    fields = (str(body.event_id),body.workload,body.state,body.detail)
    with store().connect() as db:
        db.execute("INSERT OR IGNORE INTO observations VALUES (?,?,?,?,?)", (*fields,time.time()))
        if db.execute("SELECT event_id,workload,state,detail FROM observations WHERE event_id=?",fields[:1]).fetchone() != fields:
            raise HTTPException(409,"This event ID already identifies a different observation.")
    return {"recorded": True}


@app.get("/api/history")
def history(profile: Literal["employee", "engineer", "approver"], thread: uuid.UUID,
            request: Request, x_demo_token: Annotated[str | None, Header()] = None):
    authorize(request, x_demo_token)
    store()
    config = {"configurable": {"thread_id": namespace(PROFILES[profile], str(thread))}}
    with SqliteSaver.from_conn_string(str(DATA_DIR / "checkpoints.db")) as saver:
        saved = saver.get_tuple(config)
    messages = saved.checkpoint["channel_values"].get("messages", []) if saved else []
    user = PROFILES[profile]
    with store().connect() as db:
        receipts = {turn:json.loads(data) for turn,data in db.execute(
            "SELECT turn,response FROM turn_receipts WHERE tenant=? AND human=? AND thread=?",
            (user.tenant,user.subject,str(thread)))}
    transcript = []
    turn = None
    for message in messages:
        if isinstance(message,HumanMessage):
            turn = receipts.get(message.id)
            transcript.append({"author":"You","text":sanitize(str(message.content))})
        elif isinstance(message,AIMessage) and message.content:
            entry = {"author":"Agent","text":sanitize(str(message.content))}
            if turn and entry["text"] == turn["answer"]:
                entry.update(author="Identity assistant · for " + user.subject,
                             actor=turn["actor"],receipts=turn["receipts"])
            transcript.append(entry)
    return {"messages":transcript}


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
    if not os.getenv("DEMO_HOOK_TOKEN"):
        DATA_DIR.mkdir(exist_ok=True, parents=True)
        credential = DATA_DIR / "hook-token"
        try:
            with os.fdopen(os.open(credential, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
                f.write(secrets.token_urlsafe(32))
        except FileExistsError:
            pass
        os.environ["DEMO_HOOK_TOKEN"] = credential.read_text().strip()
    uvicorn.run(app, host="127.0.0.1", port=8001)


if __name__ == "__main__":
    main()
