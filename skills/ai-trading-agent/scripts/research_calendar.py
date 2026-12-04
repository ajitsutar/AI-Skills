"""Pinned regular sessions for historical replays on a dependency-limited host."""
from datetime import timezone
from functools import lru_cache
import base64
import hashlib
import io
import json
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


PROFILES = Path(__file__).resolve().parents[1] / 'profiles'
SCHEDULE = 'xnys-historical-sessions.json'
SCHEDULE_SHA256 = '26566d2b275898ad50cf3dddf6d7b3be6aa1fb803c336466c8f613126a7f8bf6'
ZONE = 'america-new-york-zone.json'
ZONE_SHA256 = 'd7f2206b3a45989fc9ad63d558922532fa7352280d5f87176bf1db79cb1d1fa9'


def verified_bytes(name, expected, *, text=False):
    raw = (PROFILES / name).read_bytes()
    if text:
        raw = raw.replace(b'\r\n', b'\n')
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('RESEARCH_CALENDAR_HASH_MISMATCH:' + name)
    return raw


@lru_cache(maxsize=1)
def archived_grid():
    return json.loads(verified_bytes(SCHEDULE, SCHEDULE_SHA256, text=True))


def archived_sessions(first, last, exchange, missing):
    archive = archived_grid()
    # These two Nasdaq aliases resolve to XNYS in the pinned library for regular sessions.
    if exchange not in ('XNYS', 'XNAS', 'NASDAQ') or not archive['start'] <= first <= last <= archive['end']:
        raise ModuleNotFoundError(
            f"{missing}; bundled regular XNYS calendar covers {archive['start']} through {archive['end']}; "
            f"install exchange_calendars for {exchange} {first} through {last}", name=getattr(missing, 'name', 'tzdata')) from missing
    result = []
    for row in archive['sessions']:
        day = row[:10]
        if first <= day <= last:
            _, opening, closing = row.split()
            result.append(dict(date=day, open=f'{day}T{opening}:00+00:00', close=f'{day}T{closing}:00+00:00'))
    return result


def research_zone(name):
    """Use the host IANA database first. Two exact zones also work without it."""
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        if name == 'UTC':
            return timezone.utc
        if name != 'America/New_York':
            raise
        payload = json.loads((PROFILES / ZONE).read_text(encoding='utf-8'))
        raw = base64.b64decode(payload['tzif_base64'], validate=True)
        if hashlib.sha256(raw).hexdigest() != ZONE_SHA256:
            raise ValueError('RESEARCH_ZONE_HASH_MISMATCH')
        return ZoneInfo.from_file(io.BytesIO(raw), key=name)
