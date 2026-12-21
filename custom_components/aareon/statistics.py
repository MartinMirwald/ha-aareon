"""Publish portal billing figures as monthly chart statistics."""

from datetime import UTC, datetime
from hashlib import sha256

from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.const import UnitOfEnergy

LABELS = {"heating": "Heating", "hot_water": "Hot water"}


def statistic_id(entry_id, reference, key):
    """Derive a stable identifier without exposing the contract reference."""
    identifier = sha256(f"{entry_id}:{reference}".encode()).hexdigest()[:20]
    return f"aareon:{identifier}_{key}"


def publish_statistics(hass, entry, history):
    """Update a single historical reading for each reported month."""
    if "recorder" not in hass.config.components:
        return

    for reference, months in history.items():
        for key, label in LABELS.items():
            rows = []
            for period, values in sorted(months.items()):
                if key not in values:
                    continue
                year, month = map(int, period.split("-"))
                # Mid-month UTC keeps the row in its billing month in any HA time zone.
                start = datetime(year, month, 15, 12, tzinfo=UTC)
                amount = values[key]
                rows.append({"start": start, "mean": amount, "min": amount, "max": amount})
            if rows:
                async_add_external_statistics(
                    hass,
                    {
                        "statistic_id": statistic_id(entry.entry_id, reference, key),
                        "source": "aareon",
                        "name": f"Aareon {label} monthly consumption ({reference})",
                        "unit_of_measurement": UnitOfEnergy.KILO_WATT_HOUR,
                        "unit_class": "energy",
                        "mean_type": StatisticMeanType.ARITHMETIC,
                        "has_sum": False,
                    },
                    rows,
                )
