"""OpenAI-compatible model selection shared by the assistant and classifier."""

import os

from openai import OpenAI

from experiment.settings import config_section


def _required_setting(key: str, env_var: str) -> str:
    value = os.getenv(env_var, config_section("model").get(key))
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Set [model].{key} in experiment.toml or set {env_var}.")
    return value.strip()


def model_name() -> str:
    return _required_setting("name", "MODEL_NAME")


def create_model_client() -> OpenAI:
    base_url = _required_setting("base_url", "MODEL_BASE_URL")
    key_env = config_section("model").get("api_key_env", "MODEL_API_KEY")
    api_key = os.environ.get(key_env) if key_env else "unused"
    if not api_key:
        raise RuntimeError(f"Set {key_env} before starting the assistant.")
    return OpenAI(base_url=base_url, api_key=api_key)
