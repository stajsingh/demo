"""Portfolio code using synthetic enterprise records."""
import os

# Even when tracing is enabled by the host, suppress raw inputs and outputs.
os.environ["LANGSMITH_HIDE_INPUTS"] = "true"
os.environ["LANGSMITH_HIDE_OUTPUTS"] = "true"
