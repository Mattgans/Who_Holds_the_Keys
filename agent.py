
import json
import os

import httpx
from nlip_sdk.nlip import NLIP_Factory, NLIP_Message
from ollama import chat

MODEL = 'qwen3.5:0.8b' 

NLIP_API = os.getenv("NLIP_TIME_URL", "http://127.0.0.1:8001")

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



tools = [get_time]
functions = {
    "get_time": get_time,
}

def main():
    messages = [
        {
            "role": "system",
            "content": (
                "You are a smart-home assistant. "
                "Use the available tools to help the user with their requests."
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
