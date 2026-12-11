"""Safe optional maintenance state and diagnostics; no remote command strings."""
from datetime import datetime
import math
from typing import Any

ACTIONS = {'refresh_library': 'library_refresh', 'restart_ui': 'ui_restart'}
METRICS = ('uptime_seconds', 'load_1', 'ram_free_bytes', 'disk_free_bytes', 'swap_used_bytes', 'swap_total_bytes')


def normalize_maintenance(raw: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, dict):
        return {}
    result = {}
    for action in ACTIONS:
        job = raw.get(action)
        if not isinstance(job, dict) or job.get('state') not in ('idle', 'running', 'succeeded', 'failed'):
            continue
        state = job['state']
        out = {'state': state}
        if state in ('succeeded', 'failed'):
            try:
                value = datetime.fromisoformat(job['finished_at'])
                if value.tzinfo is None:
                    continue
                out['finished_at'] = value.isoformat()
            except (KeyError, TypeError, ValueError):
                continue
        result[action] = out
    return result


def normalize_diagnostics(raw: Any) -> dict[str, int | float]:
    if not isinstance(raw, dict):
        return {}
    result = {}
    def number(key):
        value = raw.get(key)
        return value if type(value) in (float, int) and 0 <= value <= 2**53 and math.isfinite(value) else None
    for key in ('uptime_seconds', 'load_1'):
        value = number(key)
        if value is not None:
            result[key] = value
    for prefix in ('ram', 'disk', 'swap'):
        total, used = number(f'{prefix}_total_bytes'), number(f'{prefix}_used_bytes')
        if total is None or used is None or used > total or (prefix != 'swap' and total == 0):
            continue
        if prefix == 'swap':
            result['swap_used_bytes'], result['swap_total_bytes'] = used, total
        else:
            result[f'{prefix}_free_bytes'] = total - used
    return result
