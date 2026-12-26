# Verification record

Verified locally on 26 December 2026 using Python 3.12 on macOS ARM64.

| Check | Observed result |
| --- | --- |
| Unit and regression tests | 30 passing cases |
| Semantic RAG | Nomic embeddings and FAISS retrieved source passages for a model-generated onboarding answer |
| Model-selected tool | Qwen3 1.7B called lookup_workload and summarized its returned record |
| Preference memory | Model invoked remember_response_style and saved detailed answers for the profile |
| Action proposal | Model invoked request_svid_rotation and created a pending request |
| Human approval | Engineer approval denied, separate approver accepted |
| Chat persistence | Browser refresh recovered the stored conversation and preference |
| Local startup | Restart script recognized the existing running agent |

The browser demonstration uses synthetic documents and profiles. Purchases and certificate rotation remain simulated external actions. Approvals update the local request record.

Live PostgreSQL/pgvector, Vault Transit, real OIDC/SharePoint/Confluence tenants, LangSmith and Slack integrations have not been exercised. Their adapters and deployment design are separate from the verified local chat.

The model can produce unsupported statements or omit inline citations. The UI exposes retrieved passages and executed tool results for inspection. Permission checks and proposal validation run outside the model.
