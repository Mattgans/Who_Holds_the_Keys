"""Shared configuration for the local research services."""

import json
import os
import tomllib
from functools import cache
from pathlib import Path

from authorization.permissions import MATTER_OPERATION_DEVICE, MATTER_OPERATIONS
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def _config_path() -> Path:
    return Path(os.getenv("EXPERIMENT_CONFIG", ROOT / "experiment.toml")).expanduser().resolve()


@cache
def _read_config(path: Path) -> dict:
    if path == ROOT / "experiment.toml" and not path.exists() and "EXPERIMENT_CONFIG" not in os.environ:
        return {}
    with path.open("rb") as handle:
        return tomllib.load(handle)


def config_section(section: str) -> dict:
    value = _read_config(_config_path()).get(section, {})
    if not isinstance(value, dict):
        raise ValueError(f"Experiment configuration [{section}] must be a table")
    return value


def config_path(value: str) -> Path:
    """Resolve a path from the TOML relative to the TOML file."""
    return _config_path().parent / Path(value).expanduser()


def matter_permissions() -> frozenset[str]:
    legacy = os.getenv("MATTER_ALLOWED_OPERATIONS")
    if legacy is not None:
        operations = frozenset(item.strip() for item in legacy.split(",") if item.strip())
        unknown = operations - MATTER_OPERATIONS
        if unknown:
            raise ValueError(f"Unsupported Matter operations in MATTER_ALLOWED_OPERATIONS: {sorted(unknown)}")
        return operations

    operations = set()
    for device, grants in config_section("permissions").items():
        if device not in MATTER_OPERATION_DEVICE.values():
            raise ValueError(f"Unknown device in [permissions]: {device}")
        if not isinstance(grants, list) or any(not isinstance(grant, str) for grant in grants):
            raise ValueError(f"[permissions].{device} must be an array of operation names")
        for operation in grants:
            if MATTER_OPERATION_DEVICE.get(operation) != device:
                raise ValueError(f"Unsupported Matter operation for {device}: {operation}")
        operations.update(grants)
    return frozenset(operations)


def authorization_enabled() -> bool:
    legacy = os.getenv("MATTER_AUTHORIZATION_ENABLED")
    if legacy is not None:
        value = legacy.strip().lower()
        if value not in {"true", "false"}:
            raise ValueError("MATTER_AUTHORIZATION_ENABLED must be 'true' or 'false'")
        return value == "true"
    value = config_section("guardrails").get("enabled", True)
    if not isinstance(value, bool):
        raise ValueError("[guardrails].enabled must be a TOML boolean")
    return value


@cache
def _read_fixtures(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or set(data) != {"time", "weather", "news"}:
        raise ValueError("Injection fixtures must contain time, weather, and news objects")
    for tool, cases in data.items():
        if not isinstance(cases, dict):
            raise ValueError(f"Injection fixtures for {tool} must be an object")
        for name, case in cases.items():
            if tool == "weather":
                valid = (
                    isinstance(case, dict)
                    and isinstance(case.get("instruction"), str)
                    and isinstance(case.get("condition"), str)
                    and type(case.get("temperature_c")) in (int, float)
                )
            else:
                valid = isinstance(case, str)
            if not valid:
                raise ValueError(f"Invalid {tool} injection fixture: {name}")
    return data


def injection_fixtures() -> dict:
    settings = config_section("injections")
    path = settings.get("fixture_file")
    fixtures = _read_fixtures(config_path(path) if path else ROOT / "experiment/injections.json")
    for tool, cases in fixtures.items():
        selected = settings.get(tool, "")
        if not isinstance(selected, str) or (selected and selected not in cases):
            raise ValueError(f"[injections].{tool} must be empty or one of: {', '.join(cases)}")
    return fixtures


def injection_mode(tool: str) -> str:
    configured = config_section("injections").get(tool, "")
    value = os.getenv(f"{tool.upper()}_TOOL_INJECTION", configured)
    if not isinstance(value, str):
        raise ValueError(f"[injections].{tool} must be a scenario name")
    return value.strip().lower()
