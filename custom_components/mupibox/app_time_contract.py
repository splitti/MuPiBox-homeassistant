"""Shared generation-neutral parental app time contract."""

from typing import Any


def normalize_app_time(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict) or type(raw.get("limit_active")) is not bool:
        raise ValueError("Invalid app time state")
    result = {"limit_active": raw["limit_active"]}
    for key in ("used_seconds_today", "limit_minutes", "extension_minutes"):
        value = raw.get(key)
        if type(value) is not int or value < 0:
            raise ValueError("Invalid app time counter")
        result[key] = value
    remaining = raw.get("remaining_seconds_today")
    if result["limit_active"]:
        if type(remaining) is not int or remaining < 0 or result["limit_minutes"] == 0:
            raise ValueError("Invalid active app time quota")
    elif remaining is not None:
        raise ValueError("Inactive app time quota must be null")
    result["remaining_seconds_today"] = remaining
    result["exhausted"] = result["limit_active"] and remaining == 0
    return result


def validate_action(action: str, minutes: int) -> None:
    if type(minutes) is not int:
        raise ValueError("Minutes must be integer")
    if action == "extend_games_today" and 1 <= minutes <= 240:
        return
    if action == "reset_games_today" and minutes == 0:
        return
    raise ValueError("Unsupported app time action")
