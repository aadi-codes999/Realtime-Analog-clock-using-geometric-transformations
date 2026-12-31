"""Unit tests for 2D geometric transformations and clock geometry."""

from __future__ import annotations

import math
import unittest
from datetime import datetime

from clock_geometry import (
    build_circle_polygon,
    build_hand_matrix,
    build_numeral_positions,
    build_tick_geometry,
    build_view_matrix,
    compute_angles,
)
from transforms import (
    apply,
    compose,
    identity,
    reflection_x,
    rotation,
    scaling,
    translation,
)


class TestTransforms(unittest.TestCase):
    def assertPointAlmostEqual(self, actual, expected, places=6):
        self.assertAlmostEqual(actual[0], expected[0], places=places)
        self.assertAlmostEqual(actual[1], expected[1], places=places)

    def test_identity(self):
        self.assertPointAlmostEqual(apply(identity(), (3.5, -2.0)), (3.5, -2.0))

    def test_translation(self):
        m = translation(10.0, -5.0)
        self.assertPointAlmostEqual(apply(m, (2.0, 3.0)), (12.0, -2.0))

    def test_scaling(self):
        m = scaling(2.0, 3.0)
        self.assertPointAlmostEqual(apply(m, (4.0, -1.0)), (8.0, -3.0))

    def test_rotation_ccw(self):
        m = rotation(math.pi / 2.0)
        self.assertPointAlmostEqual(apply(m, (1.0, 0.0)), (0.0, 1.0))
        self.assertPointAlmostEqual(apply(m, (0.0, 1.0)), (-1.0, 0.0))

    def test_reflection_x(self):
        m = reflection_x()
        self.assertPointAlmostEqual(apply(m, (3.0, 4.0)), (3.0, -4.0))

    def test_compose_order_right_to_left(self):
        # Scale by 2, then rotate CCW 90 deg, then translate (+10, 0).
        m = compose(translation(10.0, 0.0), rotation(math.pi / 2.0), scaling(2.0))
        # (1, 0) -> scale (2, 0) -> rot (0, 2) -> trans (10, 2)
        self.assertPointAlmostEqual(apply(m, (1.0, 0.0)), (10.0, 2.0))


class TestClockGeometry(unittest.TestCase):
    def assertPointAlmostEqual(self, actual, expected, places=5):
        self.assertAlmostEqual(actual[0], expected[0], places=places)
        self.assertAlmostEqual(actual[1], expected[1], places=places)

    def test_cardinal_positions_on_screen(self):
        cx, cy, radius = 300.0, 250.0, 200.0
        vm = build_view_matrix(cx, cy, radius)
        tip_local = (0.0, 1.0)

        # 12 o'clock (0 deg) -> top (cx, cy - radius)
        self.assertPointAlmostEqual(
            apply(build_hand_matrix(vm, 0.0), tip_local),
            (cx, cy - radius),
        )
        # 3 o'clock (90 deg) -> right (cx + radius, cy)
        self.assertPointAlmostEqual(
            apply(build_hand_matrix(vm, math.pi / 2.0), tip_local),
            (cx + radius, cy),
        )
        # 6 o'clock (180 deg) -> bottom (cx, cy + radius)
        self.assertPointAlmostEqual(
            apply(build_hand_matrix(vm, math.pi), tip_local),
            (cx, cy + radius),
        )
        # 9 o'clock (270 deg) -> left (cx - radius, cy)
        self.assertPointAlmostEqual(
            apply(build_hand_matrix(vm, 3.0 * math.pi / 2.0), tip_local),
            (cx - radius, cy),
        )

    def test_compute_angles_at_3_oclock(self):
        t = datetime(2026, 12, 30, 15, 0, 0)
        angles = compute_angles(t, smooth_sweep=False)
        self.assertAlmostEqual(angles.hour, math.pi / 2.0, places=6)
        self.assertAlmostEqual(angles.minute, 0.0, places=6)
        self.assertAlmostEqual(angles.second, 0.0, places=6)

    def test_compute_angles_smooth_sweep(self):
        t = datetime(2026, 12, 30, 12, 0, 30, 500_000)
        angles = compute_angles(t, smooth_sweep=True)
        expected_sec = 30.5 * (2.0 * math.pi / 60.0)
        self.assertAlmostEqual(angles.second, expected_sec, places=6)
        self.assertAlmostEqual(angles.minute, expected_sec / 60.0, places=6)

    def test_ticks_and_numerals(self):
        ticks = build_tick_geometry()
        self.assertEqual(len(ticks), 60)
        self.assertEqual(sum(1 for is_hour, _ in ticks if is_hour), 12)

        numerals = build_numeral_positions()
        self.assertEqual(len(numerals), 12)
        # Numeral 12 points straight up along +Y
        self.assertPointAlmostEqual(numerals[11][1], (0.0, 0.70))
        # Numeral 3 points right along +X
        self.assertPointAlmostEqual(numerals[2][1], (0.70, 0.0))

    def test_circle_polygon_radius(self):
        pts = build_circle_polygon(0.5, segments=32)
        self.assertEqual(len(pts), 32)
        for x, y in pts:
            self.assertAlmostEqual(math.hypot(x, y), 0.5, places=6)


if __name__ == "__main__":
    unittest.main()
