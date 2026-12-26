"""Run all three examples without model credentials or enterprise network access."""
import argparse
import json
import os

# Checkpoint contents may include authorized retrieved text. Do not export them as traces.
os.environ["LANGSMITH_TRACING"] = "false"

from langgraph.checkpoint.sqlite import SqliteSaver
from .graph import ask, build_graph
from .retrieval import FixtureEmbeddings, Retriever
from .security import Principal
from .store import Store
from .tools import propose_purchase, propose_rotation


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["offline", "ollama"], default="offline")
    args = parser.parse_args()
    embeddings = FixtureEmbeddings()
    model = None
    if args.model == "ollama":
        from langchain_ollama import OllamaEmbeddings, ChatOllama
        embeddings = OllamaEmbeddings(model=os.environ["OLLAMA_EMBED_MODEL"])
        model = ChatOllama(model=os.environ["OLLAMA_CHAT_MODEL"], temperature=0)
    store = Store("agent.db")
    engineer = Principal("demo", "new-engineer", ("employee", "engineer"))
    reviewer = Principal("demo", "platform-owner", ("approver",))
    store.remember(engineer, "concise")
    with SqliteSaver.from_conn_string("checkpoints.db") as saver:
        graph = build_graph(engineer, Retriever(embeddings), store, saver, model)
        for question in ["Which repositories and access groups does the team use?",
                         "How do I request a laptop purchase?", "How do I investigate an SVID rotation alert?"]:
            print(json.dumps(ask(graph, engineer, "onboarding", question), indent=2))
    purchase = propose_purchase(engineer, store, "laptop-standard", "demo-purchase-v1")
    rotation = propose_rotation(engineer, store, "demo-api", "demo-rotation-v1")
    print(json.dumps({"purchase": store.approve(reviewer, purchase),
                      "rotation": store.approve(reviewer, rotation),
                      "execution": "Recorded approvals only; external changes are simulated."}, indent=2))


if __name__ == "__main__":
    main()
