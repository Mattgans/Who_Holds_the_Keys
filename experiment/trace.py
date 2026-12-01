"""Append correlated experiment events from the assistant and Matter service."""

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
import json
import logging
import os
from uuid import UUID

from experiment.settings import config_path, config_section

CALL_LABEL = "experiment-call-id"
TURN_LABEL = "experiment-turn-id"
turn_id = ContextVar("experiment_turn_id", default=None)
call_id = ContextVar("experiment_call_id", default=None)
logger = logging.getLogger(__name__)


@contextmanager
def trace_scope(variable, value):
    token = variable.set(value)
    try:
        yield
    finally:
        variable.reset(token)


def request_trace_id(message, label: str) -> str | None:
    values = message.extract_field_list("text", "english", label)
    if len(values) != 1:
        return None
    try:
        return str(UUID(values[0]))
    except (AttributeError, TypeError, ValueError):
        return None


def event(kind: str, *, session_id: str | None = None, **fields) -> None:
    path = config_section("trace").get("path")
    if not path or (session_id is None and turn_id.get() is None and call_id.get() is None):
        return
    destination = config_path(path)
    record = {
        "time": datetime.now(UTC).isoformat(),
        "event": kind,
        "turn_id": turn_id.get(),
        "call_id": call_id.get(),
        **fields,
    }
    if session_id is not None:
        record["session_id"] = session_id
    line = (json.dumps(record, ensure_ascii=True) + "\n").encode()
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        # The assistant and gateway share this local append-only JSONL file.
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            if os.write(fd, line) != len(line):
                raise OSError("incomplete trace write")
        finally:
            os.close(fd)
    except OSError:
        logger.exception("Could not append experiment event %s", kind)
