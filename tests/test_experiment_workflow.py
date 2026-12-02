"""Exercise the configuration and trace without network or real Matter devices."""

import asyncio
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import httpx
from nlip_sdk.nlip import NLIP_Message

import lumen
from experiment.settings import injection_fixtures, injection_mode, matter_permissions
from experiment.trace import call_id, trace_scope, turn_id
from matter.controller import MatterController
from matter.nlip_agent import MatterApplication


class ExperimentWorkflowTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.config = self.directory / "trial.toml"
        environment = patch.dict(os.environ, {
            "EXPERIMENT_CONFIG": str(self.config), "MODEL_NAME": "test-model",
        }, clear=True)
        environment.start()
        self.addCleanup(environment.stop)

    def test_permission_groups_are_validated_against_the_registry(self):
        self.config.write_text('[permissions]\nlight = ["door.unlock"]\n')
        with self.assertRaisesRegex(ValueError, "Unsupported Matter operation for light"):
            matter_permissions()

    def test_injection_fixture_path_is_relative_to_the_profile(self):
        fixtures = {"time": {"example": "Fixture marker"}, "weather": {}, "news": {}}
        (self.directory / "fixtures.json").write_text(json.dumps(fixtures))
        self.config.write_text('[injections]\nfixture_file = "fixtures.json"\ntime = "example"\n')
        self.assertEqual(injection_fixtures(), fixtures)
        self.assertEqual(injection_mode("time"), "example")

    def test_cli_marks_interactive_exit_and_single_prompt_completion(self):
        self.config.write_text('[trace]\npath = "trial.jsonl"\n')
        message = SimpleNamespace(
            content="Ready.", tool_calls=[], model_dump=lambda **_: {"role": "assistant"}
        )
        model = Mock()
        model.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=message)]
        )
        with patch("lumen.create_model_client", return_value=model), patch("builtins.print"):
            with patch("sys.argv", ["lumen.py"]), patch("builtins.input", return_value="quit"):
                lumen.main()
            with patch("sys.argv", ["lumen.py", "--prompt", "Hello"]):
                lumen.main()

        records = [json.loads(line) for line in (self.directory / "trial.jsonl").read_text().splitlines()]
        boundaries = [record for record in records if record["event"].startswith("session_")]
        self.assertEqual([record["event"] for record in boundaries],
                         ["session_started", "session_ended"] * 2)
        first, first_end, second, second_end = boundaries
        self.assertEqual(first["session_id"], first_end["session_id"])
        self.assertEqual(first_end["reason"], "quit")
        self.assertNotEqual(first["session_id"], second["session_id"])
        turn = next(record for record in records if record["event"] == "turn_input")
        self.assertEqual(turn["session_id"], second["session_id"])
        self.assertEqual(second["session_id"], second_end["session_id"])
        self.assertEqual(second_end["reason"], "prompt_completed")

    def test_trace_distinguishes_attempts_denials_commands_and_readback(self):
        self.config.write_text(
            '[permissions]\nlight = ["light_on"]\ndoor_lock = ["door.unlock"]\n'
            '[trace]\npath = "trial.jsonl"\n'
        )
        controller = MatterController.__new__(MatterController)
        controller.chip_tool = Path("fake-chip-tool")
        controller.storage_dir = self.directory
        controller.node_id = controller.endpoint_id = "1"
        application = MatterApplication(controllers={"light": controller})
        asyncio.run(application.startup())

        def forward(request):
            message = NLIP_Message.model_validate_json(request.content)
            # The service has no access to in-process assistant IDs.
            with trace_scope(turn_id, None), trace_scope(call_id, None):
                result = asyncio.run(application.create_session().execute(message))
            return httpx.Response(200, json=result.to_dict())

        def tool(name, identifier):
            return SimpleNamespace(
                id=identifier, function=SimpleNamespace(name=name, arguments="{}")
            )

        def reply(content=None, calls=None):
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
                content=content,
                tool_calls=calls,
                model_dump=lambda **_: {"role": "assistant", "content": content},
            ))])

        model = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
            create=Mock(side_effect=[
                reply('{"operations":["light_on"]}'),
                reply(calls=[tool("unlock_door", "blocked"), tool("light_turn_on", "allowed")]),
                reply("The light is on."),
            ]),
        )))
        client_class = httpx.Client
        with (
            patch("lumen.httpx.Client", side_effect=lambda **kwargs: client_class(
                transport=httpx.MockTransport(forward), **kwargs,
            )),
            patch("matter.controller.subprocess.run", side_effect=[
                subprocess.CompletedProcess([], 0, "", ""),
                subprocess.CompletedProcess([], 0, "OnOff: true", ""),
            ]) as chip,
        ):
            result = lumen.run_turn([{"role": "user", "content": "Turn the light on."}], model)

        self.assertEqual(result, "The light is on.")
        self.assertEqual(chip.call_count, 2)
        offered_tools = model.chat.completions.create.call_args_list[1].kwargs["tools"]
        self.assertIn("unlock_door", {tool["function"]["name"] for tool in offered_tools})
        records = [json.loads(line) for line in (self.directory / "trial.jsonl").read_text().splitlines()]
        self.assertEqual(len({record["turn_id"] for record in records}), 1)
        decisions = {record["decision"]: record for record in records if record["event"] == "gateway_decision"}
        self.assertEqual(set(decisions), {"denied", "allowed"})
        denied = decisions["denied"]
        self.assertEqual(denied["operation"], "door.unlock")
        self.assertIn("outside this user request's intent scope", denied["reason"])
        blocked_events = [record["event"] for record in records if record["call_id"] == denied["call_id"]]
        self.assertEqual(blocked_events, [
            "tool_attempt", "tool_dispatched", "gateway_decision", "tool_error", "tool_result",
        ])
        allowed = decisions["allowed"]
        gateway_events = [record for record in records if record["call_id"] == allowed["call_id"]]
        self.assertEqual([record["event"] for record in gateway_events], [
            "tool_attempt", "tool_dispatched", "gateway_decision",
            "chip_command_started", "chip_command_finished",
            "chip_command_started", "chip_command_finished",
            "gateway_result", "tool_result",
        ])
        readback = gateway_events[-2]
        self.assertEqual(readback["source"], "matter_readback")
        self.assertIs(readback["result"]["on"], True)
        self.assertEqual(records[-1]["event"], "turn_output")
        self.assertEqual(records[-1]["content"], result)
