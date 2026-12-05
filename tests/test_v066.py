"""0.6.6: Keine E-Mail-Adresse im Titel der Einrichtung."""

from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.greenworks.const import DOMAIN

from .test_greenworks import UID
from .test_v030 import cloud

EMAIL = "privat.person@example.org"


async def _setup_entry(hass, aioclient_mock, title, minor_version=2):
    cloud(aioclient_mock)
    entry = MockConfigEntry(domain=DOMAIN, unique_id=str(UID), title=title,
                            minor_version=minor_version,
                            data={CONF_EMAIL: EMAIL, CONF_PASSWORD: "x"})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_new_install_title_without_email(hass, aioclient_mock):
    cloud(aioclient_mock)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EMAIL: EMAIL, CONF_PASSWORD: "x"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] == "create_entry"
    assert result["title"] == "Greenworks"
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert EMAIL not in entry.title
    assert entry.minor_version == 3


async def test_old_title_is_migrated(hass, aioclient_mock):
    entry = await _setup_entry(hass, aioclient_mock, f"Greenworks ({EMAIL})")
    assert entry.title == "Greenworks"
    assert entry.minor_version == 3
    assert entry.data[CONF_EMAIL] == EMAIL  # Anmeldung bleibt unveraendert


async def test_very_old_entry_is_migrated(hass, aioclient_mock):
    """Einrichtung von vor 0.3.0 (1.1): Gruppen und Titel werden in einem Rutsch umgestellt."""
    entry = await _setup_entry(hass, aioclient_mock, f"Greenworks ({EMAIL})", minor_version=1)
    assert entry.title == "Greenworks"
    assert entry.minor_version == 3
    assert "groups" in entry.options


async def test_own_title_is_kept(hass, aioclient_mock):
    entry = await _setup_entry(hass, aioclient_mock, "Rasenrobo Garten")
    assert entry.title == "Rasenrobo Garten"
    assert entry.minor_version == 3
