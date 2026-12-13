"""Reduced-order coupled-circuit transient model for a shared Mono Spiral PI coil.

This is a parameterized engineering model, NOT an FEM or validated hardware model.
The target is one equivalent shorted RL loop coupled to the search winding.
The clamp is represented by a resistive discharge path, not a TVS/MOSFET model.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable


@dataclass(frozen=True)
class Coil:
    # Nominal placeholders only: replace with geometry-specific or measured R/L.
    resistance_ohm: float = 0.37898
    inductance_h: float = 163.53e-6


@dataclass(frozen=True)
class Target:
    resistance_ohm: float
    inductance_h: float
    mutual_inductance_h: float

    def validate(self, coil: Coil) -> None:
        if self.resistance_ohm <= 0 or self.inductance_h <= 0:
            raise ValueError("Target R and L must be positive")
        if self.mutual_inductance_h < 0:
            raise ValueError("Mutual inductance must be non-negative")
        if self.mutual_inductance_h ** 2 >= coil.inductance_h * self.inductance_h:
            raise ValueError("Unphysical coupling: require M^2 < Lcoil*Ltarget")


@dataclass(frozen=True)
class Pulse:
    # Deliberately required: there is no assumed supply voltage, pulse width,
    # or clamp resistance in the active device specification.
    voltage_v: float | None = None
    on_time_s: float | None = None
    # Select exactly one simplified clamp representation:
    # resistor clamp OR constant-voltage TVS-like clamp.
    clamp_resistance_ohm: float | None = None
    clamp_voltage_v: float | None = None
    driver_series_resistance_ohm: float = 0.0
    sample_start_s: float = 20e-6
    sample_stop_s: float = 500e-6
    # RX blanking/settling gate only; not an analog AFE recovery simulation.
    afe_recovery_s: float = 0.0
    time_step_s: float = 0.25e-6

    def validate(self) -> None:
        if self.voltage_v is None or self.voltage_v < 0:
            raise ValueError("voltage_v must be explicitly supplied and non-negative")
        if self.on_time_s is None or self.on_time_s <= 0:
            raise ValueError("on_time_s must be explicitly supplied and positive")
        resistor_selected = self.clamp_resistance_ohm is not None
        voltage_selected = self.clamp_voltage_v is not None
        if resistor_selected == voltage_selected:
            raise ValueError("select exactly one of clamp_resistance_ohm or clamp_voltage_v")
        if resistor_selected and self.clamp_resistance_ohm <= 0:
            raise ValueError("clamp_resistance_ohm must be positive")
        if voltage_selected and self.clamp_voltage_v <= 0:
            raise ValueError("clamp_voltage_v must be positive")
        if self.driver_series_resistance_ohm < 0:
            raise ValueError("driver_series_resistance_ohm must be non-negative")
        if self.time_step_s <= 0:
            raise ValueError("time_step_s must be positive")
        if self.sample_start_s < 0 or self.sample_stop_s <= self.sample_start_s:
            raise ValueError("invalid sample window")
        if self.afe_recovery_s < 0:
            raise ValueError("afe_recovery_s must be non-negative")


def _derivative(i_coil: float, i_target: float, coil: Coil,
                target: Target, source_v: float, series_r: float,
                clamp_drop_v: float = 0.0) -> tuple[float, float]:
    # [L1 M; M L2] [di1/dt; di2/dt] = [V - R1*i1; -R2*i2]
    a = source_v - series_r * i_coil - clamp_drop_v
    b = -target.resistance_ohm * i_target
    determinant = coil.inductance_h * target.inductance_h - target.mutual_inductance_h ** 2
    di1 = (target.inductance_h * a - target.mutual_inductance_h * b) / determinant
    di2 = (coil.inductance_h * b - target.mutual_inductance_h * a) / determinant
    return di1, di2


def _rk4_step(i1: float, i2: float, dt: float, coil: Coil, target: Target,
              source_v: float, series_r: float,
              clamp_drop_v: float = 0.0) -> tuple[float, float]:
    f = lambda x, y: _derivative(
        x, y, coil, target, source_v, series_r, clamp_drop_v
    )
    k1 = f(i1, i2)
    k2 = f(i1 + 0.5 * dt * k1[0], i2 + 0.5 * dt * k1[1])
    k3 = f(i1 + 0.5 * dt * k2[0], i2 + 0.5 * dt * k2[1])
    k4 = f(i1 + dt * k3[0], i2 + dt * k3[1])
    return (
        i1 + dt * (k1[0] + 2*k2[0] + 2*k3[0] + k4[0]) / 6.0,
        i2 + dt * (k1[1] + 2*k2[1] + 2*k3[1] + k4[1]) / 6.0,
    )


def _annotate_energy(rows: list[dict[str, float]], coil: Coil,
                     target: Target, pulse: Pulse) -> None:
    """Add trapezoidal source/loss energy accounting to the simulated trace."""
    cumulative = {
        "source_energy_j": 0.0,
        "coil_copper_energy_j": 0.0,
        "driver_series_energy_j": 0.0,
        "clamp_resistor_energy_j": 0.0,
        "tvs_absorbed_energy_j": 0.0,
        "target_dissipation_j": 0.0,
    }
    previous_power: dict[str, float] | None = None
    previous_time: float | None = None

    for row in rows:
        phase = row["phase"]
        i1 = row["coil_current_a"]
        i2 = row["target_current_a"]
        powers = {
            "source_energy_j": pulse.voltage_v * i1 if phase == 0.0 else 0.0,
            "coil_copper_energy_j": coil.resistance_ohm * i1 * i1 if phase in (0.0, 1.0) else 0.0,
            "driver_series_energy_j": pulse.driver_series_resistance_ohm * i1 * i1 if phase == 0.0 else 0.0,
            "clamp_resistor_energy_j": (
                pulse.clamp_resistance_ohm * i1 * i1
                if phase == 1.0 and pulse.clamp_resistance_ohm is not None else 0.0
            ),
            "tvs_absorbed_energy_j": (
                pulse.clamp_voltage_v * max(i1, 0.0)
                if phase == 1.0 and pulse.clamp_voltage_v is not None else 0.0
            ),
            "target_dissipation_j": target.resistance_ohm * i2 * i2,
        }
        row.update({name.replace("_energy_j", "_power_w"): value
                    for name, value in powers.items()})
        if previous_power is not None and previous_time is not None:
            dt = row["time_s"] - previous_time
            for name, power in powers.items():
                cumulative[name] += 0.5 * (previous_power[name] + power) * dt
        row.update(cumulative)
        previous_power = powers
        previous_time = row["time_s"]


def simulate(coil: Coil, target: Target, pulse: Pulse) -> list[dict[str, float]]:
    """Simulate drive, resistive clamp discharge, AFE blanking, and target RX decay.

    The drive source has a series resistance. During clamp, the source is
    disconnected and a resistor is placed in the primary discharge loop.
    RX starts after primary isolation and the optional AFE blanking interval.
    Energy outputs are reduced-order trapezoidal estimates, not a validated
    switching-loss or thermal model. The optional constant-voltage clamp is
    only a first-order TVS-like energy surrogate: it does not model a TVS
    datasheet curve, dynamic resistance, junction temperature, layout
    inductance, MOSFET capacitance, or SOA. MOSFET voltage stress is not
    predicted by this model. Soil, distributed target currents, and analog
    AFE saturation are absent.
    """
    target.validate(coil)
    pulse.validate()
    dt = pulse.time_step_s
    clamp_r = pulse.clamp_resistance_ohm or 0.0
    effective_decay_r = coil.resistance_ohm + clamp_r
    t_decay = max(
        10.0 * coil.inductance_h / effective_decay_r,
        20e-6,
    )
    i1 = 0.0
    i2 = 0.0
    rows: list[dict[str, float]] = [{
        "time_s": 0.0,
        "phase": 0.0,
        "coil_current_a": i1,
        "target_current_a": i2,
    }]

    # Integrate drive and clamp as separate intervals so both phase boundaries
    # are exact even when on_time or t_decay is not an integer multiple of dt.
    drive_steps = math.ceil(pulse.on_time_s / dt)
    elapsed = 0.0
    for _ in range(drive_steps):
        step_dt = min(dt, pulse.on_time_s - elapsed)
        i1, i2 = _rk4_step(
            i1, i2, step_dt, coil, target, pulse.voltage_v,
            coil.resistance_ohm + pulse.driver_series_resistance_ohm,
        )
        elapsed += step_dt
        rows.append({
            "time_s": elapsed,
            "phase": 0.0,
            "coil_current_a": i1,
            "target_current_a": i2,
        })

    clamp_steps = math.ceil(t_decay / dt)
    clamp_elapsed = 0.0
    for _ in range(clamp_steps):
        step_dt = min(dt, t_decay - clamp_elapsed)
        clamp_drop = pulse.clamp_voltage_v or 0.0
        i1, i2 = _rk4_step(
            i1, i2, step_dt, coil, target, 0.0,
            coil.resistance_ohm + clamp_r, clamp_drop,
        )
        # A unidirectional clamp cannot sustain negative primary current.
        if i1 < 0.0:
            i1 = 0.0
        clamp_elapsed += step_dt
        rows.append({
            "time_s": pulse.on_time_s + clamp_elapsed,
            "phase": 1.0,
            "coil_current_a": i1,
            "target_current_a": i2,
            "clamp_voltage_v": pulse.clamp_voltage_v or 0.0,
            # This is not a MOSFET rating check. It is only the ideal
            # low-side topology estimate Vbus + clamp voltage.
            "ideal_low_side_vds_estimate_v": (
                pulse.voltage_v + (pulse.clamp_voltage_v or 0.0)
            ),
        })

    # Primary is isolated. The receiver remains blanked while target current
    # decays during the configured AFE settling interval.
    t0 = rows[-1]["time_s"]
    i2_0 = rows[-1]["target_current_a"]
    tau = target.inductance_h / target.resistance_ohm
    recovery_steps = math.ceil(pulse.afe_recovery_s / dt)
    for n in range(1, recovery_steps + 1):
        tr = n * dt
        i2_recovery = i2_0 * math.exp(-tr / tau)
        rows.append({
            "time_s": t0 + tr,
            "recovery_elapsed_s": tr,
            "phase": 1.5,
            "coil_current_a": 0.0,
            "target_current_a": i2_recovery,
            "rx_sample_active": False,
        })
    if recovery_steps:
        t0 = rows[-1]["time_s"]
        i2_0 = rows[-1]["target_current_a"]

    # Open-circuit mutual emf from the equivalent target RL decay.
    rx_steps = math.ceil(pulse.sample_stop_s / dt)
    for n in range(1, rx_steps + 1):
        tr = n * dt
        i2_rx = i2_0 * math.exp(-tr / tau)
        di2_dt = -i2_rx / tau
        rows.append({
            "time_s": t0 + tr,
            "rx_elapsed_s": tr,
            "rx_sample_active": pulse.sample_start_s <= tr <= pulse.sample_stop_s,
            "phase": 2.0,
            "coil_current_a": 0.0,
            "target_current_a": i2_rx,
            "rx_voltage_v": target.mutual_inductance_h * di2_dt,
        })

    _annotate_energy(rows, coil, target, pulse)
    return rows


def window_peak_abs(rows: Iterable[dict[str, float]], start_s: float,
                    stop_s: float) -> float:
    values = [
        abs(row.get("rx_voltage_v", 0.0))
        for row in rows
        if row["phase"] == 2.0
        and row.get("rx_sample_active", True)
        and start_s <= row["time_s"] <= stop_s
    ]
    return max(values, default=0.0)
