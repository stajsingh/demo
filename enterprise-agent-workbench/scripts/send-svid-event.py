"""Send a synthetic observation to the running loopback demo."""
import argparse
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
import uuid

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--workload", choices=["demo-api", "production-api"], default="demo-api")
parser.add_argument("--state", choices=["healthy", "issuance_failed", "rotation_due"], default="issuance_failed")
parser.add_argument("--detail", default="Synthetic alert: workload selector differs from the registration entry.")
args = parser.parse_args()
directory = Path(os.environ.get("DEMO_DATA_DIR", ".demo-state"))
token = os.getenv("DEMO_HOOK_TOKEN") or (directory / "hook-token").read_text().strip()
event = {"event_id":str(uuid.uuid4()), **vars(args)}
request = Request("http://127.0.0.1:8001/api/hooks/svid",data=json.dumps(event).encode(),
                  headers={"Content-Type":"application/json","Authorization":"Bearer "+token})
with urlopen(request, timeout=10) as response:
    print(response.read().decode())
