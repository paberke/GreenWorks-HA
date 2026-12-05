"""0.6.7: Die Diagnose verraet nichts ueber Person oder Ort - auch nicht verschluesselt.

Die Rohdaten des Maehers enthalten jeden Befehl zusaetzlich als Hex-Text. Darin
stecken Position, Seriennummer, PIN und Sicherheitscode als Zahlen
(little-endian). Der Test baut solche Datenpunkte mit erfundenen Werten nach und
sucht die Werte in allen Schreibweisen (Klartext, Hex in beiden Byte-Reihenfolgen).
"""

import json
import struct

from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.greenworks.const import BASE_URL, DOMAIN
from custom_components.greenworks.diagnostics import async_get_config_entry_diagnostics

from .test_greenworks import DID, PID, PROPERTIES, UID
from .test_v050 import CHARGING

LAT, LON = 12.3456789, -34.5678901  # erfunden: offener Atlantik
SERIAL_NO = 0x12345678              # erfunden: 1 bis 8
SERIAL = "SN0815471100"
PIN = 4711
LOOP_CODE = 0x0BAD
NAME = "Maeher von Erika Mustermann"
EMAIL = "erika.mustermann@example.org"
PRODUCTION = 1579046400
SECRET_TEXT = "Musterstrasse 12, 12345 Musterstadt"


def _le32(value: int) -> str:
    return struct.pack("<i", value).hex()


def _forms(value: int, size: int = 4) -> set[str]:
    raw = value.to_bytes(size, "little", signed=True)
    return {raw.hex(), raw[::-1].hex(), str(value)}


LAT_E7, LON_E7 = round(LAT * 1e7), round(LON * 1e7)
POSITION_HEX = "5a000919" + _le32(LAT_E7) + _le32(LON_E7) + "05"

DATAPOINTS = {
    "34": json.dumps({
        "request": {"latitude": LAT, "longitude": LON, "hdop": "0.5",
                    "request_time": "2026-06-30T14:00:00.000Z",
                    "request_payload": POSITION_HEX},
        "response": {"return_code": 0, "response_payload": "5b000100"}}),
    "6": {"request": {"request_payload": "0800025c02"},
          "response": {"latitude": LAT, "longitude": LON,
                       "response_payload": "09000900" + _le32(LAT_E7) + _le32(LON_E7)}},
    "21": {"response": {"serial_number": SERIAL, "mower_name": NAME,
                        "mower_production_time": PRODUCTION,
                        "response_payload": "3d0033" + _le32(PRODUCTION) + _le32(SERIAL_NO)}},
    "118": {"request": {"mower_serial_number": SERIAL_NO,
                        "request_payload": "24010e" + _le32(SERIAL_NO) + "640002"}},
    "4": {"request": {"request_payload": "040004ffff" + PIN.to_bytes(2, "little").hex()}},
    "12": {"request": {"request_payload": "280002" + LOOP_CODE.to_bytes(2, "little").hex()},
           "response": {"loop_code": LOOP_CODE, "response_payload": "290002000f"}},
    "96": {"request": {"override_timer": 0,
                       "request_payload": "e40004" + PIN.to_bytes(2, "little").hex()}},
    "3": "9d0009004aa8dd67100e0000",
    "ip": "192.0.2.17",
    "cm_id": "abcdef0123456789",
    "device_id": DID,
    "unbekannt_spaeter": SECRET_TEXT,
    "230": "SIM 8949000000000000000",
    "last_login": "2026-06-30T00:00:00.50Z",
    "online": False,
}


def _forbidden() -> set[str]:
    values = {EMAIL, SERIAL, NAME, SECRET_TEXT, "192.0.2.17", "abcdef0123456789",
              str(LAT), str(LON), str(DID), str(UID), "8949000000000000000"}
    for number in (LAT_E7, LON_E7, SERIAL_NO, PRODUCTION):
        values |= _forms(number)
    values |= {PIN.to_bytes(2, "little").hex(), LOOP_CODE.to_bytes(2, "little").hex()}
    values.add(POSITION_HEX)
    return values


async def test_diagnostics_reveal_nothing(hass, aioclient_mock):
    aioclient_mock.post(f"{BASE_URL}user_auth", json={
        "access_token": "t", "refresh_token": "r", "user_id": UID, "expire_in": 7200})
    aioclient_mock.get(f"{BASE_URL}user/{UID}/subscribe/devices", json={"list": [
        {"id": DID, "product_id": PID, "name": NAME, "sn": SERIAL, "is_online": True}]})
    aioclient_mock.get(f"{BASE_URL}product/{PID}/device/{DID}/property", json={
        **PROPERTIES, "geofence_latitude": LAT, "geofence_longitude": LON,
        "device_model_name": "Optimow 10", "adresse": SECRET_TEXT})
    aioclient_mock.get(f"{BASE_URL}product/{PID}/v_device/{DID}", json={**CHARGING, **DATAPOINTS})
    entry = MockConfigEntry(domain=DOMAIN, unique_id=str(UID), title="Greenworks",
                            options={"pin": str(PIN)},
                            data={CONF_EMAIL: EMAIL, CONF_PASSWORD: "geheim"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    diag = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(diag, default=str).lower()
    for value in _forbidden():
        assert value.lower() not in text, value

    # Zur Fehlersuche bleibt das Wichtige lesbar
    mower = diag["mowers"]["mower_1"]
    assert mower["model"] == "Optimow 10"
    assert mower["raw_properties"]["device_model_name"] == "Optimow 10"
    raw = mower["raw_datapoints"]
    assert raw["34"]["request"]["hdop"] == "0.5"
    assert raw["34"]["request"]["request_time"] == "2026-06-30T14:00:00.000Z"
    assert raw["96"]["request"]["override_timer"] == 0
    assert raw["online"] is False
