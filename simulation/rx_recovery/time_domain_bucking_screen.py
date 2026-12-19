"""Reduced-order time-domain bucking screen; not a physical circuit model."""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class BuckingFit:
    amplitude: float
    tau_us: float


def exp_signal(t_us: float, amplitude: float, tau_us: float) -> float:
    if tau_us <= 0:
        raise ValueError("tau_us must be positive")
    return amplitude * math.exp(-t_us / tau_us)


def fit_no_target_reference(samples: list[tuple[float, float]]) -> BuckingFit:
    """Fit log-linear exponential amplitude/tau to positive no-target samples."""
    if len(samples) < 2 or any(t < 0 or v <= 0 for t, v in samples):
        raise ValueError("need at least two positive no-target samples")
    xs = [float(t) for t, _ in samples]
    ys = [math.log(float(v)) for _, v in samples]
    xbar = sum(xs) / len(xs)
    ybar = sum(ys) / len(ys)
    denom = sum((x - xbar) ** 2 for x in xs)
    if denom == 0:
        raise ValueError("sample times must differ")
    slope = sum((x - xbar) * (y - ybar) for x, y in zip(xs, ys)) / denom
    if slope >= 0:
        raise ValueError("reference decay must have a negative slope")
    intercept = ybar - slope * xbar
    return BuckingFit(amplitude=math.exp(intercept), tau_us=-1.0 / slope)


def residual(coil_v: float, reference_v: float) -> float:
    return coil_v - reference_v


def target_delta(
    t_us: float,
    baseline_amplitude: float,
    baseline_tau_us: float,
    target_amplitude: float,
    target_tau_us: float,
    reference: BuckingFit,
) -> float:
    """Target-present residual minus matched no-target residual."""
    no_target = exp_signal(t_us, baseline_amplitude, baseline_tau_us)
    with_target = no_target + exp_signal(t_us, target_amplitude, target_tau_us)
    ref = exp_signal(t_us, reference.amplitude, reference.tau_us)
    return residual(with_target, ref) - residual(no_target, ref)


def retention_ratio(
    t_us: float,
    baseline_amplitude: float,
    baseline_tau_us: float,
    target_amplitude: float,
    target_tau_us: float,
    reference: BuckingFit,
) -> float:
    """Target delta after bucking / target delta without bucking."""
    expected = exp_signal(t_us, target_amplitude, target_tau_us)
    if expected == 0:
        raise ValueError("target response is zero")
    return target_delta(
        t_us, baseline_amplitude, baseline_tau_us,
        target_amplitude, target_tau_us, reference
    ) / expected
