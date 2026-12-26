"""Explicit safe telemetry. Application payloads and checkpoints stay local."""
from langsmith import Client


def report_metrics(case_id: str, retrieved: int, latency_ms: float):
    client = Client(hide_inputs=True, hide_outputs=True)
    client.create_run(name="synthetic-evaluation", run_type="chain", inputs={},
                      outputs={}, extra={"metadata": {"case_id": case_id,
                      "retrieved_count": retrieved, "latency_ms": latency_ms}})
