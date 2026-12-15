# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded, privacy-preserving security issue for the native preview."""
import logging

from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
ISSUE_ID = "unauthorized_command"


def report_denied_identity(hass, principal):
    """Keep the verified actor in logs, not in the shared repairs payload."""
    _LOGGER.warning("Rejected unauthorized medication command from HA user %s",
                    principal or "anonymous")
    try:
        ir.async_create_issue(
            hass, DOMAIN, ISSUE_ID, is_fixable=False, is_persistent=True,
            severity=ir.IssueSeverity.WARNING, translation_key=ISSUE_ID,
        )
    except Exception:
        # Alert delivery must never turn a rejected action into an accepted one.
        _LOGGER.exception("Unable to create medication security repair issue")
