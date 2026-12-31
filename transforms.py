"""2D homogeneous geometric transformation matrices (3x3) in pure Python.

All points are treated as column vectors [x, y, 1]^T in homogeneous coordinates.
Matrix composition follows standard mathematical order: compose(A, B, C) returns
A @ B @ C, so applying it to point p computes A @ (B @ (C @ p)).
"""

from __future__ import annotations

import math
from typing import Iterable, List, Sequence, Tuple

Matrix3x3 = List[List[float]]
Point2D = Tuple[float, float]


def identity() -> Matrix3x3:
    """Return the 3x3 identity matrix."""
    return [
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0],
    ]


def translation(tx: float, ty: float) -> Matrix3x3:
    """Return a 3x3 translation matrix shifting by (tx, ty)."""
    return [
        [1.0, 0.0, float(tx)],
        [0.0, 1.0, float(ty)],
        [0.0, 0.0, 1.0],
    ]


def scaling(sx: float, sy: float | None = None) -> Matrix3x3:
    """Return a 3x3 scaling matrix by (sx, sy). Uses uniform scale if sy is None."""
    if sy is None:
        sy = sx
    return [
        [float(sx), 0.0, 0.0],
        [0.0, float(sy), 0.0],
        [0.0, 0.0, 1.0],
    ]


def rotation(angle_rad: float) -> Matrix3x3:
    """Return a 3x3 counter-clockwise rotation matrix in Cartesian coordinates."""
    c = math.cos(angle_rad)
    s = math.sin(angle_rad)
    return [
        [c, -s, 0.0],
        [s, c, 0.0],
        [0.0, 0.0, 1.0],
    ]


def reflection_x() -> Matrix3x3:
    """Return a 3x3 reflection matrix across the X-axis (flips Y -> -Y).

    Used to map standard right-handed Cartesian coordinates (+Y up)
    to screen/canvas coordinates (+Y down).
    """
    return [
        [1.0, 0.0, 0.0],
        [0.0, -1.0, 0.0],
        [0.0, 0.0, 1.0],
    ]


def mat_mul(a: Matrix3x3, b: Matrix3x3) -> Matrix3x3:
    """Multiply two 3x3 matrices (A @ B)."""
    result = [[0.0, 0.0, 0.0] for _ in range(3)]
    for i in range(3):
        for j in range(3):
            result[i][j] = (
                a[i][0] * b[0][j]
                + a[i][1] * b[1][j]
                + a[i][2] * b[2][j]
            )
    return result


def compose(*matrices: Matrix3x3) -> Matrix3x3:
    """Compose matrices left-to-right: compose(A, B, C) == A @ B @ C.

    When applied to a column vector p, C acts first, then B, then A.
    """
    result = identity()
    for matrix in matrices:
        result = mat_mul(result, matrix)
    return result


def apply(matrix: Matrix3x3, point: Point2D) -> Point2D:
    """Apply a 3x3 homogeneous transformation matrix to a 2D point."""
    x, y = point
    tx = matrix[0][0] * x + matrix[0][1] * y + matrix[0][2]
    ty = matrix[1][0] * x + matrix[1][1] * y + matrix[1][2]
    w = matrix[2][0] * x + matrix[2][1] * y + matrix[2][2]
    if w != 0.0 and w != 1.0:
        return (tx / w, ty / w)
    return (tx, ty)


def apply_many(matrix: Matrix3x3, points: Iterable[Point2D]) -> List[Point2D]:
    """Apply a 3x3 homogeneous transformation matrix to an iterable of 2D points."""
    return [apply(matrix, p) for p in points]


def flatten_points(points: Sequence[Point2D]) -> List[float]:
    """Flatten [(x1, y1), (x2, y2), ...] into [x1, y1, x2, y2, ...] for Canvas."""
    coords: List[float] = []
    for x, y in points:
        coords.append(x)
        coords.append(y)
    return coords


def format_matrix(matrix: Matrix3x3, decimals: int = 2) -> str:
    """Format a 3x3 matrix into an aligned multi-line string."""
    width = decimals + 5
    lines = []
    for row in matrix:
        formatted = " ".join(f"{val:>{width}.{decimals}f}" for val in row)
        lines.append(f"[ {formatted} ]")
    return "\n".join(lines)
