"""Whether an Amazon account has to be connected again."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import KindleConfigEntry
from .entity import HouseholdEntity

SIGN_IN = BinarySensorEntityDescription(
    key="sign_in", translation_key="sign_in", device_class=BinarySensorDeviceClass.PROBLEM
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KindleConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the alert."""
    async_add_entities([KindleSignInProblem(entry.runtime_data, SIGN_IN)])


class KindleSignInProblem(HouseholdEntity, BinarySensorEntity):
    """On when Amazon no longer accepts a sign-in."""

    @property
    def is_on(self) -> bool:
        """Return whether there is a problem."""
        return bool(self.values["sign_in_problem"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return whose account it is, and why."""
        return {"problems": self.values["sign_in_problem"]}
