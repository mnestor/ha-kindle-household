"""Adding the integration installs, starts and links the app, against a stand-in for the Supervisor."""

from types import SimpleNamespace as Row
from unittest.mock import patch

import pytest
from aiohasupervisor import SupervisorError
from homeassistant.config_entries import SOURCE_HASSIO, SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.kindle_household import linking
from custom_components.kindle_household.const import DOMAIN, REPOSITORY

from test_integration import DATA, STATE, answer, found

SLUG = "abc123_kindle_household"


class Supervisor:
    """What the store, the apps and the discovery messages would answer."""

    def __init__(self, known=False, installed=False, running=False, broken=False):
        self.known, self.installed, self.running, self.broken, self.did = known, installed, running, broken, []
        self.store = self.addons = self.discovery = self

    async def repositories_list(self):
        return [Row(slug="abc123", source=REPOSITORY + ".git", url="x")] if self.known else []

    async def add_repository(self, options):
        self.did.append(("repository", options.repository))
        self.known = True

    async def addons_list(self):
        mine = Row(slug=SLUG, repository="abc123", installed=self.installed)
        return [Row(slug="core_ssh", repository="core", installed=True), *([mine] if self.known else [])]

    async def install_addon(self, slug):
        if self.broken:
            raise SupervisorError("no space left")
        self.did.append(("install", slug))
        self.installed = True

    async def addon_info(self, slug):
        return Row(state="started" if self.running else "stopped")

    async def start_addon(self, slug):
        self.did.append(("start", slug))
        self.running = True

    async def list(self):
        return [Row(addon="other", service="mqtt", config={}), *([Row(addon=SLUG, service=DOMAIN, config=DATA)] if self.running else [])]


async def settle(hass, flow):
    """Home Assistant goes on by itself once the work is done: the entry's data, or the step it stopped at."""
    assert flow["type"] is FlowResultType.SHOW_PROGRESS
    await hass.async_block_till_done()
    if entries := hass.config_entries.async_entries(DOMAIN):
        return {"type": FlowResultType.CREATE_ENTRY, "data": dict(entries[0].data)}
    return await hass.config_entries.flow.async_configure(flow["flow_id"])


@pytest.fixture
def add(hass, aioclient_mock):
    answer(aioclient_mock, STATE)

    async def start(supervisor):
        with (
            patch.object(linking, "get_supervisor_client", return_value=supervisor),
            patch("custom_components.kindle_household.config_flow.is_hassio", return_value=True),
            patch.object(linking, "EVERY", 0),
            patch.object(linking, "PATIENCE", 0.05),
        ):
            flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
            if flow["type"] is FlowResultType.FORM and flow["step_id"] == "app":
                assert supervisor.did == []  # nothing is installed before the question is answered
                flow = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
            return await settle(hass, flow)

    return start


async def test_the_app_is_installed_started_and_linked(add):
    supervisor = Supervisor()
    done = await add(supervisor)
    assert (done["type"], done["data"]) == (FlowResultType.CREATE_ENTRY, DATA)
    assert supervisor.did == [("repository", REPOSITORY), ("install", SLUG), ("start", SLUG)]


async def test_an_app_that_is_there_is_only_linked(add):
    supervisor = Supervisor(known=True, installed=True, running=True)
    assert (await add(supervisor))["data"] == DATA
    assert supervisor.did == []


async def test_a_stopped_app_is_started(add):
    supervisor = Supervisor(known=True, installed=True)
    assert (await add(supervisor))["data"] == DATA
    assert supervisor.did == [("start", SLUG)]


async def test_trouble_is_shown_and_can_be_tried_again(hass, add):
    supervisor = Supervisor(broken=True)
    failed = await add(supervisor)
    assert (failed["type"], failed["step_id"]) == (FlowResultType.MENU, "failed")
    assert "no space left" in failed["description_placeholders"]["error"]
    assert failed["menu_options"] == ["link", "manual"]
    supervisor.broken = False
    with patch.object(linking, "get_supervisor_client", return_value=supervisor), patch.object(linking, "EVERY", 0):
        again = await hass.config_entries.flow.async_configure(failed["flow_id"], {"next_step_id": "link"})
        assert (await settle(hass, again))["data"] == DATA


async def test_an_app_that_never_reports_is_not_waited_for_forever(add):
    supervisor = Supervisor(known=True, installed=True, running=True)

    async def nothing():
        return []

    supervisor.list = nothing
    failed = await add(supervisor)
    assert (failed["type"], failed["step_id"]) == (FlowResultType.MENU, "failed")


async def test_what_home_assistant_finds_meanwhile_is_not_asked_twice(hass, add):
    assert (await add(Supervisor()))["type"] is FlowResultType.CREATE_ENTRY
    again = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_HASSIO}, data=found())
    assert again["reason"] == "already_configured"
    assert hass.config_entries.flow.async_progress() == []


async def test_without_a_supervisor_it_is_typed(hass):
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert (flow["type"], flow["step_id"]) == (FlowResultType.FORM, "manual")
