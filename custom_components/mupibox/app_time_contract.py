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


WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
MAX_APP_TIME_MINUTES = 1440


def validate_weekday_limit(day: str, minutes: int) -> None:
    if day not in WEEKDAYS or type(minutes) is not int or not 0 <= minutes <= MAX_APP_TIME_MINUTES:
        raise ValueError("Invalid weekday app time limit")


def normalize_app_time_settings(raw: Any) -> dict[str, int]:
    if not isinstance(raw, dict) or not isinstance(raw.get("limits_minutes"), dict):
        raise ValueError("Invalid app time settings")
    limits = raw["limits_minutes"]
    if set(limits) != set(WEEKDAYS):
        raise ValueError("Incomplete app time weekday limits")
    for day, minutes in limits.items():
        validate_weekday_limit(day, minutes)
    return dict(limits)
