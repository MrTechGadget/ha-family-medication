# SPDX-License-Identifier: GPL-3.0-or-later
"""Resolve authenticated HA identities; never trust command payload identities."""
from .command_policy import Context, Denied, Policy


class IdentityDenied(Denied):
    """Authentication or authorization failed, not an ordinary stale action."""


async def async_dashboard_identity(hass, ha_context, profile_id, profiles):
    """Build a scoped policy from configured mappings and HA auth state."""
    principal = ha_context.user_id
    if not principal:
        raise IdentityDenied("Missing authenticated user")
    user = await hass.auth.async_get_user(principal)
    if user is None or not user.is_active or user.system_generated:
        raise IdentityDenied("Inactive or unknown user")
    by_id = {p["profile_id"]: p for p in profiles}
    if len(by_id) != len(profiles) or profile_id not in by_id:
        raise IdentityDenied("Invalid profile mapping")
    assigned = [p["ha_user_id"] for p in profiles if p.get("ha_user_id")]
    if len(set(assigned)) != len(assigned):
        raise IdentityDenied("Duplicate identity mapping")
    for p in profiles:
        links = p.get("caregiver_profiles", [])
        if (len(set(links)) != len(links) or
                any(link not in by_id or link == p["profile_id"] for link in links)):
            raise IdentityDenied("Invalid caregiver mapping")
    profile = by_id[profile_id]
    member = profile.get("ha_user_id")
    caregivers = frozenset(
        by_id[p].get("ha_user_id") for p in profile.get("caregiver_profiles", [])
        if p in by_id and p != profile_id and by_id[p].get("ha_user_id")
    )
    members = frozenset([member]) if member else frozenset()
    if principal not in members | caregivers:
        raise IdentityDenied("User not authorized")
    return Policy(profile_id, members, caregivers, frozenset()), Context(principal, "dashboard")
