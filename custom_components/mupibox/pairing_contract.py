"""Validate pairing grants without treating requested permissions as granted."""

from typing import Any


def granted_scopes(raw: Any, requested: list[str], *, exact: bool) -> list[str] | None:
    if not isinstance(raw, list) or not all(isinstance(scope, str) for scope in raw):
        return None
    granted = set(raw)
    wanted = set(requested)
    if len(raw) != len(granted) or not {"read", "control"}.issubset(granted) or not granted.issubset(wanted):
        return None
    if exact and granted != wanted:
        return None
    return raw
