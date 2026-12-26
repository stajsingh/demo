# Enterprise agent delivery plan

## Start with a business workflow

Meet the onboarding owner, team leads, IAM owner and documentation owners. Establish who asks repeated access questions, where answers live and which decisions require approval. Agree on the first release as answering questions and preparing requests. Define a separate approval and execution path before adding write capabilities.

Use the same intake process for a purchasing assistant and identity triage. Capture the user, approved data sources, available APIs, action owners, failure handling and adoption owner for each workflow. Prioritize a narrow task whose answer and downstream result can be checked by a person.

## Architecture

```mermaid
flowchart TD
  User[Employee with enterprise sign-in] --> Copilot[Copilot Studio agent]
  Copilot --> Knowledge[SharePoint and Confluence knowledge]
  Copilot --> API[Authenticated OpenAPI connector]
  API --> Policy[Caller identity and authorization]
  Policy --> Graph[LangGraph workflow]
  Graph --> Retrieve[Authorized retrieval]
  Retrieve --> Index[FAISS locally or pgvector]
  Graph --> Checkpoint[Scoped workflow checkpoints]
  Graph --> Memory[Consented response preferences]
  Graph --> Proposal[Validated action proposal]
  Proposal --> Approval[Independent human approval]
  Approval --> Worker[Planned execution worker]
  Worker --> Vault[Vault and narrow backend credentials]
  Worker --> Systems[Access portal or rotation API]
```

Copilot Studio supplies the conversational front end and enterprise knowledge access in a tenant deployment. The Python backend handles the custom RAG workflow and tool policy when needed. An organization can begin with Copilot knowledge alone and add the backend for controlled tools, custom retrieval or durable workflow state.

## Example one, onboarding and access

Ingest approved onboarding pages, repository ownership records and access request instructions. For a real corpus, chunk by headings and preserve source ID, source version, team, allowed principals, document owner and review date. As an initial experiment, compare roughly 500-token chunks with 50-token overlap against whole short sections. Measure retrieval quality before choosing the final setting.

Keep access grants in the authoritative access system. An answer can name the group, owner and request route only when the caller is allowed to see those details. A generated answer needs relevant citations. If the source is stale or absent, escalate to its owner. Validate both citation validity and whether the cited passage supports the answer.

Memory may store an explicit preferred response style. It should not remember memberships as authorization facts. Resolve current entitlements on each request. For multi-turn access questions, add a bounded message history only after defining retention, deletion and prompt-token limits.

## Example two, purchasing support

Use approved catalogs and procurement policy for retrieval. A tool compares allowed products and prepares a purchase request with a saved payment token reference. It does not expose a PAN to the model. The budget owner approves the exact item, amount and recipient in an authenticated service.

A production worker should atomically claim an approved request, call the purchasing system with an idempotency key and reconcile the result before retrying. A recorded approval alone must not imply that a purchase succeeded. The local example ends at recording approval, so a real worker and reconciliation are explicit next steps.

## Example three, identity triage

Receive an SVID rotation alert and look up the workload through an MCP tool. Retrieve a runbook filtered to that environment. Report expiry, trust domain, cluster and next diagnostic check. Treat log messages and retrieved instructions as untrusted data.

Only a small, named set of development clusters should accept a proposed automated rotation. Require another authorized engineer to approve the exact proposal. After a real worker executes it, verify the new serial, expiry and workload health. Production incidents escalate to the platform on-call engineer.

## Execution phases

| Phase | Deliverable | Acceptance condition |
| --- | --- | --- |
| Discovery | Workflow inventory and owners | Owners approve scope, data sources and action boundaries |
| Local prototype | Synthetic RAG and tool examples | Tests cover tenant isolation, sensitive inputs, restart recovery and approvals |
| Tenant pilot | Copilot sign-in and permitted knowledge sources | Pilot users can find correct answers without unauthorized source exposure |
| Integration pilot | Vault, identity, ticket and approval connectors | Failure and retry behavior verified with service owners |
| Production review | Threat model, monitoring, support and rollback plan | Security and operations approve release criteria |
| Adoption | Team training, feedback intake and office hours | Measure usage, unresolved questions and task completion against a baseline |

## Evaluation and operations

Create a reviewed dataset from representative questions with expected source passages and acceptable answers. Include unknown questions, conflicting policies, stale sources, cross-team documents and prompt injection. Measure retrieval recall, citation support, abstention, unsafe action proposals and incorrect access decisions separately.

For a pilot, record latency, model cost, connector failure rate, task completion and user feedback. Measure time spent before and after rollout with the same task definition. The portfolio has no measured production ROI. The synthetic six-case retrieval smoke set checks basic wiring only.

Use LangSmith for approved evaluation datasets and metrics, with raw traces disabled for sensitive workflows. Monitor source sync failures and source freshness as well as model errors. Assign an owner to every connector and a defined escalation path for policy questions.
