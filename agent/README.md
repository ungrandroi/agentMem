# Building an agent

An agent combines a model client, available tools, an execution loop, and memory.

| File | Responsibility |
|---|---|
| `client.py` | Send messages and tool schemas to a Chat Completions endpoint |
| `loop.py` | Request an action, execute a tool, store the result, and continue |
| `memory.py` | Decide which messages the model sees next |

The shared loop is experiment-independent. The current five-task runner is `environments/runner.py`; it validates one tool call and keeps audit records separate from observations. KeyRooms also retains its original research runner.

## Call an LLM

```python
from agent.client import HTTPClient

client = HTTPClient("http://127.0.0.1:11434/v1", "YOUR_MODEL", request_timeout=120)
reply = client.complete([{"role": "user", "content": "Hello"}], tools=[])
```

Set `MODEL_API_KEY` only if the endpoint requires authentication. Requests use temperature 0 and default seed 0; pass `seed=None` for endpoints without seed support. These settings do not guarantee deterministic inference.

## Connect an environment

```python
from environments.runner import create, run
from agent.client import HTTPClient

env = create("keyrooms", rule_id="3", seed=0)
client = HTTPClient("http://127.0.0.1:8000/v1", "MODEL", seed=None)
trace = run(env, client, max_decisions=100)
```

See [environment registry](../environments/README.md) for configuration and API usage. The uniform runner preserves full history; the memory classes below remain available to custom research loops.

## Replace memory

Implement `reset()`, `update(message)`, and `render()`. `render()` is the only source of model messages; no hidden history is appended by the loop. Pass your instance with `memory=YourMemory()`.

- `IdentityMemory`: all messages.
- `RecentTurnsMemory(turns=1)`: system messages and the latest N user turns, preserving complete tool exchanges. Full history is still stored internally.
- `CurrentObservationMemory`: discards earlier non-system messages on each new user observation; available for explicit memory interventions.

Each custom shared-loop episode resets memory.
