"""Local registration service and its delegated tool boundary."""
import json
import sqlite3
import time
import uuid
from dataclasses import dataclass

import jwt
from cryptography.hazmat.primitives.asymmetric import ec

from .tools import INVENTORY

ISSUER = "workbench-local-issuer"
AUDIENCE = "workbench-registration"
SIGNER = ec.generate_private_key(ec.SECP256R1())
READ = "registration.read"
REPAIR = "registration.reconcile"
SCHEMA = """
CREATE TABLE IF NOT EXISTS turn_receipts(
    tenant TEXT, human TEXT, thread TEXT, turn TEXT, question TEXT, response TEXT,
    PRIMARY KEY (tenant,human,thread,turn));
CREATE TABLE IF NOT EXISTS registrations (
    tenant TEXT, workload TEXT, selector TEXT, inventory_selector TEXT,
    PRIMARY KEY (tenant, workload));
INSERT OR IGNORE INTO registrations VALUES
    ('demo','demo-api','k8s:sa:demo-api-v1','k8s:sa:demo-api'),
    ('demo','production-api','k8s:sa:production-api','k8s:sa:production-api');
CREATE TABLE IF NOT EXISTS activity (
    id INTEGER PRIMARY KEY, tenant TEXT, human TEXT, agent TEXT, delegation TEXT,
    project TEXT, thread TEXT, turn TEXT, operation TEXT, workload TEXT, outcome TEXT,
    details TEXT, occurred REAL);
CREATE INDEX IF NOT EXISTS activity_turn ON activity(tenant,human,thread,turn);
"""


@dataclass
class Delegation:
    token: str
    agent: str

    @classmethod
    def issue(cls, principal, project, thread, turn):
        now = int(time.time())
        session = uuid.uuid5(uuid.NAMESPACE_URL, json.dumps([principal.tenant, principal.subject, thread]))
        agent = f"spiffe://workbench.invalid/agent/identity-assistant/{session}"
        scopes = [READ, REPAIR] if "engineer" in principal.roles else []
        claims = dict(iss=ISSUER, aud=AUDIENCE, sub=principal.subject, act={"sub":agent},
                      tenant=principal.tenant, project=project, thread=thread, turn=turn,
                      scope=scopes, jti=str(uuid.uuid4()), iat=now, exp=now+300)
        return cls(jwt.encode(claims, SIGNER, algorithm="ES256"), agent)

    def claims(self):
        return jwt.decode(self.token, SIGNER.public_key(), algorithms=["ES256"], audience=AUDIENCE,
                          issuer=ISSUER, options={"require":["exp","sub","act","jti","scope","tenant","thread","turn"]})


def record(db, claims, operation, workload, outcome, details):
    db.execute("INSERT INTO activity(tenant,human,agent,delegation,project,thread,turn,operation,workload,"
               "outcome,details,occurred) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
               (claims["tenant"],claims["sub"],claims["act"]["sub"],claims["jti"],claims["project"],
                claims["thread"],claims["turn"],operation,workload,outcome,json.dumps({**details, "scopes":claims["scope"], "expires":claims["exp"]}),time.time()))


def registration_tool(store, delegation, workload, operation):
    claims = delegation.claims()
    target = INVENTORY.get(workload, {})
    permitted = (operation in (READ, REPAIR) and operation in claims["scope"]
                 and claims["tenant"] == target.get("tenant")
                 and (operation == READ or target["cluster"] == "dev-a"))
    with store.connect() as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        if not permitted:
            record(db,claims,operation,workload,"denied",{"reason":"Human role, agent scope or environment policy denied access."})
        else:
            args = (claims["tenant"], workload)
            row = db.execute("SELECT selector,inventory_selector FROM registrations WHERE tenant=? AND workload=?",args).fetchone()
            before, desired = row
            result = {"before":before,"observed_selector":desired,"after":before}
            observation = db.execute("SELECT state,detail FROM observations WHERE workload=? ORDER BY received DESC LIMIT 1",
                                     (workload,)).fetchone()
            if operation == REPAIR:
                prior = db.execute("SELECT details FROM activity WHERE tenant=? AND human=? AND thread=? AND turn=? "
                                   "AND operation=? AND workload=? AND outcome IN ('repaired','already matched')",
                                   (claims["tenant"], claims["sub"], claims["thread"], claims["turn"],operation,workload)).fetchone()
                if prior:
                    return json.loads(prior[0])
                db.execute("UPDATE registrations SET selector=inventory_selector WHERE tenant=? AND workload=?",args)
                after = db.execute("SELECT selector FROM registrations WHERE tenant=? AND workload=?",args).fetchone()[0]
                if after != desired:
                    raise RuntimeError("Selector readback failed.")
                result.update(after=after,outcome="repaired" if before != after else "already matched")
            else:
                result["outcome"] = "read"
            result.update(workload=workload, **target)
            if observation:
                result.update(status=observation["state"], last_observation=observation["detail"])
            record(db,claims,operation,workload,result["outcome"],result)
            return result
    raise PermissionError("Registration operation outside the caller and agent's delegated scope.")
