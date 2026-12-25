"""Einrichtung der Greenworks-Integration ueber die Oberflaeche."""

from __future__ import annotations

from collections.abc import Mapping
import logging
import re
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, CONF_SCAN_INTERVAL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    GreenworksAuthError,
    GreenworksClient,
    GreenworksError,
    GreenworksLoginRejected,
)
from .const import (
    BLADE_LIMIT_RANGE,
    CONF_BLADE_LIMIT,
    CONF_CONTROL,
    CONF_GROUPS,
    CONF_OFFLINE_HOURS,
    CONF_OUTAGE_GRACE,
    CONF_PIN,
    CONTROL_OPTIONS,
    CONTROL_READ_ONLY,
    DEFAULT_BLADE_LIMIT,
    DEFAULT_GROUPS_EXISTING,
    DEFAULT_GROUPS_NEW,
    DEFAULT_OFFLINE_HOURS,
    DEFAULT_OUTAGE_GRACE,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    OFFLINE_HOURS_RANGE,
    OPTIONAL_GROUPS,
    OUTAGE_GRACE_RANGE,
    SCAN_INTERVAL_RANGE,
    TITLE,
)

_LOGGER = logging.getLogger(__name__)

# Links auf "Getestete Maeher" in der Readme (URLs duerfen nicht in strings.json)
TESTED_MOWERS_URL = "https://github.com/paberke/GreenWorks-HA#tested-mowers"
TESTED_MOWERS_URL_DE = (
    "https://github.com/paberke/GreenWorks-HA/blob/main/README.de.md#getestete-maher"
)

USER_SCHEMA = vol.Schema(
    {vol.Required(CONF_EMAIL): str, vol.Required(CONF_PASSWORD): str}
)


class GreenworksConfigFlow(ConfigFlow, domain=DOMAIN):
    """Konfigurationsablauf fuer Greenworks."""

    VERSION = 1
    # 1.2: Gruppen in den Optionen (ab 0.3.0)
    # 1.3: Titel ohne E-Mail-Adresse (ab 0.6.6)
    MINOR_VERSION = 3

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._title = ""

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return GreenworksOptionsFlow()

    async def _async_validate(
        self, email: str, password: str
    ) -> tuple[dict[str, str], int | None, int]:
        """Zugangsdaten pruefen. Gibt Fehler, user_id und Anzahl Maeher zurueck."""
        errors: dict[str, str] = {}
        client = GreenworksClient(async_get_clientsession(self.hass), email, password)
        try:
            await client.async_login()
            devices = await client.async_get_devices()
        except GreenworksAuthError:
            errors["base"] = "invalid_auth"
            return errors, None, 0
        except GreenworksLoginRejected:
            errors["base"] = "login_rejected"
            return errors, None, 0
        except GreenworksError:
            errors["base"] = "cannot_connect"
            return errors, None, 0
        except Exception as err:  # noqa: BLE001
            # Nur die Art des Fehlers: sein Text kann persoenliche Daten enthalten
            _LOGGER.error(
                "Unerwarteter Fehler bei der Einrichtung: %s", type(err).__name__
            )
            errors["base"] = "unknown"
            return errors, None, 0
        if not devices:
            errors["base"] = "no_devices"
        return errors, client.user_id, len(devices)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            email = user_input[CONF_EMAIL].strip()
            errors, user_id, _ = await self._async_validate(
                email, user_input[CONF_PASSWORD]
            )
            if not errors:
                await self.async_set_unique_id(str(user_id))
                self._abort_if_unique_id_configured()
                # Keine E-Mail im Titel (Datenschutz, z. B. bei Screenshots)
                self._title = TITLE
                self._data = {CONF_EMAIL: email, CONF_PASSWORD: user_input[CONF_PASSWORD]}
                return await self.async_step_groups()
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_groups(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 2: Was soll angezeigt werden? (Standard ist immer dabei)"""
        if user_input is not None:
            return self.async_create_entry(
                title=self._title,
                data=self._data,
                options={CONF_GROUPS: list(user_input.get(CONF_GROUPS, []))},
            )
        schema = vol.Schema(
            {vol.Optional(CONF_GROUPS, default=list(DEFAULT_GROUPS_NEW)): _groups_selector()}
        )
        return self.async_show_form(step_id="groups", data_schema=schema)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            errors, _, _ = await self._async_validate(
                entry.data[CONF_EMAIL], user_input[CONF_PASSWORD]
            )
            if not errors:
                password = {CONF_PASSWORD: user_input[CONF_PASSWORD]}
                if entry.update_listeners:
                    # Integration laeuft: ihr Update-Listener laedt nach dem
                    # Speichern selbst neu (HA meldet sonst doppeltes Neuladen)
                    self.hass.config_entries.async_update_entry(
                        entry, data={**entry.data, **password}
                    )
                    return self.async_abort(reason="reauth_successful")
                return self.async_update_reload_and_abort(entry, data_updates=password)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
            description_placeholders={"email": entry.data[CONF_EMAIL]},
            errors=errors,
        )


def _number(minimum: int, maximum: int, unit: str) -> NumberSelector:
    """Zahlenfeld zum Eintippen (statt Schieberegler), mit Einheit."""
    return NumberSelector(
        NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=1,
            mode=NumberSelectorMode.BOX,
            unit_of_measurement=unit,
        )
    )


def _groups_selector() -> SelectSelector:
    """Auswahl der Gruppen als Liste mit Haken."""
    return SelectSelector(
        SelectSelectorConfig(
            options=list(OPTIONAL_GROUPS),
            multiple=True,
            mode=SelectSelectorMode.LIST,
            translation_key="groups",
        )
    )


class GreenworksOptionsFlow(OptionsFlow):
    """Einstellungen der Integration (Knopf "Konfigurieren")."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            pin = str(user_input.get(CONF_PIN) or "").strip()
            if pin and not re.fullmatch(r"\d{4}", pin):
                errors[CONF_PIN] = "pin_invalid"
            else:
                data: dict[str, Any] = {
                    key: int(value)
                    for key, value in user_input.items()
                    if key not in (CONF_GROUPS, CONF_CONTROL, CONF_PIN)
                }
                data[CONF_GROUPS] = list(user_input.get(CONF_GROUPS, []))
                data[CONF_CONTROL] = user_input.get(CONF_CONTROL, CONTROL_READ_ONLY)
                if pin:
                    data[CONF_PIN] = pin
                return self.async_create_entry(data=data)
        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_GROUPS,
                    default=list(options.get(CONF_GROUPS, DEFAULT_GROUPS_EXISTING)),
                ): _groups_selector(),
                vol.Required(
                    CONF_CONTROL,
                    default=options.get(CONF_CONTROL, CONTROL_READ_ONLY),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=list(CONTROL_OPTIONS),
                        mode=SelectSelectorMode.LIST,
                        translation_key="control",
                    )
                ),
                vol.Optional(
                    CONF_PIN,
                    description={"suggested_value": options.get(CONF_PIN, "")},
                ): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): _number(*SCAN_INTERVAL_RANGE, "s"),
                vol.Required(
                    CONF_OUTAGE_GRACE,
                    default=options.get(CONF_OUTAGE_GRACE, DEFAULT_OUTAGE_GRACE),
                ): _number(*OUTAGE_GRACE_RANGE, "min"),
                vol.Required(
                    CONF_BLADE_LIMIT,
                    default=options.get(CONF_BLADE_LIMIT, DEFAULT_BLADE_LIMIT),
                ): _number(*BLADE_LIMIT_RANGE, "h"),
                vol.Required(
                    CONF_OFFLINE_HOURS,
                    default=options.get(CONF_OFFLINE_HOURS, DEFAULT_OFFLINE_HOURS),
                ): _number(*OFFLINE_HOURS_RANGE, "h"),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "tested_mowers_url": TESTED_MOWERS_URL_DE
                if (self.hass.config.language or "").startswith("de")
                else TESTED_MOWERS_URL
            },
        )


# Version 0.6.10
