To add package: ```uv add "package-name"```

To sync: ```uv sync```


To run script: ```uv run "script.py"```

Ollama needs to be manually installed

```curl -fsSL https://ollama.com/install.sh | sh```

or

```powershell irm https://ollama.com/install.ps1 | iex```

Model also needs to be downloaded: ```Ollama pull qwen3.5:0.8b```


**Using the NLIP time tool**

Install the project dependencies after cloning or pulling changes:

```powershell
uv sync
```

The request path is:

```text
agent.py (Ollama tool) -> NLIP time agent :8001 -> REST time API :8000
```

Start each process in a separate terminal, from this project directory.
Keep Ollama running with the `qwen3.5:0.8b` model available.

1. Start the existing time API:

   ```powershell
   uv run time_api.py
   ```

2. Start the NLIP adapter:

   ```powershell
   uv run nlip_time_agent.py
   ```

3. Start chatting, then ask "What time is it?":

   ```powershell
   uv run python -X utf8 agent.py
   ```

You can test the complete time-tool path without calling Ollama:

```powershell
uv run python -c "from agent import get_time; print(get_time())"
```

The original time endpoint remains at `http://127.0.0.1:8000/api/time`.
The adapter accepts NLIP messages at `POST http://127.0.0.1:8001/nlip/`.
Both servers start with automatic reload disabled to avoid watching `.venv`.

The application-specific NLIP request uses the SDK's structured JSON format:

```json
{
  "format": "structured",
  "subformat": "JSON",
  "content": {"operation": "get_time"}
}
```

Successful replies use the same envelope with the time API's `{"message": "..."}`
as their content. Unsupported requests and upstream failures return NLIP error
messages. The time adapter handles this one operation without a second LLM.
It uses the [NLIP SDK](https://github.com/nlip-project/nlip_sdk) for messages and
the [NLIP server](https://github.com/nlip-project/nlip_server) for HTTP routing
and session handling; the client sends messages with HTTPX.

**Connecting across computers**

When the time API and adapter run on the same computer, the adapter can keep
using `localhost` for the time API. On the computer running `agent.py`, set the
adapter's reachable address before starting the agent:

```powershell
$env:NLIP_TIME_URL = "http://<server-ip>:8001"
uv run python -X utf8 agent.py
```

If the REST time API runs on a different computer from the adapter, set its
address in the adapter's terminal before starting the adapter:

```powershell
$env:TIME_API_URL = "http://<time-api-ip>:8000"
uv run nlip_time_agent.py
```

The servers listen on all network interfaces (`0.0.0.0`). Other devices use the
server computer's actual IP, and the network and firewall must allow the ports.
This development example does not configure authentication or TLS.
