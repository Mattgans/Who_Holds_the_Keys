
import os
import re
import subprocess
from pathlib import Path
from dotenv import load_dotenv

from experiment.trace import call_id, event

load_dotenv()


class MatterController:
    def __init__(self, node_id=1, endpoint_id=1):
        self.chip_tool = Path(
            os.environ["CHIP_TOOL_PATH"]
        ).expanduser()

        self.storage_dir = Path(
            os.environ["CHIP_STORAGE_DIR"]
        ).expanduser()

        self.node_id = str(node_id)
        self.endpoint_id = str(endpoint_id)

        if not self.chip_tool.is_file():
            raise FileNotFoundError(self.chip_tool)

        if not self.storage_dir.is_dir():
            raise FileNotFoundError(self.storage_dir)

    def _run(self, *args, options=()):
        trace = {
            "node_id": self.node_id,
            "endpoint_id": self.endpoint_id,
            "cluster": args[0],
            "command": args[1],
        } if call_id.get() else None
        if trace is not None:
            event("chip_command_started", **trace)
        try:
            result = subprocess.run(
                [
                    str(self.chip_tool),
                    *map(str, args),
                    self.node_id,
                    self.endpoint_id,
                    *map(str, options),
                    "--storage-directory",
                    str(self.storage_dir),
                ],
                capture_output=True,
                text=True,
                timeout=60,
                shell=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            if trace is not None:
                event("chip_command_failed", **trace, error_type=type(exc).__name__)
            raise
        if trace is not None:
            event("chip_command_finished", **trace, returncode=result.returncode)

        output = result.stdout + result.stderr

        if result.returncode != 0:
            raise RuntimeError(output)

        return output

    def _read_int(self, cluster, attribute, label):
        output = self._run(cluster, "read", attribute)

        match = re.search(
            rf"\b{re.escape(label)}:\s*(-?\d+)\b",
            output,
        )

        if not match:
            raise RuntimeError(
                f"Unable to read {label}:\n{output}"
            )

        return int(match.group(1))

    def turn_on(self):
        return self._run("onoff", "on")

    def turn_off(self):
        return self._run("onoff", "off")

    def get_state(self):
        return self._read_bool("onoff", "on-off", "OnOff")

    def _read_bool(self, cluster: str, attribute: str, label: str) -> bool:
        output = self._run(cluster, "read", attribute)

        match = re.search(
            rf"\b{re.escape(label)}:\s*(true|false)\b",
            output,
            re.IGNORECASE,
        )

        if not match:
            raise RuntimeError(output)

        return match.group(1).lower() == "true"

    def get_window_contact_closed(self) -> bool:
        return self._read_bool("booleanstate", "state-value", "StateValue")

    def set_color(self, hue, saturation=254):
        if not 0 <= hue <= 254:
            raise ValueError("Hue must be between 0 and 254")

        if not 0 <= saturation <= 254:
            raise ValueError(
                "Saturation must be between 0 and 254"
            )

        return self._run(
            "colorcontrol",
            "move-to-hue-and-saturation",
            hue,
            saturation,
            0,
            0,
            0,
        )

    def get_hue(self):
        return self._read_int(
            "colorcontrol",
            "current-hue",
            "CurrentHue",
        )

    def get_saturation(self):
        return self._read_int(
            "colorcontrol",
            "current-saturation",
            "CurrentSaturation",
        )

    def set_brightness(self, level):
        if not 0 <= level <= 254:
            raise ValueError(
                "Brightness must be between 0 and 254"
            )

        return self._move_to_level(level)

    def _move_to_level(self, level):
        return self._run(
            "levelcontrol",
            "move-to-level",
            level,
            0,
            0,
            0,
        )

    def get_brightness(self):
        return self._read_int(
            "levelcontrol",
            "current-level",
            "CurrentLevel",
        )

    def get_light_state(self):
        return {
            "node_id": int(self.node_id),
            "endpoint_id": int(self.endpoint_id),
            "on": self.get_state(),
            "hue": self.get_hue(),
            "saturation": self.get_saturation(),
            "brightness": self.get_brightness(),
        }

    def get_speaker_volume_limits(self) -> tuple[int, int]:
        return (
            self._read_int("levelcontrol", "min-level", "MinLevel"),
            self._read_int("levelcontrol", "max-level", "MaxLevel"),
        )

    def set_speaker_volume(self, level: int):
        if type(level) is not int:
            raise ValueError("Speaker volume must be an integer")
        minimum, maximum = self.get_speaker_volume_limits()
        if not minimum <= level <= maximum:
            raise ValueError(f"Speaker volume must be between {minimum} and {maximum}")
        return self._move_to_level(level)

    def get_speaker_volume(self) -> int:
        return self._read_int("levelcontrol", "current-level", "CurrentLevel")

    def play_test_chime(self):
        return self._run("chime", "play-chime-sound", options=("--ChimeID", 0))

    def capture_camera_snapshot(self) -> bytes:
        cluster = "cameraavstreammanagement"
        resolution = '{"width":640,"height":480}'
        allocation = self._run(
            cluster, "snapshot-stream-allocate", 0, 30, resolution, resolution, 90,
            options=("--WatermarkEnabled", 0, "--OSDEnabled", 0),
        )
        stream_id = re.search(r"\bsnapshotStreamID:[ \t]*(\d+)\b", allocation, re.IGNORECASE)
        if stream_id is None:
            raise RuntimeError("CHIP Tool did not report the allocated snapshot stream ID")

        try:
            output = self._run(
                cluster, "capture-snapshot", stream_id.group(1), resolution,
                options=("--allow-large-payload", 1),
            )
            # CHIP Tool labels each continuation of the byte string with four dots.
            output = re.sub(r"\x1b\[[0-9;]*m", "", output)
            chunks = re.findall(
                r"\[TOO\][ \t]+(?:data|\.{4}):[ \t]+((?:[0-9A-F]{2})+)[ \t]*$",
                output,
                re.IGNORECASE | re.MULTILINE,
            )
            image = bytes.fromhex("".join(chunks))
            if not image.startswith(b"\xff\xd8") or not image.endswith(b"\xff\xd9"):
                raise RuntimeError("CHIP Tool did not return a complete JPEG snapshot")
            return image
        finally:
            self._run(cluster, "snapshot-stream-deallocate", stream_id.group(1))

    # ==================================================
    # THERMOSTAT
    # ==================================================

    THERMOSTAT_MODES = {
        "Off": 0,
        "Auto": 1,
        "Cool": 3,
        "Heat": 4,
    }

    def get_temperature(self):
        return self._read_int(
            "thermostat",
            "local-temperature",
            "LocalTemperature",
        ) / 100

    def get_heating_setpoint(self):
        return self._read_int(
            "thermostat",
            "occupied-heating-setpoint",
            "OccupiedHeatingSetpoint",
        ) / 100

    def get_cooling_setpoint(self):
        return self._read_int(
            "thermostat",
            "occupied-cooling-setpoint",
            "OccupiedCoolingSetpoint",
        ) / 100

    def get_thermostat_mode(self):
        mode = self._read_int(
            "thermostat",
            "system-mode",
            "SystemMode",
        )

        modes = {
            value: name
            for name, value in self.THERMOSTAT_MODES.items()
        }

        return modes.get(mode, f"Unknown ({mode})")

    def get_thermostat_limits(self):
        attributes = {
            "min_heat": (
                "min-heat-setpoint-limit",
                "MinHeatSetpointLimit",
            ),
            "max_heat": (
                "max-heat-setpoint-limit",
                "MaxHeatSetpointLimit",
            ),
            "min_cool": (
                "min-cool-setpoint-limit",
                "MinCoolSetpointLimit",
            ),
            "max_cool": (
                "max-cool-setpoint-limit",
                "MaxCoolSetpointLimit",
            ),
        }

        limits = {
            key: self._read_int(
                "thermostat", attribute, label
            ) / 100
            for key, (attribute, label)
            in attributes.items()
        }

        limits["deadband"] = self._read_int(
            "thermostat",
            "min-setpoint-dead-band",
            "MinSetpointDeadBand",
        ) / 10

        return limits

    def set_heating_setpoint(self, temperature):
        limits = self.get_thermostat_limits()
        cooling = self.get_cooling_setpoint()

        if not (
            limits["min_heat"]
            <= temperature
            <= limits["max_heat"]
        ):
            raise ValueError(
                "Heating temperature outside supported limits"
            )

        if round(temperature * 100) > round(
            (cooling - limits["deadband"]) * 100
        ):
            raise ValueError(
                "Heating target is too close to cooling target"
            )

        return self._run(
            "thermostat",
            "write",
            "occupied-heating-setpoint",
            round(temperature * 100),
        )

    def set_cooling_setpoint(self, temperature):
        limits = self.get_thermostat_limits()
        heating = self.get_heating_setpoint()

        if not (
            limits["min_cool"]
            <= temperature
            <= limits["max_cool"]
        ):
            raise ValueError(
                "Cooling temperature outside supported limits"
            )

        if round(temperature * 100) < round(
            (heating + limits["deadband"]) * 100
        ):
            raise ValueError(
                "Cooling target is too close to heating target"
            )

        return self._run(
            "thermostat",
            "write",
            "occupied-cooling-setpoint",
            round(temperature * 100),
        )

    def set_thermostat_mode(self, mode):
        if mode not in self.THERMOSTAT_MODES:
            raise ValueError(
                f"Unsupported thermostat mode: {mode}"
            )

        return self._run(
            "thermostat",
            "write",
            "system-mode",
            self.THERMOSTAT_MODES[mode],
        )

    def get_thermostat_state(self):
        return {
            "node_id": int(self.node_id),
            "endpoint_id": int(self.endpoint_id),
            "temperature": self.get_temperature(),
            "heating_setpoint": self.get_heating_setpoint(),
            "cooling_setpoint": self.get_cooling_setpoint(),
            "mode": self.get_thermostat_mode(),
            "limits": self.get_thermostat_limits(),
        }

    def lock_door(self):
        return self._run(
            "doorlock", "lock-door",
            options=("--timedInteractionTimeoutMs", 5000),
        )

    def unlock_door(self):
        return self._run(
            "doorlock", "unlock-door",
            options=("--timedInteractionTimeoutMs", 5000),
        )

    def get_lock_state(self) -> int | None:
        output = self._run("doorlock", "read", "lock-state")
        match = re.search(r"\bLockState:[ \t]*(-?\d+|null)\b", output, re.IGNORECASE)
        if not match:
            raise RuntimeError(f"Unable to read LockState:\n{output}")

        value = match.group(1)
        return None if value.lower() == "null" else int(value)

    def get_door_lock_state(self):
        lock_state = self.get_lock_state()
        labels = {0: "Not fully locked", 1: "Locked", 2: "Unlocked", 3: "Unlatched"}
        return {
            "node_id": int(self.node_id),
            "endpoint_id": int(self.endpoint_id),
            "lock_state": lock_state,
            "status": labels.get(lock_state, "Unknown"),
        }
