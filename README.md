# Aareon Tenant Portal for Home Assistant

A community integration that reads monthly heating and hot water consumption from Aareon CRM tenant portals. Each active contract has two sensors in kWh. The `billing_month` sensor attribute gives the billing month in `YYYY-MM` format.

<!-- ha-marketplace:exclude-start -->
## Installation

[![Open Aareon Tenant Portal in Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=MartinMirwald&repository=ha-aareon&category=integration)

1. Use the button to open the repository in Home Assistant Marketplace or HACS. Confirm adding it as a custom repository if prompted.
2. Install the integration. For manual installation, download the ZIP from the [latest release](https://github.com/MartinMirwald/ha-aareon/releases/latest) and copy `custom_components/aareon` into your Home Assistant configuration directory under `custom_components`.
3. Restart Home Assistant.
<!-- ha-marketplace:exclude-end -->

## Setup

Go to **Settings → Devices & services → Add integration** and select **Aareon Tenant Portal**. Enter your portal URL, email address, and password. You can use either the portal application URL or its Aareon sign-in URL.

Home Assistant fetches consumption during setup and then once a week. It restores cached readings after a restart. If a scheduled request fails, it retries no more than once a day. The integration renews the session automatically. If your password changes, Home Assistant prompts you to sign in again.

## Example dashboard card

The initial sync requests up to two years of monthly readings. Home Assistant keeps the months the portal actually returns and updates earlier values if the portal corrects them. The latest reading remains available as a sensor.

To show the history beside your electricity cards, add a **Statistics graph** card to your dashboard. Each Aareon sensor has a `monthly_statistic_id` attribute in **Developer tools → States**. Add the card below in the dashboard's YAML editor and replace the two example statistic IDs with the full values from those attributes, including the `aareon:` prefix.

```yaml
type: statistics-graph
title: Heating and hot water · 12 months
chart_type: bar
period: month
days_to_show: 365
stat_types:
  - mean
entities:
  - entity: aareon:YOUR_HEATING_STATISTIC_ID
    name: Heating
  - entity: aareon:YOUR_HOT_WATER_STATISTIC_ID
    name: Hot water
grid_options:
  columns: full
  rows: 5
```

Each series has one reading per billing month, so `mean` shows that month's reported kWh. Missing months have no bar. The series are intended for a dashboard card alongside electricity readings.

## Compatibility and data

The integration supports Aareon CRM portals that use a same-domain Keycloak password form and provide monthly consumption through the EED service. External identity providers and multi-step sign-in are currently unsupported.

Missing kWh readings appear as unknown. Each value covers a single billing month, so these sensors are unavailable as cumulative meters in the Energy dashboard.

Home Assistant stores your portal credentials in its local configuration. The integration sends them over HTTPS only to the configured portal. Keep your Home Assistant configuration and backups private.

Tested with the Wohnungsgenossenschaft München-West tenant portal. This community integration is independent of Aareon.
