# SPDX-License-Identifier: GPL-3.0-or-later
"""Native person zone membership; never read coordinates or trust event data."""
import re

MAX_DESTINATIONS = 3


def configured_zones(profile):
    zones = profile.get("location_zones", [])
    if (not isinstance(zones, list) or len(zones) > MAX_DESTINATIONS
            or any(not isinstance(z, str) or not re.fullmatch(r"zone\.[a-z0-9_]+", z)
                   for z in zones)
            or len(set(zones)) != len(zones)):
        raise ValueError("Invalid location destinations")
    return tuple(zones)


def location_inputs(hass, profile):
    """Return existing configured destinations and HA-reported presence.

    Only one person linked to the mapped account is eligible. Unknown or
    unavailable presence never counts as arrival. The engine retains its
    persisted time-based fallback even if an entity disappears.
    """
    zones = configured_zones(profile)
    principal = profile.get("ha_user_id")
    if not zones or not principal:
        return (), ()
    destinations = tuple(z for z in zones if
                         (state := hass.states.get(z)) is not None
                         and state.state not in ("unknown", "unavailable")
                         and not state.attributes.get("passive", False))
    persons = [s for s in hass.states.async_all("person")
               if s.attributes.get("user_id") == principal]
    if len(persons) != 1:
        return (), ()
    person = persons[0]
    if person.state in ("unknown", "unavailable") or not person.attributes.get("source"):
        return destinations, ()
    membership = person.attributes.get("in_zones")
    if not isinstance(membership, (tuple, list)):
        return destinations, ()
    return destinations, tuple(z for z in destinations if z in membership)


def zone_labels(hass, destinations):
    return {z: str(hass.states.get(z).attributes.get("friendly_name") or z.removeprefix("zone."))[:60]
            for z in destinations if hass.states.get(z) is not None}
