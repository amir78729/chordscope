"""Validated JSON-lines protocol shared by the service and model worker."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

METHOD_IDS = frozenset({"dsp", "htdemucs"})
STAGES = frozenset({"validating", "decoding", "separating", "writing", "verifying"})
EVENTS = frozenset({"stage", "progress", "complete", "error", "heartbeat"})
MAX_EVENT_BYTES = 64 * 1024
STEM_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,31}$")


def is_valid_stem_id(value: Any) -> bool:
    return isinstance(value, str) and STEM_ID_PATTERN.fullmatch(value) is not None


class ProtocolError(ValueError):
    """Raised for an invalid worker request or event."""


def decode_event(line: bytes) -> dict[str, Any]:
    """Decode and minimally validate one bounded worker JSONL event."""

    if not line or len(line) > MAX_EVENT_BYTES:
        raise ProtocolError("Worker emitted an invalid event length.")
    try:
        event = json.loads(line)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("Worker emitted invalid JSON.") from exc
    if not isinstance(event, dict) or event.get("v") != 1 or event.get("event") not in EVENTS:
        raise ProtocolError("Worker emitted an unsupported event.")
    if not isinstance(event.get("run_id"), str):
        raise ProtocolError("Worker event has no run id.")
    stage = event.get("stage")
    if stage is not None and stage not in STAGES:
        raise ProtocolError("Worker event has an invalid stage.")
    progress = event.get("progress")
    if progress is not None and (not isinstance(progress, (int, float)) or not 0 <= progress <= 1):
        raise ProtocolError("Worker event has invalid progress.")
    return event


def emit_event(event: dict[str, Any]) -> str:
    """Return a protocol-safe JSONL event for worker stdout."""

    encoded = json.dumps(event, separators=(",", ":"), ensure_ascii=True)
    if len(encoded.encode()) > MAX_EVENT_BYTES:
        raise ProtocolError("Worker event exceeds the protocol size limit.")
    return encoded


def managed_path(value: str, root: Path) -> Path:
    """Resolve a worker path and reject values outside the managed root."""

    path = Path(value).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError as exc:
        raise ProtocolError("Worker path is outside the managed data directory.") from exc
    return path
