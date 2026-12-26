# Secrets, PII and payment data in an agent workflow

## Keep sensitive operations in a service

Give the model a business reference such as a customer record ID or saved payment token. A backend resolves that reference only after checking the user, purpose and requested operation. It obtains a short-lived secret from Vault at runtime and makes the approved downstream call. Return the minimum result, such as a request ID or payment authorization status.

The local purchasing example stores a synthetic payment token reference and records independent approval. It never accepts a card field. The optional Vault adapter shows a TLS-protected Transit encrypt call for backend data, separate from the model context.

## Proposed controls

| Data or capability | Design |
| --- | --- |
| API credentials | Vault workload authentication, narrowly scoped policy and short-lived delivery to the backend |
| Personal information | Classify source fields, restrict retrieval, minimize outputs and encrypt sensitive records |
| Payment card data | Prefer an established payment processor's tokenization boundary and return opaque references |
| CTM tokenization | Authenticate the backend using a dedicated certificate trust chain, scope the permitted operation and audit use |
| Workload identity | SPIFFE ID and short-lived X.509-SVID, with separate trust domains for each environment |
| User authorization | Verify caller identity, role and resource entitlement at each tool boundary |
| Memory | Retain explicit low-risk preferences with TTL; derive entitlements from the current source |
| Observability | Metrics and sanitized identifiers, with raw prompts and outputs suppressed |

Vault Transit supplies encryption services. Tokenization is a separate design choice; do not equate encryption with tokenization or PCI compliance. Vault Transform, Thales CTM or a payment processor may supply the required tokenization service depending on licensing and architecture. No live tokenization service or PCI certification is included here.

## Attacks and failure cases

Retrieved pages and tool results can contain prompt injection. The live agent can propose changes through an allowlisted tool set. Tool services validate role and workload scope independently. The model has no approval or external execution tool. It does not claim the model can always recognize a malicious instruction. Validate generated statements against source passages during evaluation.

Role filtering happens before FAISS indexing. In PostgreSQL, tenant and role predicates precede vector ordering in a parameterized query. A production database should also have a restricted service role, reviewed grants and row-level security where appropriate. A shared ANN index needs filtered-recall tests and a privacy review.

Regex checks block several common sensitive patterns in this example. They can miss unrecognized PII and can produce false positives. A production ingestion pipeline needs a policy-driven classifier, review workflow and controls for the full document lifecycle, including deletions.

Approvals bind to a stored action payload and a distinct authorized person. A production executor must recheck the resource state and authorization, enforce an expiry and handle exactly-once business effects with downstream idempotency and reconciliation.

The memory database and graph checkpointer require retention, deletion, backup and restore controls. Raw checkpoint state must not be exported to LangSmith. Synthetic test data are the only public content in this repository.

Read the [Vault Transit documentation](https://developer.hashicorp.com/vault/docs/secrets/transit) and [LangSmith trace privacy guide](https://docs.langchain.com/langsmith/mask-inputs-outputs) for the underlying platform controls.
