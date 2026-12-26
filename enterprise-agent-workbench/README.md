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
