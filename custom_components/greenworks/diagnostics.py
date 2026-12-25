"""Diagnosedaten (Einstellungen > Geraete > Diagnose herunterladen)."""

from __future__ import annotations

from dataclasses import asdict
import json
import re
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant

from .coordinator import GreenworksConfigEntry

TO_REDACT = {
    CONF_EMAIL,
    CONF_PASSWORD,
    "serial",
    "sn",
    "serial_number",
    "mower_serial_number",
    "latitude",
    "longitude",
    "geofence_latitude",
    "geofence_longitude",
    "mac",
    "ip",
    "return_code",
    "loop_code",
    "cm_id",
    "pin",
    # Konto- und Zugangsdaten, falls die Cloud sie irgendwo mitliefert
    "user_id",
    "uid",
    "owner",
    "owner_id",
    "email",
    "phone",
    "access_token",
    "refresh_token",
    "token",
    "authorize",
    "iccid",
    "imei",
    "imsi",
    "ssid",
    "wifi_ssid",
    # Geraetenummer in der Cloud, selbst vergebener Name, Fertigungszeitpunkt
    # (sekundengenau, also so eindeutig wie eine Seriennummer)
    "device_id",
    "did",
    "name",
    "mower_name",
    "production_date",
    "mower_production_time",
}

# Datenpunkte ab 225 sind Fertigungs-/Geraetedaten als Text (u. a. Seriennummer,
# Teilenummern, SIM-Kartennummer) - komplett unkenntlich machen.
RAW_ID_DATAPOINT_MIN = 225

REDACTED = "**REDACTED**"

# Eigenschaften aus der Cloud, die gezeigt werden duerfen. Alles andere (auch
# neue Felder, die die Cloud spaeter einmal mitliefert) wird ausgeblendet.
RAW_PROPERTIES_SHOWN = {
    "is_frost_sensor_on",
    "is_rain_sensor_on",
    "device_blade_usage_time",
    "device_type_no",
    "device_model_name",
}

# Zeitangaben und Zahlen als Text duerfen in den Rohdaten stehen bleiben,
# jeder andere Text (Hex-Befehle, Namen, Kennungen) nicht.
_HARMLESS_TEXT = re.compile(
    r"^(\d{4}-\d{2}-\d{2}T[\d:.]+Z?|-?\d{1,4}(\.\d+)?)$"
)


def _scrub_raw(value: Any) -> Any:
    """Rohdaten des Maehers bereinigen.

    Die Befehle stehen dort zusaetzlich als Hex-Text ("request_payload",
    "response_payload"). Darin stecken dieselben Werte, die einzeln schon
    ausgeblendet sind (Position, Seriennummer, PIN, Sicherheitscode) - nur
    verschluesselt als Zahlen. Deshalb bleibt von Texten nur, was sicher
    harmlos ist: Zeitangaben und kurze Zahlen.
    """
    if isinstance(value, dict):
        return {key: _scrub_raw(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_scrub_raw(item) for item in value]
    if isinstance(value, str):
        parsed = _parse_text(value)
        if parsed is not value:
            return _scrub_raw(parsed)
        return value if _HARMLESS_TEXT.match(value.strip()) else REDACTED
    return value


def _parse_text(value: str) -> Any:
    """JSON-Text (so kommen manche Datenpunkte) auspacken, sonst unveraendert."""
    stripped = value.strip()
    if stripped[:1] in ("{", "["):
        try:
            return json.loads(stripped)
        except ValueError:
            pass
    return value


def _redact_mower(mower: dict[str, Any]) -> dict[str, Any]:
    raw = mower.get("raw_datapoints")
    if isinstance(raw, dict):
        mower["raw_datapoints"] = {
            key: (
                REDACTED
                if key.isdigit() and int(key) >= RAW_ID_DATAPOINT_MIN
                else _scrub_raw(value)
            )
            for key, value in raw.items()
        }
    props = mower.get("raw_properties")
    if isinstance(props, dict):
        mower["raw_properties"] = {
            key: (
                (_parse_text(value) if isinstance(value, str) else value)
                if key in RAW_PROPERTIES_SHOWN
                else REDACTED
            )
            for key, value in props.items()
        }
    return async_redact_data(mower, TO_REDACT)


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: GreenworksConfigEntry
) -> dict[str, Any]:
    coordinator = entry.runtime_data
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "options": async_redact_data(dict(entry.options), TO_REDACT),
        "mowers": {
            # Statt der Geraetenummer aus der Cloud nur eine laufende Nummer
            f"mower_{index}": _redact_mower(asdict(mower))
            for index, mower in enumerate((coordinator.data or {}).values(), 1)
        },
    }


# Version 0.6.10
