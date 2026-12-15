# SPDX-License-Identifier: GPL-3.0-or-later
"""Real Home Assistant tests for the deliberately inactive integration."""

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.ha_family_medication.const import CONF_SYNTHETIC_ONLY, DOMAIN, SERVICE_PREVIEW_COMMAND


async def test_setup_flow(hass: HomeAssistant) -> None:
    """Require explicit consent and prevent duplicate household entries."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SYNTHETIC_ONLY: False}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "synthetic_only_required"}
    assert not hass.config_entries.async_entries(DOMAIN)

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_SYNTHETIC_ONLY: True}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    entry = result["result"]
    assert entry.unique_id == DOMAIN
    assert entry.data == {CONF_SYNTHETIC_ONLY: True}
    assert entry.state is ConfigEntryState.LOADED
    assert set(hass.services.async_services().get(DOMAIN, {})) == {SERVICE_PREVIEW_COMMAND}
    assert not hass.states.async_entity_ids(DOMAIN)

    duplicate = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert duplicate["type"] is FlowResultType.ABORT
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_reload_unload(hass: HomeAssistant) -> None:
    """The preview registers its command service and removes it on unload."""
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=DOMAIN, data={CONF_SYNTHETIC_ONLY: True}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.services.has_service(DOMAIN, SERVICE_PREVIEW_COMMAND)
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.services.has_service(DOMAIN, SERVICE_PREVIEW_COMMAND)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert not hass.services.async_services().get(DOMAIN)


async def test_invalid_stored_configuration(hass: HomeAssistant) -> None:
    """Fail closed if consent is absent from persisted configuration."""
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert not hass.services.async_services().get(DOMAIN)
