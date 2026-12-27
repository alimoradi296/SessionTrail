"""Configured local source homes for agent transcripts.

Defaults stay on the historical single home for each agent. Extra homes are
opt-in through a private config file. The public package does not ship user
paths.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


CONFIG_ENV = "AGENT_SESSIONS_CONFIG"


@dataclass(frozen=True)
class SourceHome:
    agent: str
    path: Path
    profile: str

    @property
    def sessions_dir(self) -> Path:
        if self.agent == "codex":
            return self.path / "sessions"
        return self.path


def config_path() -> Path:
    override = os.environ.get(CONFIG_ENV)
    if override:
        return Path(override).expanduser()
    return Path.home() / ".agent-sessions" / "config.json"


def load_config() -> dict:
    path = config_path()
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as error:
        raise ValueError(f"Cannot read source config at {path}") from error
    if not isinstance(payload, dict):
        raise ValueError(f"Source config at {path} must be a JSON object")
    return payload


def _profile_name(raw: object, fallback: str) -> str:
    if raw is None or raw == "":
        return fallback
    if not isinstance(raw, str) or not raw.strip() or any(ch.isspace() for ch in raw.strip()):
        raise ValueError("Source profile must be a single non-empty token")
    return raw.strip()


def codex_homes() -> list[SourceHome]:
    """Return configured Codex homes, or the default home when none are listed."""
    payload = load_config()
    rows = payload.get("codex_homes")
    if rows is None:
        home = Path.home() / ".codex"
        return [SourceHome(agent="codex", path=home, profile="default")]
    if not isinstance(rows, list) or not rows:
        raise ValueError("codex_homes must be a non-empty list")
    homes: list[SourceHome] = []
    seen: set[Path] = set()
    seen_profiles: set[str] = set()
    for index, row in enumerate(rows):
        if isinstance(row, str):
            path = Path(row).expanduser()
            profile = _profile_name(None, "default" if index == 0 else path.name.lstrip(".") or f"home{index + 1}")
        elif isinstance(row, dict):
            raw_path = row.get("path")
            if not isinstance(raw_path, str) or not raw_path.strip():
                raise ValueError("Each codex home needs a path")
            path = Path(raw_path).expanduser()
            profile = _profile_name(row.get("profile"), "default" if index == 0 else path.name.lstrip(".") or f"home{index + 1}")
        else:
            raise ValueError("Each codex home must be a path or an object")
        resolved = path.resolve()
        if resolved in seen:
            raise ValueError(f"Duplicate Codex home: {path}")
        seen.add(resolved)
        if profile in seen_profiles:
            raise ValueError(f"Duplicate Codex profile: {profile}")
        seen_profiles.add(profile)
        homes.append(SourceHome(agent="codex", path=path, profile=profile))
    return homes


def codex_home_for(path: Path) -> SourceHome | None:
    resolved = path.expanduser().resolve()
    for home in codex_homes():
        try:
            resolved.relative_to(home.path.resolve())
        except ValueError:
            continue
        return home
    return None


def codex_sessions_root(path: Path) -> Path | None:
    home = codex_home_for(path)
    if home is None:
        return None
    sessions = home.sessions_dir.resolve()
    try:
        path.expanduser().resolve().relative_to(sessions)
    except ValueError:
        return None
    return sessions


def codex_group_key(path: Path, session_id: str) -> tuple[str, str]:
    """Group resume segments inside one home. Do not merge homes by ID."""
    home = codex_home_for(path)
    home_id = str(home.path.resolve()) if home else str(path.parent.resolve())
    return (home_id, session_id)


def codex_home_id(paths: list[str]) -> str | None:
    """Return a stable home identity for archived Codex source paths.

    The identity comes from the path itself, not the current config. Removing a
    home from the config must not make an archived session look unowned.
    """
    for raw in paths:
        if not raw:
            continue
        path = Path(raw).expanduser()
        try:
            resolved = path.resolve()
        except OSError:
            resolved = path
        for parent in resolved.parents:
            if parent.name == "sessions":
                return str(parent.parent)
        home = codex_home_for(path)
        if home is not None:
            return str(home.path.resolve())
    return None


def codex_home_conflict(incoming_paths: list[str], previous: dict | None) -> bool:
    """True when an archived Codex session belongs to a different home."""
    if not previous or previous.get("agent") != "codex":
        return False
    incoming = codex_home_id(incoming_paths)
    stored = previous.get("source_home")
    previous_home = stored if isinstance(stored, str) and stored else codex_home_id(list(previous.get("source_paths") or []))
    return bool(incoming and previous_home and incoming != previous_home)
