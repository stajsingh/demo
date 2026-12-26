"""Tools validate their own authorization and return minimum necessary fields."""
from .security import Principal
from .store import Store

INVENTORY = {
    "demo-api": {"tenant": "demo", "cluster": "dev-a", "status": "rotation_due",
                 "spiffe_id": "spiffe://dev.example.invalid/service/demo-api"},
    "production-api": {"tenant": "demo", "cluster": "prod-a", "status": "healthy",
                       "spiffe_id": "spiffe://prod.example.invalid/service/production-api"},
}
CATALOG = {"laptop-standard": {"price_usd": 1200, "payment_ref": "payment-token-demo-1"}}


def identity_lookup(principal: Principal, workload: str) -> dict:
    row = INVENTORY.get(workload)
    if "engineer" not in principal.roles or not row or row["tenant"] != principal.tenant:
        raise PermissionError("Workload lookup is outside the caller's scope.")
    return {"workload": workload, **row}


def propose_rotation(principal: Principal, store: Store, workload: str, nonce: str) -> str:
    row = identity_lookup(principal, workload)
    if row["cluster"] != "dev-a":
        raise PermissionError("The demonstration allows changes only in dev-a.")
    return store.propose(principal, nonce, {"kind": "svid_rotation", "workload": workload,
                                            "cluster": row["cluster"]})


def propose_purchase(principal: Principal, store: Store, item: str, nonce: str) -> str:
    if principal.tenant != "demo" or not set(principal.roles).intersection({"employee", "engineer"}):
        raise PermissionError("Purchasing is outside this caller's scope.")
    if item not in CATALOG:
        raise ValueError("Choose an approved catalog item.")
    return store.propose(principal, nonce, {"kind": "purchase", "item": item, **CATALOG[item]})
