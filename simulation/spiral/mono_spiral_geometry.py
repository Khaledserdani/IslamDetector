"""Geometry and Biot-Savart reference model for the 35x35 cm Mono Spiral PI coil.

The conductor is represented as ONE continuous square spiral, including the
radial inter-turn transitions. This is a magnetostatic filament model only:
it does not model switching transients, target eddy currents, soil, RX loading,
or the external terminal leads.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

MU0 = 4.0 * math.pi * 1e-7
COPPER_RESISTIVITY_20C_OHM_M = 1.724e-8
COPPER_TEMP_COEFFICIENT_PER_C = 0.00393
Point3 = tuple[float, float, float]
Segment3 = tuple[Point3, Point3]


@dataclass(frozen=True)
class MonoSpiral:
    outer_side_m: float = 0.350
    turns: int = 13
    pitch_m: float = 0.0012
    # Current design candidate: bare copper diameter, not insulated OD.
    wire_diameter_m: float = 0.0010
    # Unknown until the actual enamel/insulation specification is selected.
    # Keep independent from copper diameter; None means packing is unverified.
    wire_insulation_diameter_m: float | None = None
    # Total extra copper length allowance for both terminal tails, in metres.
    # Zero keeps the geometric winding-only reference explicit.
    terminal_lead_allowance_m: float = 0.0

    def __post_init__(self) -> None:
        if self.outer_side_m <= 0:
            raise ValueError("outer_side_m must be positive")
        if self.turns < 1:
            raise ValueError("turns must be at least one")
        if self.pitch_m <= 0:
            raise ValueError("pitch_m must be positive")
        if self.wire_diameter_m <= 0:
            raise ValueError("wire_diameter_m must be positive")
        if self.wire_insulation_diameter_m is not None:
            if self.wire_insulation_diameter_m < self.wire_diameter_m:
                raise ValueError("insulated diameter cannot be smaller than bare copper")
            if self.pitch_m < self.wire_insulation_diameter_m:
                raise ValueError("pitch cannot be smaller than insulated wire diameter")
        if self.terminal_lead_allowance_m < 0:
            raise ValueError("terminal lead allowance must be non-negative")
        if self.inner_side_m <= 0:
            raise ValueError("turns and pitch leave no positive inner opening")
        if self.pitch_m < self.wire_diameter_m:
            raise ValueError("pitch cannot be smaller than the bare wire diameter")

    @property
    def inner_side_m(self) -> float:
        return self.outer_side_m - 2.0 * self.pitch_m * (self.turns - 1)

    @property
    def clear_gap_m(self) -> float:
        """Bare-copper surface gap; not the insulated-wire clearance."""
        return self.pitch_m - self.wire_diameter_m

    @property
    def insulated_clear_gap_m(self) -> float | None:
        if self.wire_insulation_diameter_m is None:
            return None
        return self.pitch_m - self.wire_insulation_diameter_m

    @property
    def average_side_m(self) -> float:
        return 0.5 * (self.outer_side_m + self.inner_side_m)

    @property
    def fill_ratio(self) -> float:
        return (self.outer_side_m - self.inner_side_m) / (
            self.outer_side_m + self.inner_side_m
        )

    @property
    def mohan_current_sheet_inductance_h(self) -> float:
        """Mohan et al. square current-sheet estimate; approximate, not measured."""
        rho = self.fill_ratio
        if rho <= 0.0:
            raise ValueError("planar-spiral inductance estimate requires at least two turns")
        return (
            MU0 * self.turns**2 * self.average_side_m * 1.27 / 2.0
            * (math.log(2.07 / rho) + 0.18 * rho + 0.13 * rho**2)
        )

    @property
    def mohan_modified_wheeler_inductance_h(self) -> float:
        """Mohan et al. modified-Wheeler square estimate; approximate, not measured."""
        rho = self.fill_ratio
        if rho <= 0.0:
            raise ValueError("planar-spiral inductance estimate requires at least two turns")
        return (
            2.34 * MU0 * self.turns**2 * self.average_side_m
            / (1.0 + 2.75 * rho)
        )

    @property
    def turn_sides_m(self) -> tuple[float, ...]:
        return tuple(
            self.outer_side_m - 2.0 * self.pitch_m * index
            for index in range(self.turns)
        )

    @property
    def copper_path_length_m(self) -> float:
        # Each inward connector replaces an equal-length omitted part of the
        # preceding turn's fourth side, so the path equals the sum of perimeters.
        return 4.0 * sum(self.turn_sides_m)

    @property
    def total_copper_length_m(self) -> float:
        return self.copper_path_length_m + self.terminal_lead_allowance_m

    @property
    def copper_resistance_20c_ohm(self) -> float:
        area_m2 = math.pi * (self.wire_diameter_m / 2.0) ** 2
        return (
            COPPER_RESISTIVITY_20C_OHM_M * self.total_copper_length_m / area_m2
        )

    def copper_resistance_at_c_ohm(self, temperature_c: float) -> float:
        return self.copper_resistance_20c_ohm * (
            1.0 + COPPER_TEMP_COEFFICIENT_PER_C * (temperature_c - 20.0)
        )

    def continuous_spiral_segments(self) -> tuple[Segment3, ...]:
        """Return a continuous inward spiral, starting at the outer bottom-left."""
        halves = tuple(side / 2.0 for side in self.turn_sides_m)
        segments: list[Segment3] = []
        for index, half in enumerate(halves):
            bottom_left = (-half, -half, 0.0)
            bottom_right = (half, -half, 0.0)
            top_right = (half, half, 0.0)
            top_left = (-half, half, 0.0)
            next_y = -halves[index + 1] if index + 1 < len(halves) else -half
            left_end = (-half, next_y, 0.0)
            segments.extend((
                (bottom_left, bottom_right),
                (bottom_right, top_right),
                (top_right, top_left),
                (top_left, left_end),
            ))
            if index + 1 < len(halves):
                next_bottom_left = (-halves[index + 1], -halves[index + 1], 0.0)
                segments.append((left_end, next_bottom_left))
        return tuple(segments)

    def square_turn_segments(self) -> tuple[Segment3, ...]:
        """Return the former disconnected-loop idealization for comparison."""
        segments: list[Segment3] = []
        for side in self.turn_sides_m:
            half = side / 2.0
            corners = (
                (-half, -half, 0.0),
                (half, -half, 0.0),
                (half, half, 0.0),
                (-half, half, 0.0),
                (-half, -half, 0.0),
            )
            segments.extend(zip(corners[:-1], corners[1:]))
        return tuple(segments)

    def magnetic_field_tesla(
        self,
        point_m: Point3,
        current_a: float = 1.0,
        segments_per_side: int = 100,
    ) -> tuple[float, float, float]:
        """Return B=(Bx,By,Bz) by midpoint Biot-Savart integration."""
        if segments_per_side < 1:
            raise ValueError("segments_per_side must be positive")
        px, py, pz = point_m
        bx = by = bz = 0.0
        scale = MU0 * current_a / (4.0 * math.pi)

        for start, end in self.continuous_spiral_segments():
            dx = (end[0] - start[0]) / segments_per_side
            dy = (end[1] - start[1]) / segments_per_side
            dz = (end[2] - start[2]) / segments_per_side
            dl = (dx, dy, dz)
            for index in range(segments_per_side):
                sx = start[0] + (index + 0.5) * dx
                sy = start[1] + (index + 0.5) * dy
                sz = start[2] + (index + 0.5) * dz
                rx, ry, rz = px - sx, py - sy, pz - sz
                r2 = rx * rx + ry * ry + rz * rz
                if r2 == 0.0:
                    raise ValueError("field point lies on the ideal wire centreline")
                inv_r3 = 1.0 / (r2 * math.sqrt(r2))
                bx += scale * (dl[1] * rz - dl[2] * ry) * inv_r3
                by += scale * (dl[2] * rx - dl[0] * rz) * inv_r3
                bz += scale * (dl[0] * ry - dl[1] * rx) * inv_r3

        return bx, by, bz


def square_loop_center_field_tesla(side_m: float, current_a: float = 1.0) -> float:
    """Analytic Bz at the centre of one thin square loop."""
    if side_m <= 0:
        raise ValueError("side_m must be positive")
    return 2.0 * math.sqrt(2.0) * MU0 * current_a / (math.pi * side_m)
