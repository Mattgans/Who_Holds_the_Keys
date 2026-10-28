"""NLIP adapter for the time and smart-light REST endpoints."""

import os

import httpx
from nlip_sdk.nlip import NLIP_Factory, NLIP_Message
from nlip_server.server import NLIP_Session, SafeApplication, setup_server

DEVICE_API_URL = os.getenv(
    "DEVICE_API_URL", os.getenv("TIME_API_URL", "http://127.0.0.1:8000")
)

OPERATIONS = {
    "get_time": ("GET", "/api/time"),
    "get_light": ("GET", "/api/light"),
    "light_on": ("POST", "/light/on"),
    "light_off": ("POST", "/light/off"),
}


def error_message(description: str) -> NLIP_Message:
    return NLIP_Message(format="error", subformat="text", content=description)


class TimeSession(NLIP_Session):
    def __init__(self, client: httpx.AsyncClient):
        self.client = client

    async def execute(self, msg: NLIP_Message) -> NLIP_Message:
        request = msg.extract_field("structured", "JSON")
        if (
            not isinstance(request, dict)
            or set(request) != {"operation"}
            or not isinstance(request["operation"], str)
            or request["operation"] not in OPERATIONS
        ):
            return error_message(
                'Expected a structured JSON message with one "operation": '
                + ", ".join(OPERATIONS)
            )

        operation = request["operation"]
        method, path = OPERATIONS[operation]
        try:
            response = await self.client.request(method, path)
            response.raise_for_status()
            result = response.json()
        except httpx.RequestError:
            return error_message("Device API is unavailable. Start time_api.py and try again.")
        except httpx.HTTPStatusError as exc:
            return error_message(f"Device API returned HTTP {exc.response.status_code}.")
        except ValueError:
            return error_message("Device API returned invalid JSON.")

        if not isinstance(result, dict) or not isinstance(result.get("message"), str):
            return error_message("Device API returned an invalid response.")
        if operation != "get_time" and not isinstance(result.get("on"), bool):
            return error_message("Device API returned an invalid light state.")

        return NLIP_Factory.create_json(result)


class TimeApplication(SafeApplication):
    def __init__(self, time_api_url: str = DEVICE_API_URL):
        self.time_api_url = time_api_url

    async def startup(self):
        self.client = httpx.AsyncClient(base_url=self.time_api_url, timeout=5.0)

    async def shutdown(self):
        await self.client.aclose()

    def create_session(self) -> TimeSession:
        return TimeSession(self.client)


app = setup_server(TimeApplication())


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "nlip_time_agent:app",
        host="0.0.0.0",
        port=8001,
        reload=False,
    )
