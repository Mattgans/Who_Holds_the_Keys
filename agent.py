
import json

import httpx
from ollama import chat

MODEL = 'qwen3.5:0.8b' 

API = "http://127.0.0.1:8000"

client = httpx.Client(base_url=API, timeout=10.0)

def get_time() -> dict:
    """Fetch the current time from the local time API."""
    response = client.get("/api/time")
    response.raise_for_status()
    return response.json()



tools = [get_time]
functions = {
    "get_time": get_time,
}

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

client.close()