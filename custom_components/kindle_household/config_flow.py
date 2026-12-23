"""Confirming the app Home Assistant found, or typing what its Settings page shows."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from homeassistant.helpers.service_info.hassio import HassioServiceInfo

from .client import KindleClient, KindleError, WrongKey
from .const import CONF_KEY, DEFAULT_PORT, DOMAIN

TITLE = "Kindle household"


class KindleHouseholdConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow."""

    VERSION = 1

    def __init__(self) -> None:
        self._found: dict[str, Any] = {}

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

    async def async_step_hassio(self, discovery_info: HassioServiceInfo) -> ConfigFlowResult:
        """Take what the app says at each start; an entry that exists follows a new address."""
        self._found = {key: discovery_info.config[key] for key in (CONF_HOST, CONF_PORT, CONF_KEY)}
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
        """Take what the app's Settings page shows."""
        await self.async_set_unique_id(DOMAIN, raise_on_progress=False)
        self._abort_if_unique_id_configured()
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
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )
