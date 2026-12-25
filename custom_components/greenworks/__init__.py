"""Greenworks-Maehroboter fuer Home Assistant."""

from __future__ import annotations

import logging

from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import GreenworksClient
from .const import (
    CONF_GROUPS,
    DEFAULT_GROUPS_EXISTING,
    DOMAIN,
    ENTITY_GROUPS,
    REMOVED_ENTITIES,
    TITLE,
)
from .control import GreenworksControl
from .coordinator import (
    GreenworksConfigEntry,
    GreenworksCoordinator,
    control_enabled,
    counter_store,
    enabled_groups,
)

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CALENDAR,
    Platform.DEVICE_TRACKER,
    Platform.EVENT,
    Platform.LAWN_MOWER,
    Platform.NUMBER,
    Platform.SENSOR,
    Platform.SWITCH,
]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Aktionen einmal beim Start anmelden (unabhaengig von der Einrichtung)."""
    from .lawn_mower import async_setup_services  # noqa: PLC0415

    async_setup_services(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: GreenworksConfigEntry) -> bool:
    """Bestehende Einrichtungen anheben (1.2: Gruppen ab 0.3.0, 1.3: Titel ab 0.6.6)."""
    if entry.version == 1 and entry.minor_version < 2:
        options = dict(entry.options)
        options.setdefault(CONF_GROUPS, list(DEFAULT_GROUPS_EXISTING))
        hass.config_entries.async_update_entry(entry, options=options, minor_version=2)
        _LOGGER.debug("Greenworks-Einrichtung auf Version 1.2 umgestellt")
    if entry.version == 1 and entry.minor_version < 3:
        # Bis 0.6.5 stand die E-Mail-Adresse im Titel. Nur den alten
        # Standardtitel ersetzen, einen selbst vergebenen Namen behalten.
        title = entry.title
        if title.startswith("Greenworks (") and title.endswith(")"):
            title = TITLE
        hass.config_entries.async_update_entry(entry, title=title, minor_version=3)
        _LOGGER.debug("Greenworks-Einrichtung auf Version 1.3 umgestellt")
    return True


@callback
def _async_sync_groups(hass: HomeAssistant, entry: GreenworksConfigEntry) -> None:
    """Entitaeten ausgeschalteter Gruppen deaktivieren, eingeschalteter wieder aktivieren.

    Nichts wird geloescht: die Entity-IDs bleiben gleich, wenn man eine Gruppe
    spaeter wieder einschaltet. Von Hand deaktivierte Entitaeten bleiben, wie sie sind.
    """
    groups = enabled_groups(entry)
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        _, _, key = entity.unique_id.partition("_")
        if key in REMOVED_ENTITIES:
            # in 0.3.0 angelegt, ab 0.3.1 entfernt (Software-Update-Anzeige)
            registry.async_remove(entity.entity_id)
            continue
        group = ENTITY_GROUPS.get(key)
        if group is None:
            continue
        if group in groups:
            if entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION:
                registry.async_update_entity(entity.entity_id, disabled_by=None)
        elif entity.disabled_by is None:
            registry.async_update_entity(
                entity.entity_id, disabled_by=er.RegistryEntryDisabler.INTEGRATION
            )
            # Den alten Zustand ("nicht verfuegbar") nicht stehen lassen
            hass.states.async_remove(entity.entity_id)


async def async_setup_entry(hass: HomeAssistant, entry: GreenworksConfigEntry) -> bool:
    """Integration aus einem Konfigurationseintrag einrichten."""
    client = GreenworksClient(
        async_get_clientsession(hass), entry.data[CONF_EMAIL], entry.data[CONF_PASSWORD]
    )
    coordinator = GreenworksCoordinator(hass, entry, client)
    await coordinator.async_load_counters()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    _async_sync_groups(hass, entry)

    # Steuerkanal nur bei "Lesen und steuern"; sonst wird nichts verbunden
    if control_enabled(entry):
        control = GreenworksControl(
            hass,
            client,
            list(coordinator.data or {}),
            on_continuous=coordinator.async_set_continuous,
        )
        await control.async_start()
        coordinator.control = control
        entry.async_on_unload(control.async_stop)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    entry.async_on_unload(
        coordinator.async_add_listener(_new_mower_watcher(hass, entry, coordinator))
    )
    return True


def _new_mower_watcher(
    hass: HomeAssistant, entry: GreenworksConfigEntry, coordinator: GreenworksCoordinator
):
    """Neuer Maeher im Konto: Einrichtung einmal neu laden, damit er dazukommt.

    So bekommt er alle Entitaeten, seine Gruppen-Einstellungen und den
    Steuerkanal - ohne dass man selbst etwas tun muss.
    """
    known = set(coordinator.data or {})

    @callback
    def _check() -> None:
        if not coordinator.last_update_success or not coordinator.data:
            return
        if set(coordinator.data) - known:
            known.update(coordinator.data)
            _LOGGER.info("Neuer Maeher im Konto gefunden, Greenworks wird neu geladen")
            hass.config_entries.async_schedule_reload(entry.entry_id)

    return _check


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: GreenworksConfigEntry, device: dr.DeviceEntry
) -> bool:
    """Geraet von Hand loeschen: nur Maeher, die nicht mehr im Konto sind.

    Laeuft die Einrichtung gerade nicht, ist das nicht bekannt. Dann darf man
    loeschen; ein Maeher, der noch im Konto ist, kommt beim naechsten Laden wieder.
    """
    coordinator = getattr(entry, "runtime_data", None)
    current = {str(device_id) for device_id in (coordinator.data if coordinator else None) or {}}
    return not any(
        domain == DOMAIN and identifier in current
        for domain, identifier in device.identifiers
    )


async def _async_options_updated(hass: HomeAssistant, entry: GreenworksConfigEntry) -> None:
    """Einstellungen geaendert: Integration neu laden."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: GreenworksConfigEntry) -> bool:
    """Integration entladen."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_flush()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: GreenworksConfigEntry) -> None:
    """Integration entfernt: gespeicherte Zaehler und eigene Hinweise aufraeumen."""
    await counter_store(hass, entry.entry_id).async_remove()
    for domain, issue_id in list(ir.async_get(hass).issues):
        if domain == DOMAIN:
            ir.async_delete_issue(hass, DOMAIN, issue_id)


# Version 0.6.10
