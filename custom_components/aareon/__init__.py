"""Aareon CRM portal consumption integration."""

from datetime import timedelta

from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
import logging

from .api import AareonClient, LoginError, PortalError, UnsupportedLogin, parse_portal

DOMAIN = "aareon"
LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry):
    """Start periodic portal updates."""
    client = AareonClient(
        async_get_clientsession(hass),
        parse_portal(entry.data["portal"]),
        entry.data["username"],
        entry.data["password"],
    )

    async def update():
        try:
            return await client.fetch()
        except (LoginError, UnsupportedLogin) as err:
            raise ConfigEntryAuthFailed("Aareon sign-in failed") from err
        except PortalError as err:
            raise UpdateFailed("Aareon consumption is unavailable") from err

    coordinator = DataUpdateCoordinator(
        hass, LOGGER, config_entry=entry, name=DOMAIN,
        update_method=update, update_interval=timedelta(hours=6),
    )
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, [Platform.SENSOR])
    return True


async def async_unload_entry(hass, entry):
    """Unload the consumption sensors."""
    return await hass.config_entries.async_unload_platforms(entry, [Platform.SENSOR])
