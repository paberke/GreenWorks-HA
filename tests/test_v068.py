"""0.6.8: Auch im Debug-Log weder Geraetenummer noch Name oder Kontodaten.

Der Test schaltet das Debug-Log der Integration ein und laesst alles laufen,
was etwas ins Log schreibt: Abruf, Abruffehler, Befehl mit Antwort, Abfrage,
offline und wieder online.
"""

import logging
from unittest.mock import patch

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.greenworks.const import BASE_URL

from .test_greenworks import DID, PID, UID
from .test_v030 import _refresh, _setup, cloud, eid
from .test_v050 import CONTROL, _connect, _press_and_reply

SECRETS = (str(DID), str(UID), "Testmaeher", "SN0000001", "t@e.de")


def _integration_log(caplog) -> str:
    return "\n".join(
        record.getMessage()
        for record in caplog.records
        if record.name.startswith("custom_components.greenworks")
    )


async def test_debug_log_without_ids_or_names(hass, aioclient_mock, caplog):
    caplog.set_level(logging.DEBUG, logger="custom_components.greenworks")
    entry = await _setup(hass, aioclient_mock, options=CONTROL)
    control = _connect(entry)

    # Befehl mit Antwort des Maehers
    await _press_and_reply(hass, control, lambda: hass.services.async_call(
        "lawn_mower", "dock", {"entity_id": eid(hass, "lawn_mower", "mower")},
        blocking=True), "e60002feff")
    # Abfrage ohne Antwort
    control._mqtt.publish.side_effect = None
    with pytest.raises(HomeAssistantError):
        await control.async_query(DID, "0007000900546000A0039c0000", "9c0000", timeout=0.01)

    # Eigenschaften nicht abrufbar
    cloud(aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.post(f"{BASE_URL}user_auth", json={
        "access_token": "tok", "refresh_token": "ref", "user_id": UID, "expire_in": 7200})
    aioclient_mock.get(f"{BASE_URL}user/{UID}/subscribe/devices", json={"list": [
        {"id": DID, "product_id": PID, "name": "Testmaeher", "sn": "SN0000001",
         "is_online": True}]})
    aioclient_mock.get(f"{BASE_URL}product/{PID}/device/{DID}/property", status=500, json={})
    aioclient_mock.get(f"{BASE_URL}product/{PID}/v_device/{DID}", json={"online": True})
    await _refresh(hass, entry)

    # offline und wieder online
    cloud(aioclient_mock, online=False)
    await _refresh(hass, entry)
    cloud(aioclient_mock, online=True)
    await _refresh(hass, entry)

    log = _integration_log(caplog)
    assert "Sende Befehl an Maeher 1" in log
    assert "Antwort von Maeher 1" in log
    assert "Abfrage an Maeher 1" in log
    assert "Eigenschaften fuer Maeher 1 nicht abrufbar" in log
    assert "Maeher 1 ist offline" in log and "Maeher 1 ist wieder online" in log
    for secret in SECRETS:
        assert secret not in log, secret


def test_unknown_device_label():
    from custom_components.greenworks.control import GreenworksControl

    control = GreenworksControl.__new__(GreenworksControl)
    control._device_ids = [DID]
    assert control._label(DID) == "Maeher 1"
    assert control._label(str(DID)) == "Maeher 1"
    assert control._label(999) == "Maeher ?"
