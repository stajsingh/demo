# Interactive local agent

Start the service from the project directory with `bash scripts/start-demo.sh`, then open http://127.0.0.1:8001 on the same computer.

The application uses the Qwen3 1.7B model through Ollama for generated responses and tool selection. Nomic embeddings and FAISS supply semantic retrieval over the synthetic corpus. LangGraph checkpoints retain conversation messages in `.demo-state/checkpoints.db`. A separate SQLite store retains an explicit response preference and proposed changes.

## Try the workflow

1. As Jordan, ask which repositories the team owns and what access group is required. Inspect the source passages in the right panel.
2. Ask for the current certificate status of `demo-api`. Expand the executed tool result and compare it with the answer.
3. Ask the agent to remember detailed answers. The memory panel updates after the tool runs. Start a new conversation and inspect the same saved preference.
4. Request a proposed SVID rotation for `demo-api`. The server validates the workload and records a pending request.
5. Attempt approval as Jordan to see the role check. Switch to Sam and approve the pending request.
6. Switch back to Jordan and refresh the page. The conversation is restored from checkpoints. The request and preference remain in the database.

## Execution graph

```mermaid
flowchart LR
  Start[User message] --> Retrieve[Permitted semantic retrieval]
  Retrieve --> Agent[Local language model]
  Agent -->|tool call| Tools[Validate and run tool]
  Tools --> Agent
  Agent -->|final answer| End[Chat response]
```

The available tools search documents, look up workload records, remember response style and prepare rotation or laptop requests. They validate the supplied profile's scope independently of the model. External infrastructure and purchase execution remain simulated. Approval changes the synthetic request record only.

## Local scope

The service binds to loopback. A page token, same-origin checks and trusted-host middleware protect its local API from casual cross-origin invocation. The profile selector deliberately simulates identities. It is not an enterprise authentication mechanism. The separate `agentlab.api` service remains an OIDC integration example.

The model sees at most the four most recent user turns and their associated assistant/tool messages, plus retrieved context. Full checkpoint records can outlive that prompt window. Deleting a remembered preference does not delete checkpoint history. Use synthetic content for this demonstration.

## Files to inspect

- `agentlab/chat_agent.py` defines the agent/tool loop and bounded prompt history.
- `agentlab/live_demo.py` serves the UI and validates API requests.
- `agentlab/web/index.html` renders chat, tool results, sources and requests.
- `agentlab/store.py` persists preferences and approval requests.
- `tests/test_chat_agent.py` checks tool authorization and scoped history recovery.
