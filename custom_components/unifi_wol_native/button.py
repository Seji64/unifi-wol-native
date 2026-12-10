from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import (
    CONF_CLIENT_MAC,
    CONF_CLIENT_NAME,
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SITE,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    DEFAULT_PORT,
)
from . import wake_via_unifi


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the UniFi wake button."""
    async_add_entities([UniFiWakeButton(hass, entry)])


class UniFiWakeButton(ButtonEntity):
    """Wake a client via the UniFi gateway's native Wake-on-LAN."""

    _attr_icon = "mdi:access-point-network"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the button."""
        self.hass = hass
        self._entry = entry
        # Display-Name: Optionen (nach "Optionen ändern") schlagen die Daten.
        self._attr_name = (
            entry.options.get(CONF_CLIENT_NAME) or entry.data[CONF_CLIENT_NAME]
        )
        self._attr_unique_id = f"{entry.entry_id}_wake"

    async def async_press(self) -> None:
        """Handle the button press."""
        d = self._entry.data
        ok = await wake_via_unifi(
            d[CONF_HOST],
            d[CONF_USERNAME],
            d[CONF_PASSWORD],
            d[CONF_SITE],
            d[CONF_CLIENT_MAC],
            port=d.get(CONF_PORT, DEFAULT_PORT),
            verify_ssl=d.get(CONF_VERIFY_SSL, False),
        )
        self._attr_extra_state_attributes = {
            "letzter_versuch": dt_util.now().isoformat(),
            "ergebnis": "ok" if ok else "fehlgeschlagen",
        }
        self.async_write_ha_state()