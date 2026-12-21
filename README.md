# Aareon Tenant Portal for Home Assistant

A community integration that reads monthly heating and hot water consumption from Aareon CRM tenant portals. Each active contract has two sensors in kWh. The `billing_month` sensor attribute gives the billing month in `YYYY-MM` format.

## Installation

[![Open Aareon Tenant Portal in Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=MartinMirwald&repository=ha-aareon&category=integration)

1. Use the button to open the repository in Home Assistant Marketplace or HACS. Confirm adding it as a custom repository if prompted.
2. Select the **v0.1.1** pre-release and install it. For manual installation, download the [release ZIP](https://github.com/MartinMirwald/ha-aareon/releases/tag/v0.1.1) and copy `custom_components/aareon` into your Home Assistant configuration directory under `custom_components`.
3. Restart Home Assistant.

Go to **Settings → Devices & services → Add integration** and select **Aareon Tenant Portal**. Enter your portal URL, email address, and password. You can use either the portal application URL or its Aareon sign-in URL.

Home Assistant fetches consumption during setup and every six hours afterward. The integration renews the session automatically. If your password changes, Home Assistant prompts you to sign in again.

## Compatibility and data

The integration supports Aareon CRM portals that use a same-domain Keycloak password form and provide monthly consumption through the EED service. External identity providers and multi-step sign-in are currently unsupported.

Missing kWh readings appear as unknown. Each value covers a single billing month, so these sensors are unavailable as cumulative meters in the Energy dashboard.

Home Assistant stores your portal credentials in its local configuration. The integration sends them over HTTPS only to the configured portal. Keep your Home Assistant configuration and backups private.

This is a pre-release. The portal sign-in form has been checked live. A full test with a real account in Home Assistant is pending.
