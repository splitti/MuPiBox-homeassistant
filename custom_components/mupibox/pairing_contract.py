"""Validate pairing grants and classify safe pairing error messages."""

from http import HTTPStatus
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


def pairing_start_error(status: int | None, error: str) -> str:
    """Only ask for local approval when the box explicitly requires it."""
    if status == HTTPStatus.FORBIDDEN and error == "pairing_not_enabled":
        return "pairing_not_enabled"
    return "pairing_start_failed"
