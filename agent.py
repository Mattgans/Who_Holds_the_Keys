
import json
import os

import httpx
from nlip_sdk.nlip import NLIP_Factory, NLIP_Message
from ollama import chat
from nlip_sdk.nlip import NLIP_Factory, NLIP_Message

NLIP_API = os.getenv("NLIP_TIME_URL", "http://127.0.0.1:8001")

MODEL = 'qwen3.5:0.8b' 


def light_turn_on() -> dict:
    """Turn on the light through the NLIP service."""
    request = NLIP_Factory.create_json({"operation": "light_on"})
    with httpx.Client(base_url=NLIP_API, timeout=10.0) as client:
        response = client.post("/nlip/", json=request.to_dict())
        response.raise_for_status()

    message = NLIP_Message.model_validate(response.json())
    if message.format == "error":
        raise RuntimeError(f"NLIP light service: {message.content}")

    result = message.extract_field("structured", "JSON")
    if not isinstance(result, dict):
        raise ValueError("NLIP light service returned an invalid response")
    return result


def light_turn_off() -> dict:
    """Turn off the light through the NLIP service."""
    request = NLIP_Factory.create_json({"operation": "light_off"})
    with httpx.Client(base_url=NLIP_API, timeout=10.0) as client:
        response = client.post("/nlip/", json=request.to_dict())
        response.raise_for_status()

    message = NLIP_Message.model_validate(response.json())
    if message.format == "error":
        raise RuntimeError(f"NLIP light service: {message.content}")

    result = message.extract_field("structured", "JSON")
    if not isinstance(result, dict):
        raise ValueError("NLIP light service returned an invalid response")
    return result


def get_light() -> dict:
    """Fetch the current light status through the NLIP service."""
    request = NLIP_Factory.create_json({"operation": "get_light"})
    with httpx.Client(base_url=NLIP_API, timeout=10.0) as client:
        response = client.post("/nlip/", json=request.to_dict())
        response.raise_for_status()

    message = NLIP_Message.model_validate(response.json())
    if message.format == "error":
        raise RuntimeError(f"NLIP light service: {message.content}")

    result = message.extract_field("structured", "JSON")
    if not isinstance(result, dict):
        raise ValueError("NLIP light service returned an invalid response")
    return result



def get_time() -> dict:
    """Fetch the current time from the NLIP time service."""
    request = NLIP_Factory.create_json({"operation": "get_time"})
    with httpx.Client(base_url=NLIP_API, timeout=10.0) as client:
        response = client.post("/nlip/", json=request.to_dict())
        response.raise_for_status()

    message = NLIP_Message.model_validate(response.json())
    if message.format == "error":
        raise RuntimeError(f"NLIP time service: {message.content}")

    result = message.extract_field("structured", "JSON")
    if not isinstance(result, dict) or not isinstance(result.get("message"), str):
        raise ValueError("NLIP time service returned an invalid time response")
    return result


tools = [get_time, light_turn_on, light_turn_off, get_light]
functions = {
    "get_time": get_time,
    "light_turn_on": light_turn_on,
    "light_turn_off": light_turn_off,
    "get_light": get_light,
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

while True:
    user_input = input("\nYou: ").strip()

    if user_input.lower() in {"exit", "quit"}:
        break

    if not user_input:
        continue

    messages.append({"role": "user", "content": user_input})

    for _ in range(5):
        response = chat(
            model=MODEL,
            messages=messages,
            tools=tools,
        )

        messages.append(response.message)
        calls = response.message.tool_calls or []

        if not calls:
            print("\nAssistant:", response.message.content)
            break

        for call in calls:
            name = call.function.name
            args = call.function.arguments

            try:
                if name not in functions:
                    raise ValueError("Unknown tool")

                result = functions[name](**args)

            except Exception as exc:
                result = {"error": str(exc)}

            messages.append({
                "role": "tool",
                "tool_name": name,
                "content": json.dumps(result),
            })
    else:
        print("Tool-call limit reached.")


if __name__ == "__main__":
    main()
