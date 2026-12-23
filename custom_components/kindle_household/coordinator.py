"""Asks the app for its counts."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import KindleClient, KindleError
from .const import BUSY_INTERVAL, DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type KindleConfigEntry = ConfigEntry[KindleCoordinator]


class KindleCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Holds the app's last answer, with the readers by their id."""

    config_entry: KindleConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: KindleConfigEntry, client: KindleClient
    ) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=SCAN_INTERVAL
        )
        self.client = client

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            state = await self.client.state()
        except KindleError as err:
            raise UpdateFailed(str(err)) from err
        self.update_interval = BUSY_INTERVAL if state["busy"] else SCAN_INTERVAL
        return {**state, "readers": {reader["id"]: reader for reader in state["readers"]}}

    async def new_books(self) -> None:
        """Look for new books, and follow it."""
        await self.client.new_books()
        self.update_interval = BUSY_INTERVAL
        await self.async_request_refresh()
