"""Installing and linking the app, confirming a found one, or typing what its Settings show."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import voluptuous as vol
from aiohasupervisor import SupervisorError
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.hassio import is_hassio
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from homeassistant.helpers.service_info.hassio import HassioServiceInfo

from . import linking
from .client import KindleClient, KindleError, WrongKey
from .const import CONF_KEY, DEFAULT_PORT, DOMAIN

_LOGGER = logging.getLogger(__name__)

TITLE = "Kindle household"


class KindleHouseholdConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow."""

    VERSION = 1

    def __init__(self) -> None:
        self._found: dict[str, Any] = {}
        self._linking: asyncio.Task[dict[str, Any]] | None = None
        self._error = ""

    async def _problem(self, data: dict[str, Any]) -> dict[str, str]:
        client = KindleClient(
            async_get_clientsession(self.hass), data[CONF_HOST], data[CONF_PORT], data[CONF_KEY]
        )
        try:
            await client.state()
        except WrongKey:
            return {CONF_KEY: "invalid_auth"}
        except KindleError:
            return {"base": "cannot_connect"}
        return {}

    def _take(self, config: dict[str, Any]) -> None:
        self._found = {key: config[key] for key in (CONF_HOST, CONF_PORT, CONF_KEY)}

    async def async_step_hassio(self, discovery_info: HassioServiceInfo) -> ConfigFlowResult:
        """Take what the app says at each start; an entry that exists follows a new address."""
        self._take(discovery_info.config)
        # One app per Home Assistant, and the same one however it was set up.
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured(updates=self._found)
        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask before using the app that was found."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await self._problem(self._found)
            if not errors:
                return self.async_create_entry(title=TITLE, data=self._found)
            errors = {"base": next(iter(errors.values()))}
        return self.async_show_form(step_id="confirm", errors=errors)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Link the app; ask first when it still has to be installed."""
        await self.async_set_unique_id(DOMAIN, raise_on_progress=False)
        self._abort_if_unique_id_configured()
        if not is_hassio(self.hass):
            return await self.async_step_manual()
        try:
            app = await linking.find(self.hass)
        except SupervisorError as err:
            self._error = str(err)
            return await self.async_step_failed()
        return await (self.async_step_link() if app and app.installed else self.async_step_app())

    async def async_step_app(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask before installing the app."""
        if user_input is None:
            return self.async_show_form(step_id="app")
        return await self.async_step_link()

    async def async_step_link(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show that it is working, for as long as it takes."""
        if self._linking is None:
            # In the background from the start: the first answer has to be the progress.
            self._linking = self.hass.async_create_task(linking.link(self.hass), eager_start=False)
        if not self._linking.done():
            return self.async_show_progress(
                step_id="link", progress_action="link", progress_task=self._linking
            )
        task, self._linking = self._linking, None
        try:
            self._take(task.result())
        except (SupervisorError, HomeAssistantError) as err:
            _LOGGER.error("Could not link the Kindle household app: %s", err)
            self._error = str(err)
            return self.async_show_progress_done(next_step_id="failed")
        return self.async_show_progress_done(next_step_id="linked")

    async def async_step_linked(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Finish, once the app answers."""
        if errors := await self._problem(self._found):
            self._error = next(iter(errors.values()))
            return await self.async_step_failed()
        return self.async_create_entry(title=TITLE, data=self._found)

    async def async_step_failed(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Offer another try, or typing it."""
        return self.async_show_menu(
            step_id="failed",
            menu_options=["link", "manual"],
            description_placeholders={"error": self._error},
        )

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Take what the app's Settings page shows."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {
                **user_input,
                CONF_HOST: user_input[CONF_HOST].strip(),
                CONF_KEY: user_input[CONF_KEY].strip(),
            }
            errors = await self._problem(data)
            if not errors:
                return self.async_create_entry(title=TITLE, data=data)
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=65535)
                ),
                vol.Required(CONF_KEY): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(
            step_id="manual",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )
