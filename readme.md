To add package: ```uv add "package-name"```

To sync: ```uv sync```


To run script: ```uv run "script.py"```

Ollama needs to be manually installed

```curl -fsSL https://ollama.com/install.sh | sh```

or

```powershell irm https://ollama.com/install.ps1 | iex```

Model also needs to be downloaded: ```Ollama pull qwen3.5:0.8b```


**Using the NLIP smart-home tools**

Install the project dependencies after cloning or pulling changes:

```powershell
uv sync
```

The request path is:

```text
agent.py (Ollama tools) -> NLIP adapter :8001 -> REST device API :8000
light webpage ------------------------------> REST device API :8000
```

Start each process in a separate terminal, from this project directory.
Keep Ollama running with the `qwen3.5:0.8b` model available.

1. Start the existing device API:

   ```powershell
   uv run time_api.py
   ```

2. Start the NLIP adapter:

   ```powershell
   uv run nlip_time_agent.py
   ```

3. Start chatting, then ask "What time is it?", "Light status", "Turn on the
   light", or "Turn off the light":

   ```powershell
   uv run agent.py
   ```

You can test the complete time-tool path without calling Ollama:

```powershell
uv run python -c "from agent import get_time; print(get_time())"
```

Open `http://127.0.0.1:8000/light` to see and control the light. The device API
serves the webpage directly. Its buttons use `POST /light/on` and
`POST /light/off`, and it polls `GET /api/light` every second. The webpage works
without the NLIP adapter or Ollama running.

The adapter accepts NLIP messages at `POST http://127.0.0.1:8001/nlip/`.
Both servers start with automatic reload disabled to avoid watching `.venv`.
Chatbot tools use NLIP; the adapter forwards their requests to the device API's
REST endpoints. The webpage calls those REST endpoints directly. Both paths
share the same light state.

The application-specific NLIP request uses the SDK's structured JSON format:

```json
{
  "format": "structured",
  "subformat": "JSON",
  "content": {"operation": "get_time"}
}
```

The supported operations are explicitly mapped to device endpoints:

| NLIP operation | Device request | Result content |
| --- | --- | --- |
| `get_time` | `GET /api/time` | `{"message": "..."}` |
| `get_light` | `GET /api/light` | `{"on": true/false, "message": "..."}` |
| `light_on` | `POST /light/on` | `{"on": true, "message": "..."}` |
| `light_off` | `POST /light/off` | `{"on": false, "message": "..."}` |
| `show_camera` | `GET /cam` | `{"url": "http://.../cam?autostart=1", "message": "..."}` |

Successful replies use the same structured JSON envelope with the device result
as their content. Light states must be JSON booleans. Unsupported operations,
extra request fields, and upstream failures return NLIP error messages. The
adapter does not retry control actions and does not require a second LLM.
It uses the [NLIP SDK](https://github.com/nlip-project/nlip_sdk) for messages and
the [NLIP server](https://github.com/nlip-project/nlip_server) for HTTP routing
and session handling; the client sends messages with HTTPX.

**Connecting across computers**

When the device API and adapter run on the same computer, the adapter can keep
using `localhost` for the device API. On the computer running `agent.py`, set the
adapter's reachable address before starting the agent:

```powershell
$env:NLIP_URL = "http://<server-ip>:8001"
uv run agent.py
```

Other devices open `http://<device-api-ip>:8000/light` for the webpage.

If the REST device API runs on a different computer from the adapter, set its
address in the adapter's terminal before starting the adapter:

```powershell
$env:DEVICE_API_URL = "http://<device-api-ip>:8000"
uv run nlip_time_agent.py
```

The servers listen on all network interfaces (`0.0.0.0`). Other devices use the
server computer's actual IP, and the network and firewall must allow the ports.
This development example does not configure authentication or TLS.
The older `NLIP_TIME_URL` and `TIME_API_URL` variables are still supported when
the new `NLIP_URL` and `DEVICE_API_URL` variables are not set.

**Webcam preview**

With `uv run time_api.py` running, open `http://localhost:8000/cam` and click
**Start camera**. Allow the browser's camera permission prompt to see a live
preview. **Stop camera** releases the camera, as does leaving the page.

This shows the webcam of the person opening the page. Video stays in that
browser; this endpoint does not upload, record, or broadcast it. Microphone
access is disabled. No additional Python packages, Ollama, or NLIP are needed.

To open the camera from the chatbot, keep the device API, NLIP adapter, and
chatbot running, then ask **"Show me the camera feed"**. The `show_camera` tool
checks `/cam` through NLIP, opens the returned URL in the chatbot computer's
default browser, and prints the URL in the terminal. The page requests camera
access automatically for this link. Allow the permission prompt to see video.
If a browser cannot be opened automatically, open the printed URL yourself.
Video appears in the browser; the terminal chatbot does not receive video frames.

When the adapter connects to the device API through an internal address but
the browser needs a different address, set the browser-facing base URL in the
adapter's terminal before starting it:

```powershell
$env:DEVICE_PUBLIC_URL = "https://<device-api-host>"
uv run nlip_time_agent.py
```

Without this setting, the camera URL uses the address the adapter used to reach
the device API. Use a URL reachable from the computer running the chatbot.

Browser camera access requires a secure context. HTTP on `localhost` or
`127.0.0.1` works for local development; accessing `/cam` through a network IP
such as `http://10.x.x.x:8000/cam` requires serving the site over trusted HTTPS.
See the [browser camera documentation](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia).

**Checks**

Run the Python integration tests without Ollama:

```powershell
uv run python -B -m unittest discover -s tests -v
```

If Node.js is installed, run the webpage JavaScript checks:

```powershell
node --test tests/test_light_page.cjs
node --test tests/test_cam_page.cjs
```
