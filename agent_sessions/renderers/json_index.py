"""Render and maintain sessions.json — machine-readable session index."""

from __future__ import annotations

import json
import re
from pathlib import Path

from agent_sessions.models import Agent, Session
from agent_sessions.sources import codex_home_id
from agent_sessions.metrics import session_token_basis
from agent_sessions.storage import (
    StorageError, InvalidIndexError, archive_filename, archive_key,
    directory_lock, atomic_write_text, validate_session_id,
)


class JsonIndexRenderer:

    @classmethod
    def session_to_dict(cls, session: Session, *, filename: str | None = None) -> dict:
        key = archive_key(session.agent.value, session.profile, session.id)
        return {
            "id": session.id,
            "archive_key": key,
            "agent": session.agent.value,
            "title": session.title,
            "summary": (session.summary or "")[:300],
            "branch": session.branch,
            "cwd": session.cwd,
            "model": session.model,
            "model_provider": session.model_provider,
            "project_slug": session.project_slug,
            "date": session.date_str,
            "date_source": session.date_source,
            "observed_at": session.observed_at.isoformat() if session.observed_at else None,
            "source_paths": session.source_paths or ([session.source_path] if session.source_path else []),
            "started_at": session.started_at.isoformat() if session.started_at else None,
            "ended_at": session.ended_at.isoformat() if session.ended_at else None,
            "duration_seconds": session.duration_seconds,
            "duration_human": session.duration_human,
            "parent_id": session.parent_id,
            "message_count": session.message_count,
            "parsed_tool_records": session.tool_record_counts,
            "user_messages": session.user_message_count,
            "assistant_messages": session.assistant_message_count,
            "tokens": {
                "input": session.usage.input_tokens,
                "output": session.usage.output_tokens,
                "cache_read": session.usage.cache_read_tokens,
                "cache_write": session.usage.cache_write_tokens,
                "reasoning": session.usage.reasoning_tokens,
                "total": session.usage.total_tokens,
            },
            "token_basis": session_token_basis(session),
            "profile": session.profile or ("default" if session.agent.value == "codex" else ""),
            "source_home": (
                codex_home_id(session.source_paths or ([session.source_path] if session.source_path else [])) or ""
                if session.agent.value == "codex" else ""
            ),
            "compactions": session.compactions,
            "file": filename or f"{session.id}.md",
        }

    @classmethod
    def find_entry(cls, entries: dict[str, dict], session_id: str, *, agent: str,
                   profile: str = "") -> dict | None:
        key = archive_key(agent, profile, session_id)
        return next((row for row in entries.values() if row.get("archive_key") == key), None)

    @classmethod
    def find_by_id(cls, entries: dict[str, dict], session_id: str, *, agent: str | None = None,
                   profile: str | None = None) -> dict | None:
        matches = [row for row in entries.values()
                   if row.get("id") == session_id
                   and (agent is None or row.get("agent") == agent)
                   and (profile is None or row.get("profile", "") == profile)]
        if len(matches) > 1:
            raise ValueError(f"Session ID {session_id!r} is ambiguous; select its profile.")
        return matches[0] if matches else None

    @classmethod
    def prepare_entry(cls, session: Session, entries: dict[str, dict]) -> dict:
        key = archive_key(session.agent.value, session.profile, session.id)
        existing = cls.find_entry(entries, session.id, agent=session.agent.value, profile=session.profile)
        if existing:
            filename = existing.get("file") or f"{session.id}.md"
        elif any(row.get("id") == session.id for row in entries.values()):
            filename = archive_filename(session.id, key)
        else:
            filename = f"{session.id}.md"
        return cls.session_to_dict(session, filename=filename)

    @classmethod
    def read_entries(cls, index_path: Path) -> dict[str, dict]:
        """Read existing entries without discarding invalid data."""
        entries: dict[str, dict] = {}
        if index_path.exists():
            try:
                data = json.loads(index_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    rows = data.get("sessions")
                    version = data.get("version", 1)
                    if version not in (1, 2) or not isinstance(rows, list):
                        raise ValueError("Unsupported index shape or version")
                    if "count" in data and (type(data["count"]) is not int or data["count"] != len(rows)):
                        raise ValueError("Inconsistent index count")
                elif isinstance(data, list):
                    rows = data
                    version = 1
                else:
                    raise ValueError("Expected an index object or list")
                by_identity: dict[str, dict] = {}
                ids: dict[str, int] = {}
                for row in rows:
                    if not isinstance(row, dict):
                        raise ValueError("Expected an index entry object")
                    sid = row.get("id")
                    if not isinstance(sid, str) or not sid:
                        raise ValueError("Missing session ID")
                    validate_session_id(sid)
                    if row.get("agent") not in [agent.value for agent in Agent]:
                        raise ValueError("Unknown agent")
                    profile = row.get("profile") or ("default" if row.get("agent") == "codex" else "")
                    if not isinstance(profile, str):
                        raise ValueError("Invalid profile")
                    key = archive_key(row["agent"], profile, sid)
                    row["profile"] = profile
                    row["archive_key"] = key
                    row.setdefault("file", f"{sid}.md")
                    if not isinstance(row["file"], str) or not re.fullmatch(r"[\w-]+\.md", row["file"]):
                        raise ValueError("Invalid transcript reference")
                    if key in by_identity or any(old.get("file") == row["file"] for old in by_identity.values()):
                        raise ValueError("Duplicate archive identity or transcript filename")
                    for field in ("started_at", "date"):
                        if row.get(field) is not None and not isinstance(row[field], str):
                            raise ValueError("Invalid date field")
                    by_identity[key] = row
                    ids[sid] = ids.get(sid, 0) + 1
                entries = {
                    (key if ids[row["id"]] > 1 else row["id"]): row
                    for key, row in by_identity.items()
                }
            except (ValueError, UnicodeError, OSError, StorageError) as error:
                raise InvalidIndexError(
                    f"Cannot update invalid or unreadable JSON index at {index_path}. Run doctor before retrying."
                ) from error
        return entries

    @classmethod
    def render_update(cls, session: Session, index_path: Path, entry: dict | None = None) -> str:
        """Prepare an update without writing or discarding invalid entries."""
        validate_session_id(session.id)
        entries = cls.read_entries(index_path)
        entry = entry or cls.prepare_entry(session, entries)
        key = entry["archive_key"]
        entries = {entry_key: row for entry_key, row in entries.items()
                   if row.get("archive_key") != key}
        collision_exists = any(row.get("id") == session.id for row in entries.values())
        entries[key if collision_exists else session.id] = entry
        sorted_entries = sorted(entries.values(), key=lambda e: e.get("started_at") or e.get("date") or "", reverse=True)
        return json.dumps({"version": 2, "count": len(sorted_entries), "sessions": sorted_entries},
                          indent=2, ensure_ascii=False) + "\n"

    @classmethod
    def update(cls, session: Session, index_path: Path) -> None:
        validate_session_id(session.id)
        with directory_lock(index_path.parent):
            atomic_write_text(index_path, cls.render_update(session, index_path))
