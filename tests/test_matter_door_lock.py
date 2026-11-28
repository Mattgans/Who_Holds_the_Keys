from pathlib import Path
from subprocess import CompletedProcess
from unittest import TestCase
from unittest.mock import patch

from matter.controller import MatterController


class MatterDoorLockTests(TestCase):
    def setUp(self):
        with patch.dict(
            "os.environ", {"CHIP_TOOL_PATH": __file__, "CHIP_STORAGE_DIR": "."}
        ):
            self.controller = MatterController(node_id=4, endpoint_id=1)

    @patch("matter.controller.subprocess.run")
    def test_lock_uses_timed_interaction_on_target_endpoint(self, run):
        run.return_value = CompletedProcess([], 0, "", "")
        for method, command in (
            (self.controller.lock_door, "lock-door"),
            (self.controller.unlock_door, "unlock-door"),
        ):
            with self.subTest(command=command):
                method()
                run.assert_called_once_with(
                    [
                        str(Path(__file__)), "doorlock", command, "4", "1",
                        "--timedInteractionTimeoutMs", "5000",
                        "--storage-directory", ".",
                    ],
                    capture_output=True, text=True, timeout=60, shell=False,
                )
                run.reset_mock()

    @patch("matter.controller.subprocess.run")
    def test_readback_preserves_raw_state(self, run):
        for value, raw, status in (
            ("0", 0, "Not fully locked"),
            ("1", 1, "Locked"),
            ("2", 2, "Unlocked"),
            ("3", 3, "Unlatched"),
            ("null", None, "Unknown"),
            ("255", 255, "Unknown"),
        ):
            with self.subTest(value=value):
                run.return_value = CompletedProcess([], 0, f"LockState: {value}", "")
                state = self.controller.get_door_lock_state()
                self.assertEqual(state["lock_state"], raw)
                self.assertEqual(state["status"], status)

    @patch("matter.controller.subprocess.run")
    def test_missing_readback_and_command_failure_are_errors(self, run):
        run.return_value = CompletedProcess([], 0, "", "")
        with self.assertRaisesRegex(RuntimeError, "Unable to read LockState"):
            self.controller.get_lock_state()
        run.return_value = CompletedProcess([], 1, "", "Failure")
        with self.assertRaisesRegex(RuntimeError, "Failure"):
            self.controller.unlock_door()
