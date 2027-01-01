"""The library for an assistant, at Home Assistant's address, with Home Assistant's sign-in."""

from http import HTTPStatus

from aiohttp import ClientError
from homeassistant.setup import async_setup_component

from test_integration import URL, setup

PING = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
MCP = "/api/kindle_household/mcp"


async def test_signed_in_the_app_answers_for_that_user(
    hass, aioclient_mock, hass_client_no_auth, hass_access_token, hass_admin_user
):
    await async_setup_component(hass, "http", {})
    await setup(hass, aioclient_mock)
    aioclient_mock.post(f"{URL}/mcp", json={"jsonrpc": "2.0", "id": 1, "result": {}})
    client = await hass_client_no_auth()
    answer = await client.post(MCP, json=PING, headers={"Authorization": f"Bearer {hass_access_token}"})
    assert answer.status == HTTPStatus.OK
    assert await answer.json() == {"jsonrpc": "2.0", "id": 1, "result": {}}
    sent = aioclient_mock.mock_calls[-1]
    assert sent[3]["X-Kindle-User"] == hass_admin_user.id
    assert sent[3]["Authorization"] == "Bearer k"


async def test_without_a_sign_in_it_says_where_to_get_one(hass, aioclient_mock, hass_client_no_auth):
    await async_setup_component(hass, "http", {})
    await setup(hass, aioclient_mock)
    client = await hass_client_no_auth()
    for headers in ({}, {"Authorization": "Bearer not-a-token"}, {"Authorization": "Basic x"}):
        answer = await client.post(MCP, json=PING, headers=headers)
        assert answer.status == HTTPStatus.UNAUTHORIZED
        assert 'resource_metadata="http://127.0.0.1' in answer.headers["WWW-Authenticate"]
    meta = await (await client.get(f"/.well-known/oauth-protected-resource{MCP}")).json()
    assert meta["resource"].endswith(MCP)
    assert meta["authorization_servers"] == [meta["resource"].removesuffix(MCP)]
    assert (await client.get(MCP)).status == HTTPStatus.METHOD_NOT_ALLOWED


async def test_the_app_away(hass, aioclient_mock, hass_client_no_auth, hass_access_token):
    await async_setup_component(hass, "http", {})
    await setup(hass, aioclient_mock)
    aioclient_mock.post(f"{URL}/mcp", exc=ClientError())
    client = await hass_client_no_auth()
    answer = await client.post(MCP, json=PING, headers={"Authorization": f"Bearer {hass_access_token}"})
    assert answer.status == HTTPStatus.BAD_GATEWAY
