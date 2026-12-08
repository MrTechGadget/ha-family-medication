# SPDX-License-Identifier: GPL-3.0-or-later
"""Dispatch Family Medication notifications by registered Companion device ID.

The native mobile_app device action takes a static device ID. This adapter
uses the same registration lookup for dynamically selected device lists.
It has no access to the medication state, archive or command interface.
"""
import re

import voluptuous as vol

from homeassistant.components.mobile_app.util import (
    get_notify_service,
    supports_push,
    webhook_id_from_device_id,
)
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

DOMAIN = "family_medication_notify"
CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)
SEND_SCHEMA = vol.Schema({
    vol.Required("device_id"): vol.All(cv.string, vol.Match(r"^[a-f0-9]{32}$")),
    vol.Required("message"): cv.string,
    vol.Optional("title"): cv.string,
    vol.Optional("data"): dict,
})


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register a notification-only action for the native coordinator."""
    async def send(call: ServiceCall) -> None:
        if call.context.user_id is not None:
            raise HomeAssistantError("Direct user calls to the medication notification adapter are not supported")
        device_id = call.data["device_id"]
        webhook_id = webhook_id_from_device_id(hass, device_id)
        if not webhook_id or not supports_push(hass, webhook_id):
            raise HomeAssistantError("Selected Companion device does not support notifications")
        service = get_notify_service(hass, webhook_id)
        if not service or not re.fullmatch(r"mobile_app_[a-z0-9_]+", service):
            raise HomeAssistantError("No registered notification action for selected Companion device")
        # Never infer a service name from a device label, or omit the exact
        # target (which could otherwise allow a broad notification).
        payload = {key: value for key, value in call.data.items() if key != "device_id"}
        payload["target"] = webhook_id
        await hass.services.async_call(
            "notify", service, payload, blocking=True, context=call.context
        )

    hass.services.async_register(DOMAIN, "send", send, schema=SEND_SCHEMA)
    return True
