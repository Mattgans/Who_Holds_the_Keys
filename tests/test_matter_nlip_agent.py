"""Verify Lumen's implemented Matter tools pass through authorization."""

from contextlib import contextmanager
from types import SimpleNamespace
import json
import os
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from nlip_sdk.nlip import NLIP_Factory
from nlip_server.server import setup_server

import lumen
from authorization.permissions import MATTER_OPERATIONS
from authorization.policy_engine import AuthorizationPolicy
from matter.nlip_agent import MatterApplication


class FakeMatterController:
    def __init__(self, node_id):
        self.node_id = node_id
        self.endpoint_id = 1
        self.calls = []
        self.state = False
        self.hue = 0
        self.saturation = 254
        self.brightness = 127
        self.fail_light_telemetry = False
        self.thermostat = {
            "node_id": node_id,
            "endpoint_id": 1,
            "temperature": 20.0,
            "heating_setpoint": 20.0,
            "cooling_setpoint": 25.0,
            "mode": "Off",
            "limits": {
                "min_heat": 7.0,
                "max_heat": 30.0,
                "min_cool": 16.0,
                "max_cool": 32.0,
                "deadband": 2.0,
            },
        }

    def turn_on(self):
        self.calls.append("turn_on")
        self.state = True

    def turn_off(self):
        self.calls.append("turn_off")
        self.state = False

    def get_state(self):
        self.calls.append("get_state")
        return self.state

    def get_light_state(self):
        self.calls.append("get_light_state")
        if self.fail_light_telemetry:
            raise RuntimeError("ColorControl cluster unsupported")
        return {
            "node_id": self.node_id,
            "endpoint_id": self.endpoint_id,
            "on": self.state,
            "hue": self.hue,
            "saturation": self.saturation,
            "brightness": self.brightness,
        }

    def set_color(self, hue, saturation=254):
        self.calls.append("set_color")
        self.hue = hue
        self.saturation = saturation

    def set_brightness(self, level):
        self.calls.append("set_brightness")
        self.brightness = level

    def get_thermostat_state(self):
        self.calls.append("get_thermostat_state")
        return dict(self.thermostat)

    def set_heating_setpoint(self, temperature):
        self.calls.append("set_heating_setpoint")
        self.thermostat["heating_setpoint"] = temperature

    def set_cooling_setpoint(self, temperature):
        self.calls.append("set_cooling_setpoint")
        self.thermostat["cooling_setpoint"] = temperature

    def set_thermostat_mode(self, mode):
        self.calls.append("set_thermostat_mode")
        self.thermostat["mode"] = mode


def fake_controllers():
    return {
        "light": FakeMatterController(node_id=1),
        "plug": FakeMatterController(node_id=2),
        "thermostat": FakeMatterController(node_id=3),
    }


@contextmanager
def matter_service(controllers, allowed_operations=()):
    application = MatterApplication(
        policy=AuthorizationPolicy(allowed_operations=set(allowed_operations)),
        controllers=controllers,
    )
    with TestClient(setup_server(application)) as server:
        yield server


def call_lumen_tool(server, tool, **arguments):
    def forward(request):
        response = server.post(
            request.url.path,
            content=request.content,
            headers={"content-type": "application/json"},
        )
        return httpx.Response(response.status_code, content=response.content)

    tool_client = httpx.Client(
        transport=httpx.MockTransport(forward),
        base_url="http://matter-nlip.test",
    )
    with patch("lumen.httpx.Client", return_value=tool_client):
        return tool(**arguments)


class MatterNlipAgentTests(unittest.TestCase):
    def test_all_implemented_device_tools_are_authorized_and_routed(self):
        controllers = fake_controllers()
        light = controllers["light"]
        plug = controllers["plug"]
        thermostat = controllers["thermostat"]

        with matter_service(controllers, MATTER_OPERATIONS) as server:
            light_on = call_lumen_tool(server, lumen.light_turn_on)
            light_state = call_lumen_tool(server, lumen.get_light)
            color = call_lumen_tool(
                server,
                lumen.set_light_color,
                hue=85,
                saturation=200,
            )
            brightness = call_lumen_tool(
                server,
                lumen.set_light_brightness,
                level=160,
            )
            light_off = call_lumen_tool(server, lumen.light_turn_off)

            plug_on = call_lumen_tool(server, lumen.plug_turn_on)
            plug_state = call_lumen_tool(server, lumen.get_plug)
            plug_off = call_lumen_tool(server, lumen.plug_turn_off)

            thermostat_state = call_lumen_tool(server, lumen.get_thermostat)
            heating = call_lumen_tool(
                server,
                lumen.set_thermostat_heating,
                temperature=21,
            )
            cooling = call_lumen_tool(
                server,
                lumen.set_thermostat_cooling,
                temperature=26,
            )
            mode = call_lumen_tool(
                server,
                lumen.set_thermostat_mode,
                mode="Heat",
            )

        self.assertIs(light_on["on"], True)
        self.assertEqual(light_state["node_id"], 1)
        self.assertEqual((color["hue"], color["saturation"]), (85, 200))
        self.assertEqual(brightness["brightness"], 160)
        self.assertIs(light_off["on"], False)
        self.assertIs(plug_on["on"], True)
        self.assertIs(plug_state["on"], True)
        self.assertIs(plug_off["on"], False)
        self.assertEqual(thermostat_state["mode"], "Off")
        self.assertEqual(heating["heating_setpoint"], 21)
        self.assertEqual(cooling["cooling_setpoint"], 26)
        self.assertEqual(mode["mode"], "Heat")
        self.assertIn("set_color", light.calls)
        self.assertIn("set_brightness", light.calls)
        self.assertIn("set_heating_setpoint", thermostat.calls)
        self.assertIn("set_cooling_setpoint", thermostat.calls)
        self.assertIn("set_thermostat_mode", thermostat.calls)

    def test_default_deny_blocks_device_actions_and_unknown_door_operation(self):
        controllers = fake_controllers()
        with matter_service(controllers) as server:
            denied_tools = (
                lumen.light_turn_on,
                lumen.plug_turn_on,
                lumen.set_thermostat_mode,
            )
            arguments = ({}, {}, {"mode": "Unlock"})
            for tool, tool_arguments in zip(denied_tools, arguments):
                with self.subTest(tool=tool.__name__):
                    with self.assertRaisesRegex(RuntimeError, "Authorization denied"):
                        call_lumen_tool(server, tool, **tool_arguments)

            response = server.post(
                "/nlip/",
                json=NLIP_Factory.create_json(
                    {"operation": "door.unlock"}
                ).to_dict(),
            )

        self.assertEqual(response.json()["format"], "error")
        self.assertTrue(all(not controller.calls for controller in controllers.values()))

    def test_invalid_operation_parameters_do_not_execute_controller(self):
        controllers = fake_controllers()
        with matter_service(controllers, {"light.set_color"}) as server:
            response = server.post(
                "/nlip/",
                json=NLIP_Factory.create_json({
                    "operation": "light.set_color",
                    "parameters": {"hue": "blue"},
                }).to_dict(),
            )

        self.assertEqual(response.json()["format"], "error")
        self.assertEqual(controllers["light"].calls, [])

    def test_light_power_control_needs_only_onoff_readback(self):
        controllers = fake_controllers()
        light = controllers["light"]
        light.fail_light_telemetry = True

        with matter_service(controllers, {"light_on"}) as server:
            result = call_lumen_tool(server, lumen.light_turn_on)

        self.assertIs(result["on"], True)
        self.assertEqual(light.calls, ["turn_on", "get_state"])

    def test_environment_policy_accepts_only_registered_matter_operations(self):
        with patch.dict(
            os.environ,
            {"MATTER_ALLOWED_OPERATIONS": "plug.on,thermostat.read"},
        ):
            application = MatterApplication()
        self.assertEqual(
            application.policy.allowed_operations,
            {"plug.on", "thermostat.read"},
        )

        with patch.dict(
            os.environ,
            {"MATTER_ALLOWED_OPERATIONS": "door.unlock"},
        ):
            with self.assertRaisesRegex(ValueError, "Unsupported Matter operations"):
                MatterApplication()

    def test_lumen_dispatch_accepts_valid_color_and_brightness_arguments(self):
        self.assertEqual(
            lumen._tool_arguments(
                "set_light_color",
                '{"hue": 85, "saturation": 254}',
            ),
            {"hue": 85, "saturation": 254},
        )
        self.assertEqual(
            lumen._tool_arguments(
                "set_light_brightness",
                '{"level": 127}',
            ),
            {"level": 127},
        )

        with self.assertRaisesRegex(ValueError, "Invalid arguments"):
            lumen._tool_arguments("set_light_brightness", '{"hue": 85}')

    def test_lumen_function_call_dispatches_via_nlip_gateway(self):
        controllers = fake_controllers()

        def tool_message(name, call_id="call-1"):
            call = SimpleNamespace(
                id=call_id,
                function=SimpleNamespace(name=name, arguments="{}"),
            )

            class AssistantMessage:
                content = None
                tool_calls = [call]

                def model_dump(self, exclude_none=True):
                    return {
                        "role": "assistant",
                        "tool_calls": [{
                            "id": call.id,
                            "type": "function",
                            "function": {
                                "name": call.function.name,
                                "arguments": call.function.arguments,
                            },
                        }],
                    }

            return SimpleNamespace(
                choices=[SimpleNamespace(message=AssistantMessage())]
            )

        class FinalMessage:
            content = "The light is on."
            tool_calls = None

            def model_dump(self, exclude_none=True):
                return {"role": "assistant", "content": self.content}

        model = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=unittest.mock.Mock(side_effect=[
                        tool_message("light_turn_on"),
                        SimpleNamespace(choices=[
                            SimpleNamespace(message=FinalMessage())
                        ]),
                    ])
                )
            )
        )
        conversation = [{"role": "user", "content": "Turn on the light"}]

        with matter_service(controllers, {"light_on"}) as server:
            def forward(request):
                response = server.post(
                    request.url.path,
                    content=request.content,
                    headers={"content-type": "application/json"},
                )
                return httpx.Response(
                    response.status_code,
                    content=response.content,
                )

            tool_client = httpx.Client(
                transport=httpx.MockTransport(forward),
                base_url="http://matter-nlip.test",
            )
            with patch("lumen.httpx.Client", return_value=tool_client):
                answer = lumen.run_turn(conversation, model)

        self.assertEqual(answer, "The light is on.")
        self.assertIn("turn_on", controllers["light"].calls)
        tool_result = json.loads(conversation[-2]["content"])
        self.assertIs(tool_result["on"], True)


if __name__ == "__main__":
    unittest.main()
