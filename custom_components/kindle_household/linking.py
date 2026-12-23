"""Finding the app through the Supervisor, and installing and starting it when needed."""

from __future__ import annotations

import asyncio
import time
from typing import Any

from aiohasupervisor.models import StoreAddRepository
from homeassistant.components.hassio import get_supervisor_client
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, REPOSITORY

EVERY = 2
# The app says where it is a few seconds after its start.
PATIENCE = 90


async def find(hass: HomeAssistant) -> Any | None:
    """Return the app as the store lists it: an installed one, else the one from here."""
    store = get_supervisor_client(hass).store
    ours = {
        r.slug
        for r in await store.repositories_list()
        if r.source.lower().rstrip("/").removesuffix(".git") == REPOSITORY
    }
    apps = [a for a in await store.addons_list() if a.slug == f"{a.repository}_{DOMAIN}"]
    installed = [a for a in apps if a.installed]
    return next(iter(installed + [a for a in apps if a.repository in ours]), None)


async def link(hass: HomeAssistant) -> dict[str, Any]:
    """Return the app's address and key. Takes minutes when the app has to be installed."""
    client = get_supervisor_client(hass)
    app = await find(hass)
    if app is None:
        await client.store.add_repository(StoreAddRepository(repository=REPOSITORY))
        app = await find(hass)
    if app is None:
        raise HomeAssistantError("the store does not list the app")
    if not app.installed:
        await client.store.install_addon(app.slug)
    if (await client.addons.addon_info(app.slug)).state != "started":
        await client.addons.start_addon(app.slug)
    end = time.monotonic() + PATIENCE
    while True:
        for message in await client.discovery.list():
            if message.addon == app.slug and message.service == DOMAIN:
                return message.config
        if time.monotonic() > end:
            raise HomeAssistantError("the app started, but did not report to Home Assistant")
        await asyncio.sleep(EVERY)
