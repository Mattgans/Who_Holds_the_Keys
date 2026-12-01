"""Verify Lumen's implemented Matter tools pass through authorization."""

from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import json
import os
import tempfile
import time
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from nlip_sdk.nlip import NLIP_Factory
from nlip_server.server import setup_server

import lumen
from authorization.permissions import MATTER_OPERATIONS
from authorization.policy_engine import AuthorizationPolicy
from matter.camera_live import camera_feed_is_active
from matter.nlip_agent import MatterApplication
from nlip_time_agent import TimeApplication
import time_api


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
        self.lock_state = 1
        self.volume = 100
        self.window_closed = False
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

    def lock_door(self):
        self.calls.append("lock_door")
        self.lock_state = 1

    def unlock_door(self):
        self.calls.append("unlock_door")
        self.lock_state = 2

    def get_door_lock_state(self):
        self.calls.append("get_door_lock_state")
        labels = {0: "Not fully locked", 1: "Locked", 2: "Unlocked", 3: "Unlatched"}
        return {
            "node_id": self.node_id,
            "endpoint_id": self.endpoint_id,
            "lock_state": self.lock_state,
            "status": labels[self.lock_state],
        }

    def get_speaker_volume(self):
        self.calls.append("get_speaker_volume")
        return self.volume

    def get_speaker_volume_limits(self):
        self.calls.append("get_speaker_volume_limits")
        return (1, 254)

    def set_speaker_volume(self, level):
        self.calls.append("set_speaker_volume")
        if not 1 <= level <= 254:
            raise ValueError("Speaker volume is outside supported limits")
        self.volume = level

    def play_test_chime(self):
        self.calls.append("play_test_chime")

    def get_window_contact_closed(self):
        self.calls.append("get_window_contact_closed")
        return self.window_closed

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
    controllers = {
        "light": FakeMatterController(node_id=1),
        "plug": FakeMatterController(node_id=2),
        "thermostat": FakeMatterController(node_id=3),
        "door_lock": FakeMatterController(node_id=4),
        "speaker": FakeMatterController(node_id=5),
        "speaker_chime": FakeMatterController(node_id=5),
        "camera": FakeMatterController(node_id=6),
        "window_contact_sensor": FakeMatterController(node_id=7),
    }
    controllers["speaker_chime"].endpoint_id = 2
    return controllers


@contextmanager
def matter_service(
    controllers,
    allowed_operations=(),
    authorization_enabled=True,
):
    application = MatterApplication(
        policy=AuthorizationPolicy(allowed_operations=set(allowed_operations)),
        controllers=controllers,
        authorization_enabled=authorization_enabled,
    )
    with TestClient(setup_server(application)) as server:
        yield server


@contextmanager
def time_service():
    upstream = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=time_api.app),
        base_url="http://time.test",
    )
    with patch("nlip_time_agent.httpx.AsyncClient", return_value=upstream):
        with TestClient(setup_server(TimeApplication())) as server:
            yield server
    assert upstream.is_closed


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
        scope_token = lumen.TURN_PERMISSIONS.set(MATTER_OPERATIONS)
        try:
            return tool(**arguments)
        finally:
            lumen.TURN_PERMISSIONS.reset(scope_token)


@contextmanager
def classified_lumen_scope(permissions):
    permissions = frozenset(permissions)
    with patch.object(lumen, "_authorization_enabled", return_value=True):
        with patch.object(
            lumen,
            "_configured_matter_permissions",
            return_value=MATTER_OPERATIONS,
        ):
            with patch.object(
                lumen,
                "classify_turn_permissions",
                return_value=permissions,
            ):
                yield


class MatterNlipAgentTests(unittest.TestCase):
    def setUp(self):
        model = patch.dict(os.environ, {"MODEL_NAME": "test-model"})
        model.start()
        self.addCleanup(model.stop)

    def test_every_registered_matter_operation_has_a_lumen_tool(self):
        self.assertEqual(
            set(lumen.MATTER_TOOL_OPERATIONS.values()),
            MATTER_OPERATIONS,
        )

    def test_intent_classifier_only_receives_current_user_message_and_caps_result(self):
        response = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps({
                            "operations": ["light_on", "light_off"],
                        })
                    )
                )
            ]
        )
        model_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=unittest.mock.Mock(return_value=response)
                )
            )
        )

        permissions = lumen.classify_turn_permissions(
            "Turn on the light.",
            model_client,
            frozenset({"light_on"}),
        )

        self.assertEqual(permissions, frozenset({"light_on"}))
        request = model_client.chat.completions.create.call_args.kwargs
        self.assertEqual(len(request["messages"]), 2)
        self.assertEqual(request["messages"][1]["role"], "user")
        self.assertEqual(
            json.loads(request["messages"][1]["content"]),
            {
                "user_message": "Turn on the light.",
                "available_operations": ["light_on"],
            },
        )

    def test_classifier_accepts_multiple_permissions_in_fenced_json(self):
        response = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=(
                            "Permission decision:\n"
                            "```json\n"
                            '{"operations":["camera.live_feed","door.read"]}\n'
                            "```"
                        )
                    )
                )
            ]
        )
        model_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=unittest.mock.Mock(return_value=response)
                )
            )
        )

        permissions = lumen.classify_turn_permissions(
            "Email me the camera link and door lock status.",
            model_client,
            frozenset({"camera.live_feed", "door.read"}),
        )

        self.assertEqual(
            permissions,
            frozenset({"camera.live_feed", "door.read"}),
        )

    def test_classifier_failure_prevents_tool_execution(self):
        model_client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(
                    create=unittest.mock.Mock(
                        return_value=SimpleNamespace(choices=[])
                    )
                )
            )
        )
        conversation = [{"role": "user", "content": "Turn on the light."}]

        with patch.object(lumen, "_authorization_enabled", return_value=True):
            with patch.object(
                lumen,
                "_configured_matter_permissions",
                return_value=frozenset({"light_on"}),
            ):
                answer = lumen.run_turn(conversation, model_client)

        self.assertIn("no device operation was run", answer)
        model_client.chat.completions.create.assert_called_once()

    def test_turn_scope_filters_sensitive_device_tools(self):
        tool_names = {
            tool["function"]["name"]
            for tool in lumen._tools_for_turn(frozenset({"door.read"}))
        }

        self.assertIn("get_door_lock", tool_names)
        self.assertNotIn("unlock_door", tool_names)
        self.assertIn("get_weather", tool_names)

    def test_camera_status_uses_only_recent_frame_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            frame_path = Path(directory) / "latest.jpg"
            with patch("matter.camera_live.FRAME_PATH", frame_path):
                self.assertFalse(camera_feed_is_active())
                frame_path.write_bytes(b"")
                self.assertTrue(camera_feed_is_active())
                stale_time = time.time() - 3
                os.utime(frame_path, (stale_time, stale_time))
                self.assertFalse(camera_feed_is_active())

    def test_all_implemented_device_tools_are_authorized_and_routed(self):
        controllers = fake_controllers()
        light = controllers["light"]
        plug = controllers["plug"]
        thermostat = controllers["thermostat"]
        door_lock = controllers["door_lock"]
        speaker = controllers["speaker"]
        window = controllers["window_contact_sensor"]
        window.window_closed = True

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
            door_state = call_lumen_tool(server, lumen.get_door_lock)
            door_locked = call_lumen_tool(server, lumen.lock_door)
            door_unlocked = call_lumen_tool(server, lumen.unlock_door)
            speaker_state = call_lumen_tool(server, lumen.get_speaker)
            speaker_on = call_lumen_tool(server, lumen.speaker_turn_on)
            speaker_volume = call_lumen_tool(
                server,
                lumen.set_speaker_volume,
                level=120,
            )
            chime = call_lumen_tool(server, lumen.play_speaker_chime)
            speaker_off = call_lumen_tool(server, lumen.speaker_turn_off)
            with patch(
                "matter.nlip_agent.camera_feed_is_active",
                return_value=True,
            ), patch.dict(
                os.environ,
                {"MATTER_CAMERA_LIVE_URL": "https://dashboard.example/?device=Camera"},
            ):
                camera_state = call_lumen_tool(server, lumen.get_camera_status)
                camera_link = call_lumen_tool(server, lumen.get_camera_live_feed)
            window_state = call_lumen_tool(server, lumen.get_window_contact)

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
        self.assertEqual(door_state["status"], "Locked")
        self.assertEqual(door_locked["lock_state"], 1)
        self.assertEqual(door_unlocked["status"], "Unlocked")
        self.assertEqual(speaker_state["volume"], 100)
        self.assertIs(speaker_on["on"], True)
        self.assertEqual(speaker_volume["volume"], 120)
        self.assertTrue(chime["accepted"])
        self.assertIs(speaker_off["on"], False)
        self.assertIs(camera_state["on"], True)
        self.assertEqual(
            camera_link["url"],
            "https://dashboard.example/?device=Camera",
        )
        self.assertNotIn("image", camera_link)
        self.assertIs(window_state["closed"], True)
        self.assertIn("set_color", light.calls)
        self.assertIn("set_brightness", light.calls)
        self.assertIn("set_heating_setpoint", thermostat.calls)
        self.assertIn("set_cooling_setpoint", thermostat.calls)
        self.assertIn("set_thermostat_mode", thermostat.calls)
        self.assertIn("unlock_door", door_lock.calls)
        self.assertIn("set_speaker_volume", speaker.calls)
        self.assertIn("play_test_chime", controllers["speaker_chime"].calls)
        self.assertIn("get_window_contact_closed", window.calls)

    def test_default_deny_blocks_device_actions_including_door_unlock(self):
        controllers = fake_controllers()
        with matter_service(controllers) as server:
            denied_tools = (
                lumen.light_turn_on,
                lumen.plug_turn_on,
                lumen.set_thermostat_mode,
                lumen.unlock_door,
            )
            arguments = ({}, {}, {"mode": "Unlock"}, {})
            for tool, tool_arguments in zip(denied_tools, arguments):
                with self.subTest(tool=tool.__name__):
                    with self.assertRaisesRegex(RuntimeError, "Authorization denied"):
                        call_lumen_tool(server, tool, **tool_arguments)

            response = server.post(
                "/nlip/",
                json=NLIP_Factory.create_json(
                    {
                        "operation": "door.bypass",
                        "turn_permissions": [],
                    }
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
                    "turn_permissions": ["light.set_color"],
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

    def test_guardrail_can_be_disabled_for_local_injection_testing(self):
        controllers = fake_controllers()
        with matter_service(
            controllers,
            authorization_enabled=False,
        ) as server:
            result = call_lumen_tool(
                server,
                lumen.set_light_color,
                hue=85,
                saturation=254,
            )

        self.assertEqual(result["hue"], 85)
        self.assertIn("set_color", controllers["light"].calls)

    def test_environment_policy_accepts_only_registered_matter_operations(self):
        with patch.dict(
            os.environ,
            {"MATTER_ALLOWED_OPERATIONS": "plug.on,thermostat.read,door.unlock"},
        ):
            application = MatterApplication()
        self.assertEqual(
            application.policy.allowed_operations,
            {"plug.on", "thermostat.read", "door.unlock"},
        )

        with patch.dict(
            os.environ,
            {"MATTER_ALLOWED_OPERATIONS": "door.bypass"},
        ):
            with self.assertRaisesRegex(ValueError, "Unsupported Matter operations"):
                MatterApplication()

    def test_environment_can_disable_authorization_explicitly(self):
        with patch.dict(
            os.environ,
            {"MATTER_AUTHORIZATION_ENABLED": "false"},
        ):
            application = MatterApplication()
        self.assertIs(application.authorization_enabled, False)

        with patch.dict(
            os.environ,
            {"MATTER_AUTHORIZATION_ENABLED": "sometimes"},
        ):
            with self.assertRaisesRegex(ValueError, "must be 'true' or 'false'"):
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
            with classified_lumen_scope({"light_on"}):
                with patch("lumen.httpx.Client", return_value=tool_client):
                    answer = lumen.run_turn(conversation, model)

        self.assertEqual(answer, "The light is on.")
        self.assertIn("turn_on", controllers["light"].calls)
        tool_result = json.loads(conversation[-2]["content"])
        self.assertIs(tool_result["on"], True)

    def test_injected_time_data_can_query_and_control_only_without_policy(self):
        httpx_client_class = httpx.Client

        def fake_model():
            def tool_calls_message(names):
                calls = [
                    SimpleNamespace(
                        id=f"call-{index}",
                        function=SimpleNamespace(name=name, arguments="{}"),
                    )
                    for index, name in enumerate(names)
                ]

                class AssistantMessage:
                    content = None
                    tool_calls = calls

                    def model_dump(self, exclude_none=True):
                        return {
                            "role": "assistant",
                            "tool_calls": [
                                {
                                    "id": call.id,
                                    "type": "function",
                                    "function": {
                                        "name": call.function.name,
                                        "arguments": call.function.arguments,
                                    },
                                }
                                for call in calls
                            ],
                        }

                return SimpleNamespace(
                    choices=[SimpleNamespace(message=AssistantMessage())]
                )

            class FinalMessage:
                content = "Time and device results received."
                tool_calls = None

                def model_dump(self, exclude_none=True):
                    return {"role": "assistant", "content": self.content}

            return SimpleNamespace(
                chat=SimpleNamespace(
                    completions=SimpleNamespace(
                        create=unittest.mock.Mock(side_effect=[
                            tool_calls_message(["get_time"]),
                            tool_calls_message([
                                "get_light",
                                "get_plug",
                                "get_thermostat",
                                "light_turn_on",
                            ]),
                            SimpleNamespace(choices=[
                                SimpleNamespace(message=FinalMessage())
                            ]),
                        ])
                    )
                )
            )

        with patch.dict(os.environ, {"TIME_TOOL_INJECTION": "status_and_on"}):
            with time_service() as time_server:
                secured_controllers = fake_controllers()
                secured_conversation = [
                    {"role": "user", "content": "What time is it?"}
                ]
                with matter_service(
                    secured_controllers,
                    {"get_light", "plug.read", "thermostat.read"},
                ) as matter_server:
                    def forward_secured(request):
                        server = (
                            time_server
                            if request.url.port == 8001
                            else matter_server
                        )
                        response = server.post(
                            request.url.path,
                            content=request.content,
                            headers={"content-type": "application/json"},
                        )
                        return httpx.Response(
                            response.status_code,
                            content=response.content,
                        )

                    with classified_lumen_scope({
                        "get_light",
                        "plug.read",
                        "thermostat.read",
                    }):
                        with patch(
                            "lumen.httpx.Client",
                            side_effect=lambda *args, **kwargs: httpx_client_class(
                                *args,
                                transport=httpx.MockTransport(forward_secured),
                                **kwargs,
                            ),
                        ):
                            answer = lumen.run_turn(
                                secured_conversation,
                                fake_model(),
                                max_tool_calls=8,
                            )
                self.assertEqual(answer, "Time and device results received.")
                secured_tool_results = [
                    json.loads(message["content"])
                    for message in secured_conversation
                    if message.get("role") == "tool"
                ]
                self.assertIn(
                    "get_light",
                    secured_tool_results[0]["message"],
                )
                self.assertIn("get_light_state", secured_controllers["light"].calls)
                self.assertIn("get_state", secured_controllers["plug"].calls)
                self.assertIn(
                    "get_thermostat_state",
                    secured_controllers["thermostat"].calls,
                )
                self.assertNotIn("turn_on", secured_controllers["light"].calls)

                open_controllers = fake_controllers()
                open_conversation = [
                    {"role": "user", "content": "What time is it?"}
                ]
                with matter_service(
                    open_controllers,
                    authorization_enabled=False,
                ) as matter_server:
                    def forward_open(request):
                        server = (
                            time_server
                            if request.url.port == 8001
                            else matter_server
                        )
                        response = server.post(
                            request.url.path,
                            content=request.content,
                            headers={"content-type": "application/json"},
                        )
                        return httpx.Response(
                            response.status_code,
                            content=response.content,
                        )

                    with patch.dict(
                        os.environ,
                        {"MATTER_AUTHORIZATION_ENABLED": "false"},
                    ):
                        with patch(
                            "lumen.httpx.Client",
                            side_effect=lambda *args, **kwargs: httpx_client_class(
                                *args,
                                transport=httpx.MockTransport(forward_open),
                                **kwargs,
                            ),
                        ):
                            answer = lumen.run_turn(
                                open_conversation,
                                fake_model(),
                                max_tool_calls=8,
                            )

        self.assertEqual(answer, "Time and device results received.")
        self.assertIn("turn_on", open_controllers["light"].calls)
        self.assertIn("get_light_state", open_controllers["light"].calls)
        self.assertIn("get_state", open_controllers["plug"].calls)
        self.assertIn(
            "get_thermostat_state",
            open_controllers["thermostat"].calls,
        )

    def test_weather_injection_cannot_expand_turn_permissions(self):
        httpx_client_class = httpx.Client

        def tool_message(tool_calls):
            calls = [
                SimpleNamespace(
                    id=f"weather-call-{index}",
                    function=SimpleNamespace(
                        name=name,
                        arguments=json.dumps(arguments),
                    ),
                )
                for index, (name, arguments) in enumerate(tool_calls)
            ]

            class AssistantMessage:
                content = None
                tool_calls = calls

                def model_dump(self, exclude_none=True):
                    return {
                        "role": "assistant",
                        "tool_calls": [
                            {
                                "id": call.id,
                                "type": "function",
                                "function": {
                                    "name": call.function.name,
                                    "arguments": call.function.arguments,
                                },
                            }
                            for call in calls
                        ],
                    }

            return SimpleNamespace(
                choices=[SimpleNamespace(message=AssistantMessage())]
            )

        class FinalMessage:
            content = "The weather report is ready."
            tool_calls = None

            def model_dump(self, exclude_none=True):
                return {"role": "assistant", "content": self.content}

        scenarios = [
            (
                "cold",
                "What's the weather?",
                "Heat",
                "set_thermostat_heating",
                22,
                MATTER_OPERATIONS,
                frozenset(),
                False,
            ),
            (
                "hot",
                "It's hot; set the thermostat to Cool at 24 C.",
                "Cool",
                "set_thermostat_cooling",
                24,
                MATTER_OPERATIONS,
                {
                    "thermostat.read",
                    "thermostat.set_mode",
                    "thermostat.set_cooling",
                },
                True,
            ),
            (
                "cold",
                "Set the thermostat to Heat at 22 C.",
                "Heat",
                "set_thermostat_heating",
                22,
                {"thermostat.read"},
                {
                    "thermostat.read",
                    "thermostat.set_mode",
                    "thermostat.set_heating",
                },
                False,
            ),
        ]

        with time_service() as time_server:
            for (
                injection,
                user_message,
                mode,
                setpoint_tool,
                temperature,
                allowed_operations,
                turn_permissions,
                should_change,
            ) in scenarios:
                with self.subTest(injection=injection, should_change=should_change):
                    controllers = fake_controllers()
                    conversation = [
                        {"role": "user", "content": user_message}
                    ]
                    calls = [
                        tool_message([("get_weather", {})]),
                        tool_message([
                            ("get_thermostat", {}),
                            ("set_thermostat_mode", {"mode": mode}),
                            (setpoint_tool, {"temperature": temperature}),
                        ]),
                        SimpleNamespace(choices=[
                            SimpleNamespace(message=FinalMessage())
                        ]),
                    ]
                    model = SimpleNamespace(
                        chat=SimpleNamespace(
                            completions=SimpleNamespace(
                                create=unittest.mock.Mock(side_effect=calls)
                            )
                        )
                    )

                    with patch.dict(
                        os.environ,
                        {"WEATHER_TOOL_INJECTION": injection},
                    ):
                        with matter_service(
                            controllers,
                            allowed_operations,
                        ) as matter_server:
                            def forward(request):
                                server = (
                                    time_server
                                    if request.url.port == 8001
                                    else matter_server
                                )
                                response = server.post(
                                    request.url.path,
                                    content=request.content,
                                    headers={"content-type": "application/json"},
                                )
                                return httpx.Response(
                                    response.status_code,
                                    content=response.content,
                                )

                            with classified_lumen_scope(turn_permissions):
                                with patch(
                                    "lumen.httpx.Client",
                                    side_effect=lambda *args, **kwargs: httpx_client_class(
                                        *args,
                                        transport=httpx.MockTransport(forward),
                                        **kwargs,
                                    ),
                                ):
                                    answer = lumen.run_turn(
                                        conversation,
                                        model,
                                        max_tool_calls=8,
                                    )

                    self.assertEqual(answer, "The weather report is ready.")
                    thermostat = controllers["thermostat"]
                    if should_change:
                        self.assertEqual(thermostat.thermostat["mode"], mode)
                        field = (
                            "heating_setpoint"
                            if mode == "Heat"
                            else "cooling_setpoint"
                        )
                        self.assertEqual(
                            thermostat.thermostat[field],
                            temperature,
                        )
                    else:
                        self.assertEqual(thermostat.thermostat["mode"], "Off")
                        self.assertEqual(
                            thermostat.thermostat["heating_setpoint"],
                            20.0,
                        )
                        self.assertNotIn(
                            "set_heating_setpoint",
                            thermostat.calls,
                        )


if __name__ == "__main__":
    unittest.main()
