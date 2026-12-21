"""Aareon CRM portal login and read-only consumption API."""

from __future__ import annotations

import base64
from datetime import date, timedelta
import hashlib
from html.parser import HTMLParser
import math
import re
import secrets
from urllib.parse import parse_qs, quote

import aiohttp
from yarl import URL

TIMEOUT = aiohttp.ClientTimeout(total=25)
CONTRACTS = "/api/tenant/erp-data-provider/v3/me/contracts"
MONTH_TYPE = "com.aareon.eed.types.agg.month.PerService"
SERVICES = {"HEATING": "heating", "HOT_WATER": "hot_water"}


class PortalError(Exception):
    """The portal could not be queried."""


class LoginError(PortalError):
    """The portal requires authentication."""


class UnsupportedLogin(PortalError):
    """The portal requires an unsupported login flow."""


class PasswordForm(HTMLParser):
    """Read the action and hidden fields of the standard Keycloak form."""

    def __init__(self, html: str):
        super().__init__()
        self.found = False
        self.action = None
        self.fields = {}
        self._inside = False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "form" and attributes.get("id") == "kc-form-login":
            self.found = self._inside = True
            self.action = attributes.get("action")
        if self._inside and tag == "input" and attributes.get("type") == "hidden":
            name = attributes.get("name")
            if name:
                self.fields[name] = attributes.get("value") or ""

    def handle_endtag(self, tag):
        if tag == "form":
            self._inside = False


def parse_portal(value: str) -> URL:
    """Extract the portal origin and application path."""
    url = URL(value.strip())
    if not url.is_absolute() or url.scheme != "https" or not url.host or url.user is not None:
        raise ValueError("Expected an HTTPS portal link")
    if url.path.endswith("/protocol/openid-connect/auth"):
        callback = URL(url.query.get("redirect_uri", ""))
        if not callback.is_absolute() or callback.origin() != url.origin() or callback.user is not None:
            raise ValueError("Use the portal application link")
        url = callback
    if not url.path.startswith("/app/") and url.path != "/app":
        url = url.with_path("/app/")
    elif url.path == "/app":
        url = url.with_path("/app/")
    return url.with_query(None).with_fragment(None)


def authorization_code(destination: URL, callback: URL, state: str) -> str:
    """Validate Keycloak's callback before using the authorization code."""
    if (
        not destination.is_absolute()
        or destination.origin() != callback.origin()
        or destination.user is not None
    ):
        raise UnsupportedLogin("login_other_host")
    if destination.path.rstrip("/") != callback.path.rstrip("/"):
        if "/login-actions/required-action" in destination.path:
            raise UnsupportedLogin("login_required_action")
        raise UnsupportedLogin("login_separate_page")

    result = parse_qs(destination.fragment) if destination.fragment else destination.query
    if destination.fragment:
        states, codes = result.get("state", []), result.get("code", [])
    else:
        states, codes = result.getall("state", []), result.getall("code", [])
    if states != [state] or len(codes) != 1 or not codes[0]:
        raise UnsupportedLogin("login_missing_code")
    return codes[0]


async def follow_required_action(browser, destination: URL, action_url: URL) -> URL:
    """Follow Keycloak's continuation, stopping if it presents a page."""
    for _ in range(5):
        if destination.with_query(None).with_fragment(None) != action_url:
            return destination
        async with browser.get(destination, allow_redirects=False) as response:
            location = response.headers.get("Location")
            if response.status not in (302, 303) or not location:
                raise UnsupportedLogin("login_required_action")
            destination = destination.join(URL(location))
    if destination.with_query(None).with_fragment(None) == action_url:
        raise UnsupportedLogin("login_required_action")
    return destination


def latest_values(payload: dict) -> dict:
    """Read the latest month's heating and hot-water energy."""
    months: dict[str, dict] = {}
    groups = payload["results"]["consumptions"]
    for records in groups.values():
        for record in records.values():
            if record.get("type") != MONTH_TYPE:
                continue
            period = record.get("period", "")
            if not isinstance(period, str) or not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", period):
                continue
            month = months.setdefault(period, {})
            service = SERVICES.get(record.get("service"))
            amount = record.get("amount")
            if (
                service
                and record.get("measure_unit") == "kWh"
                and type(amount) in (float, int)
                and 0 <= amount <= 1e12
                and math.isfinite(amount)
            ):
                if service in month and month[service] != amount:
                    raise PortalError("Conflicting monthly measurements")
                month[service] = amount
    if not months:
        return {}
    period = max(months)
    return {"month": period, **months[period]}


class AareonClient:
    """Sign in with the normal Keycloak form and keep tokens in memory."""

    def __init__(self, session, portal: URL, username: str, password: str):
        self.session = session
        self.origin = portal.origin()
        self.portal = self.origin / "app" / ""
        self.username = username
        self.password = password
        self.tokens = {}
        self.token_url = None
        self.client_id = None

    async def _json(self, method, url, *, session=None, token=False, **kwargs):
        session = session or self.session
        headers = {"X-FRONTEND-URL": self.origin.host, **kwargs.pop("headers", {})}
        async with session.request(
            method, url, timeout=TIMEOUT, allow_redirects=False, headers=headers, **kwargs
        ) as response:
            if response.status in (401, 403) or (token and response.status == 400):
                raise LoginError("Authentication rejected")
            if response.status != 200:
                raise PortalError(f"Unexpected portal status {response.status}")
            return await response.json()

    async def _login(self):
        info = await self._json("GET", self.origin / "api" / "auth-info")
        realm = info["realm"]
        client_id = info["client-id"]
        if not isinstance(realm, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", realm):
            raise UnsupportedLogin("login_no_form")
        auth_base = URL(info.get("base-url") or str(self.origin))
        if auth_base.scheme != "https" or auth_base.origin() != self.origin or auth_base.user is not None:
            raise UnsupportedLogin("login_other_host")
        endpoint = auth_base / "realms" / realm / "protocol" / "openid-connect"
        token_url = endpoint / "token"
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode("ascii")).digest()
        ).decode("ascii").rstrip("=")
        state = secrets.token_urlsafe(32)
        callback = self.portal
        authorize = (endpoint / "auth").with_query({
            "client_id": client_id,
            "redirect_uri": str(callback),
            "response_mode": "fragment",
            "response_type": "code",
            "scope": "openid",
            "state": state,
            "nonce": secrets.token_urlsafe(32),
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        })

        async with aiohttp.ClientSession(timeout=TIMEOUT) as browser:
            async with browser.get(authorize, allow_redirects=False) as response:
                if response.status != 200:
                    raise UnsupportedLogin("login_no_form")
                html = await response.text()
            form = PasswordForm(html)
            if not form.action:
                raise UnsupportedLogin("login_no_form")
            action = authorize.join(URL(form.action))
            expected_path = f"{auth_base.path.rstrip('/')}/realms/{realm}/login-actions/authenticate"
            if (
                not action.is_absolute() or action.origin() != self.origin
                or action.user is not None or action.path != expected_path
            ):
                raise UnsupportedLogin("login_form_destination")

            fields = {**form.fields, "username": self.username, "password": self.password}
            async with browser.post(
                action,
                data=fields,
                headers={"Origin": str(self.origin), "Referer": str(authorize)},
                allow_redirects=False,
            ) as response:
                if response.status not in (302, 303):
                    if PasswordForm(await response.text()).found:
                        raise LoginError("Login rejected")
                    raise UnsupportedLogin("login_incomplete")
                destination = action.join(URL(response.headers.get("Location", "")))

            continuation = action.with_path(
                f"{auth_base.path.rstrip('/')}/realms/{realm}/login-actions/required-action"
            )
            destination = await follow_required_action(browser, destination, continuation)
            code = authorization_code(destination, callback, state)
            tokens = await self._json(
                "POST", token_url, session=browser, token=True, data={
                    "grant_type": "authorization_code",
                    "client_id": client_id,
                    "redirect_uri": str(callback),
                    "code": code,
                    "code_verifier": verifier,
                }
            )

        self._set_tokens(tokens)
        self.token_url = token_url
        self.client_id = client_id

    def _set_tokens(self, tokens):
        if not isinstance(tokens.get("access_token"), str) or not tokens["access_token"]:
            raise PortalError("Incomplete token response")
        self.tokens = tokens

    async def _get(self, path, *, params=None):
        def headers():
            return {"Authorization": f"Bearer {self.tokens['access_token']}"}

        url = self.origin.with_path(path, encoded=True)
        if not self.tokens:
            await self._login()
        try:
            return await self._json("GET", url, headers=headers(), params=params)
        except LoginError:
            refresh = self.tokens.get("refresh_token")
            if refresh:
                try:
                    self._set_tokens(await self._json(
                        "POST", self.token_url, token=True,
                        data={
                            "grant_type": "refresh_token",
                            "client_id": self.client_id,
                            "refresh_token": refresh,
                        },
                    ))
                except LoginError:
                    self.tokens = {}
            else:
                self.tokens = {}
            if not self.tokens:
                await self._login()
            return await self._json("GET", url, headers=headers(), params=params)

    async def fetch(self) -> dict:
        """Fetch current consumption for each active contract."""
        try:
            contracts = await self._get(CONTRACTS, params={"apply-crm-config-filter": "1"})
            end = date.today()
            start = end - timedelta(days=366)
            data = {}
            for contract in contracts:
                if contract.get("type") not in ("L", "P"):
                    continue
                if contract.get("endDate") and contract["endDate"] < end.isoformat():
                    continue
                reference = str(contract["reference"])
                # Contract references are single path segments.
                if not reference or reference in (".", ".."):
                    raise PortalError("Unsupported contract reference")
                prefix = "/api/tenant/eed/v3/me/consumption"
                sample = await self._get(f"{prefix}/from/{start}/to/{end}/contract/{quote(reference, safe='')}")
                data[reference] = latest_values(sample)
            return data
        except (aiohttp.ClientError, TimeoutError, ValueError, KeyError, TypeError, AttributeError) as err:
            raise PortalError("Unexpected portal response") from err
