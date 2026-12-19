"""Behavioral time-domain bucking screen with mismatch, drift, noise and headroom.

This is a deterministic reduced-order behavioral model, not SPICE, a vendor
macromodel, a soil/metal model, or hardware evidence.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class BuckingFit:
    amplitude: float
    tau_us: float


@dataclass(frozen=True)
class ScreenConfig:
    coil_amplitude: float = 3.0
    coil_tau_us: float = 22.0
    reference_gain: float = 1.0
    reference_amplitude: float = 3.0
    reference_tau_us: float = 22.0
    target_amplitude: float = 0.08
    target_tau_us: float = 125.0
    output_headroom_v: float = 0.25
    offset_v: float = 0.0
    drift_v_per_us: float = 0.0
    noise_v: tuple[float, ...] = (0.0,)


@dataclass(frozen=True)
class WindowResult:
    time_us: float
    no_target_output_v: float
    target_output_v: float
    target_delta_v: float
    ideal_target_delta_v: float
    retention_ratio: float
    saturated: bool
    headroom_margin_v: float


def exp_signal(t_us: float, amplitude: float, tau_us: float) -> float:
    if t_us < 0 or tau_us <= 0:
        raise ValueError("time must be nonnegative and tau_us positive")
    return amplitude * math.exp(-t_us / tau_us)


def fit_no_target_reference(samples: list[tuple[float, float]]) -> BuckingFit:
    """Fit log-linear exponential amplitude/tau to positive no-target samples."""
    if len(samples) < 2 or any(t < 0 or v <= 0 for t, v in samples):
        raise ValueError("need at least two positive no-target samples")
    xs = [float(t) for t, _ in samples]
    ys = [math.log(float(v)) for _, v in samples]
    xbar, ybar = sum(xs) / len(xs), sum(ys) / len(ys)
    denom = sum((x - xbar) ** 2 for x in xs)
    if denom == 0:
        raise ValueError("sample times must differ")
    slope = sum((x - xbar) * (y - ybar) for x, y in zip(xs, ys)) / denom
    if slope >= 0:
        raise ValueError("reference decay must have a negative slope")
    return BuckingFit(math.exp(ybar - slope * xbar), -1.0 / slope)


def residual(coil_v: float, reference_v: float) -> float:
    return coil_v - reference_v


def _clip(value: float, headroom: float) -> tuple[float, bool]:
    clipped = max(-headroom, min(headroom, value))
    return clipped, not math.isclose(clipped, value, rel_tol=0.0, abs_tol=1e-15)


def screen_windows(
    times_us: tuple[float, ...], config: ScreenConfig
) -> list[WindowResult]:
    """Matched no-target/target comparison; same offset, drift and noise per pair."""
    if not times_us or not config.noise_v or config.output_headroom_v <= 0:
        raise ValueError("times, noise sequence and positive output headroom are required")
    if min(config.coil_tau_us, config.reference_tau_us, config.target_tau_us) <= 0:
        raise ValueError("all decay constants must be positive")
    results = []
    for index, t in enumerate(times_us):
        noise = config.noise_v[index % len(config.noise_v)]
        common = config.offset_v + config.drift_v_per_us * t + noise
        coil = exp_signal(t, config.coil_amplitude, config.coil_tau_us)
        reference = config.reference_gain * exp_signal(
            t, config.reference_amplitude, config.reference_tau_us
        )
        no_target_raw = residual(coil, reference) + common
        target_raw = no_target_raw + exp_signal(
            t, config.target_amplitude, config.target_tau_us
        )
        no_target_out, sat0 = _clip(no_target_raw, config.output_headroom_v)
        target_out, sat1 = _clip(target_raw, config.output_headroom_v)
        delta = target_out - no_target_out
        ideal = exp_signal(t, config.target_amplitude, config.target_tau_us)
        retention = delta / ideal if ideal else 0.0
        results.append(WindowResult(
            time_us=t,
            no_target_output_v=no_target_out,
            target_output_v=target_out,
            target_delta_v=delta,
            ideal_target_delta_v=ideal,
            retention_ratio=retention,
            saturated=sat0 or sat1,
            headroom_margin_v=config.output_headroom_v - abs(no_target_out),
        ))
    return results
