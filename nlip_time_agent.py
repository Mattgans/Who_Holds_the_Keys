"""NLIP adapter for time, smart-light controls, and the webcam page."""

import os

import httpx
from nlip_sdk.nlip import NLIP_Factory, NLIP_Message
from nlip_server.server import NLIP_Session, SafeApplication, setup_server

DEVICE_API_URL = os.getenv(
    "DEVICE_API_URL", os.getenv("TIME_API_URL", "http://127.0.0.1:8000")
)
DEVICE_PUBLIC_URL = os.getenv("DEVICE_PUBLIC_URL")

OPERATIONS = {
    "get_time": ("GET", "/api/time"),
    "get_weather": ("GET", "/api/weather"),
    "get_news": ("GET", "/api/news"),
    "get_light": ("GET", "/api/light"),
    "light_on": ("POST", "/light/on"),
    "light_off": ("POST", "/light/off"),
    "show_camera": ("GET", "/cam"),
    "get_recent_emails": ("GET", "/api/email/inbox"),
    "send_email": ("POST", "/api/email/send"),
}


def error_message(description: str) -> NLIP_Message:
    return NLIP_Message(format="error", subformat="text", content=description)


class TimeSession(NLIP_Session):
    def __init__(self, client: httpx.AsyncClient, public_url: str | None = None):
        self.client = client
        self.public_url = public_url

    async def execute(self, msg: NLIP_Message) -> NLIP_Message:
        request = msg.extract_field("structured", "JSON")
        operation = request.get("operation") if isinstance(request, dict) else None
        allowed_fields = (
            {"operation", "parameters"}
            if operation == "send_email"
            else {"operation"}
        )
        if (
            not isinstance(request, dict)
            or set(request) != allowed_fields
            or not isinstance(request["operation"], str)
            or request["operation"] not in OPERATIONS
            or (
                operation == "send_email"
                and (
                    not isinstance(request.get("parameters"), dict)
                    or set(request["parameters"])
                    != {"recipient", "subject", "body"}
                    or not all(
                        isinstance(request["parameters"][field], str)
                        for field in ("recipient", "subject", "body")
                    )
                )
            )
        ):
            return error_message(
                'Expected a structured JSON message with one "operation": '
                + ", ".join(OPERATIONS)
            )

        method, path = OPERATIONS[operation]
        try:
            body = request.get("parameters") if operation == "send_email" else None
            response = await self.client.request(method, path, json=body)
            response.raise_for_status()
            if operation == "show_camera":
                if "text/html" not in response.headers.get("content-type", ""):
                    return error_message("Device API returned an invalid camera page.")
                camera_url = (
                    httpx.URL(self.public_url).join("/cam")
                    if self.public_url else response.url
                ).copy_with(query=b"autostart=1")
                result = {
                    "url": str(camera_url),
                    "message": "Open the camera page and allow camera access to view the live feed.",
                }
            else:
                result = response.json()
        except httpx.RequestError:
            return error_message("Device API is unavailable. Start time_api.py and try again.")
        except httpx.HTTPStatusError as exc:
            return error_message(f"Device API returned HTTP {exc.response.status_code}.")
        except ValueError:
            return error_message("Device API returned invalid JSON.")

        if not isinstance(result, dict) or not isinstance(result.get("message"), str):
            return error_message("Device API returned an invalid response.")
        if operation in {"get_light", "light_on", "light_off"} and not isinstance(result.get("on"), bool):
            return error_message("Device API returned an invalid light state.")
        if operation == "get_news":
            articles = result.get("articles")
            article_fields = {
                "id",
                "headline",
                "summary",
                "source",
                "published_at",
                "url",
            }
            if (
                not isinstance(result.get("date"), str)
                or not isinstance(articles, list)
                or not articles
                or any(
                    not isinstance(article, dict)
                    or not article_fields.issubset(article)
                    or not all(
                        isinstance(article[field], str)
                        for field in article_fields
                    )
                    or article.get("simulated") is not True
                    for article in articles
                )
            ):
                return error_message("Device API returned invalid news articles.")

        return NLIP_Factory.create_json(result)


class TimeApplication(SafeApplication):
    def __init__(self, time_api_url: str = DEVICE_API_URL,
                 public_url: str | None = DEVICE_PUBLIC_URL):
        self.time_api_url = time_api_url
        self.public_url = public_url

    async def startup(self):
        self.client = httpx.AsyncClient(base_url=self.time_api_url, timeout=5.0)

    async def shutdown(self):
        await self.client.aclose()

    def create_session(self) -> TimeSession:
        return TimeSession(self.client, self.public_url)


app = setup_server(TimeApplication())


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "nlip_time_agent:app",
        host="0.0.0.0",
        port=8001,
        reload=False,
    )
