"""
Simulated meter values for EV charging sessions.

Models the electrical readings a real EVSE (Electric Vehicle Supply Equipment)
would report: voltage, current, power, energy delivered, and temperature.
Includes realistic charging curves with ramp-up, steady-state, and taper phases.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class MeterValues:
    """Simulated meter readings for a charging connector.

    Models a Level 2 AC charger (240V, up to 32A) with realistic noise
    and charging curve behavior.

    Attributes:
        voltage: Line voltage in volts (V)
        current: Charging current in amps (A)
        power_kw: Active power in kilowatts (kW)
        energy_kwh: Cumulative energy delivered in kilowatt-hours (kWh)
        temperature_c: Connector temperature in degrees Celsius (°C)
        soc_percent: Simulated battery State of Charge (%)
        max_current: Maximum allowed current (A) for this connector
        max_voltage: Nominal line voltage (V)
    """

    voltage: float = 0.0
    current: float = 0.0
    power_kw: float = 0.0
    energy_kwh: float = 0.0
    temperature_c: float = 25.0
    soc_percent: float = 20.0
    max_current: float = 32.0
    max_voltage: float = 240.0
    _step_count: int = field(default=0, repr=False)

    def reset(self) -> None:
        """Reset all meter values to idle state."""
        self.voltage = 0.0
        self.current = 0.0
        self.power_kw = 0.0
        self.energy_kwh = 0.0
        self.temperature_c = 25.0
        self.soc_percent = 20.0
        self._step_count = 0

    def step(self, dt_seconds: float = 1.0) -> dict:
        """Advance the simulation by one time step.

        Simulates a realistic charging curve:
        - Phase 1 (SoC < 30%): Ramp-up — current increases linearly
        - Phase 2 (30% <= SoC < 80%): Steady state — max current
        - Phase 3 (SoC >= 80%): Taper — current decreases as battery fills

        Args:
            dt_seconds: Time step duration in seconds.

        Returns:
            Dictionary of current meter values with timestamps.
        """
        self._step_count += 1

        # Apply voltage with realistic noise (±2V)
        self.voltage = self.max_voltage + random.uniform(-2.0, 2.0)

        # Charging current based on SoC phase
        if self.soc_percent < 30:
            # Ramp-up phase: linearly increase to max
            target_current = self.max_current * (self.soc_percent / 30.0)
            target_current = max(target_current, 6.0)  # Minimum 6A
        elif self.soc_percent < 80:
            # Steady-state phase: full power
            target_current = self.max_current
        else:
            # Taper phase: reduce current as battery fills
            taper_factor = 1.0 - ((self.soc_percent - 80.0) / 20.0)
            target_current = self.max_current * max(taper_factor, 0.05)

        # Add realistic current noise (±0.5A)
        self.current = target_current + random.uniform(-0.5, 0.5)
        self.current = max(0.0, min(self.current, self.max_current * 1.1))

        # Calculate power: P = V * I / 1000 (kW)
        self.power_kw = (self.voltage * self.current) / 1000.0

        # Accumulate energy: E = P * dt (kWh)
        energy_increment = self.power_kw * (dt_seconds / 3600.0)
        self.energy_kwh += energy_increment

        # Update SoC (assuming 60 kWh battery)
        battery_capacity_kwh = 60.0
        self.soc_percent += (energy_increment / battery_capacity_kwh) * 100.0
        self.soc_percent = min(self.soc_percent, 100.0)

        # Temperature: rises with current, ambient cooling
        heat_generation = (self.current / self.max_current) * 0.3
        cooling = (self.temperature_c - 25.0) * 0.02
        self.temperature_c += heat_generation - cooling
        self.temperature_c += random.uniform(-0.1, 0.1)

        return self.to_dict()

    def to_dict(self) -> dict:
        """Serialize meter values in OCPP 1.6 MeterValue format."""
        timestamp = datetime.now(timezone.utc).isoformat()
        return {
            "timestamp": timestamp,
            "sampled_value": [
                {
                    "value": str(round(self.voltage, 1)),
                    "context": "Sample.Periodic",
                    "measurand": "Voltage",
                    "unit": "V",
                },
                {
                    "value": str(round(self.current, 2)),
                    "context": "Sample.Periodic",
                    "measurand": "Current.Import",
                    "unit": "A",
                },
                {
                    "value": str(round(self.power_kw, 3)),
                    "context": "Sample.Periodic",
                    "measurand": "Power.Active.Import",
                    "unit": "kW",
                },
                {
                    "value": str(round(self.energy_kwh, 3)),
                    "context": "Sample.Periodic",
                    "measurand": "Energy.Active.Import.Register",
                    "unit": "kWh",
                },
                {
                    "value": str(round(self.temperature_c, 1)),
                    "context": "Sample.Periodic",
                    "measurand": "Temperature",
                    "unit": "Celsius",
                },
                {
                    "value": str(round(self.soc_percent, 1)),
                    "context": "Sample.Periodic",
                    "measurand": "SoC",
                    "unit": "Percent",
                },
            ],
        }

    def inject_overcurrent(self, multiplier: float = 1.5) -> None:
        """Force current above safe threshold for fault testing.

        Args:
            multiplier: How many times above max_current to inject.
        """
        self.current = self.max_current * multiplier
        self.power_kw = (self.voltage * self.current) / 1000.0

    def inject_over_temperature(self, target_temp: float = 90.0) -> None:
        """Force temperature above safe threshold for fault testing.

        Args:
            target_temp: Temperature to set in °C.
        """
        self.temperature_c = target_temp

    def inject_voltage_anomaly(self, voltage: float = 0.0) -> None:
        """Force unusual voltage for fault testing.

        Args:
            voltage: Voltage to inject in V (0 = loss of power).
        """
        self.voltage = voltage
        self.power_kw = (self.voltage * self.current) / 1000.0
