"""What the entities have in common."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import KindleCoordinator


class HouseholdEntity(CoordinatorEntity[KindleCoordinator]):
    """Something the whole household shares."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: KindleCoordinator, description: EntityDescription) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Kindle household",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def values(self) -> dict[str, Any]:
        """What the app said about it."""
        return self.coordinator.data


class ReaderEntity(CoordinatorEntity[KindleCoordinator]):
    """Something of one reader."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: KindleCoordinator, description: EntityDescription, reader: str
    ) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.entity_description = description
        self.reader = reader
        self._attr_unique_id = f"{entry.entry_id}_{reader}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_{reader}")},
            name=f"Kindle {self.values['name']}",
            via_device=(DOMAIN, entry.entry_id),
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def available(self) -> bool:
        """Not once the reader was taken out of the app."""
        return super().available and self.reader in self.coordinator.data["readers"]

    @property
    def values(self) -> dict[str, Any]:
        """What the app said about this reader."""
        return self.coordinator.data["readers"][self.reader]
