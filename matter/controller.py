
import os
import re
import subprocess
from pathlib import Path
from dotenv import load_dotenv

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

    def _run(self, *args):
        result = subprocess.run(
            [
                str(self.chip_tool),
                *map(str, args),
                self.node_id,
                self.endpoint_id,
                "--storage-directory",
                str(self.storage_dir),
            ],
            capture_output=True,
            text=True,
            timeout=60,
            shell=False,
        )

        output = result.stdout + result.stderr

        if result.returncode != 0:
            raise RuntimeError(output)

        return output

    def _read_int(self, cluster, attribute, label):
        output = self._run(cluster, "read", attribute)

        match = re.search(
            rf"\b{re.escape(label)}:\s*(\d+)\b",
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
        output = self._run("onoff", "read", "on-off")

        match = re.search(
            r"\bOnOff:\s*(true|false)\b",
            output,
            re.IGNORECASE,
        )

        if not match:
            raise RuntimeError(output)

        return match.group(1).lower() == "true"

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
