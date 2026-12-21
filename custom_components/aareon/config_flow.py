"""Configure an Aareon account through Home Assistant."""

import hashlib

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from . import DOMAIN, history_store
from .api import AareonClient, LoginError, PortalError, UnsupportedLogin, parse_portal

PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class AareonConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Connect a portal account and validate access to consumption data."""

    async def _validate(self, data):
        try:
            portal = parse_portal(data["portal"])
        except ValueError:
            return "invalid_portal"

        client = AareonClient(
            async_get_clientsession(self.hass), portal, data["username"], data["password"]
        )
        try:
            await client.fetch()
        except LoginError:
            return "invalid_auth"
        except UnsupportedLogin as err:
            return str(err)
        except PortalError:
            return "cannot_connect"

        data["portal"] = str(portal.origin())
        return None

    async def async_step_user(self, user_input=None):
        """Collect portal URL, e-mail and password."""
        errors = {}
        if user_input is not None:
            data = dict(user_input)
            data["username"] = data["username"].strip()
            error = await self._validate(data)
            if error is None:
                account = f"{data['portal']}\n{data['username'].casefold()}"
                await self.async_set_unique_id(hashlib.sha256(account.encode()).hexdigest())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=parse_portal(data["portal"]).host, data=data,
                )
            errors["base"] = error

        schema = vol.Schema({
            vol.Required("portal"): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
            vol.Required("username"): TextSelector(TextSelectorConfig(type=TextSelectorType.EMAIL)),
            vol.Required("password"): PASSWORD,
        })
        if user_input is not None:
            schema = self.add_suggested_values_to_schema(
                schema, {key: user_input[key] for key in ("portal", "username")}
            )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_reauth(self, entry_data):
        """Request an updated password for the same account."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        errors = {}
        if user_input is not None:
            entry = self._get_reauth_entry()
            data = {**entry.data, "password": user_input["password"]}
            error = await self._validate(data)
            if error is None:
                store = history_store(self.hass, entry)
                if cache := await store.async_load():
                    cache.pop("last_attempt", None)
                    cache.pop("last_success", None)
                    await store.async_save(cache)
                return self.async_update_reload_and_abort(entry, data=data)
            errors["base"] = error
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required("password"): PASSWORD}),
            errors=errors,
        )
