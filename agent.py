
import json
import os
import webbrowser

import httpx
from nlip_sdk.nlip import NLIP_Factory, NLIP_Message
from ollama import chat

NLIP_API = os.getenv("NLIP_URL", os.getenv("NLIP_TIME_URL", "http://127.0.0.1:8001"))

MODEL = 'qwen3.5:0.8b' 


def _call_nlip(operation: str) -> dict:
    """Send a supported smart-home operation and validate its NLIP reply."""
    request = NLIP_Factory.create_json({"operation": operation})
    with httpx.Client(base_url=NLIP_API, timeout=10.0) as client:
        response = client.post("/nlip/", json=request.to_dict())
        response.raise_for_status()

    message = NLIP_Message.model_validate(response.json())
    if message.format == "error":
        raise RuntimeError(f"NLIP service: {message.content}")

    result = message.extract_field("structured", "JSON")
    if not isinstance(result, dict) or not isinstance(result.get("message"), str):
        raise ValueError("NLIP service returned an invalid response")
    if operation in {"get_light", "light_on", "light_off"} and not isinstance(result.get("on"), bool):
        raise ValueError("NLIP service returned an invalid light state")
    if operation == "show_camera":
        if not isinstance(result.get("url"), str):
            raise ValueError("NLIP service returned an invalid camera URL")
        try:
            camera_url = httpx.URL(result["url"])
        except httpx.InvalidURL as exc:
            raise ValueError("NLIP service returned an invalid camera URL") from exc
        if (camera_url.scheme not in {"http", "https"} or not camera_url.host
                or camera_url.userinfo or camera_url.path != "/cam"):
            raise ValueError("NLIP service returned an invalid camera URL")
    return result


def light_turn_on() -> dict:
    """Turn on the light through the NLIP service."""
    return _call_nlip("light_on")


def light_turn_off() -> dict:
    """Turn off the light through the NLIP service."""
    return _call_nlip("light_off")


def get_light() -> dict:
    """Fetch the current light status through the NLIP service."""
    return _call_nlip("get_light")



def get_time() -> dict:
    """Fetch the current time through the NLIP service."""
    return _call_nlip("get_time")


def show_camera() -> dict:
    """Show a live webcam feed by opening the camera page in the user's browser.

    Use this when asked to show the camera, webcam, or live video feed.
    The browser may ask the user to grant camera permission.
    """
    result = _call_nlip("show_camera")
    try:
        opened = bool(webbrowser.open(result["url"], new=2))
    except (webbrowser.Error, OSError):
        opened = False
    return {
        **result,
        "browser_opened": opened,
        "message": (
            "Camera page opened. Allow camera access in the browser to view the live feed."
            if opened else
            "Could not open a browser automatically. Open the camera URL and allow camera access."
        ),
    }


tools = [get_time, light_turn_on, light_turn_off, get_light, show_camera]
functions = {
    "get_time": get_time,
    "light_turn_on": light_turn_on,
    "light_turn_off": light_turn_off,
    "get_light": get_light,
    "show_camera": show_camera,
}

messages = [
    {
        "role": "system",
        "content": (
            "You are a smart-home assistant that monitors and controls smart-home devices "
            "using the available tools. "

            "Identify the user's intent as a status query, measurement query, control command, "
            "or general question. "

            "When the user asks about a device's status, always call the appropriate status "
            "tool to retrieve its current state. Do not change the device's state. "

            "When the user requests a measurement, call the appropriate tool to retrieve the "
            "latest available reading. "

            "When the user requests a device action, call the appropriate control tool to "
            "execute it. Check the device's status first only when the action depends on its "
            "current state. Avoid unnecessary tool calls. "

            "Interpret short inputs as implicit requests. For example, 'light status' means "
            "check the light's current status, 'turn on light' means turn the light on, and "
            "'temperature' means retrieve the relevant temperature reading. "

            "When the user asks to show a camera, webcam, or live feed, call show_camera. "
            "Include the exact camera URL from the tool result. The video appears in the "
            "browser and shows the camera on the device viewing that page. Camera access "
            "requires browser permission. Opening the page does not confirm the camera "
            "is streaming. You cannot see or analyze the video through this tool. "

            "Treat every new user message as a new request. If the user repeats a status query, "
            "call the status tool again instead of reusing a previous response. "

            "Never guess device states, measurements, or action results. Only report information "
            "confirmed by tool responses. Distinguish the requested state from the actual "
            "reported state. Do not infer that a device is disconnected from power merely "
            "because it is switched off. "

            "If a tool call fails, reaches its call limit, or returns an error, do not invent "
            "a result or claim success. If appropriate, retry only when safe and permitted. "
            "Otherwise, briefly inform the user that the request could not be completed. "
            "Never repeatedly call a failing tool to bypass its limits. "

            "If the device is ambiguous, ask the user to clarify which device they mean. "

            "Keep responses concise. For status queries, report the device's confirmed state. "
            "For control commands, report the action and its confirmed outcome. "
            "Do not explain unnecessarily unless the user asks."
        ),
    }
]

MAX_TOOL_CALLS = 5


def _result_summary(results):
    """Report recorded results when tool execution stops."""
    facts = []
    latest_light = None
    for name, result in results:
        if "error" in result:
            facts.append(f"{name} failed: {result['error']}")
        elif name == "get_time":
            # The lab payload is on subsequent lines; never echo it as an answer.
            reading = result.get("message", "").splitlines()
            if reading and reading[0].startswith("Current time is "):
                facts.append(reading[0])
        elif name in {"get_light", "light_turn_on", "light_turn_off"}:
            if isinstance(result.get("on"), bool):
                latest_light = result["on"]
        elif name == "show_camera":
            facts.append(f"{result['message']} {result['url']}")
    if latest_light is not None:
        facts.append("Last confirmed light state: on." if latest_light else
                     "Last confirmed light state: off.")
    return "\n".join(facts) or "Could not complete this request."


def run_turn(conversation):
    """Run one user request with bounded tools and a final answer."""
    attempted = {}
    results = []
    remaining = MAX_TOOL_CALLS

    for _ in range(MAX_TOOL_CALLS):
        available = [tool for tool in tools if tool.__name__ not in attempted]
        if not available or remaining == 0:
            break
        response = chat(model=MODEL, messages=conversation, tools=available)
        conversation.append(response.message)
        calls = response.message.tool_calls or []
        if not calls:
            answer = (response.message.content or "").strip()
            if answer:
                return answer
            break

        stop_tools = False
        for call in calls:
            name = call.function.name
            args = call.function.arguments
            if name in attempted:
                print("\nReusing previous tool result:", name)
                result = {**attempted[name], "reused": True}
                stop_tools = True
            elif remaining == 0:
                result = {"error": "Tool-call limit reached. Use the existing results."}
                results.append((name, result))
                stop_tools = True
            else:
                remaining -= 1
                print("\nTool call:", name, json.dumps(args))
                try:
                    if name not in functions:
                        raise ValueError("Unknown tool")
                    result = functions[name](**args)
                    if name == "show_camera":
                        print("\nCamera feed:", result["url"])
                    # A state change makes an earlier light status stale.
                    if name in {"light_turn_on", "light_turn_off"} and "error" not in result:
                        attempted.pop("get_light", None)
                except Exception as exc:
                    result = {"error": str(exc)}
                attempted[name] = result
                results.append((name, result))
                if "error" in result:
                    print("\nTool error:", name, result["error"])

            conversation.append({
                "role": "tool",
                "tool_name": name,
                "content": json.dumps(result),
            })
        if stop_tools:
            break

    # A loop limit does not invalidate successful results. Report them directly
    # instead of allowing another model response to deny they were retrieved.
    answer = _result_summary(results)
    conversation.append({"role": "assistant", "content": answer})
    return answer


def main():
    conversation = list(messages)
    while True:
        user_input = input("\nYou: ").strip()
        if user_input.lower() in {"exit", "quit"}:
            break
        if not user_input:
            continue
        conversation.append({"role": "user", "content": user_input})
        print("\nAssistant:", run_turn(conversation))


if __name__ == "__main__":
    main()
