"""Local-space clock geometry and transformation builders.

All base shapes are defined in normalized right-handed Cartesian coordinates:
- Origin (0, 0) is the center of the clock face.
- Outer dial radius is 1.0.
- 12 o'clock points straight up along the +Y axis.

Geometric transformations from `transforms.py` map these local shapes into
screen coordinates via:
    M_view = T(cx, cy) @ S(scale, scale) @ Reflect_X
    M_hand = M_view @ R(-angle)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from typing import List, Sequence, Tuple

from transforms import (
    Matrix3x3,
    Point2D,
    apply,
    compose,
    reflection_x,
    rotation,
    scaling,
    translation,
)

TAU = 2.0 * math.pi


@dataclass(frozen=True)
class ClockAngles:
    """Clockwise hand angles in radians measured from 12 o'clock (+Y axis)."""

    hour: float
    minute: float
    second: float


# Base hand polygons in local coordinates pointing toward 12 o'clock (+Y).
HOUR_HAND_LOCAL: Tuple[Point2D, ...] = (
    (0.0, -0.11),
    (-0.036, 0.0),
    (-0.028, 0.42),
    (0.0, 0.54),
    (0.028, 0.42),
    (0.036, 0.0),
)

MINUTE_HAND_LOCAL: Tuple[Point2D, ...] = (
    (0.0, -0.14),
    (-0.026, 0.0),
    (-0.019, 0.64),
    (0.0, 0.78),
    (0.019, 0.64),
    (0.026, 0.0),
)

SECOND_HAND_LOCAL: Tuple[Point2D, ...] = (
    (-0.008, -0.22),
    (0.008, -0.22),
    (0.005, 0.85),
    (0.0, 0.89),
    (-0.005, 0.85),
)

# Subtle hollow inlay inside hour/minute hands for crisp watch-like contrast.
HOUR_INLAY_LOCAL: Tuple[Point2D, ...] = (
    (0.0, 0.14),
    (-0.012, 0.39),
    (0.0, 0.46),
    (0.012, 0.39),
)

MINUTE_INLAY_LOCAL: Tuple[Point2D, ...] = (
    (0.0, 0.18),
    (-0.009, 0.61),
    (0.0, 0.71),
    (0.009, 0.61),
)

# Base tick segments in local coordinates along the +Y axis (12 o'clock).
HOUR_TICK_LOCAL: Tuple[Point2D, Point2D] = ((0.0, 0.80), (0.0, 0.91))
MINUTE_TICK_LOCAL: Tuple[Point2D, Point2D] = ((0.0, 0.86), (0.0, 0.91))

# Base numeral position at 12 o'clock.
NUMERAL_ANCHOR_LOCAL: Point2D = (0.0, 0.70)


def compute_angles(now: datetime, smooth_sweep: bool = True) -> ClockAngles:
    """Compute clockwise hand angles (radians) for the given timestamp."""
    if smooth_sweep:
        sec_val = now.second + now.microsecond / 1_000_000.0
    else:
        sec_val = float(now.second)

    min_val = now.minute + sec_val / 60.0
    hour_val = (now.hour % 12) + min_val / 60.0

    return ClockAngles(
        hour=hour_val * (TAU / 12.0),
        minute=min_val * (TAU / 60.0),
        second=sec_val * (TAU / 60.0),
    )


def build_view_matrix(cx: float, cy: float, radius: float) -> Matrix3x3:
    """Build world-to-screen transform: T(cx, cy) @ S(radius, radius) @ Reflect_X."""
    return compose(
        translation(cx, cy),
        scaling(radius, radius),
        reflection_x(),
    )


def build_hand_matrix(view_matrix: Matrix3x3, clockwise_angle_rad: float) -> Matrix3x3:
    """Build local-to-screen transform for a clock hand: M_view @ R(-angle)."""
    return compose(view_matrix, rotation(-clockwise_angle_rad))


def build_circle_polygon(radius: float, segments: int = 96) -> List[Point2D]:
    """Generate a circle polygon centered at (0, 0) by rotating a seed point."""
    seed: Point2D = (0.0, radius)
    step = TAU / segments
    return [apply(rotation(-i * step), seed) for i in range(segments)]


def build_tick_geometry() -> List[Tuple[bool, Tuple[Point2D, Point2D]]]:
    """Return all 60 clock ticks rotated into local Cartesian space.

    Each item is (is_hour_tick, (start_point, end_point)).
    """
    ticks: List[Tuple[bool, Tuple[Point2D, Point2D]]] = []
    for i in range(60):
        is_hour = i % 5 == 0
        base = HOUR_TICK_LOCAL if is_hour else MINUTE_TICK_LOCAL
        rot = rotation(-i * (TAU / 60.0))
        ticks.append((is_hour, (apply(rot, base[0]), apply(rot, base[1]))))
    return ticks


def build_numeral_positions() -> List[Tuple[int, Point2D]]:
    """Return (label, local_position) for hours 1..12 via rotation matrices."""
    positions: List[Tuple[int, Point2D]] = []
    for hour in range(1, 13):
        rot = rotation(-hour * (TAU / 12.0))
        positions.append((hour, apply(rot, NUMERAL_ANCHOR_LOCAL)))
    return positions


def polygon_with_shadow(
    matrix: Matrix3x3,
    points: Sequence[Point2D],
    shadow_dx: float,
    shadow_dy: float,
) -> Tuple[List[Point2D], List[Point2D]]:
    """Return (shadow_points, main_points) using an explicit screen translation."""
    shadow_matrix = compose(translation(shadow_dx, shadow_dy), matrix)
    return (
        [apply(shadow_matrix, p) for p in points],
        [apply(matrix, p) for p in points],
    )
