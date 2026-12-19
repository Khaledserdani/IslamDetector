"""Attach a finite-output behavioral time-domain bucking branch to an RX deck.

Structural deck transformer only; no ngspice or physical evidence is implied.
All analog-output parameters are explicit screening placeholders, not component
selections or vendor macromodel parameters.
"""
from __future__ import annotations

import math
import re

SWITCH_LINE = "S_RX_ISOLATE RX_PROTECTED AFE_IN RX_SWITCH_CTRL 0 SW_RX"
BUCKING_MARKER = "* ---- ISLAM2 time-domain bucking reference (behavioral only) ----"

# Reproducible initial stress point only. These are not selected components,
# an approved amplifier specification, or acceptance limits.
DEFAULT_OUTPUT_RESISTANCE_OHM = 1_000.0
DEFAULT_OUTPUT_CAPACITANCE_PF = 1_000.0
DEFAULT_OUTPUT_SWING_LIMIT_V = 0.35
DEFAULT_OUTPUT_GAIN = 1.0
DEFAULT_OUTPUT_OFFSET_V = 0.0


def attach_bucking_branch(
    deck: str,
    reference_amplitude_v: float,
    reference_tau_us: float,
    tx_turnoff_us: float,
    *,
    reference_polarity: float = 1.0,
    output_resistance_ohm: float = DEFAULT_OUTPUT_RESISTANCE_OHM,
    output_capacitance_pf: float = DEFAULT_OUTPUT_CAPACITANCE_PF,
    output_swing_limit_v: float = DEFAULT_OUTPUT_SWING_LIMIT_V,
    output_gain: float = DEFAULT_OUTPUT_GAIN,
    output_offset_v: float = DEFAULT_OUTPUT_OFFSET_V,
) -> str:
    """Subtract a synthetic decay through a finite-RC, swing-limited output stage."""
    values = (
        reference_amplitude_v, reference_tau_us, tx_turnoff_us, reference_polarity,
        output_resistance_ohm, output_capacitance_pf,
        output_swing_limit_v, output_gain, output_offset_v,
    )
    if not all(math.isfinite(value) for value in values):
        raise ValueError("bucking parameters must be finite")
    if reference_amplitude_v < 0 or reference_tau_us <= 0 or tx_turnoff_us <= 0:
        raise ValueError("reference amplitude must be nonnegative; tau and TX turnoff must be positive")
    if output_resistance_ohm <= 0 or output_capacitance_pf <= 0 or output_swing_limit_v <= 0:
        raise ValueError("output resistance, capacitance and swing limit must be positive")
    if reference_polarity not in (-1.0, 1.0):
        raise ValueError("reference polarity must be -1 or +1")
    if output_gain < 0:
        raise ValueError("output gain must be nonnegative")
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
        "* Synthetic post-TX exponential reference; not fitted to a measured coil tail.",
        f".param T_BUCK_TX_OFF={tx_turnoff_us:.12g}u",
        f".param V_BUCK_REF0={reference_polarity * reference_amplitude_v:.12g}",
        f".param TAU_BUCK={reference_tau_us:.12g}u",
        "B_BUCK_REFERENCE BUCK_REF RX_BIAS V={if(time>T_BUCK_TX_OFF, V_BUCK_REF0*exp(-(time-T_BUCK_TX_OFF)/TAU_BUCK), 0)}",
        "* Finite-output subtractor surrogate: gain/offset, series R, load C and swing clamps.",
        f".param G_BUCK_OUTPUT={output_gain:.12g}",
        f".param V_BUCK_OFFSET={output_offset_v:.12g}",
        f".param R_BUCK_OUT={output_resistance_ohm:.12g}",
        f".param C_BUCK_LOAD={output_capacitance_pf:.12g}p",
        f".param V_BUCK_SWING_LIMIT={output_swing_limit_v:.12g}",
        "B_BUCK_OUTPUT_RAW BUCK_RAW RX_BIAS V={G_BUCK_OUTPUT*(V(RX_PROTECTED,RX_BIAS)-V(BUCK_REF,RX_BIAS))+V_BUCK_OFFSET}",
        "R_BUCK_OUT BUCK_RAW BUCKED_RX {R_BUCK_OUT}",
        "C_BUCK_LOAD BUCKED_RX RX_BIAS {C_BUCK_LOAD}",
        "* Soft diode clamps bound output swing about the RX mid-bias.",
        "V_BUCK_CLAMP_HI RX_BUCK_CLAMP_HI RX_BIAS {V_BUCK_SWING_LIMIT}",
        "V_BUCK_CLAMP_LO RX_BUCK_CLAMP_LO RX_BIAS {-V_BUCK_SWING_LIMIT}",
        "V_BUCK_CLAMP_HI_SENSE BUCKED_RX BUCKED_HI_SENSE 0",
        "D_BUCK_CLAMP_HI BUCKED_HI_SENSE RX_BUCK_CLAMP_HI D_BUCK_CLAMP",
        "V_BUCK_CLAMP_LO_SENSE RX_BUCK_CLAMP_LO BUCKED_LO 0",
        "D_BUCK_CLAMP_LO BUCKED_LO BUCKED_RX D_BUCK_CLAMP",
        ".model D_BUCK_CLAMP D(Is=1p N=0.01 Rs=1 Cjo=2p Tt=0)",
        ".meas tran BUCK_OUTPUT_MAX_FROM_BIAS MAX V(BUCKED_RX,RX_BIAS)",
        ".meas tran BUCK_OUTPUT_MIN_FROM_BIAS MIN V(BUCKED_RX,RX_BIAS)",
        ".meas tran BUCK_CLAMP_HI_CURRENT_PEAK MAX par('abs(I(V_BUCK_CLAMP_HI_SENSE))')",
        ".meas tran BUCK_CLAMP_LO_CURRENT_PEAK MAX par('abs(I(V_BUCK_CLAMP_LO_SENSE))')",
        "* ---- end finite-output behavioral bucking branch ----",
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
