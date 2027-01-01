"""The library for an assistant such as Claude, at /api/kindle_household/mcp of Home Assistant.

Whoever signs in to Home Assistant can use it, with Home Assistant's sign-in: a long-lived token,
or the OAuth that an assistant goes through by itself. The app answers (shelves/mcp.py), for the
reader whose Home Assistant user that is. The token is checked here rather than by Home
Assistant, so an assistant without one is told where to sign in.
"""

from __future__ import annotations

from http import HTTPStatus

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import KEY_HASS

from .client import CannotConnect
from .const import DOMAIN

URL = f"/api/{DOMAIN}/mcp"
METADATA = f"/.well-known/oauth-protected-resource{URL}"


def _origin(request: web.Request) -> str:
    """The address the assistant used: the one Home Assistant's sign-in is at, too."""
    return str(request.url.origin())


def _refused(request: web.Request, text: str) -> web.Response:
    where = f'Bearer resource_metadata="{_origin(request)}{METADATA}"'
    return web.json_response(
        {"error": text}, status=HTTPStatus.UNAUTHORIZED, headers={"WWW-Authenticate": where}
    )


class AssistantView(HomeAssistantView):
    """One JSON-RPC message in, one answer out."""

    url = URL
    name = f"api:{DOMAIN}:mcp"
    requires_auth = False

    async def post(self, request: web.Request) -> web.StreamResponse:
        """Check the sign-in, then let the app answer."""
        hass: HomeAssistant = request.app[KEY_HASS]
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token:
            return _refused(request, "Sign in to Home Assistant first.")
        refresh = hass.auth.async_validate_access_token(token)
        if refresh is None or not refresh.user.is_active:
            return _refused(request, "The sign-in has ended. Sign in to Home Assistant again.")
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            return web.json_response(
                {"error": "The Kindle household integration is not set up."},
                status=HTTPStatus.SERVICE_UNAVAILABLE,
            )
        try:
            status, body, kind = await entries[0].runtime_data.client.assistant(
                await request.read(), refresh.user.id
            )
        except CannotConnect:
            return web.json_response(
                {"error": "The Kindle household app does not answer."},
                status=HTTPStatus.BAD_GATEWAY,
            )
        return web.Response(status=status, body=body, content_type=kind or "application/json")

    async def get(self, request: web.Request) -> web.Response:
        """No stream of messages from the server: every answer comes with its question."""
        return web.Response(status=HTTPStatus.METHOD_NOT_ALLOWED, headers={"Allow": "POST"})


class MetadataView(HomeAssistantView):
    """Where an assistant learns that Home Assistant itself signs people in (RFC 9728)."""

    url = METADATA
    name = f"{DOMAIN}:mcp:metadata"
    requires_auth = False

    async def get(self, request: web.Request) -> web.Response:
        """Home Assistant's own address is the authorization server."""
        origin = _origin(request)
        return web.json_response(
            {"resource": origin + URL, "authorization_servers": [origin],
             "bearer_methods_supported": ["header"]}
        )


def register(hass: HomeAssistant) -> None:
    """Once, however often the integration is set up again."""
    if hass.data.get(f"{DOMAIN}_assistant"):
        return
    hass.data[f"{DOMAIN}_assistant"] = True
    hass.http.register_view(AssistantView)
    hass.http.register_view(MetadataView)
