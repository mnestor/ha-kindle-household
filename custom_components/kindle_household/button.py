"""Get new books now."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .client import KindleError
from .coordinator import KindleConfigEntry
from .entity import HouseholdEntity

NEW_BOOKS = ButtonEntityDescription(key="new_books", translation_key="new_books")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KindleConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the button."""
    async_add_entities([KindleNewBooks(entry.runtime_data, NEW_BOOKS)])


class KindleNewBooks(HouseholdEntity, ButtonEntity):
    """Looks for new books at Amazon."""

    async def async_press(self) -> None:
        """Ask the app; it refuses a second time within two minutes."""
        try:
            await self.coordinator.new_books()
        except KindleError as err:
            raise HomeAssistantError(str(err)) from err
