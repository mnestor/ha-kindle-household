"""What somebody has to look at: a lost sign-in, or collections that could not be updated."""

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

PROBLEMS = tuple(
    BinarySensorEntityDescription(
        key=key, translation_key=key, device_class=BinarySensorDeviceClass.PROBLEM
    )
    for key in ("sign_in", "collections")
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KindleConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the alerts."""
    async_add_entities(KindleProblem(entry.runtime_data, description) for description in PROBLEMS)


class KindleProblem(HouseholdEntity, BinarySensorEntity):
    """On when the app says something is wrong."""

    @property
    def problems(self) -> list[str] | None:
        """Return what is wrong. An older app does not say it of everything."""
        return self.values.get(f"{self.entity_description.key}_problem")

    @property
    def is_on(self) -> bool | None:
        """Return whether there is a problem."""
        return None if self.problems is None else bool(self.problems)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return whose account it is, and why."""
        return {"problems": self.problems}
