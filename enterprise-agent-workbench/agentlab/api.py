"""OpenAPI-compatible chat interface for a Copilot Studio custom connector."""
import os
from typing import Annotated
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from langgraph.checkpoint.sqlite import SqliteSaver
from pydantic import BaseModel, ConfigDict, Field

from .auth import authenticate
from .graph import ask, build_graph
from .retrieval import FixtureEmbeddings, Retriever
from .security import Principal
from .store import Store

app = FastAPI(title="Enterprise Agent Workbench", version="0.1.0")
bearer = HTTPBearer()


def caller(credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]) -> Principal:
    try:
        return authenticate(credentials.credentials)
    except KeyError:
        raise HTTPException(503, "OIDC configuration is required.") from None
    except Exception:
        raise HTTPException(401, "Token validation failed.") from None


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    thread: str = Field(min_length=1, max_length=100)
    question: str = Field(min_length=1, max_length=4000)


@app.post("/chat")
def chat(body: Question, principal: Annotated[Principal, Depends(caller)]):
    # Configure indexed tenant IDs to the verified issuer before using a live connector.
    store = Store(os.getenv("AGENT_STORE", "agent.db"))
    with SqliteSaver.from_conn_string(os.getenv("AGENT_CHECKPOINTS", "checkpoints.db")) as saver:
        graph = build_graph(principal, Retriever(FixtureEmbeddings()), store, saver)
        try:
            return ask(graph, principal, body.thread, body.question)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
