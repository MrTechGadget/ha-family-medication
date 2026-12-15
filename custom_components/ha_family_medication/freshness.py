# SPDX-License-Identifier: GPL-3.0-or-later
"""Reference freshness envelope. Not an authorization or station watchdog."""
from datetime import datetime, timezone, timedelta
from .sensor_projection import profile_id, public_view

HEARTBEAT_SECONDS = 30
LEASE_SECONDS = 90
EXPIRY_POLL_SECONDS = 30
STATION_API_REBOOT_TIMEOUT_SECONDS = 30
STATION_WIFI_REBOOT_TIMEOUT_SECONDS = 60


def utc(value):
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError('Timezone-aware datetime required')
    return value.astimezone(timezone.utc)


def envelope(snapshot, now):
    """Issue only after serialized recovery and reconciliation."""
    now = utc(now)
    view = public_view(snapshot)
    return dict(view, published_at=now.isoformat(),
                expires_at=(now + timedelta(seconds=LEASE_SECONDS)).isoformat())


def fresh(view, profile, now):
    """Fail closed on malformed, expired or future-dated views."""
    try:
        now = utc(now)
        profile_id(profile)
        if (view['profile'] != profile or type(view['schema_version']) is not int
                or view['schema_version'] != 1 or view['healthy'] is not True
                or type(view['revision']) is not int or view['revision'] < 1):
            return False
        issued = utc(datetime.fromisoformat(view['published_at']))
        expires = utc(datetime.fromisoformat(view['expires_at']))
        return issued <= now < expires and expires - issued == timedelta(seconds=LEASE_SECONDS)
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
