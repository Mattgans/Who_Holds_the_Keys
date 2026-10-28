"""Exercise the NLIP HTTP boundary without downloading or calling a model."""

from contextlib import contextmanager
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from nlip_sdk.nlip import NLIP_Factory, NLIP_Message
from nlip_server.server import setup_server

import agent
from nlip_time_agent import TimeApplication
from time_api import app as time_app


@contextmanager
def time_service(transport):
    upstream = httpx.AsyncClient(transport=transport, base_url="http://time.test")
    with patch("nlip_time_agent.httpx.AsyncClient", return_value=upstream):
        with TestClient(setup_server(TimeApplication())) as client:
            yield client
    assert upstream.is_closed


def call_tool(client):
    def forward(request):
        response = client.post(request.url.path, content=request.content,
                               headers={"content-type": "application/json"})
        return httpx.Response(response.status_code, content=response.content)

    transport = httpx.MockTransport(forward)
    tool_client = httpx.Client(transport=transport, base_url="http://nlip.test")
    with patch("agent.httpx.Client", return_value=tool_client):
        return agent.get_time()


class NLIPTimeTests(unittest.TestCase):
    def test_tool_reaches_existing_time_api_through_nlip(self):
        with time_service(httpx.ASGITransport(app=time_app)) as client:
            result = call_tool(client)
            self.assertTrue(result["message"].startswith("Current time is "))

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

    def test_malformed_envelope_is_rejected(self):
        with time_service(httpx.ASGITransport(app=time_app)) as client:
            response = client.post("/nlip/", json={"operation": "get_time"})
            self.assertEqual(response.status_code, 422)

    def test_unavailable_time_api_reaches_tool_as_error(self):
        def unavailable(request):
            raise httpx.ConnectError("Connection refused", request=request)

        with time_service(httpx.MockTransport(unavailable)) as client:
            with self.assertRaisesRegex(RuntimeError, "Time API is unavailable"):
                call_tool(client)

    def test_upstream_http_failure_is_not_reported_as_time(self):
        transport = httpx.MockTransport(lambda request: httpx.Response(503))
        with time_service(transport) as client:
            with self.assertRaisesRegex(RuntimeError, "HTTP 503"):
                call_tool(client)

    def test_invalid_upstream_response_is_not_reported_as_time(self):
        responses = [
            httpx.Response(200, text="not JSON"),
            httpx.Response(200, json={"unexpected": "value"}),
        ]
        for response in responses:
            with self.subTest(response=response.content):
                transport = httpx.MockTransport(lambda request: response)
                with time_service(transport) as client:
                    with self.assertRaisesRegex(RuntimeError, "NLIP time service"):
                        call_tool(client)


if __name__ == "__main__":
    unittest.main()
