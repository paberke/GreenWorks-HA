"""0.6.5: Neu anmelden laedt genau einmal neu, ohne Hinweis von Home Assistant."""

import logging
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.greenworks.const import DOMAIN

from .test_greenworks import UID, mock_cloud
from .test_v030 import _setup


async def test_reauth_running_reloads_once(hass, aioclient_mock, caplog):
    caplog.set_level(logging.WARNING)
    entry = await _setup(hass, aioclient_mock)
    result = await entry.start_reauth_flow(hass)
    with patch.object(hass.config_entries, "async_reload",
                      wraps=hass.config_entries.async_reload) as reload:
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_PASSWORD: "neu"})
        await hass.async_block_till_done()
    assert result["type"] == "abort" and result["reason"] == "reauth_successful"
    assert entry.data[CONF_PASSWORD] == "neu"
    assert reload.call_count == 1
    assert entry.state is ConfigEntryState.LOADED
    assert "update listener" not in caplog.text


async def test_reauth_after_failed_setup_reloads(hass, aioclient_mock):
    """Falsches Passwort schon beim Start: nach dem Neu-Anmelden laeuft die Integration."""
    mock_cloud(aioclient_mock, login_status=400)
    entry = MockConfigEntry(domain=DOMAIN, unique_id=str(UID),
                            data={CONF_EMAIL: "t@e.de", CONF_PASSWORD: "alt"})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    aioclient_mock.clear_requests()
    mock_cloud(aioclient_mock)
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PASSWORD: "neu"})
    await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert entry.state is ConfigEntryState.LOADED
