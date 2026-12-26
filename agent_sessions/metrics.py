"""Archive token-record helpers. Missing usage is unavailable, not zero spend."""

from __future__ import annotations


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
