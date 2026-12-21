"""Monthly energy consumption per Aareon contract."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfEnergy
from homeassistant.core import callback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .statistics import statistic_id


async def async_setup_entry(hass, entry, async_add_entities):
    """Discover contracts at startup and after each successful refresh."""
    coordinator = entry.runtime_data
    known_contracts = set()

    @callback
    def add_contracts():
        new_contracts = sorted(coordinator.data.keys() - known_contracts)
        for reference in new_contracts:
            async_add_entities([
                AareonEnergySensor(coordinator, entry, reference, key)
                for key in ("heating", "hot_water")
            ])
        known_contracts.update(new_contracts)

    add_contracts()
    entry.async_on_unload(coordinator.async_add_listener(add_contracts))


class AareonEnergySensor(CoordinatorEntity, SensorEntity):
    """Energy for the latest month shown by the portal."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR

    def __init__(self, coordinator, entry, reference, key):
        super().__init__(coordinator)
        self._reference = reference
        self._key = key
        self._attr_unique_id = f"{entry.entry_id}_{reference}_{key}"
        self._statistic_id = statistic_id(entry.entry_id, reference, key)
        label = "Heating" if key == "heating" else "Hot water"
        self._attr_name = f"Aareon {label} monthly consumption ({reference})"

    @property
    def available(self):
        return super().available and self._reference in self.coordinator.data

    @property
    def native_value(self):
        return self.coordinator.data.get(self._reference, {}).get(self._key)

    @property
    def extra_state_attributes(self):
        return {
            "billing_month": self.coordinator.data.get(self._reference, {}).get("month"),
            "monthly_statistic_id": self._statistic_id,
        }
