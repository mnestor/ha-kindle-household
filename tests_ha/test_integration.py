"""The integration in a real Home Assistant, against a made-up answer of the app."""

import copy

import pytest
from homeassistant.config_entries import SOURCE_HASSIO, SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service_info.hassio import HassioServiceInfo
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.kindle_household.const import DOMAIN

URL = "http://app:8098"
DATA = {"host": "app", "port": 8098, "key": "k"}


def reader(name, **more):
    return {
        "id": name.lower(), "name": name, "borrowed": 2, "next_out": 3, "caught_up": 4, "finished": 5,
        "paused": 1, "unfiled": 7, "read_lately": 1, "read_lately_titles": ["A book"],
        "next_release": "2027-01-05", "next_release_title": "Soon", **more,
    }


STATE = {
    "readers": [reader("Ann")], "loans": 6, "titles": 900, "last_sync": 1798000000.5,
    "last_weekly": None, "busy": False, "sign_in_problem": [], "collections_problem": [],
}


def answer(aioclient_mock, state, url=URL):
    aioclient_mock.get(f"{url}/state", json=state)
    aioclient_mock.post(f"{url}/users", json={"ok": True})


async def setup(hass, aioclient_mock, state=STATE):
    answer(aioclient_mock, state)
    entry = MockConfigEntry(domain=DOMAIN, data=DATA, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def refresh(hass, aioclient_mock, entry, state):
    aioclient_mock.clear_requests()
    answer(aioclient_mock, state)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


async def test_the_counts(hass, aioclient_mock):
    entry = await setup(hass, aioclient_mock)
    assert entry.state is ConfigEntryState.LOADED
    assert aioclient_mock.mock_calls[0][3]["Authorization"] == "Bearer k"
    value = lambda name: hass.states.get(name).state
    assert value("sensor.kindle_ann_borrowed") == "2"
    assert value("sensor.kindle_ann_next_book_out") == "3"
    assert value("sensor.kindle_ann_next_release") == "2027-01-05"
    assert hass.states.get("sensor.kindle_ann_next_release").attributes["title"] == "Soon"
    assert hass.states.get("sensor.kindle_ann_read_lately").attributes["titles"] == ["A book"]
    assert value("sensor.kindle_household_borrowed_now") == "6"
    assert value("sensor.kindle_ann_nobodys_yet") == "7"
    assert value("sensor.kindle_household_last_sync").startswith("2026-12-23")
    assert value("binary_sensor.kindle_household_amazon_sign_in") == "off"
    assert len(hass.states.async_all()) == 8 + 3 + 2 + 1


async def test_the_app_hears_who_can_log_in(hass, aioclient_mock):
    ann = await hass.auth.async_create_user("Ann")
    await hass.auth.async_create_system_user("Supervisor")
    gone = await hass.auth.async_create_user("Gone")
    await hass.auth.async_update_user(gone, is_active=False)
    await setup(hass, aioclient_mock)
    sent = [c[2] for c in aioclient_mock.mock_calls if str(c[1]) == f"{URL}/users"]
    assert sent == [{"users": [{"id": ann.id, "name": "Ann"}]}]


async def test_an_app_that_does_not_take_users_still_works(hass, aioclient_mock):
    aioclient_mock.post(f"{URL}/users", status=404, json={"error": "not found"})
    aioclient_mock.get(f"{URL}/state", json=STATE)
    entry = MockConfigEntry(domain=DOMAIN, data=DATA, unique_id=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)


async def test_one_shared_account_has_no_read_lately_count(hass, aioclient_mock):
    await setup(hass, aioclient_mock, {**STATE, "readers": [reader("Ann", read_lately=None, read_lately_titles=[])]})
    assert hass.states.get("sensor.kindle_ann_read_lately").state == "unknown"


async def test_nothing_to_show_yet(hass, aioclient_mock):
    empty = reader("Ann", next_release=None, next_release_title=None)
    await setup(hass, aioclient_mock, {**STATE, "readers": [empty], "titles": None, "last_sync": None})
    for name in ("sensor.kindle_ann_next_release", "sensor.kindle_household_last_sync", "sensor.kindle_household_library"):
        assert hass.states.get(name).state == "unknown"


async def test_readers_come_and_go(hass, aioclient_mock):
    entry = await setup(hass, aioclient_mock)
    both = {**copy.deepcopy(STATE), "readers": [reader("Ann"), reader("Ben")], "sign_in_problem": ["Ben: gone"]}
    await refresh(hass, aioclient_mock, entry, both)
    assert hass.states.get("sensor.kindle_ben_borrowed").state == "2"
    assert hass.states.get("binary_sensor.kindle_household_amazon_sign_in").state == "on"
    await refresh(hass, aioclient_mock, entry, STATE)
    assert hass.states.get("sensor.kindle_ben_borrowed").state == "unavailable"

    from custom_components.kindle_household import async_remove_config_entry_device as may_go

    devices = {d.name: d for d in dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)}
    assert [await may_go(hass, entry, devices[n]) for n in ("Kindle household", "Kindle Ann", "Kindle Ben")] == [False, False, True]


async def test_the_collections_say_what_is_in_the_way(hass, aioclient_mock):
    entry = await setup(hass, aioclient_mock)
    state = lambda: hass.states.get("binary_sensor.kindle_household_kindle_collections")
    assert state().state == "off"
    await refresh(hass, aioclient_mock, entry, {**STATE, "collections_problem": ["The name is taken."]})
    assert (state().state, state().attributes["problems"]) == ("on", ["The name is taken."])
    before = {k: v for k, v in STATE.items() if k != "collections_problem"}  # an app from before 0.5.5
    await refresh(hass, aioclient_mock, entry, before)
    assert state().state == "unknown"


async def test_the_app_is_away(hass, aioclient_mock):
    entry = await setup(hass, aioclient_mock)
    aioclient_mock.clear_requests()
    aioclient_mock.post(f"{URL}/users", exc=TimeoutError)
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("sensor.kindle_ann_borrowed").state == "unavailable"
    await refresh(hass, aioclient_mock, entry, STATE)
    assert hass.states.get("sensor.kindle_ann_borrowed").state == "2"


async def test_the_button(hass, aioclient_mock):
    await setup(hass, aioclient_mock)
    press = lambda: hass.services.async_call("button", "press", {"entity_id": "button.kindle_household_get_new_books"}, blocking=True)
    aioclient_mock.post(f"{URL}/new-books", json={"state": "waiting"})
    await press()
    assert [str(c[1]) for c in aioclient_mock.mock_calls].count(f"{URL}/new-books") == 1
    aioclient_mock.clear_requests()
    aioclient_mock.post(f"{URL}/new-books", status=429, json={"error": "just looked"})
    with pytest.raises(HomeAssistantError, match="just looked"):
        await press()


def found(**more):
    return HassioServiceInfo(config={**DATA, "addon": "Kindle household", **more}, name="Kindle household", slug="x_kindle_household", uuid="1")


async def test_found_by_home_assistant(hass, aioclient_mock):
    answer(aioclient_mock, STATE)
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_HASSIO}, data=found())
    assert (flow["type"], flow["step_id"]) == (FlowResultType.FORM, "confirm")
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    assert (done["type"], done["data"]) == (FlowResultType.CREATE_ENTRY, DATA)
    await hass.async_block_till_done()

    answer(aioclient_mock, STATE, "http://moved:8098")
    again = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_HASSIO}, data=found(host="moved", key="new"))
    assert again["reason"] == "already_configured"
    await hass.async_block_till_done()
    assert hass.config_entries.async_entries(DOMAIN)[0].data == {**DATA, "host": "moved", "key": "new"}


async def test_by_hand(hass, aioclient_mock):
    aioclient_mock.get(f"{URL}/state", status=401, json={"error": "wrong key"})
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    wrong = await hass.config_entries.flow.async_configure(flow["flow_id"], {**DATA, "host": " app "})
    assert wrong["errors"] == {"key": "invalid_auth"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{URL}/state", exc=TimeoutError)
    assert (await hass.config_entries.flow.async_configure(flow["flow_id"], DATA))["errors"] == {"base": "cannot_connect"}
    aioclient_mock.clear_requests()
    answer(aioclient_mock, STATE)
    done = await hass.config_entries.flow.async_configure(flow["flow_id"], {**DATA, "host": " app "})
    assert done["data"] == DATA
    await hass.async_block_till_done()
