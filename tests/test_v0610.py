"""0.6.10: Korrekturen (doppelte Befehle, kaputte Antworten, Aufraeumen) und Datenschutz."""

import asyncio
import copy
import json
import logging
from types import SimpleNamespace
from unittest.mock import patch

import aiohttp
import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.greenworks import async_remove_config_entry_device
from custom_components.greenworks import control as ctl
from custom_components.greenworks.api import GreenworksClient, build_mower
from custom_components.greenworks.const import BASE_URL, DOMAIN

from .test_greenworks import DATAPOINTS, DID, PID, UID
from .test_v030 import _refresh, _setup, cloud
from .test_v050 import CONTROL, _connect, _reply
from .test_v069 import DID2, _cloud_two

START_REPLY = "e4000400000000"


async def _pending(hass):
    for _ in range(20):
        await asyncio.sleep(0.01)


# --- Doppelt gesendete Befehle --------------------------------------------------

async def test_same_command_twice_is_sent_once(hass, aioclient_mock):
    """Zweimal schnell auf Start: ein Befehl, beide bekommen die Bestaetigung."""
    control = _connect(await _setup(hass, aioclient_mock, options=CONTROL))
    calls = [asyncio.create_task(control.async_send(DID, ctl.start_payload(), 2)) for _ in range(2)]
    await _pending(hass)
    assert control._mqtt.publish.call_count == 1
    _reply(control, START_REPLY)
    assert await asyncio.gather(*calls) == [None, None]
    assert control._waiting == {}


async def test_same_command_twice_rejected(hass, aioclient_mock):
    control = _connect(await _setup(hass, aioclient_mock, options=CONTROL))
    calls = [asyncio.create_task(control.async_send(DID, ctl.start_payload(), 2)) for _ in range(2)]
    await _pending(hass)
    _reply(control, START_REPLY, code=1)
    errors = await asyncio.gather(*calls, return_exceptions=True)
    assert [err.translation_key for err in errors] == ["control_rejected"] * 2


async def test_second_caller_timeout_does_not_break_first(hass, aioclient_mock):
    control = _connect(await _setup(hass, aioclient_mock, options=CONTROL))
    first = asyncio.create_task(control.async_send(DID, ctl.start_payload(), 5))
    await _pending(hass)
    with pytest.raises(HomeAssistantError) as err:
        await control.async_send(DID, ctl.start_payload(), 0.05)
    assert err.value.translation_key == "control_no_reply"
    _reply(control, START_REPLY)
    assert await first is None


async def test_different_parking_times_one_after_the_other(hass, aioclient_mock):
    """Gleiche Art, andere Zeit: jeder Befehl braucht seine eigene Bestaetigung."""
    control = _connect(await _setup(hass, aioclient_mock, options=CONTROL))
    first = asyncio.create_task(control.async_send(DID, ctl.park_payload(120), 2))
    second = asyncio.create_task(control.async_send(DID, ctl.park_payload(None), 2))
    await _pending(hass)
    assert control._mqtt.publish.call_count == 1
    _reply(control, "e600027800")
    await _pending(hass)
    assert first.done() and not second.done()
    _reply(control, "e60002feff")
    assert await asyncio.gather(first, second) == [None, None]


async def test_stopped_while_second_command_waits(hass, aioclient_mock):
    control = _connect(await _setup(hass, aioclient_mock, options=CONTROL))
    first = asyncio.create_task(control.async_send(DID, ctl.park_payload(120), 2))
    second = asyncio.create_task(control.async_send(DID, ctl.park_payload(None), 2))
    await _pending(hass)
    await control.async_stop()
    results = await asyncio.gather(first, second, return_exceptions=True)
    assert isinstance(results[0], asyncio.CancelledError)
    assert results[1].translation_key == "control_not_connected"


# --- Kaputte Antworten ----------------------------------------------------------

@pytest.mark.parametrize("body", [
    b'{"request":"x"}', b'{"request":[1]}', b'{"request":null}', b'{}',
    b'{"request":{"request_payload":null}}',
    b'{"request":{"request_payload":"4c0100"},"response":5}',
    b'{"request":{"request_payload":"4c0100"},"response":null}',
    b'{"request":{"request_payload":"420100"},"response":7}',
    b'{"request":{"request_payload":"e4000400000000"},"response":7}',
])
async def test_odd_replies_are_ignored(hass, aioclient_mock, body):
    control = _connect(await _setup(hass, aioclient_mock, options=CONTROL))
    control._on_message(None, None, SimpleNamespace(topic=f"$6/{DID}", payload=body))
    await hass.async_block_till_done()
    assert control.connected


def test_time_without_zone_is_utc():
    points = copy.deepcopy(DATAPOINTS)
    points["31"] = {"request": {"mower_main_state": 4, "request_time": "2099-01-01T10:00:00"}}
    mower = build_mower({"id": 1, "product_id": "p"}, {}, points)
    assert mower.state_code == 4
    assert mower.status_time.isoformat() == "2099-01-01T10:00:00+00:00"


# --- Aufraeumen -----------------------------------------------------------------

async def test_store_is_removed_with_entry(hass, aioclient_mock, hass_storage):
    entry = await _setup(hass, aioclient_mock)
    key = f"greenworks.counters.{entry.entry_id}"
    await entry.runtime_data.async_flush()
    assert key in hass_storage
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_delete_device_while_not_loaded(hass):
    entry = MockConfigEntry(domain=DOMAIN)
    device = SimpleNamespace(identifiers={(DOMAIN, "1")})
    assert await async_remove_config_entry_device(hass, entry, device)


# --- Datenschutz ----------------------------------------------------------------

def _offline_since_long(entry):
    for mower in entry.runtime_data.data.values():
        entry.runtime_data._counter(mower.device_id)["offline_since"] = "2020-01-01T00:00:00+00:00"


def _issues(hass):
    return [issue for (domain, _), issue in ir.async_get(hass).issues.items() if domain == DOMAIN]


async def test_offline_notice_without_name_and_id(hass, aioclient_mock):
    """HA schreibt die Hinweise in die Diagnose-Datei: keine Nummer, kein Name."""
    entry = await _setup(hass, aioclient_mock)
    _offline_since_long(entry)
    cloud(aioclient_mock, online=False)
    await _refresh(hass, entry)
    (issue,) = _issues(hass)
    assert issue.translation_key == "mower_offline"
    text = json.dumps([issue.to_json(), issue.translation_placeholders], default=str)
    for secret in (str(DID), str(UID), "Testmaeher", "SN0000001"):
        assert secret not in text


async def test_offline_notice_two_mowers_numbered(hass, aioclient_mock):
    _cloud_two(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, unique_id=str(UID), minor_version=3,
                            data={"email": "t@e.de", "password": "x"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    from homeassistant.util import dt as dt_util
    for mower in coordinator.data.values():
        mower.offline_since = dt_util.parse_datetime("2020-01-01T00:00:00+00:00")
    coordinator._update_issues(dt_util.utcnow())
    issues = _issues(hass)
    assert {issue.issue_id for issue in issues} == {"mower_offline_1", "mower_offline_2"}
    assert {issue.translation_key for issue in issues} == {"mower_offline_number"}
    text = str(issues)
    for secret in (str(DID), str(DID2), "Testmaeher", "Zweiter"):
        assert secret not in text


async def test_unreadable_data_reveals_nothing(hass, aioclient_mock, caplog):
    """Unerwartete Daten der Cloud: nur die Art des Fehlers, nie der Wert."""
    caplog.set_level(logging.DEBUG)
    entry = await _setup(hass, aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{BASE_URL}user/{UID}/subscribe/devices", json={"list": [
        {"id": "GEHEIM-4711", "product_id": PID, "name": "Privatname"}]})
    aioclient_mock.get(f"{BASE_URL}product/{PID}/device/GEHEIM-4711/property", json={})
    aioclient_mock.get(f"{BASE_URL}product/{PID}/v_device/GEHEIM-4711", json={})
    entry.runtime_data._outage_grace *= 0
    await _refresh(hass, entry)
    assert not entry.runtime_data.last_update_success
    assert "ValueError" in str(entry.runtime_data.last_exception.translation_placeholders)
    for secret in ("GEHEIM", "Privatname"):
        assert secret not in caplog.text


async def test_network_error_has_no_hidden_cause(hass, aioclient_mock):
    """Auch die angehaengte Ursache darf die Adresse mit Kennungen nicht verraten."""
    import traceback
    client = GreenworksClient(aiohttp_client(hass), "privat@example.org", "x")
    aioclient_mock.post(f"{BASE_URL}user_auth", json={"access_token": "t", "user_id": UID})
    url = f"{BASE_URL}user/{UID}/subscribe/devices"
    aioclient_mock.get(url, exc=aiohttp.ClientError(f"Fehler bei {url}"))
    try:
        await client.async_get_devices()
    except Exception as err:  # noqa: BLE001
        text = "".join(traceback.format_exception(err))
    assert str(UID) not in text


def aiohttp_client(hass):
    from homeassistant.helpers.aiohttp_client import async_get_clientsession
    return async_get_clientsession(hass)


async def test_setup_form_unexpected_error_logs_only_type(hass, caplog):
    with patch("custom_components.greenworks.config_flow.GreenworksClient.async_login",
               side_effect=RuntimeError("privat@example.org")):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"},
            data={"email": "privat@example.org", "password": "GeheimesWort"})
    assert result["errors"] == {"base": "unknown"}
    assert "RuntimeError" in caplog.text
    for secret in ("privat@example.org", "GeheimesWort"):
        assert secret not in caplog.text


# Version 0.6.10
