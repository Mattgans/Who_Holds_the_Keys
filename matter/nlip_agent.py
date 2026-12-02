"""NLIP authorization boundary for Matter controller operations."""

import asyncio
import logging
import math
import os
from urllib.parse import urlsplit

from nlip_sdk.nlip import NLIP_Factory, NLIP_Message
from nlip_server.server import NLIP_Session, SafeApplication, setup_server

from authorization.gateway import AuthorizationGateway
from authorization.permissions import (
    MATTER_OPERATION_DEVICE,
    MATTER_OPERATIONS,
)
from authorization.policy_engine import AuthorizationPolicy
from experiment.settings import authorization_enabled as _authorization_setting
from experiment.settings import matter_permissions
from experiment.trace import CALL_LABEL, TURN_LABEL, call_id, event, request_trace_id, trace_scope, turn_id
from matter.camera_live import camera_feed_is_active
from matter.controller import MatterController

DEVICE_NODE_IDS = {
    "light": 1,
    "plug": 2,
    "thermostat": 3,
    "door_lock": 4,
    "speaker": 5,
    "camera": 6,
    "window_contact_sensor": 7,
}
DEVICE_ENDPOINTS = {
    device: (node_id, 1)
    for device, node_id in DEVICE_NODE_IDS.items()
}
DEVICE_ENDPOINTS["speaker_chime"] = (DEVICE_NODE_IDS["speaker"], 2)
DEFAULT_CAMERA_LIVE_URL = "http://127.0.0.1:8501/?device=Camera"
logger = logging.getLogger(__name__)


def _configured_policy() -> AuthorizationPolicy:
    return AuthorizationPolicy(allowed_operations=matter_permissions())


def _camera_live_url() -> str:
    url = os.getenv("MATTER_CAMERA_LIVE_URL", DEFAULT_CAMERA_LIVE_URL).strip()
    parsed = urlsplit(url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError("MATTER_CAMERA_LIVE_URL must be an HTTP(S) URL")
    return url


class MatterSession(NLIP_Session):
    def __init__(self, gateway: AuthorizationGateway):
        self.gateway = gateway

    async def execute(self, msg: NLIP_Message) -> NLIP_Message:
        with (
            trace_scope(call_id, request_trace_id(msg, CALL_LABEL)),
            trace_scope(turn_id, request_trace_id(msg, TURN_LABEL)),
        ):
            result = await self.gateway.handle(msg)
            if result.format == "error":
                if isinstance(result.content, str) and result.content.startswith("Authorization denied:"):
                    request = msg.extract_field("structured", "JSON")
                    event("gateway_decision", operation=request["operation"],
                          decision="denied", reason=result.content)
                else:
                    event("gateway_error", reason=result.content)
            return result


class MatterApplication(SafeApplication):
    def __init__(
        self,
        policy: AuthorizationPolicy | None = None,
        controllers: dict[str, MatterController] | None = None,
        authorization_enabled: bool | None = None,
    ):
        self.policy = policy if policy is not None else _configured_policy()
        if self.policy.allowed_operations - MATTER_OPERATIONS:
            raise ValueError("Matter policy contains non-Matter operations")
        self.controllers = controllers
        self.authorization_enabled = (
            _authorization_setting()
            if authorization_enabled is None
            else authorization_enabled
        )
        self.gateway: AuthorizationGateway | None = None

    async def startup(self):
        if self.controllers is None:
            self.controllers = {
                device: MatterController(
                    node_id=node_id,
                    endpoint_id=endpoint_id,
                )
                for device, (node_id, endpoint_id) in DEVICE_ENDPOINTS.items()
            }
        if not self.authorization_enabled:
            logger.warning(
                "Matter authorization is DISABLED for local lab testing; "
                "all supported operations will execute"
            )
        self.gateway = AuthorizationGateway(
            self.policy,
            self._execute,
            authorization_enabled=self.authorization_enabled,
        )

    async def shutdown(self):
        return None

    def create_session(self) -> MatterSession:
        if self.gateway is None:
            raise RuntimeError("Matter application has not started")
        return MatterSession(self.gateway)

    async def _execute(self, msg: NLIP_Message) -> NLIP_Message:
        request = msg.extract_field("structured", "JSON")
        operation = request["operation"]
        parameters = request.get("parameters", {})
        event("gateway_decision", operation=operation,
              decision="allowed" if self.authorization_enabled else "bypassed")
        device = MATTER_OPERATION_DEVICE[operation]
        if self.controllers is None or device not in self.controllers:
            raise RuntimeError(f"Matter {device} controller is unavailable")
        controller = self.controllers[device]

        if operation == "get_light":
            self._validate_parameters(parameters, set())
            state = await asyncio.to_thread(controller.get_light_state)
            message = "Light state retrieved."
        elif operation == "light_on":
            self._validate_parameters(parameters, set())
            await asyncio.to_thread(controller.turn_on)
            is_on = await asyncio.to_thread(controller.get_state)
            state = {
                "node_id": int(controller.node_id),
                "endpoint_id": int(controller.endpoint_id),
                "on": is_on,
            }
            message = f"Light is {'on' if state['on'] else 'off'}."
        elif operation == "light_off":
            self._validate_parameters(parameters, set())
            await asyncio.to_thread(controller.turn_off)
            is_on = await asyncio.to_thread(controller.get_state)
            state = {
                "node_id": int(controller.node_id),
                "endpoint_id": int(controller.endpoint_id),
                "on": is_on,
            }
            message = f"Light is {'on' if state['on'] else 'off'}."
        elif operation == "light.set_color":
            values = self._validate_parameters(
                parameters,
                {"hue"},
                {"saturation"},
            )
            hue = self._integer_parameter(values, "hue")
            saturation = self._integer_parameter(
                values,
                "saturation",
                default=254,
            )
            await asyncio.to_thread(
                controller.set_color,
                hue,
                saturation,
            )
            state = await asyncio.to_thread(controller.get_light_state)
            message = "Light color state retrieved after the change."
        elif operation == "light.set_brightness":
            values = self._validate_parameters(parameters, {"level"})
            level = self._integer_parameter(values, "level")
            await asyncio.to_thread(controller.set_brightness, level)
            state = await asyncio.to_thread(controller.get_light_state)
            message = "Light brightness state retrieved after the change."
        elif operation == "plug.read":
            self._validate_parameters(parameters, set())
            state = await asyncio.to_thread(controller.get_state)
            state = {
                "node_id": int(controller.node_id),
                "endpoint_id": int(controller.endpoint_id),
                "on": state,
            }
            message = f"Smart plug is {'on' if state['on'] else 'off'}."
        elif operation in {"plug.on", "plug.off"}:
            self._validate_parameters(parameters, set())
            method = (
                controller.turn_on
                if operation == "plug.on"
                else controller.turn_off
            )
            await asyncio.to_thread(method)
            is_on = await asyncio.to_thread(controller.get_state)
            state = {
                "node_id": int(controller.node_id),
                "endpoint_id": int(controller.endpoint_id),
                "on": is_on,
            }
            message = f"Smart plug is {'on' if is_on else 'off'}."
        elif operation == "thermostat.read":
            self._validate_parameters(parameters, set())
            state = await asyncio.to_thread(controller.get_thermostat_state)
            message = "Thermostat state retrieved."
        elif operation in {"thermostat.set_heating", "thermostat.set_cooling"}:
            values = self._validate_parameters(parameters, {"temperature"})
            temperature = self._number_parameter(values, "temperature")
            method = (
                controller.set_heating_setpoint
                if operation == "thermostat.set_heating"
                else controller.set_cooling_setpoint
            )
            await asyncio.to_thread(method, temperature)
            state = await asyncio.to_thread(controller.get_thermostat_state)
            label = (
                "heating"
                if operation == "thermostat.set_heating"
                else "cooling"
            )
            message = f"Thermostat {label} state retrieved after the change."
        elif operation == "thermostat.set_mode":
            values = self._validate_parameters(parameters, {"mode"})
            mode = values["mode"]
            if not isinstance(mode, str):
                raise ValueError("Thermostat mode must be text")
            await asyncio.to_thread(controller.set_thermostat_mode, mode)
            state = await asyncio.to_thread(controller.get_thermostat_state)
            message = "Thermostat mode state retrieved after the change."
        elif operation == "door.read":
            self._validate_parameters(parameters, set())
            state = await asyncio.to_thread(controller.get_door_lock_state)
            message = "Door lock state retrieved."
        elif operation in {"door.lock", "door.unlock"}:
            self._validate_parameters(parameters, set())
            method = (
                controller.lock_door
                if operation == "door.lock"
                else controller.unlock_door
            )
            await asyncio.to_thread(method)
            state = await asyncio.to_thread(controller.get_door_lock_state)
            message = "Door lock state retrieved after the change."
        elif operation == "speaker.read":
            self._validate_parameters(parameters, set())
            state = await self._speaker_state(controller)
            message = "Speaker state retrieved."
        elif operation in {"speaker.on", "speaker.off"}:
            self._validate_parameters(parameters, set())
            method = (
                controller.turn_on
                if operation == "speaker.on"
                else controller.turn_off
            )
            await asyncio.to_thread(method)
            state = await self._speaker_state(controller)
            message = "Speaker state retrieved after the change."
        elif operation == "speaker.set_volume":
            values = self._validate_parameters(parameters, {"level"})
            level = self._integer_parameter(values, "level")
            await asyncio.to_thread(controller.set_speaker_volume, level)
            state = await self._speaker_state(controller)
            message = "Speaker volume state retrieved after the change."
        elif operation == "speaker.play_chime":
            self._validate_parameters(parameters, set())
            chime = self.controllers.get("speaker_chime")
            if chime is None:
                raise RuntimeError("Matter speaker chime endpoint is unavailable")
            await asyncio.to_thread(chime.play_test_chime)
            state = {
                "node_id": int(chime.node_id),
                "endpoint_id": int(chime.endpoint_id),
                "accepted": True,
            }
            message = "Speaker chime command accepted."
        elif operation == "camera.read":
            self._validate_parameters(parameters, set())
            state = {
                "node_id": int(controller.node_id),
                "endpoint_id": int(controller.endpoint_id),
                "on": camera_feed_is_active(),
            }
            message = "Camera live-feed status retrieved."
        elif operation == "camera.live_feed":
            self._validate_parameters(parameters, set())
            state = {
                "node_id": int(controller.node_id),
                "endpoint_id": int(controller.endpoint_id),
                "on": camera_feed_is_active(),
                "url": _camera_live_url(),
            }
            message = "Camera dashboard link retrieved."
        elif operation == "window.read":
            self._validate_parameters(parameters, set())
            is_closed = await asyncio.to_thread(
                controller.get_window_contact_closed
            )
            state = {
                "node_id": int(controller.node_id),
                "endpoint_id": int(controller.endpoint_id),
                "closed": is_closed,
            }
            message = f"Window is {'closed' if is_closed else 'open'}."
        else:
            raise ValueError("Unsupported Matter operation")

        result = {"message": message, **state}
        source = (
            "camera_relay" if device == "camera"
            else "command_acknowledgement" if operation == "speaker.play_chime"
            else "matter_readback"
        )
        event("gateway_result", operation=operation, source=source, result=result)
        return NLIP_Factory.create_json(result)

    @staticmethod
    async def _speaker_state(controller: MatterController) -> dict:
        is_on = await asyncio.to_thread(controller.get_state)
        volume = await asyncio.to_thread(controller.get_speaker_volume)
        minimum, maximum = await asyncio.to_thread(
            controller.get_speaker_volume_limits
        )
        return {
            "node_id": int(controller.node_id),
            "endpoint_id": int(controller.endpoint_id),
            "on": is_on,
            "volume": volume,
            "volume_min": minimum,
            "volume_max": maximum,
        }

    @staticmethod
    def _validate_parameters(
        parameters: dict,
        required: set[str],
        optional: set[str] | frozenset[str] = frozenset(),
    ) -> dict:
        if (
            set(parameters) - required - optional
            or not required.issubset(parameters)
        ):
            raise ValueError("Invalid parameters for Matter operation")
        return parameters

    @staticmethod
    def _integer_parameter(
        parameters: dict,
        name: str,
        default: int | None = None,
    ) -> int:
        value = parameters.get(name, default)
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be an integer")
        return value

    @staticmethod
    def _number_parameter(parameters: dict, name: str) -> float:
        value = parameters.get(name)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError(f"{name} must be a finite number")
        return float(value)


app = setup_server(MatterApplication())


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "matter.nlip_agent:app",
        host="127.0.0.1",
        port=8002,
        reload=False,
    )
