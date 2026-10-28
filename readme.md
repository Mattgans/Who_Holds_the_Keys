To add package: ```uv add "package-name"```


To sync: ```uv sync```


To run script: ```uv run "script.py"```

Ollama needs to be manually installed

```curl -fsSL https://ollama.com/install.sh | sh```

or

```powershell irm https://ollama.com/install.ps1 | iex```

Model also needs to be downloaded: ```Ollama pull qwen3.5:0.8b```


**Using api tools**

run the api with

```uv run fastapi dev local-api/main.py```

and in another terminal, run to start chatting

``` uv run agent.py```
