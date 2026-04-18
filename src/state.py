from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class RotationState:
    """Runtime state persisted to disk. Survives bot restarts (PRV-06)."""
    queue_index: int           # Index into Config.rotation_queue (0-based)
    current_server_id: str     # Provider server ID of the running VPS
    current_provider: str      # e.g. "hetzner"
    current_location: str      # e.g. "hel1"
    current_ip: str            # Public IPv4 of the running VPS
    current_sni: str           # SNI chosen at last rotation (from reality_sni pool)


def load_state(state_file: str) -> Optional[RotationState]:
    """
    Load RotationState from disk. Returns None if file doesn't exist.
    Logs a warning and returns None if the file exists but is malformed.
    """
    path = Path(state_file)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text())
        return RotationState(
            queue_index=data["queue_index"],
            current_server_id=data["current_server_id"],
            current_provider=data["current_provider"],
            current_location=data["current_location"],
            current_ip=data["current_ip"],
            current_sni=data.get("current_sni", ""),
        )
    except (KeyError, json.JSONDecodeError) as exc:
        logger.warning("state.json unreadable (%s) — treating as no state", exc)
        return None


def save_state(state: RotationState, state_file: str) -> None:
    """Write RotationState to disk atomically (write to .tmp then rename)."""
    path = Path(state_file)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(state), indent=2))
    tmp.replace(path)
