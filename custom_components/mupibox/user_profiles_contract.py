"""Generation-neutral, capability-gated profile data and opaque IDs."""
from typing import Any
import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")


def validate_user_id(value: Any) -> str:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError("Invalid profile ID")
    return value


def normalize_profiles(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict) or type(raw.get("enabled")) is not bool:
        raise ValueError("Invalid profile state")
    users = raw.get("users")
    if not isinstance(users, list) or len(users) > 100:
        raise ValueError("Invalid profile list")
    profiles = []
    seen = set()
    for user in users:
        if not isinstance(user, dict):
            raise ValueError("Invalid profile")
        uid = validate_user_id(user.get("id"))
        name = user.get("name")
        if uid in seen or not isinstance(name, str) or not name.strip() or len(name) > 128:
            raise ValueError("Invalid profile name or duplicate ID")
        seen.add(uid)
        profiles.append({"id": uid, "name": name.strip()})
    if not raw["enabled"]:
        return {"enabled": False, "current": None, "users": []}
    current = validate_user_id(raw.get("current"))
    if current not in seen:
        raise ValueError("Unknown active profile")
    return {"enabled": True, "current": current, "users": profiles}


def profile_options(profiles: dict[str, Any]) -> dict[str, str]:
    """Use friendly labels, deterministic opaque-ID suffixes for duplicates."""
    users = profiles.get("users", [])
    counts = {}
    for user in users:
        key = user["name"].casefold()
        counts[key] = counts.get(key, 0) + 1
    result = {}
    for user in users:
        name, uid = user["name"], user["id"]
        label = f"{name} · {uid}" if counts[name.casefold()] > 1 else name
        while label in result:
            label += f" · {uid}"
        result[label] = uid
    return result


def active_profile(profiles: dict[str, Any], raw: Any) -> str | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("Invalid active profile")
    uid = validate_user_id(raw.get("id"))
    return uid if any(u["id"] == uid for u in profiles.get("users", [])) else None
