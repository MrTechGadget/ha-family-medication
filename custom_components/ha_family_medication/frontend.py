# SPDX-License-Identifier: GPL-3.0-or-later
"""Serve the bundled, data-free Lovelace resource once per HA process."""
from pathlib import Path

from homeassistant.components.http import StaticPathConfig

from .const import DOMAIN

CARD_URL = "/ha_family_medication/family-medication-card.js"
REGISTERED = DOMAIN + "_frontend_registered"


async def async_register_frontend(hass):
    if hass.data.get(REGISTERED):
        return
    await hass.http.async_register_static_paths([
        StaticPathConfig(CARD_URL, str(Path(__file__).with_name("family-medication-card.js")), False),
    ])
    hass.data[REGISTERED] = True
