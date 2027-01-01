"""Erzeugt sample_mower.json komplett aus erfundenen Werten.

Nichts hier stammt von einem echten Maeher. Nur der Aufbau (welche Felder es
gibt und wie sie im Hex-Befehl stehen) entspricht der Greenworks-Cloud.
Klartext und Hex werden immer aus demselben Wert gebaut. So kann in den
Rohdaten nichts stehen, was im Klartext fehlt.

Neu erzeugen:  python tests/fixtures/make_sample_mower.py
Nie Antworten der echten Cloud hier hineinkopieren, auch nicht "anonymisiert".
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import struct
from typing import Any

TARGET = Path(__file__).with_name("sample_mower.json")

# Erfunden: offener Atlantik, glatte Werte
LATITUDE, LONGITUDE, HDOP = 10.0, -30.0, 0.5
# Beispiel-PIN aus der Dokumentation
PIN = 1234
START = datetime(2021, 6, 1, 8, 0, tzinfo=timezone.utc)
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _time(minutes: int) -> str:
    return (START + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _epoch(*args: int) -> int:
    return int(datetime(*args, tzinfo=timezone.utc).timestamp())


def _pack(head: str, fmt: str = "", *values: int) -> str:
    """Kopf plus Werte, niedriges Byte zuerst (wie in der App)."""
    return head + struct.pack("<" + fmt, *values).hex()


def _dp(minute: int, req_hex: str, resp_hex: str,
        request: dict[str, Any] | None = None,
        response: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "request": {**(request or {}), "request_time": _time(minute), "request_payload": req_hex},
        "response": {**(response or {}), "response_time": _time(minute + 1),
                     "response_payload": resp_hex},
    }


def _plan(start: dict[str, tuple[int, int, int]]) -> tuple[dict[str, int], str]:
    """Wochenplan als Felder und als 70 Byte: Tag -> (Stunde, Minute, Dauer)."""
    fields: dict[str, int] = {}
    body = ""
    for day in DAYS:
        for slot in (1, 2):
            hour, minute, length = start.get(day, (0, 0, 0)) if slot == 1 else (0, 0, 0)
            mode = 1 if length else 0
            pre = f"{day}_timer_{slot}_"
            fields.update({pre + "start_time_hour": hour, pre + "start_time_minute": minute,
                           pre + "length_minutes": length, pre + "timer_mode": mode})
            body += struct.pack("<BBHB", hour, minute, length, mode).hex()
    return fields, body


def _start_points(*points: tuple[int, int, int]) -> tuple[dict[str, int], str]:
    fields: dict[str, int] = {}
    body = ""
    for n in range(1, 6):
        how, dist, often = points[n - 1] if n <= len(points) else (0, 0, 0)
        fields.update({f"start_position_{n}_how": how, f"start_position_{n}_distance": dist,
                       f"start_position_{n}_how_often": often})
        body += struct.pack("<BHH", how, dist, often).hex()
    return fields, body


def _switch(minute: int, n: int, req: int, value: int, *, write: bool) -> dict[str, Any]:
    """Startpunkt n ein/aus: gesetzt (write) oder gelesen."""
    field = {f"enable_start_position_{n}": value}
    if write:
        return _dp(minute, _pack(f"{req:02x}0001", "B", value), f"{req + 1:02x}000100", field)
    return _dp(minute, f"{req:02x}0000", _pack(f"{req + 1:02x}000200", "B", value), None, field)


# (Zeit, Schwere, Code, Zustand davor, Unterzustand, Neigung, Rollen)
# Absichtlich nicht sortiert: die Integration muss selbst sortieren.
ERRORS = (
    (_epoch(2021, 5, 20, 10, 15), 9, 13, 4, 0, 21, 4),
    (_epoch(2021, 5, 30, 16, 30), 9, 53, 4, 0, 2, 1),
    (_epoch(2021, 5, 25, 7, 5), 9, 47, 6, 1, 0, 0),
    (_epoch(2021, 5, 10, 12, 0), 9, 2, 4, 0, 3, 2),
    (_epoch(2021, 5, 1, 9, 45), 9, 40, 4, 0, 1, 0),
    (_epoch(2021, 4, 20, 14, 20), 10, 60, 7, 0, 0, 0),
    (_epoch(2021, 4, 10, 8, 10), 9, 67, 1, 0, 0, 0),
    (_epoch(2021, 3, 15, 6, 0), 11, 63, 0, 0, 0, 0),
    (_epoch(2020, 9, 9, 9, 9), 10, 31, 1, 0, 0, 0),
    (_epoch(2020, 8, 8, 8, 8), 10, 60, 7, 0, 0, 0),
    (_epoch(2019, 7, 7, 7, 7), 11, 63, 0, 0, 0, 0),
)


def _error_list() -> dict[str, Any]:
    body, data = "", []
    for when, severity, code, prev, sub, pitch, roll in ERRORS:
        body += struct.pack("<BHIBBBBII", severity, code, when, prev, sub, pitch, roll, 1, 2).hex()
        data.append({"severity": severity, "event_id": code, "timestamp": when,
                     "previous_mower_main_state": prev, "mower_sub_state": sub,
                     "pitch_angle": pitch, "roll_angle": roll, "log_data_1": 1, "log_data_2": 2})
    size = 1 + len(body) // 2
    return _dp(900, _pack("840002", "BB", 12, len(ERRORS)), _pack("8500", "BB", size, 0) + body,
               {"index": 12, "number_of_events": len(ERRORS)}, {"data": data})


def _wire(minute: int, req: str, head: str, values: tuple[int, ...], suffix: str,
          request: tuple[int, int] | None) -> dict[str, Any]:
    names = ("boundary_wire", f"guide_wire_1{suffix}", f"guide_wire_2{suffix}")
    fields = {f"{kind}_distance_to_{name}": values[i * 2 + j]
              for i, name in enumerate(names) for j, kind in enumerate(("min", "max"))}
    sent = {} if request is None else {"min_distance_to_wire": request[0],
                                       "max_distance_to_wire": request[1]}
    payload = req if request is None else _pack(req, "BB", *request)
    return _dp(minute, payload, _pack(head, "6B", *values), sent, fields)


def _software(minute: int, req: str, head: str, sub: int, version: tuple[int, int, int]) -> dict:
    return _dp(minute, req, _pack(head, "HBBBBBI", 100, 0, sub, 1, version[0], version[1],
                                  version[2])[:28],
               None, {"device_group_no": 100, "sub_device_no": sub, "variant_no": 1,
                      "major_part_of_sw_version": version[0],
                      "minor_part_of_sw_version": version[1], "build_no": version[2]})


def build() -> dict[str, Any]:
    cutting, running, charging, fatal = 3_404_520, 4_000_000, 3_000_000, 12
    old_plan, old_hex = _plan({day: (10, 0, 180) for day in DAYS[:5]})
    new_plan, new_hex = _plan({day: (11, 0, 180) for day in DAYS[:4]})
    points_new, points_new_hex = _start_points((1, 120, 40))
    points_old, points_old_hex = _start_points((1, 120, 40), (0, 15, 20))
    points_oldest, points_oldest_hex = _start_points((0, 60, 40), (0, 15, 20), (2, 30, 10))
    next_start, error_time = _epoch(2021, 6, 3, 9, 0), _epoch(2021, 6, 1, 20, 0)
    lat_e7, lon_e7 = round(LATITUDE * 1e7), round(LONGITUDE * 1e7)
    build_no = _epoch(2020, 1, 1)
    dps: dict[str, Any] = {
        "last_update": _time(2000),
        "online": True,
        "2": True,
        "132": 0,
        # Sicherheitsstufe lesen: die App schickt dabei die PIN mit
        "8": _dp(700, _pack("0c0002", "H", PIN), "0d0003000000", None, {"security_level": 0}),
        "25": _software(-90000, "440000", "45000b00", 2, (3, 20, build_no)),
        "26": _software(-89990, "460000", "47000b00", 3, (2, 1, 1)),
        "31": _dp(600, "500000", _pack("51001000", "BBIBHBBBHB", 9, 0, 0xFFFFFFFF, 80, 19, 1, 42,
                                       0, 0, 0), None,
                  {"mower_main_state": 9, "mower_sub_state": 0, "next_start": 0xFFFFFFFF,
                   "battery_status": 80, "status_flags": 19, "wireless_connection_status": 1,
                   "signal_quality": 42, "source_for_next_start": 0, "notification_to_backend": 0}),
        "32": _dp(2000, _pack("52000a", "BIBBHB", 2, next_start, 88, 2, 0, 0), "53000100",
                  {"mower_main_state": 2, "next_start": next_start, "battery_status": 88,
                   "source_for_next_start": 2, "notification_to_backend": 0}),
        "33": _dp(720, _pack("560016", "BHIBBBBIIHB", 9, 13, error_time, 9, 0, 30, 5, 1, 2, 0, 0),
                  "57000100",
                  {"current_mower_main_state": 9, "event_id": 13, "timestamp_for_error": error_time,
                   "previous_mower_main_state": 9, "mower_sub_state": 0, "pitch_angle": 30,
                   "roll_angle": 5, "event_specific_data_1": 1, "event_specific_data_2": 2,
                   "notification_to_backend": 0}),
        "34": _dp(2000, _pack("5a0009", "iiB", lat_e7, lon_e7, round(HDOP * 10)), "5b000100",
                  {"hdop": str(HDOP), "latitude": LATITUDE, "longitude": LONGITUDE}),
        "48": _dp(1000, "7c0000", _pack("7d001500", "IIIIHH", 0, cutting, running, charging, 0,
                                        fatal), None,
                  {"last_reset_of_list": 0, "cutting_time": cutting, "running_time": running,
                   "charging_time": charging, "no_of_charges": 0, "no_of_fatal_error": fatal}),
        "52": _error_list(),
        "55": _wire(400, "8a0002", "8b000700", (5, 9, 1, 3, 2, 7), "_wire", (5, 9)),
        "56": _wire(390, "8c0002", "8d000700", (5, 6, 1, 3, 2, 7), "_wire", (1, 3)),
        "58": _dp(300, _pack("900005", "BHH", 1, 120, 40), "91001a00" + points_new_hex,
                  {"start_position_how": 1, "start_position_distance": 120,
                   "start_position_how_often": 40}, points_new),
        "59": _dp(-5000, _pack("920005", "BHH", 0, 15, 20), "93001a00" + points_old_hex,
                  {"start_position_how": 0, "start_position_distance": 15,
                   "start_position_how_often": 20}, points_old),
        "60": _dp(-4990, _pack("940005", "BHH", 2, 30, 10), "95001a00" + points_oldest_hex,
                  {"start_position_how": 2, "start_position_distance": 30,
                   "start_position_how_often": 10}, points_oldest),
        "65": _dp(200, "a2000104", "a3000100", {"delay_time_boundary_wire": 4}),
        "66": _dp(410, "a40000", "a500020004", None, {"delay_time_boundary_wire": 4}),
        "67": _dp(-3000, "a60001ff", "a7000100", {"delay_time_guide_wire_1": 255}),
        "68": _dp(411, "a80000", "a900020000", None, {"delay_time_guide_wire_1": 0}),
        "79": _switch(-4980, 1, 0xBE, 1, write=True),
        "80": _switch(412, 1, 0xC0, 1, write=False),
        "81": _switch(-4979, 2, 0xC2, 1, write=True),
        "82": _switch(413, 2, 0xC4, 0, write=False),
        "83": _switch(-4978, 3, 0xC6, 1, write=True),
        "84": _switch(414, 3, 0xC8, 0, write=False),
        "86": _switch(415, 4, 0xCC, 0, write=False),
        "88": _switch(416, 5, 0xD0, 0, write=False),
        # 89 (gesetzt) ist neuer als 90 (gelesen)
        "89": _dp(430, _pack("d20002", "H", 250), "d3000100", {"drive_past_wire_distance": 250}),
        "90": _dp(420, "d400020000", _pack("d5000300", "H", 200), None,
                  {"drive_past_wire_distance": 200}),
        "95": _dp(599, "e200020000", "e3000100"),
        "96": _dp(500, "e4000400000000", "e5000100", {"override_timer": 0}),
        "97": _dp(510, _pack("e60002", "H", 60), "e7000100", {"park_rime": 60}),
        "117": _dp(1500, _pack("220112", "BBIBBIBBI", 3, 21, build_no, 2, 1, 1, 4, 5, 1),
                   "2301020001",
                   {"mower_main_application_major_sw_version": 3,
                    "mower_main_application_minor_sw_version": 21,
                    "mower_main_application_build_no": build_no,
                    "mower_cutting_application_major_sw_version": 2,
                    "mower_cutting_application_minor_sw_version": 1,
                    "mower_cutting_application_build_no": 1,
                    "mower_cs_application_major_sw_version": 4,
                    "mower_cs_application_minor_sw_version": 5,
                    "mower_cs_application_build_no": 1}, {"sw_update": 1}),
        "122": _wire(380, "380100", "39010700", (5, 6, 1, 1, 2, 7), "", None),
        "123": _dp(310, "3a0100", "3b011a00" + points_new_hex, None, points_new),
        # 125 (gelesen) ist neuer als 124 (gespeichert) und hat andere Zeiten
        "124": _dp(800, "400146" + old_hex, "41010100", old_plan),
        "125": _dp(990, "420100", "43014700" + new_hex, None, new_plan),
        "130": _dp(991, "4c0100", "4d010400000000", None, {"time_minute": 0, "override_option": 0}),
        "137": _dp(-2000, _pack("8c0104", "HH", 120, 1), "8d010100",
                   {"park_time": 120, "park_reason": 1}),
        "159": _dp(210, _pack("a40104", "BHB", 9, 3, 0), "a5010100",
                   {"start_position": 9, "distance_to_wire": 3}),
    }
    return {
        "_comment": "Komplett erfundene Beispieldaten, erzeugt von make_sample_mower.py",
        "properties": {
            "is_frost_sensor_on": True,
            "is_rain_sensor_on": True,
            "device_blade_usage_time": json.dumps(
                {"BladeUsageTime": [360000, 720000, 900000, 720000, 540000]},
                separators=(",", ":")),
            "device_type_no": '{"SubDeviceNo":1,"DeviceGroupNo":10,"VariantNo":2}',
            "device_model_name": "Optimow 10",
        },
        "datapoints": dps,
    }


def render() -> str:
    return json.dumps(build(), indent=1, ensure_ascii=True) + "\n"


if __name__ == "__main__":
    TARGET.write_text(render(), encoding="utf-8")
