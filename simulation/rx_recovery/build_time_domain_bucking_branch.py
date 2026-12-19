"""Attach an isolated behavioral time-domain bucking branch to an integrated RX deck.

Structural deck transformer only; not ngspice execution or physical evidence.
Reference amplitude and tau are explicit sweep inputs.
"""
from __future__ import annotations

import math
import re

SWITCH_LINE = "S_RX_ISOLATE RX_PROTECTED AFE_IN RX_SWITCH_CTRL 0 SW_RX"
BUCKING_MARKER = "* ---- ISLAM2 time-domain bucking reference (behavioral only) ----"


def attach_bucking_branch(deck: str, reference_amplitude_v: float,
                          reference_tau_us: float, tx_turnoff_us: float) -> str:
    """Subtract a synthetic post-TX exponential reference before RX isolation."""
    values = (reference_amplitude_v, reference_tau_us, tx_turnoff_us)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("bucking parameters must be finite")
    if reference_amplitude_v < 0 or reference_tau_us <= 0 or tx_turnoff_us <= 0:
        raise ValueError("amplitude must be nonnegative; tau and TX turnoff must be positive")
    if BUCKING_MARKER in deck:
        raise ValueError("bucking branch is already attached")
    if deck.count(SWITCH_LINE) != 1:
        raise ValueError("expected exactly one integrated RX isolation-switch line")
    switch_cap_line = "C_RX_SWITCH_OFF RX_PROTECTED AFE_IN {C_RX_SWITCH_OFF}"
    if deck.count(switch_cap_line) != 1:
        raise ValueError("expected exactly one RX isolation off-capacitance line")
    if len(re.findall(r"(?im)^\s*\.end\s*$", deck)) != 1:
        raise ValueError("expected exactly one final .end directive")

    branch = [
        BUCKING_MARKER,
        "* Reference is a declared exponential placeholder, not a fitted/physical model.",
        f".param T_BUCK_TX_OFF={tx_turnoff_us:.12g}u",
        f".param V_BUCK_REF0={reference_amplitude_v:.12g}",
        f".param TAU_BUCK={reference_tau_us:.12g}u",
        "B_BUCK_REFERENCE BUCK_REF RX_BIAS V={if(time>T_BUCK_TX_OFF, V_BUCK_REF0*exp(-(time-T_BUCK_TX_OFF)/TAU_BUCK), 0)}",
        "* Differential subtraction: (protected coil signal - synthetic reference).",
        "E_BUCK_SUBTRACT BUCKED_RX RX_BIAS RX_PROTECTED BUCK_REF 1",
        "* ---- end behavioral bucking branch ----",
    ]
    result = deck.replace(
        SWITCH_LINE, "S_RX_ISOLATE BUCKED_RX AFE_IN RX_SWITCH_CTRL 0 SW_RX", 1
    )
    result = result.replace(
        switch_cap_line, "C_RX_SWITCH_OFF BUCKED_RX AFE_IN {C_RX_SWITCH_OFF}", 1
    )
    end_match = re.search(r"(?im)^\s*\.end\s*$", result)
    if not end_match:
        raise ValueError("final .end directive disappeared during transformation")
    return result[:end_match.start()] + "\n".join(branch) + "\n" + result[end_match.start():]
