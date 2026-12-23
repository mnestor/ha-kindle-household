"""Book counts per reader, and what the household shares."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import KindleConfigEntry
from .entity import HouseholdEntity, ReaderEntity


@dataclass(frozen=True, kw_only=True)
class KindleSensorDescription(SensorEntityDescription):
    """A sensor, and where its value is in the app's answer."""

    value: Callable[[dict[str, Any]], int | date | datetime | None]
    attributes: Callable[[dict[str, Any]], dict[str, Any]] | None = None


def _count(key: str, unit: str, **more: Any) -> KindleSensorDescription:
    return KindleSensorDescription(
        key=key,
        translation_key=key,
        native_unit_of_measurement=unit,
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda values: values[key],
        **more,
    )


def _moment(seconds: float | None) -> datetime | None:
    return dt_util.utc_from_timestamp(seconds) if seconds else None


READER = (
    _count("read_lately", "books", attributes=lambda v: {"titles": v["read_lately_titles"]}),
    _count("borrowed", "books"),
    _count("next_out", "series"),
    _count("caught_up", "series"),
    _count("finished", "series"),
    _count("paused", "series"),
    _count("unfiled", "titles"),
    KindleSensorDescription(
        key="next_release",
        translation_key="next_release",
        device_class=SensorDeviceClass.DATE,
        value=lambda v: date.fromisoformat(v["next_release"]) if v["next_release"] else None,
        attributes=lambda v: {"title": v["next_release_title"]},
    ),
)

HOUSEHOLD = (
    _count("loans", "books"),
    _count("titles", "books"),
    KindleSensorDescription(
        key="last_sync",
        translation_key="last_sync",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda v: _moment(v["last_sync"]),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KindleConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the shared sensors, and those of each reader as soon as the app knows them."""
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def add_readers() -> None:
        new = coordinator.data["readers"].keys() - known
        known.update(new)
        async_add_entities(
            KindleReaderSensor(coordinator, description, reader)
            for reader in new
            for description in READER
        )

    async_add_entities(KindleHouseholdSensor(coordinator, d) for d in HOUSEHOLD)
    add_readers()
    entry.async_on_unload(coordinator.async_add_listener(add_readers))


class _Values(SensorEntity):
    """Reads the value the way its description says."""

    entity_description: KindleSensorDescription
    values: dict[str, Any]

    @property
    def native_value(self) -> int | date | datetime | None:
        """Return the value."""
        return self.entity_description.value(self.values)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the titles behind the value."""
        attributes = self.entity_description.attributes
        return attributes(self.values) if attributes else None


class KindleReaderSensor(ReaderEntity, _Values):
    """A count or date of one reader."""


class KindleHouseholdSensor(HouseholdEntity, _Values):
    """A count or date of the household."""
