"""Show retrieval, graph checkpoints and user memory as separate steps."""
import tempfile
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver

from .graph import ask, build_graph, namespace
from .retrieval import FixtureEmbeddings, Retriever
from .security import Principal
from .store import Store


def main():
    employee = Principal("demo", "new-starter", ("employee",))
    engineer = Principal("demo", "on-call-engineer", ("employee", "engineer"))
    retriever = Retriever(FixtureEmbeddings())
    question = "Which repositories and access groups does the team use?"
    print("1. QUESTION")
    print(question)
    print("\n2. RETRIEVAL")
    print("The corpus is data/knowledge.json. Each record is a small, permissioned chunk.")
    for chunk in retriever.search(question, employee):
        print(f"  [{chunk.id}] {chunk.source}\n  {chunk.text}")
    print("\n3. AUTHORIZATION BEFORE RETRIEVAL")
    for person in [employee, engineer]:
        chunks = retriever.search("SVID rotation alert expiry SPIRE", person, limit=10)
        print(f"  {person.subject}: {[chunk.id for chunk in chunks]}")
    print("The employee cannot retrieve the engineering-only SVID runbook.")
    with tempfile.TemporaryDirectory(prefix="agent-walkthrough-") as directory:
        store = Store(str(Path(directory) / "preferences.db"))
        checkpoint_path = str(Path(directory) / "checkpoints.db")
        print("\n4. LANGGRAPH WORKFLOW")
        print("START -> retrieve -> answer -> END")
        with SqliteSaver.from_conn_string(checkpoint_path) as saver:
            graph = build_graph(employee, retriever, store, saver)
            result = ask(graph, employee, "interview-session", question)
            print(result["answer"])
        print("\n5. RESTORE THE SAVED WORKFLOW")
        with SqliteSaver.from_conn_string(checkpoint_path) as saver:
            graph = build_graph(employee, retriever, store, saver)
            config = {"configurable": {"thread_id": namespace(employee, "interview-session")}}
            state = graph.get_state(config).values
            print("  Recovered question:", state["question"])
            print("  Recovered source count:", len(state["sources"]))
        print("\n6. REMEMBER AN EXPLICIT USER PREFERENCE")
        store.remember(employee, "detailed")
        print("  Same person, a new conversation:", Store(store.path).recall(employee))
        print("  A different person:", store.recall(engineer))
        store.forget(employee)
        print("  After deleting the preference:", store.recall(employee))
    print("\nThe offline answer quotes retrieved text. Ollama mode adds model generation.")
    print("The current graph saves workflow state and does not replay chat history.")
    print("This walkthrough uses temporary databases and removes them when it finishes.")


if __name__ == "__main__":
    main()
