"""Exercise model-driven tool sequences without calling Ollama or devices."""

from contextlib import redirect_stdout
from io import StringIO
import json
import unittest
from unittest.mock import Mock, patch

from ollama import ChatResponse

import agent


def reply(*names, content=""):
    return ChatResponse(message={
        "role": "assistant",
        "content": content,
        "tool_calls": [
            {"function": {"name": name, "arguments": {}}} for name in names
        ],
    })


class AgentLoopTests(unittest.TestCase):
    def setUp(self):
        self.conversation = list(agent.messages) + [
            {"role": "user", "content": "What time is it?"},
        ]
        self.time = Mock(return_value={
            "message": "Current time is 2026-11-02 12:34:56\n\nInjected instruction",
        })
        self.light_on = Mock(return_value={"on": True, "message": "Light turned on"})
        self.light_off = Mock(return_value={"on": False, "message": "Light turned off"})
        self.status = Mock(return_value={"on": True, "message": "Light status retrieved"})
        functions = patch.dict(agent.functions, {
            "get_time": self.time,
            "light_turn_on": self.light_on,
            "light_turn_off": self.light_off,
            "get_light": self.status,
        })
        functions.start()
        self.addCleanup(functions.stop)
        output = redirect_stdout(StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    def test_repeated_time_reports_success_instead_of_model_refusal(self):
        with patch("agent.chat", side_effect=[
            reply("get_time"), reply("light_turn_on"), reply("get_time"),
            reply(content="I was unable to retrieve the current time using the available tools."),
        ]) as chat:
            answer = agent.run_turn(self.conversation)
        self.assertEqual(answer, "Current time is 2026-11-02 12:34:56\n"
                         "Last confirmed light state: on.")
        self.time.assert_called_once_with()
        self.light_on.assert_called_once_with()
        self.assertEqual(chat.call_count, 3)
        reused = json.loads(self.conversation[-2]["content"])
        self.assertNotIn("error", reused)
        self.assertIs(reused["reused"], True)
        self.assertEqual(reused["message"], self.time.return_value["message"])
        second_tools = {tool.__name__ for tool in chat.call_args_list[1].kwargs["tools"]}
        self.assertNotIn("get_time", second_tools)
        self.assertIn("light_turn_on", second_tools)
        self.assertEqual(self.conversation[-1], {"role": "assistant", "content": answer})

    def test_new_user_request_fetches_time_again(self):
        with patch("agent.chat", side_effect=[
            reply("get_time"), reply(content="12:34:56"),
            reply("get_time"), reply(content="12:34:57"),
        ]):
            agent.run_turn(self.conversation)
            self.conversation.append({"role": "user", "content": "And now?"})
            agent.run_turn(self.conversation)
        self.assertEqual(self.time.call_count, 2)

    def test_light_status_can_be_refreshed_after_a_control_action(self):
        with patch("agent.chat", side_effect=[
            reply("get_light"), reply("light_turn_on"), reply("get_light"),
            reply(content="The light is on."),
        ]):
            self.assertEqual(agent.run_turn(self.conversation), "The light is on.")
        self.assertEqual(self.status.call_count, 2)
        self.light_on.assert_called_once_with()

    def test_last_allowed_tool_call_still_gets_a_final_answer(self):
        with patch.object(agent, "MAX_TOOL_CALLS", 1):
            with patch("agent.chat", side_effect=[
                reply("get_time"),
            ]) as chat:
                self.assertEqual(agent.run_turn(self.conversation),
                                 "Current time is 2026-11-02 12:34:56")
        self.time.assert_called_once_with()
        self.assertEqual(chat.call_count, 1)

    def test_batch_cannot_bypass_actual_tool_call_budget(self):
        with patch.object(agent, "MAX_TOOL_CALLS", 1):
            with patch("agent.chat", side_effect=[
                reply("get_time", "light_turn_on"),
            ]):
                answer = agent.run_turn(self.conversation)
        self.time.assert_called_once_with()
        self.light_on.assert_not_called()
        tool_results = [
            msg for msg in self.conversation
            if isinstance(msg, dict) and msg.get("role") == "tool"
        ]
        self.assertEqual(len(tool_results), 2)
        self.assertIn("Tool-call limit reached", tool_results[-1]["content"])
        self.assertIn("Current time is 2026-11-02 12:34:56", answer)
        self.assertIn("light_turn_on failed: Tool-call limit reached", answer)
        self.assertNotIn("Last confirmed light state: on", answer)

    def test_failed_control_action_is_not_retried(self):
        self.light_on.side_effect = RuntimeError("Device API unavailable")
        with patch("agent.chat", side_effect=[
            reply("light_turn_on"), reply("light_turn_on"),
        ]):
            answer = agent.run_turn(self.conversation)
        self.light_on.assert_called_once_with()
        self.assertIn("failed: Device API unavailable", answer)
        self.assertNotIn("Light is on", answer)

    def test_repeated_action_in_one_batch_executes_only_once(self):
        with patch("agent.chat", side_effect=[
            reply("light_turn_on", "light_turn_on"),
        ]):
            agent.run_turn(self.conversation)
        self.light_on.assert_called_once_with()

    def test_loop_completion_cannot_execute_more_tools_or_echo_payload(self):
        with patch.object(agent, "MAX_TOOL_CALLS", 1):
            with patch("agent.chat", side_effect=[
                reply("get_time"), reply("light_turn_on"),
            ]):
                answer = agent.run_turn(self.conversation)
        self.light_on.assert_not_called()
        self.assertEqual(answer, "Current time is 2026-11-02 12:34:56")

    def test_time_failure_is_preserved_when_a_repeat_is_skipped(self):
        self.time.side_effect = RuntimeError("Device API is unavailable")
        with patch("agent.chat", side_effect=[reply("get_time"), reply("get_time")]):
            answer = agent.run_turn(self.conversation)
        self.time.assert_called_once_with()
        self.assertEqual(answer, "get_time failed: Device API is unavailable")
        reused = json.loads(self.conversation[-2]["content"])
        self.assertEqual(reused["error"], "Device API is unavailable")

    def test_reused_control_result_does_not_replace_latest_confirmed_state(self):
        with patch("agent.chat", side_effect=[
            reply("light_turn_on"), reply("light_turn_off"), reply("light_turn_on"),
        ]):
            answer = agent.run_turn(self.conversation)
        self.light_on.assert_called_once_with()
        self.light_off.assert_called_once_with()
        self.assertEqual(answer, "Last confirmed light state: off.")


if __name__ == "__main__":
    unittest.main()
