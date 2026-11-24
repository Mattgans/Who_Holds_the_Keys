import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    base_url="https://lumen.ncsa.illinois.edu/v1",
    api_key=os.environ["LUMEN_API_KEY"],
)

resp = client.chat.completions.create(
    model="glm-5.3",
    messages=[
        {"role": "user", "content": "What time is it and what timezone am I in?"}
    ],
)

print(resp.usage.prompt_tokens)
print(resp.usage.completion_tokens)
print(resp.usage.total_tokens)
print(resp.choices[0].message.content)