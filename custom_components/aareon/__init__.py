"""Aareon CRM portal consumption integration."""

from datetime import timedelta
import logging

from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import AareonClient, LoginError, PortalError, UnsupportedLogin, parse_portal
from .statistics import publish_statistics

DOMAIN = "aareon"
LOGGER = logging.getLogger(__name__)
POLL_INTERVAL = timedelta(days=7)
RETRY_INTERVAL = timedelta(days=1)


def history_store(hass, entry):
    """Return storage for one portal account."""
    return Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")


async def async_setup_entry(hass, entry):
    """Restore locally and fetch portal data only when due."""
    store = history_store(hass, entry)
    cache = await store.async_load() or {}
    client = AareonClient(
        async_get_clientsession(hass),
        parse_portal(entry.data["portal"]),
        entry.data["username"],
        entry.data["password"],
    )

    async def update():
        now = dt_util.utcnow().timestamp()
        last_attempt = cache.get("last_attempt", 0)
        last_success = cache.get("last_success", 0)
        if now - last_success < POLL_INTERVAL.total_seconds():
            return cache["latest"]
        if now - last_attempt < RETRY_INTERVAL.total_seconds():
            if "latest" in cache:
                return cache["latest"]
            raise UpdateFailed("Waiting to retry Aareon")

        cache["last_attempt"] = now
        await store.async_save(cache)
        try:
            readings = await client.fetch()
        except (LoginError, UnsupportedLogin) as err:
            raise ConfigEntryAuthFailed("Aareon sign-in failed") from err
        except PortalError as err:
            raise UpdateFailed("Aareon consumption is unavailable") from err

        history = cache.setdefault("history", {})
        latest = {}
        for reference, incoming in readings.items():
            months = history.setdefault(reference, {})
            for period, values in incoming.items():
                months.setdefault(period, {}).update(values)
            if months:
                month = max(months)
                latest[reference] = {"month": month, **months[month]}
            else:
                latest[reference] = {}

        cache.update(last_success=now, latest=latest)
        await store.async_save(cache)
        publish_statistics(hass, entry, history)
        return latest

    # Check the persisted deadline locally so a restart cannot shift the weekly poll.
    coordinator = DataUpdateCoordinator(
        hass, LOGGER, config_entry=entry, name=DOMAIN,
        update_method=update, update_interval=timedelta(hours=1),
        always_update=False,
    )
    if cache.get("history"):
        publish_statistics(hass, entry, cache["history"])
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, [Platform.SENSOR])
    return True


async def async_unload_entry(hass, entry):
    """Unload the consumption sensors."""
    return await hass.config_entries.async_unload_platforms(entry, [Platform.SENSOR])


async def async_remove_entry(hass, entry):
    """Remove the local portal cache for a deleted account."""
    await history_store(hass, entry).async_remove()
