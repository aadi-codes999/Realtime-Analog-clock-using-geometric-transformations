# Realtime Analog Clock Using Geometric Transformations

A pure-Python realtime analog clock built with `tkinter` and explicit **3×3 homogeneous 2D geometric transformation matrices** (no external dependencies required).

## Features

- **Explicit Transformation Pipeline** — Every clock component (bezel, dial rings, 60 ticks, 12 numerals, hour/minute/second hands, counterweight ring, and drop shadows) is generated from normalized local coordinates and transformed via 3×3 matrix multiplication.
- **Live Matrix Inspector** — Toggle a side panel showing real-time `M_view`, `R(-θ_hour)`, `R(-θ_minute)`, `R(-θ_second)`, angles, and second-hand tip coordinate mapping.
- **Smooth Sweep & Quartz Tick Modes** — Switch between continuous 60 FPS sweeping motion and crisp 1-second ticks.
- **Midnight & Ivory Themes** — Toggle between dark and light palettes.
- **Responsive Resizing** — Dynamically updates scaling and translation matrices when the window is resized.
- **Zero External Dependencies** — Runs with Python's standard library (`tkinter`, `math`, `datetime`).

## Mathematical Foundation

All shapes are defined in normalized right-handed Cartesian space (origin at center, radius `1.0`, 12 o'clock along `+Y`). Points use homogeneous column vectors `[x, y, 1]^T`, transformed to screen coordinates (`+Y` down) by:

$$\mathbf{p}' = T(c_x, c_y) \cdot S(r, r) \cdot \text{Ref}_X \cdot R(-\theta) \cdot \mathbf{p}$$

Where:

- **Rotation** `R(-θ)`: rotates hands clockwise around the origin from `+Y` (12 o'clock)
- **Reflection** `Ref_X`: flips `y -> -y` to map math coordinates to screen coordinates
- **Scaling** `S(r, r)`: scales unit clock geometry to pixel radius `r`
- **Translation** `T(cx, cy)`: moves the origin to the center of the canvas

Drop shadows apply an additional screen-space translation `T(dx, dy)`.

## Project Structure

- [transforms.py](transforms.py) — Pure-Python 3×3 homogeneous matrix operations (`translation`, `scaling`, `rotation`, `reflection_x`, `compose`, `apply`, `format_matrix`)
- [clock_geometry.py](clock_geometry.py) — Local-space polygons, ticks, numerals, circle generation via rotation, and angle/matrix builders
- [main.py](main.py) — Interactive `tkinter` GUI with responsive rendering, themes, and live matrix inspector
- [tests/test_transforms.py](tests/test_transforms.py) — Unit tests for transformation math and clock geometry

## Running

```bash
python main.py
```

### Controls

| Key | Action |
| --- | --- |
| `S` | Toggle **Sweep** / **Tick** mode |
| `T` | Toggle **Midnight** / **Ivory** theme |
| `M` | Toggle live **Matrix Inspector** panel |
| `Q` / `Esc` | Quit |

## Running Tests

```bash
python -m unittest discover -s tests -v
```
