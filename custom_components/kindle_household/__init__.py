"""Kindle household: book counts per reader, from the app of the same name."""

from __future__ import annotations

from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceEntry

from . import assistant
from .client import KindleClient
from .const import CONF_KEY, DOMAIN
from .coordinator import KindleConfigEntry, KindleCoordinator

PLATFORMS = (Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SENSOR)


async def async_setup_entry(hass: HomeAssistant, entry: KindleConfigEntry) -> bool:
    """Set up from a config entry."""
    client = KindleClient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        entry.data[CONF_KEY],
    )
    entry.runtime_data = KindleCoordinator(hass, entry, client)
    await entry.runtime_data.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    assistant.register(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: KindleConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: KindleConfigEntry, device: DeviceEntry
) -> bool:
    """Let somebody delete the device of a reader who is no longer in the app."""
    current = {
        (DOMAIN, f"{entry.entry_id}_{reader}") for reader in entry.runtime_data.data["readers"]
    } | {(DOMAIN, entry.entry_id)}
    return not device.identifiers & current
