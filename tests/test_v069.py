"""0.6.9: Regeln der Home-Assistant-Qualitaetsstufen (Quality Scale)."""

import copy
from unittest.mock import patch

import pytest

from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component

from custom_components.greenworks import diagnostics, lawn_mower
from custom_components.greenworks.const import BASE_URL, DOMAIN

from .test_greenworks import DATAPOINTS, DID, PID, PROPERTIES, UID
from .test_v030 import _refresh, _setup, cloud

DID2 = 987654321


def _device(hass, entry, did):
    for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id):
        if (DOMAIN, str(did)) in device.identifiers:
            return device
    return None


def _cloud_two(aioclient_mock):
    """Konto mit zwei Maehern."""
    aioclient_mock.clear_requests()
    aioclient_mock.post(f"{BASE_URL}user_auth", json={
        "access_token": "tok", "refresh_token": "ref", "user_id": UID, "expire_in": 7200})
    aioclient_mock.get(f"{BASE_URL}user/{UID}/subscribe/devices", json={"list": [
        {"id": DID, "product_id": PID, "name": "Testmaeher", "is_online": True},
        {"id": DID2, "product_id": PID, "name": "Zweiter", "is_online": True}]})
    for did in (DID, DID2):
        aioclient_mock.get(f"{BASE_URL}product/{PID}/device/{did}/property", json=PROPERTIES)
        aioclient_mock.get(f"{BASE_URL}product/{PID}/v_device/{did}",
                           json=copy.deepcopy(DATAPOINTS))


# --- action-setup: Aktionen gibt es auch ohne laufende Einrichtung -------------

@pytest.mark.skipif(
    lawn_mower.async_register_platform_entity_service is None,
    reason="Home Assistant zu alt: Aktionen kommen dort mit der Plattform",
)
async def test_actions_registered_without_entry(hass):
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    for service in ("park", "mow_continuously", "set_schedule"):
        assert hass.services.has_service(DOMAIN, service), service


# --- dynamic-devices: neuer Maeher kommt von selbst dazu -----------------------

async def test_new_mower_is_added(hass, aioclient_mock):
    entry = await _setup(hass, aioclient_mock)
    assert _device(hass, entry, DID2) is None
    _cloud_two(aioclient_mock)
    await _refresh(hass, entry)
    await hass.async_block_till_done()
    assert _device(hass, entry, DID2) is not None
    assert set(entry.runtime_data.data) == {DID, DID2}


async def test_no_reload_without_new_mower(hass, aioclient_mock):
    entry = await _setup(hass, aioclient_mock)
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        cloud(aioclient_mock)
        await _refresh(hass, entry)
        # Cloud-Fehler: auch kein Neuladen
        aioclient_mock.clear_requests()
        aioclient_mock.post(f"{BASE_URL}user_auth", status=500, json={})
        await _refresh(hass, entry)
    reload.assert_not_called()


# --- stale-devices: alte Maeher von Hand loeschen ------------------------------

async def test_remove_only_mowers_no_longer_in_account(hass, aioclient_mock):
    from custom_components.greenworks import async_remove_config_entry_device

    entry = await _setup(hass, aioclient_mock)
    reg = dr.async_get(hass)
    current = _device(hass, entry, DID)
    assert not await async_remove_config_entry_device(hass, entry, current)
    old = reg.async_get_or_create(config_entry_id=entry.entry_id,
                                  identifiers={(DOMAIN, "111")}, name="Verkauft")
    assert await async_remove_config_entry_device(hass, entry, old)


# --- Diagnose: alle Formen der Rohdaten ----------------------------------------

def test_scrub_raw_handles_all_shapes():
    scrub = diagnostics._scrub_raw
    assert scrub(["2026-11-10T14:43:51.626Z", "0.5", "abc"]) == [
        "2026-11-10T14:43:51.626Z", "0.5", "**REDACTED**"]
    assert scrub(("12",)) == ["12"]
    assert scrub('{"a": "geheim", "b": 3}') == {"a": "**REDACTED**", "b": 3}
    assert scrub("{kaputt") == "**REDACTED**"
    assert scrub(None) is None and scrub(5) == 5


def test_raw_properties_allow_list():
    mower = {"raw_properties": {
        "device_model_name": "Optimow 10",
        "device_type_no": '{"SubDeviceNo": 1}',
        "neues_feld": "geheim"}}
    out = diagnostics._redact_mower(mower)["raw_properties"]
    assert out["device_model_name"] == "Optimow 10"
    assert out["device_type_no"] == {"SubDeviceNo": 1}
    assert out["neues_feld"] == "**REDACTED**"
