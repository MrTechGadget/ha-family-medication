# SPDX-License-Identifier: GPL-3.0-or-later
"""Internal authenticated dashboard command boundary for synthetic previews."""
import logging

from .command_policy import Denied
from .const import CONF_SYNTHETIC_ONLY
from .identity import async_dashboard_identity
from .profile_config import runtime_schedule

_LOGGER = logging.getLogger(__name__)


async def async_dashboard_command(hass, entry, ha_context, profile_id, selection, now, zone):
    """Derive policy and schedule from entry configuration, not request data."""
    try:
        if entry.data.get(CONF_SYNTHETIC_ONLY) is not True:
            raise Denied("Preview required")
        profiles = entry.options.get("profiles", [])
        policy, context = await async_dashboard_identity(hass, ha_context, profile_id, profiles)
        profile = next(p for p in profiles if p["profile_id"] == profile_id)
        periods, identity = runtime_schedule(profile, zone)
        return await entry.runtime_data.async_reconcile(
            profile_id, now, periods, zone, policy=policy, context=context,
            dashboard_selection=selection, schedule_identity=identity,
        )
    except Denied:
        _LOGGER.warning("Rejected dashboard medication command from HA user %s",
                        ha_context.user_id or "anonymous")
        raise
