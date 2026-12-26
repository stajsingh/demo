"""Small synthetic retrieval smoke set. Scores are not production quality claims."""
import json
import time
from pathlib import Path
from .retrieval import FixtureEmbeddings, Retriever
from .security import Principal

CASES = [
    ("repository owners", "repos"), ("new team onboarding access", "onboarding"),
    ("SVID rotation alert expiry", "svid"), ("laptop purchasing budget", "purchasing"),
    ("trust bundle SPIRE diagnostic", "svid"), ("saved payment instrument purchase", "purchasing"),
]


def main():
    retriever = Retriever(FixtureEmbeddings())
    principal = Principal("demo", "test-engineer", ("employee", "engineer"))
    results = []
    for question, expected in CASES:
        start = time.perf_counter()
        chunks = retriever.search(question, principal)
        results.append({"question": question, "expected": expected,
                        "retrieved": [c.id for c in chunks], "hit_at_3": expected in [c.id for c in chunks],
                        "latency_ms": round((time.perf_counter() - start) * 1000, 2)})
    report = {"mode": "synthetic token-hashing retrieval baseline", "cases": results,
              "hits": sum(c["hit_at_3"] for c in results), "total": len(results)}
    Path("results.local.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
