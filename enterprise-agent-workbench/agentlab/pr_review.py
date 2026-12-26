"""LangGraph demonstration of preparing a Slack review draft from a PR and CI report."""
import json
from pathlib import Path
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from .security import require_safe


class ReviewState(TypedDict, total=False):
    pr: dict
    findings: list[str]
    slack_draft: str


def review_graph():
    def validate(state: ReviewState):
        pr = state["pr"]
        require_safe(json.dumps(pr))
        if len(json.dumps(pr)) > 12000:
            raise ValueError("PR input exceeds the demonstration limit.")
        return {"pr": pr}

    def summarize(state: ReviewState):
        pr = state["pr"]
        # Deterministic baseline. Replace this node with an approved model for generated reviews.
        findings = ["Review trust-domain validation and the tests for cross-environment registration."]
        if pr["build"]["status"] != "passed":
            findings.append("CI requires attention. " + pr["build"]["summary"])
        return {"findings": findings}

    def draft(state: ReviewState):
        pr = state["pr"]
        message = f"PR #{pr['number']} in {pr['repository']}\n" + "\n".join(state["findings"])
        return {"slack_draft": message + "\nHuman reviewer decides whether to merge."}

    graph = StateGraph(ReviewState)
    graph.add_node("validate_input", validate)
    graph.add_node("summarize_ci", summarize)
    graph.add_node("draft_review", draft)
    graph.add_edge(START, "validate_input")
    graph.add_edge("validate_input", "summarize_ci")
    graph.add_edge("summarize_ci", "draft_review")
    graph.add_edge("draft_review", END)
    return graph.compile()


def main():
    fixture = Path(__file__).parents[1] / "data" / "pull_request.json"
    result = review_graph().invoke({"pr": json.loads(fixture.read_text())})
    print(result["slack_draft"])


if __name__ == "__main__":
    main()
