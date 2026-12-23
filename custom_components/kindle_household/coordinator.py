"""Asks the app for its counts."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import CannotConnect, KindleClient, KindleError, WrongKey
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

    async def _tell_users(self) -> None:
        """The app cannot ask for them itself without being allowed to manage everything."""
        users = [
            {"id": user.id, "name": user.name}
            for user in await self.hass.auth.async_get_users()
            if user.is_active and not user.system_generated and user.name
        ]
        try:
            await self.client.users(users)
        except (CannotConnect, WrongKey):
            raise
        except KindleError as err:  # an older app, which does not take them
            _LOGGER.debug("The app did not take the users: %s", err)

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            await self._tell_users()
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
