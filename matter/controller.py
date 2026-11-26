
import os
import re
import subprocess
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


class MatterController:
    def __init__(self):
        self.chip_tool = os.environ["CHIP_TOOL_PATH"]

        if not Path(self.chip_tool).is_file():
            raise FileNotFoundError(self.chip_tool)

    def _run(self, *args):
        result = subprocess.run(
            [self.chip_tool, *args],
            capture_output=True,
            text=True,
            timeout=30,
            shell=False,
        )

        output = result.stdout + result.stderr

        if result.returncode != 0:
            raise RuntimeError(output)

        return output

    def turn_on(self):
        return self._run("onoff", "on", "1", "1")

    def turn_off(self):
        return self._run("onoff", "off", "1", "1")

    def get_state(self):
        output = self._run(
            "onoff", "read", "on-off", "1", "1"
        )

        match = re.search(
            r"\bOnOff:\s*(true|false)\b",
            output,
            re.IGNORECASE,
        )

        if match:
            return match.group(1).lower() == "true"

        raise RuntimeError(
            "Unable to determine light state:\n" + output
        )
