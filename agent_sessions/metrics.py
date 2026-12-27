"""Archive token-record helpers. Missing usage is unavailable, not zero spend."""

from __future__ import annotations

from typing import Any


TOKEN_KEYS = ("input", "output", "total", "cache_read", "cache_write", "reasoning")


def token_basis(session: dict) -> str:
    basis = str(session.get("token_basis") or "").strip()
    if basis and basis != "unknown":
        return basis
    tokens = session.get("tokens") or {}
    if any(tokens.get(key) for key in TOKEN_KEYS):
        return "recorded"
    return "unavailable"


def tokens_recorded(session: dict) -> bool:
    return token_basis(session) != "unavailable"


def recorded_token(session: dict, key: str) -> int:
    if not tokens_recorded(session):
        return 0
    return int((session.get("tokens") or {}).get(key) or 0)


def session_token_basis(session: Any) -> str:
    """Return the parser-provided token basis or a conservative fallback."""
    basis = str(getattr(session, "token_basis", "") or "").strip()
    if basis and basis != "unknown":
        return basis
    usage = getattr(session, "usage", None)
    if usage and any(getattr(usage, name, 0) for name in (
        "input_tokens", "output_tokens", "total_tokens", "cache_read_tokens",
        "cache_write_tokens", "reasoning_tokens",
    )):
        return "recorded"
    return "unavailable"
