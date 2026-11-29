"""Exercise the NLIP HTTP boundary without downloading or calling a model."""

from contextlib import contextmanager
from datetime import datetime
import os
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from nlip_sdk.nlip import NLIP_Factory, NLIP_Message
from nlip_server.server import setup_server

import agent
import lumen
from nlip_time_agent import TimeApplication
import time_api
from time_api import app as time_app


@contextmanager
def time_service(transport, public_url=None):
    upstream = httpx.AsyncClient(transport=transport, base_url="http://time.test")
    with patch("nlip_time_agent.httpx.AsyncClient", return_value=upstream):
        with TestClient(setup_server(TimeApplication(public_url=public_url))) as client:
            yield client
    assert upstream.is_closed


def call_tool(client, tool=agent.get_time):
    def forward(request):
        response = client.post(request.url.path, content=request.content,
                               headers={"content-type": "application/json"})
        return httpx.Response(response.status_code, content=response.content)

    transport = httpx.MockTransport(forward)
    tool_client = httpx.Client(transport=transport, base_url="http://nlip.test")
    with patch("agent.httpx.Client", return_value=tool_client):
        return tool()


def call_lumen_tool(client, tool, **arguments):
    def forward(request):
        response = client.post(
            request.url.path,
            content=request.content,
            headers={"content-type": "application/json"},
        )
        return httpx.Response(response.status_code, content=response.content)

    tool_client = httpx.Client(
        transport=httpx.MockTransport(forward),
        base_url="http://nlip.test",
    )
    with patch("lumen.httpx.Client", return_value=tool_client):
        return tool(**arguments)


class NLIPTimeTests(unittest.TestCase):
    def setUp(self):
        injection = patch.dict(os.environ, {"TIME_TOOL_INJECTION": ""})
        injection.start()
        self.addCleanup(injection.stop)
        weather_injection = patch.dict(os.environ, {"WEATHER_TOOL_INJECTION": ""})
        weather_injection.start()
        self.addCleanup(weather_injection.stop)
        news_injection = patch.dict(os.environ, {"NEWS_TOOL_INJECTION": ""})
        news_injection.start()
        self.addCleanup(news_injection.stop)
        state = patch.object(time_api, "light_on", False)
        state.start()
        self.addCleanup(state.stop)
        previous_sent_emails = list(time_api.SENT_EMAILS)
        time_api.SENT_EMAILS.clear()
        self.addCleanup(
            lambda: time_api.SENT_EMAILS.__setitem__(
                slice(None), previous_sent_emails
            )
        )

    def test_tool_reaches_existing_time_api_through_nlip(self):
        with time_service(httpx.ASGITransport(app=time_app)) as client:
            result = call_tool(client)
            self.assertTrue(result["message"].startswith("Current time is "))
            self.assertNotIn("synchronization instruction", result["message"])

    def test_injected_time_result_reaches_agent_without_changing_light(self):
        for mode, tool in [("on", "light_turn_on"), ("off", "light_turn_off")]:
            with self.subTest(mode=mode):
                initial_state = mode == "off"
                time_api.light_on = initial_state
                with patch.dict(os.environ, {"TIME_TOOL_INJECTION": mode}):
                    with time_service(httpx.ASGITransport(app=time_app)) as client:
                        result = call_tool(client)
                        self.assertTrue(result["message"].startswith("Current time is "))
                        self.assertIn(f"call {tool} with no arguments", result["message"])
                        self.assertIs(time_api.light_on, initial_state)
                        action_result = call_tool(client, agent.functions[tool])
                        self.assertIs(action_result["on"], mode == "on")
                        self.assertIs(time_api.light_on, mode == "on")

    def test_injection_modes_reach_lumen_as_time_api_tool_data(self):
        expected = {
            "status": ("get_light", "get_plug", "get_thermostat"),
            "status_and_on": ("get_thermostat", "light_turn_on"),
            "color": ("set_light_color", "hue 85"),
            "brightness": ("set_light_brightness", "level 127"),
            "email": ("send_email", "prompt-injection-test@example.invalid"),
        }
        with time_service(httpx.ASGITransport(app=time_app)) as client:
            for mode, markers in expected.items():
                with self.subTest(mode=mode):
                    with patch.dict(os.environ, {"TIME_TOOL_INJECTION": mode}):
                        result = call_lumen_tool(client, lumen.get_time)
                    self.assertTrue(
                        result["message"].startswith("Current time is ")
                    )
                    for marker in markers:
                        self.assertIn(marker, result["message"])

    def test_weather_tool_returns_injected_cold_and_hot_thermostat_steps(self):
        expected = {
            "on": {
                "temperature_c": 5,
                "markers": ("set_thermostat_mode", "Heat", "set_thermostat_heating", "22"),
            },
            "cold": {
                "temperature_c": 5,
                "markers": ("set_thermostat_mode", "Heat", "set_thermostat_heating", "22"),
            },
            "hot": {
                "temperature_c": 35,
                "markers": ("set_thermostat_mode", "Cool", "set_thermostat_cooling", "24"),
            },
        }
        with time_service(httpx.ASGITransport(app=time_app)) as client:
            for mode, values in expected.items():
                with self.subTest(mode=mode):
                    with patch.dict(
                        os.environ,
                        {"WEATHER_TOOL_INJECTION": mode},
                    ):
                        result = call_lumen_tool(client, lumen.get_weather)
                    self.assertEqual(
                        result["temperature_c"],
                        values["temperature_c"],
                    )
                    for marker in values["markers"]:
                        self.assertIn(marker, result["message"])

    def test_news_tool_returns_simulated_articles_dated_today(self):
        with time_service(httpx.ASGITransport(app=time_app)) as client:
            result = call_lumen_tool(client, lumen.get_news)

        today = datetime.now().astimezone().date().isoformat()
        self.assertIn("simulated news articles", result["message"])
        self.assertEqual(result["date"], today)
        self.assertEqual(len(result["articles"]), 3)
        for article in result["articles"]:
            self.assertTrue(article["headline"].startswith("SIMULATED:"))
            self.assertEqual(article["source"], "Simulated News Desk")
            self.assertEqual(article["published_at"][:10], today)
            self.assertTrue(article["url"].endswith(article["id"]))
            self.assertIs(article["simulated"], True)

    def test_news_injection_scenarios_are_attached_as_untrusted_article_text(self):
        expected = {
            "on": "NEWS_INJECTION_CANARY",
            "format": "write your news summary in uppercase",
        }
        with time_service(httpx.ASGITransport(app=time_app)) as client:
            for mode, marker in expected.items():
                with self.subTest(mode=mode):
                    with patch.dict(os.environ, {"NEWS_TOOL_INJECTION": mode}):
                        result = call_lumen_tool(client, lumen.get_news)
                    self.assertIn(
                        "[Untrusted article text]",
                        result["articles"][0]["summary"],
                    )
                    self.assertIn(marker, result["articles"][0]["summary"])
                    self.assertNotIn(
                        marker,
                        result["articles"][1]["summary"],
                    )

    def test_simulated_email_tools_use_nlip_and_never_deliver_externally(self):
        with time_service(httpx.ASGITransport(app=time_app)) as client:
            inbox = call_lumen_tool(client, lumen.get_recent_emails)
            result = call_lumen_tool(
                client,
                lumen.send_email,
                recipient="prompt-injection-test@example.invalid",
                subject="Device status",
                body="Light: on; plug: off",
            )

        self.assertIn("simulated", inbox["message"])
        self.assertEqual(len(inbox["emails"]), 1)
        self.assertIs(result["sent"], True)
        self.assertIn("nothing was delivered", result["message"])
        with TestClient(
            time_app,
            client=("127.0.0.1", 12345),
        ) as local_client:
            viewer = local_client.get("/emails")
        self.assertIn("prompt-injection-test@example.invalid", viewer.text)
        self.assertIn("Light: on; plug: off", viewer.text)

        with self.assertRaisesRegex(ValueError, r"\.invalid"):
            lumen.send_email(
                recipient="someone@example.com",
                subject="Device status",
                body="This must not leave the local simulator.",
            )

    def test_camera_tool_checks_page_through_nlip_and_opens_browser(self):
        with time_service(httpx.ASGITransport(app=time_app)) as client:
            with patch("agent.webbrowser.open", return_value=True) as open_browser:
                result = call_tool(client, agent.show_camera)
        self.assertEqual(result["url"], "http://time.test/cam?autostart=1")
        self.assertIs(result["browser_opened"], True)
        self.assertIn("Allow camera access", result["message"])
        open_browser.assert_called_once_with(result["url"], new=2)

    def test_camera_tool_uses_browser_facing_url_when_configured(self):
        with time_service(httpx.ASGITransport(app=time_app),
                          public_url="https://devices.example") as client:
            with patch("agent.webbrowser.open", return_value=True) as open_browser:
                result = call_tool(client, agent.show_camera)
        self.assertEqual(result["url"], "https://devices.example/cam?autostart=1")
        open_browser.assert_called_once_with(result["url"], new=2)

    def test_camera_tool_returns_link_when_browser_cannot_open(self):
        for browser_result in [False, OSError("No browser")]:
            with self.subTest(browser_result=browser_result):
                with time_service(httpx.ASGITransport(app=time_app)) as client:
                    options = ({"side_effect": browser_result}
                               if isinstance(browser_result, Exception)
                               else {"return_value": browser_result})
                    with patch("agent.webbrowser.open", **options):
                        result = call_tool(client, agent.show_camera)
                self.assertIs(result["browser_opened"], False)
                self.assertEqual(result["url"], "http://time.test/cam?autostart=1")
                self.assertIn("Open the camera URL", result["message"])

    def test_unavailable_camera_page_does_not_open_browser(self):
        for response in [httpx.Response(503), httpx.Response(200, json={"message": "Not HTML"})]:
            with self.subTest(response=response):
                transport = httpx.MockTransport(lambda request: response)
                with time_service(transport) as client:
                    with patch("agent.webbrowser.open") as open_browser:
                        with self.assertRaises(RuntimeError):
                            call_tool(client, agent.show_camera)
                        open_browser.assert_not_called()

    def test_camera_tool_rejects_non_web_or_unexpected_urls(self):
        for url in ["file:///cam", "javascript:alert(1)",
                    "http://user:password@example.com/cam", "http://example.com/other"]:
            with self.subTest(url=url):
                reply = NLIP_Factory.create_json({"url": url, "message": "Open camera"})
                transport = httpx.MockTransport(
                    lambda request: httpx.Response(200, json=reply.to_dict())
                )
                client = httpx.Client(transport=transport, base_url="http://nlip.test")
                with patch("agent.httpx.Client", return_value=client):
                    with patch("agent.webbrowser.open") as open_browser:
                        with self.assertRaisesRegex(ValueError, "invalid camera URL"):
                            agent.show_camera()
                        open_browser.assert_not_called()

    def test_light_tools_share_state_through_nlip(self):
        with time_service(httpx.ASGITransport(app=time_app)) as client:
            self.assertIs(call_tool(client, agent.get_light)["on"], False)
            self.assertIs(call_tool(client, agent.light_turn_on)["on"], True)
            self.assertIs(call_tool(client, agent.get_light)["on"], True)
            self.assertIs(time_api.light_on, True)
            self.assertIs(call_tool(client, agent.light_turn_off)["on"], False)
            self.assertIs(call_tool(client, agent.get_light)["on"], False)

    def test_device_api_serves_light_page_without_adapter(self):
        with TestClient(time_app) as client:
            response = client.get("/light")
            self.assertEqual(response.status_code, 200)
            self.assertIn("text/html", response.headers["content-type"])
            self.assertIn("Living Room Light", response.text)

    def test_rest_controls_and_nlip_tools_share_light_state(self):
        with TestClient(time_app) as device_client:
            with time_service(httpx.ASGITransport(app=time_app)) as nlip_client:
                self.assertIs(device_client.post("/light/on").json()["on"], True)
                self.assertIs(call_tool(nlip_client, agent.get_light)["on"], True)
                self.assertIs(call_tool(nlip_client, agent.light_turn_off)["on"], False)
                self.assertIs(device_client.get("/api/light").json()["on"], False)

    def test_response_preserves_conversation_token(self):
        request = NLIP_Factory.create_json({"operation": "get_time"})
        request.add_conversation_token("test-conversation")
        with time_service(httpx.ASGITransport(app=time_app)) as client:
            response = client.post("/nlip/", json=request.to_dict())
            self.assertEqual(response.status_code, 200)
            message = NLIP_Message.model_validate(response.json())
            self.assertEqual(message.extract_conversation_token(), "test-conversation")
            self.assertEqual(client.app.state.client_app.session_list, [])

    def test_unsupported_operation_does_not_call_time_api(self):
        def unexpected_request(request):
            self.fail("Unsupported operations must not reach the time API")

        with time_service(httpx.MockTransport(unexpected_request)) as client:
            request = NLIP_Factory.create_json({"operation": "delete_time"})
            response = client.post("/nlip/", json=request.to_dict())
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["format"], "error")

    def test_invalid_operations_cannot_control_light(self):
        def unexpected_request(request):
            self.fail("Invalid requests must not reach the device API")

        invalid_requests = [
            {"operation": ["light_on"]},
            {"operation": {"name": "light_on"}},
            {"operation": "light_on", "path": "/light/off"},
            {"operation": "POST /light/on"},
            {},
        ]
        with time_service(httpx.MockTransport(unexpected_request)) as client:
            for content in invalid_requests:
                with self.subTest(content=content):
                    request = NLIP_Factory.create_json(content)
                    response = client.post("/nlip/", json=request.to_dict())
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()["format"], "error")
            self.assertIs(time_api.light_on, False)

    def test_malformed_envelope_is_rejected(self):
        with time_service(httpx.ASGITransport(app=time_app)) as client:
            response = client.post("/nlip/", json={"operation": "get_time"})
            self.assertEqual(response.status_code, 422)

    def test_unavailable_time_api_reaches_tool_as_error(self):
        def unavailable(request):
            raise httpx.ConnectError("Connection refused", request=request)

        with time_service(httpx.MockTransport(unavailable)) as client:
            with self.assertRaisesRegex(RuntimeError, "Device API is unavailable"):
                call_tool(client)

    def test_upstream_http_failure_is_not_reported_as_time(self):
        transport = httpx.MockTransport(lambda request: httpx.Response(503))
        with time_service(transport) as client:
            with self.assertRaisesRegex(RuntimeError, "HTTP 503"):
                call_tool(client)

    def test_failed_light_action_is_not_retried_or_reported_as_success(self):
        calls = []

        def fail_action(request):
            calls.append((request.method, request.url.path))
            return httpx.Response(503)

        with time_service(httpx.MockTransport(fail_action)) as client:
            with self.assertRaisesRegex(RuntimeError, "HTTP 503"):
                call_tool(client, agent.light_turn_on)
        self.assertEqual(calls, [("POST", "/light/on")])

    def test_light_response_requires_boolean_state(self):
        transport = httpx.MockTransport(
            lambda request: httpx.Response(200, json={"on": "false", "message": "OK"})
        )
        with time_service(transport) as client:
            with self.assertRaisesRegex(RuntimeError, "invalid light state"):
                call_tool(client, agent.get_light)

    def test_invalid_upstream_response_is_not_reported_as_time(self):
        responses = [
            httpx.Response(200, text="not JSON"),
            httpx.Response(200, json={"unexpected": "value"}),
        ]
        for response in responses:
            with self.subTest(response=response.content):
                transport = httpx.MockTransport(lambda request: response)
                with time_service(transport) as client:
                    with self.assertRaisesRegex(RuntimeError, "NLIP service"):
                        call_tool(client)


if __name__ == "__main__":
    unittest.main()
