# Enterprise Agent Workbench

A working local chat agent for onboarding, access questions and workload identity triage.

## Run the interactive demo

The agent uses local model generation, semantic retrieval and model-selected tools. It displays retrieved passages and executed tool results, retains chat history and response preferences, and records proposed changes for independent approval. All identities, documents and external actions are synthetic.

Install Python 3.12 and [Ollama](https://ollama.com/download), then run these commands.

```bash
git clone https://github.com/stajsingh/demo.git
cd demo/enterprise-agent-workbench
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock.txt
bash scripts/start-demo.sh
```

Open **http://127.0.0.1:8001** on the same computer. Keep the terminal running. The script starts Ollama when needed, downloads Qwen3 1.7B and Nomic embeddings, and starts the chat service. Ctrl+C stops the application and any Ollama process that the script itself started.

On an existing checkout, update the files before running the script. The current workspace already has its Python environment and models installed.

## Try it

- Ask which repositories the team owns and which access group is needed.
- Ask for the current certificate status of `demo-api`.
- Ask the agent to remember detailed answers, then start a new chat.
- Ask it to create a proposed SVID rotation request.
- Switch from Jordan to Sam to approve the request.
- Refresh the page to see the recovered conversation and saved preference.

See [the live demo guide](docs/live-demo.md) for the execution graph and implementation details.

## How it works

LangChain interfaces connect the local model, embeddings and tools. LangGraph controls a retrieval → model → tool → model loop, with SQLite checkpoints. FAISS searches the documents permitted for each synthetic profile. Tools independently check workload scope and record changes with idempotency keys. The agent cannot approve requests.

The UI uses deliberately selectable synthetic profiles. The loopback service is suitable for demonstrating this corpus locally. A deployed enterprise application needs verified user identity, source connector permissions, operational controls and an approved execution service.

## Other entry points

These examples run from the project directory and print their results.

```bash
.venv/bin/python -m agentlab.walkthrough
.venv/bin/python -m agentlab.demo
.venv/bin/python -m agentlab.pr_review
.venv/bin/python -m pytest -q
```

The offline demonstrations use token-hashing embeddings and quoted source text. The interactive chat uses actual local embeddings and generated responses. Synthetic source URLs ending in `.example.invalid` label the local JSON records.

The OIDC API example remains at `agentlab.api`. Start it separately with `python -m uvicorn agentlab.api:app --host 127.0.0.1 --port 8000` and open `http://127.0.0.1:8000/docs`. Its chat endpoint requires a valid OIDC token and tenant configuration.

## Storage and optional integrations

`.demo-state/` holds the interactive demo's checkpoints, preferences and requests and is ignored by Git. The prompt includes the four latest user turns and their associated messages. Checkpoint storage retains the full conversation. Response preferences expire after 30 days.

Optional code demonstrates pgvector retrieval, Vault Transit encryption, a read-only MCP server and LangSmith metrics. PostgreSQL, Vault and LangSmith integrations have separate configuration requirements. They have not been verified against live enterprise services.

## Technical documentation

- [Interactive demo](docs/live-demo.md)
- [Architecture and delivery plan](docs/delivery-plan.md)
- [Secrets and data protection](docs/data-protection.md)
- [Verification record](docs/verification.md)

## References

The implementation uses original code and synthetic data. The supplied [Persistent Agent sample](https://github.com/langchain-samples/Persistent-Agent) and [shopping assistant workshop](https://github.com/langchain-samples/shopping-assistant-agent) informed the use cases.

- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [LangSmith trace privacy](https://docs.langchain.com/langsmith/mask-inputs-outputs)
- [Vault Transit](https://developer.hashicorp.com/vault/docs/secrets/transit)

## Demonstrate a live SVID investigation

1. Open the local page as Jordan. Create a project named **GKE identity**. Send `Remember for this project: The sample cluster is dev-a.` Start a new chat in the same project and ask `What is my project context?` The project note is scoped to the selected profile. Edit or clear it in the Project memory panel. Reopen a prior chat from the Conversation menu.
2. From the project directory run `.venv/bin/python scripts/send-svid-event.py`. The loopback webhook authenticates the sender, validates the synthetic workload and stores the observation in SQLite. Repeat deliveries with the same event ID and payload are idempotent. Ask Jordan to look up the current certificate status for demo-api and expand the lookup tool result.
3. Ask Jordan to propose a rotation for demo-api. Switch to Sam and approve the matching ID. Return to Jordan’s conversation and ask **Has the request been approved?** The answer reads the current change register. It can also look up the full request ID. Approval records a decision locally. Issuance at a CA is simulated.
4. Ask about SVID rotation diagnostics. Nomic embeddings and an in-process FAISS index retrieve synthetic inventory and runbooks visible to the profile. Indexes are cached per permitted set of documents. The live observation and approval register supply operational state.

For an optional OpenAI API model, install `langchain-openai>=1,<2` in the virtual environment. Configure `OPENAI_API_KEY` outside the repository, stop the existing server, then run `DEMO_PROVIDER=openai DEMO_MODEL=gpt-5-mini bash scripts/start-demo.sh`. This sends chat context to the API; embeddings stay local. The default uses Ollama for both. A ChatGPT desktop sign-in and an API credential are separate.

This is a single-user, loopback demonstration with selectable synthetic identities. Keep it local. The webhook credential is created in the ignored state directory with owner-only permissions, or you can supply DEMO_HOOK_TOKEN. Model status summaries are snapshots at the time of each turn. Real deployments need verified user sessions, tenant-aware event publishers, managed secret storage and an execution service.

## Walk through a delegated registration repair

Select Jordan and ask **Check the current certificate status for demo-api**, then **Fix registration entry**. The local registration service compares the stored Kubernetes service-account selector with its inventory fixture, writes the correction and reads the row back in the same transaction as the audit record. Repeating the command reports that the entry already matches. A production workload and an employee profile are outside the repair scope. Certificate issuance is a separate observation from the webhook.

Expand **Agent identity and actions** on the reply. Switch to **Sam · approver / audit admin** and open **Admin activity**. The ledger records the human subject, session-specific agent URI, delegation ID and expiry, action, workload, policy outcome, before and after values, and chat correlation IDs. Direct human approvals are labeled separately. No bearer token is displayed. Historical events start when this version is installed.

The local issuer signs five-minute ES256 delegation JWTs with a process-local key. The registration service verifies the audience and signature and enforces role-derived scopes and the development-environment restriction. The identities and selectors are fixtures. The demo writes to SQLite; it does not connect to a SPIRE server, attest a human login, issue an X.509 SVID, or contact an OPA deployment.
