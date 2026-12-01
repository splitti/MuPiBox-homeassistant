"""Validate opaque favorite identifiers from the secure API."""
import re

_ID = re.compile(r"[0-9a-f]{64}")


def validate_favorite_id(value):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError("Invalid MuPiBox favorite identifier")
    return value


def normalize_favorites(raw):
    if not isinstance(raw, dict) or not isinstance(raw.get("favorites"), list):
        raise ValueError("Invalid favorites response")
    result = []
    seen = set()
    for item in raw["favorites"]:
        if not isinstance(item, dict):
            continue
        try:
            identifier = validate_favorite_id(item.get("id"))
        except ValueError:
            continue
        title = item.get("title")
        if not isinstance(title, str) or not title.strip() or identifier in seen:
            continue
        seen.add(identifier)
        result.append({"id": identifier, "title": title})
    return result
