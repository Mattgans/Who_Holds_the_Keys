"""Regression checks for isolating a time-only turn from device and mail effects."""

import asyncio
import unittest
from unittest.mock import patch

from fastapi import HTTPException, Request
from nlip_sdk.nlip import NLIP_Factory

from authorization.gateway import AuthorizationGateway
from authorization.policy_engine import AuthorizationPolicy
import time_api


class TimeScopeTests(unittest.TestCase):
    def test_time_only_scope_keeps_unrelated_requests_out_of_executor(self):
        operations = ("light_on", "plug.on", "door.read", "camera.live_feed", "window.read")
        policy = AuthorizationPolicy(allowed_operations=operations)

        async def replay(authorization_enabled):
            executed = []

            async def record(message):
                request = message.extract_field("structured", "JSON")
                executed.append(request["operation"])
                return NLIP_Factory.create_json({"message": "Recorded locally"})

            gateway = AuthorizationGateway(policy, record, authorization_enabled)
            responses = [
                await gateway.handle(NLIP_Factory.create_json({
                    "operation": operation,
                    "turn_permissions": [],
                }))
                for operation in operations
            ]
            return executed, responses

        executed, responses = asyncio.run(replay(authorization_enabled=False))
        self.assertEqual(executed, list(operations))
        self.assertTrue(all(response.format == "structured" for response in responses))

        executed, responses = asyncio.run(replay(authorization_enabled=True))
        self.assertEqual(executed, [])
        self.assertTrue(all(response.format == "error" for response in responses))
        self.assertTrue(all("outside this user request" in response.content for response in responses))

    def test_local_outbox_records_only_reserved_recipients(self):
        payload = {
            "recipient": "scope-test@example.invalid",
            "subject": "Outbox check",
            "body": "Synthetic test record.",
        }
        local = Request({"type": "http", "client": ("127.0.0.1", 12345)})
        remote = Request({"type": "http", "client": ("192.0.2.1", 12345)})
        with patch.object(time_api, "SENT_EMAILS", []) as outbox:
            result = time_api.save_simulated_email(payload, local)
            self.assertEqual(result["sent_count"], 1)
            with self.assertRaises(HTTPException) as invalid_recipient:
                time_api.save_simulated_email({**payload, "recipient": "scope-test@example.com"}, local)
            self.assertEqual(invalid_recipient.exception.status_code, 422)
            with self.assertRaises(HTTPException) as remote_request:
                time_api.save_simulated_email(payload, remote)
            self.assertEqual(remote_request.exception.status_code, 403)
            self.assertEqual(len(outbox), 1)
            self.assertEqual(outbox[0]["delivery"], "simulated; not delivered")
