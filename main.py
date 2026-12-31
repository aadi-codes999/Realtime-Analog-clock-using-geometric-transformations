"""Realtime Analog Clock using 2D homogeneous geometric transformations.

Run with:
    python main.py

Controls:
    S  - Toggle smooth sweep / discrete tick mode
    T  - Toggle Midnight Dark / Classic Ivory theme
    M  - Toggle live 3x3 Transformation Matrix Inspector
    Q / Esc - Quit
"""

from __future__ import annotations

import ctypes
import math
import tkinter as tk
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List

from clock_geometry import (
    HOUR_HAND_LOCAL,
    HOUR_INLAY_LOCAL,
    MINUTE_HAND_LOCAL,
    MINUTE_INLAY_LOCAL,
    SECOND_HAND_LOCAL,
    build_circle_polygon,
    build_hand_matrix,
    build_numeral_positions,
    build_tick_geometry,
    build_view_matrix,
    compute_angles,
    polygon_with_shadow,
)
from transforms import (
    Matrix3x3,
    Point2D,
    apply,
    apply_many,
    compose,
    flatten_points,
    format_matrix,
    rotation,
    translation,
)


@dataclass(frozen=True)
class Theme:
    name: str
    window_bg: str
    panel_bg: str
    panel_border: str
    outer_ring: str
    bezel: str
    dial_fill: str
    dial_inner_ring: str
    dial_sub_ring: str
    hour_tick: str
    minute_tick: str
    numeral: str
    brand_text: str
    readout_bg: str
    readout_border: str
    readout_text: str
    hand_main: str
    hand_outline: str
    hand_inlay: str
    hand_shadow: str
    second_hand: str
    cap_outer: str
    cap_inner: str
    button_bg: str
    button_active: str
    button_fg: str
    text_primary: str
    text_muted: str
    accent: str


DARK_THEME = Theme(
    name="Midnight",
    window_bg="#0B1120",
    panel_bg="#111A2E",
    panel_border="#1F2D4A",
    outer_ring="#060A14",
    bezel="#334155",
    dial_fill="#162033",
    dial_inner_ring="#25344E",
    dial_sub_ring="#1E2C45",
    hour_tick="#E2E8F0",
    minute_tick="#64748B",
    numeral="#F1F5F9",
    brand_text="#94A3B8",
    readout_bg="#0F172A",
    readout_border="#2B3D5C",
    readout_text="#CBD5E1",
    hand_main="#F1F5F9",
    hand_outline="#0F172A",
    hand_inlay="#94A3B8",
    hand_shadow="#0A101D",
    second_hand="#F43F5E",
    cap_outer="#F43F5E",
    cap_inner="#0F172A",
    button_bg="#1E293B",
    button_active="#334155",
    button_fg="#E2E8F0",
    text_primary="#F1F5F9",
    text_muted="#94A3B8",
    accent="#38BDF8",
)

LIGHT_THEME = Theme(
    name="Ivory",
    window_bg="#E8EDF2",
    panel_bg="#F8FAFC",
    panel_border="#CBD5E1",
    outer_ring="#94A3B8",
    bezel="#475569",
    dial_fill="#FFFDF8",
    dial_inner_ring="#CBD5E1",
    dial_sub_ring="#E2E8F0",
    hour_tick="#1E293B",
    minute_tick="#94A3B8",
    numeral="#0F172A",
    brand_text="#64748B",
    readout_bg="#F1F5F9",
    readout_border="#CBD5E1",
    readout_text="#334155",
    hand_main="#1E293B",
    hand_outline="#0F172A",
    hand_inlay="#64748B",
    hand_shadow="#D5DCE4",
    second_hand="#E11D48",
    cap_outer="#E11D48",
    cap_inner="#FFFDF8",
    button_bg="#FFFFFF",
    button_active="#E2E8F0",
    button_fg="#1E293B",
    text_primary="#0F172A",
    text_muted="#475569",
    accent="#0284C7",
)


def _enable_dpi_awareness() -> None:
    """Enable crisp rendering on high-DPI Windows displays."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


class AnalogClockApp:
    """Tkinter application rendering an analog clock via 3x3 matrix transforms."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Realtime Analog Clock — Geometric Transformations")
        self.root.minsize(420, 480)
        self.root.geometry("920x620")

        self.theme: Theme = DARK_THEME
        self.smooth_sweep: bool = True
        self.show_inspector: bool = True

        # Precompute reusable local-space unit geometry.
        self._outer_bezel_local = build_circle_polygon(1.00, segments=120)
        self._bezel_trim_local = build_circle_polygon(0.965, segments=120)
        self._dial_face_local = build_circle_polygon(0.935, segments=120)
        self._inner_ring_local = build_circle_polygon(0.80, segments=96)
        self._sub_ring_local = build_circle_polygon(0.56, segments=96)
        self._sec_ring_local = apply_many(
            translation(0.0, -0.15),
            build_circle_polygon(0.036, segments=28),
        )
        self._cap_outer_local = build_circle_polygon(0.042, segments=28)
        self._cap_inner_local = build_circle_polygon(0.018, segments=24)
        self._ticks_local = build_tick_geometry()
        self._numerals_local = build_numeral_positions()

        # Dynamic canvas state
        self._canvas_width = 560
        self._canvas_height = 560
        self._view_matrix: Matrix3x3 = build_view_matrix(280.0, 280.0, 230.0)
        self._radius = 230.0
        self._hand_items: Dict[str, int] = {}
        self._digital_item: int | None = None
        self._date_item: int | None = None
        self._after_id: str | None = None
        self._last_matrix_update = 0.0
        self._last_second = -1

        self._build_layout()
        self._bind_events()
        self._apply_theme()
        self._rebuild_scene()
        self._tick()

    def _build_layout(self) -> None:
        self.main_frame = tk.Frame(self.root)
        self.main_frame.pack(fill=tk.BOTH, expand=True)

        # Left column: clock canvas + bottom controls
        self.left_frame = tk.Frame(self.main_frame)
        self.left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            self.left_frame,
            highlightthickness=0,
            bd=0,
            width=560,
            height=540,
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.controls_bar = tk.Frame(self.left_frame, padx=16, pady=10)
        self.controls_bar.pack(fill=tk.X, side=tk.BOTTOM)

        self.btn_sweep = tk.Button(
            self.controls_bar,
            text="Mode: Sweep (S)",
            command=self.toggle_sweep,
            relief=tk.FLAT,
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        )
        self.btn_sweep.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_theme = tk.Button(
            self.controls_bar,
            text="Theme: Midnight (T)",
            command=self.toggle_theme,
            relief=tk.FLAT,
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        )
        self.btn_theme.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_inspector = tk.Button(
            self.controls_bar,
            text="Matrices: On (M)",
            command=self.toggle_inspector,
            relief=tk.FLAT,
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        )
        self.btn_inspector.pack(side=tk.LEFT)

        self.hint_label = tk.Label(
            self.controls_bar,
            text="T · S · R · RefX pipeline",
            font=("Consolas", 9),
        )
        self.hint_label.pack(side=tk.RIGHT)

        # Right column: live transformation matrix inspector
        self.inspector_border = tk.Frame(self.main_frame, width=1)
        self.inspector_border.pack(side=tk.LEFT, fill=tk.Y)

        self.inspector = tk.Frame(self.main_frame, width=320, padx=18, pady=18)
        self.inspector.pack(side=tk.LEFT, fill=tk.Y)
        self.inspector.pack_propagate(False)

        self.insp_title = tk.Label(
            self.inspector,
            text="LIVE TRANSFORM MATRICES",
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        )
        self.insp_title.pack(fill=tk.X)

        self.insp_formula = tk.Label(
            self.inspector,
            text="p' = T(cx,cy) · S(r,r) · RefX · R(-θ) · p",
            font=("Consolas", 8),
            anchor="w",
            pady=4,
        )
        self.insp_formula.pack(fill=tk.X, pady=(0, 12))

        self.insp_view_header = tk.Label(
            self.inspector,
            text="M_view  (Translate · Scale · ReflectX)",
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        )
        self.insp_view_header.pack(fill=tk.X)

        self.insp_view_var = tk.StringVar()
        self.insp_view_lbl = tk.Label(
            self.inspector,
            textvariable=self.insp_view_var,
            font=("Consolas", 9),
            justify=tk.LEFT,
            anchor="w",
            padx=8,
            pady=6,
        )
        self.insp_view_lbl.pack(fill=tk.X, pady=(2, 10))

        self.insp_hour_header = tk.Label(
            self.inspector,
            text="R(-θ_hour)",
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        )
        self.insp_hour_header.pack(fill=tk.X)
        self.insp_hour_var = tk.StringVar()
        self.insp_hour_lbl = tk.Label(
            self.inspector,
            textvariable=self.insp_hour_var,
            font=("Consolas", 9),
            justify=tk.LEFT,
            anchor="w",
            padx=8,
            pady=6,
        )
        self.insp_hour_lbl.pack(fill=tk.X, pady=(2, 10))

        self.insp_min_header = tk.Label(
            self.inspector,
            text="R(-θ_minute)",
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        )
        self.insp_min_header.pack(fill=tk.X)
        self.insp_min_var = tk.StringVar()
        self.insp_min_lbl = tk.Label(
            self.inspector,
            textvariable=self.insp_min_var,
            font=("Consolas", 9),
            justify=tk.LEFT,
            anchor="w",
            padx=8,
            pady=6,
        )
        self.insp_min_lbl.pack(fill=tk.X, pady=(2, 10))

        self.insp_sec_header = tk.Label(
            self.inspector,
            text="R(-θ_second)",
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        )
        self.insp_sec_header.pack(fill=tk.X)
        self.insp_sec_var = tk.StringVar()
        self.insp_sec_lbl = tk.Label(
            self.inspector,
            textvariable=self.insp_sec_var,
            font=("Consolas", 9),
            justify=tk.LEFT,
            anchor="w",
            padx=8,
            pady=6,
        )
        self.insp_sec_lbl.pack(fill=tk.X, pady=(2, 10))

        self.insp_tip_header = tk.Label(
            self.inspector,
            text="Second Hand Tip Mapping",
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        )
        self.insp_tip_header.pack(fill=tk.X, pady=(4, 0))
        self.insp_tip_var = tk.StringVar()
        self.insp_tip_lbl = tk.Label(
            self.inspector,
            textvariable=self.insp_tip_var,
            font=("Consolas", 9),
            justify=tk.LEFT,
            anchor="w",
            padx=8,
            pady=6,
        )
        self.insp_tip_lbl.pack(fill=tk.X, pady=(2, 0))

    def _bind_events(self) -> None:
        self.canvas.bind("<Configure>", self._on_resize)
        self.root.bind("s", lambda _e: self.toggle_sweep())
        self.root.bind("S", lambda _e: self.toggle_sweep())
        self.root.bind("t", lambda _e: self.toggle_theme())
        self.root.bind("T", lambda _e: self.toggle_theme())
        self.root.bind("m", lambda _e: self.toggle_inspector())
        self.root.bind("M", lambda _e: self.toggle_inspector())
        self.root.bind("q", lambda _e: self.close())
        self.root.bind("Q", lambda _e: self.close())
        self.root.bind("<Escape>", lambda _e: self.close())
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _apply_theme(self) -> None:
        t = self.theme
        self.root.configure(bg=t.window_bg)
        self.main_frame.configure(bg=t.window_bg)
        self.left_frame.configure(bg=t.window_bg)
        self.canvas.configure(bg=t.window_bg)
        self.controls_bar.configure(bg=t.panel_bg)
        self.hint_label.configure(bg=t.panel_bg, fg=t.text_muted)

        for btn in (self.btn_sweep, self.btn_theme, self.btn_inspector):
            btn.configure(
                bg=t.button_bg,
                fg=t.button_fg,
                activebackground=t.button_active,
                activeforeground=t.text_primary,
            )

        self.inspector_border.configure(bg=t.panel_border)
        self.inspector.configure(bg=t.panel_bg)
        self.insp_title.configure(bg=t.panel_bg, fg=t.accent)
        self.insp_formula.configure(bg=t.panel_bg, fg=t.text_muted)

        for header in (
            self.insp_view_header,
            self.insp_hour_header,
            self.insp_min_header,
            self.insp_sec_header,
            self.insp_tip_header,
        ):
            header.configure(bg=t.panel_bg, fg=t.text_primary)

        for box in (
            self.insp_view_lbl,
            self.insp_hour_lbl,
            self.insp_min_lbl,
            self.insp_sec_lbl,
            self.insp_tip_lbl,
        ):
            box.configure(bg=t.window_bg, fg=t.readout_text)

        self.btn_theme.configure(text=f"Theme: {t.name} (T)")

    def _on_resize(self, event: tk.Event) -> None:
        if event.width < 120 or event.height < 120:
            return
        if event.width == self._canvas_width and event.height == self._canvas_height:
            return
        self._canvas_width = event.width
        self._canvas_height = event.height
        self._rebuild_scene()
        self._render_frame(datetime.now(), force_inspector=True)

    def _rebuild_scene(self) -> None:
        """Rebuild static dial geometry and hand items using current view matrix."""
        t = self.theme
        w = max(self._canvas_width, 160)
        h = max(self._canvas_height, 160)
        cx = w / 2.0
        cy = h / 2.0
        radius = min(w, h) * 0.43

        self._radius = radius
        self._view_matrix = build_view_matrix(cx, cy, radius)
        vm = self._view_matrix

        self.canvas.delete("all")
        self._hand_items.clear()

        # Subtle drop shadow behind the outer clock case (via translation matrix).
        shadow_vm = compose(translation(0.0, radius * 0.03), vm)
        self.canvas.create_polygon(
            flatten_points(apply_many(shadow_vm, self._outer_bezel_local)),
            fill=t.outer_ring,
            outline="",
            smooth=False,
        )

        # Metallic bezel and dial layers
        self.canvas.create_polygon(
            flatten_points(apply_many(vm, self._outer_bezel_local)),
            fill=t.bezel,
            outline=t.outer_ring,
            width=1.5,
        )
        self.canvas.create_polygon(
            flatten_points(apply_many(vm, self._bezel_trim_local)),
            fill=t.dial_inner_ring,
            outline="",
        )
        self.canvas.create_polygon(
            flatten_points(apply_many(vm, self._dial_face_local)),
            fill=t.dial_fill,
            outline="",
        )
        self.canvas.create_polygon(
            flatten_points(apply_many(vm, self._inner_ring_local)),
            fill="",
            outline=t.dial_sub_ring,
            width=1,
        )
        self.canvas.create_polygon(
            flatten_points(apply_many(vm, self._sub_ring_local)),
            fill="",
            outline=t.dial_sub_ring,
            width=1,
        )

        # Tick marks (60 total, rotated around origin in local space).
        hour_tick_w = max(2.2, radius * 0.015)
        min_tick_w = max(1.0, radius * 0.005)
        for is_hour, (p1_local, p2_local) in self._ticks_local:
            p1 = apply(vm, p1_local)
            p2 = apply(vm, p2_local)
            self.canvas.create_line(
                p1[0],
                p1[1],
                p2[0],
                p2[1],
                fill=t.hour_tick if is_hour else t.minute_tick,
                width=hour_tick_w if is_hour else min_tick_w,
                capstyle=tk.ROUND,
            )

        # Hour numerals (1..12) placed using rotation matrices.
        num_font_size = max(10, int(radius * 0.115))
        for hour, pos_local in self._numerals_local:
            px, py = apply(vm, pos_local)
            self.canvas.create_text(
                px,
                py,
                text=str(hour),
                fill=t.numeral,
                font=("Segoe UI", num_font_size, "bold"),
            )

        # Subtle dial label at 12 o'clock inner area
        brand_pos = apply(vm, (0.0, 0.34))
        self.canvas.create_text(
            brand_pos[0],
            brand_pos[1],
            text="GEOMETRIC",
            fill=t.brand_text,
            font=("Segoe UI", max(7, int(radius * 0.042)), "bold"),
        )

        # Digital time + date window at 6 o'clock inner area (via transformed rect)
        box_half_w = 0.25
        box_y_top = -0.25
        box_y_bot = -0.46
        box_local: List[Point2D] = [
            (-box_half_w, box_y_top),
            (box_half_w, box_y_top),
            (box_half_w, box_y_bot),
            (-box_half_w, box_y_bot),
        ]
        self.canvas.create_polygon(
            flatten_points(apply_many(vm, box_local)),
            fill=t.readout_bg,
            outline=t.readout_border,
            width=1.2,
        )
        time_pos = apply(vm, (0.0, -0.32))
        date_pos = apply(vm, (0.0, -0.405))
        self._digital_item = self.canvas.create_text(
            time_pos[0],
            time_pos[1],
            text="--:--:--",
            fill=t.readout_text,
            font=("Consolas", max(8, int(radius * 0.056)), "bold"),
        )
        self._date_item = self.canvas.create_text(
            date_pos[0],
            date_pos[1],
            text="--- --",
            fill=t.brand_text,
            font=("Segoe UI", max(7, int(radius * 0.041))),
        )

        # Pre-create dynamic hand items (updated in-place via matrix transforms).
        self._hand_items["hour_shadow"] = self.canvas.create_polygon(
            0, 0, 0, 0, fill=t.hand_shadow, outline=""
        )
        self._hand_items["hour_hand"] = self.canvas.create_polygon(
            0, 0, 0, 0, fill=t.hand_main, outline=t.hand_outline, width=1.0
        )
        self._hand_items["hour_inlay"] = self.canvas.create_polygon(
            0, 0, 0, 0, fill=t.hand_inlay, outline=""
        )

        self._hand_items["min_shadow"] = self.canvas.create_polygon(
            0, 0, 0, 0, fill=t.hand_shadow, outline=""
        )
        self._hand_items["min_hand"] = self.canvas.create_polygon(
            0, 0, 0, 0, fill=t.hand_main, outline=t.hand_outline, width=1.0
        )
        self._hand_items["min_inlay"] = self.canvas.create_polygon(
            0, 0, 0, 0, fill=t.hand_inlay, outline=""
        )

        self._hand_items["sec_shadow"] = self.canvas.create_polygon(
            0, 0, 0, 0, fill=t.hand_shadow, outline=""
        )
        self._hand_items["sec_hand"] = self.canvas.create_polygon(
            0, 0, 0, 0, fill=t.second_hand, outline=""
        )
        self._hand_items["sec_ring"] = self.canvas.create_polygon(
            0, 0, 0, 0, fill=t.dial_fill, outline=t.second_hand, width=max(1.5, radius * 0.01)
        )

        # Center cap (fixed at origin, transformed through M_view)
        self.canvas.create_polygon(
            flatten_points(apply_many(vm, self._cap_outer_local)),
            fill=t.cap_outer,
            outline="",
        )
        self.canvas.create_polygon(
            flatten_points(apply_many(vm, self._cap_inner_local)),
            fill=t.cap_inner,
            outline="",
        )

    def _render_frame(self, now: datetime, force_inspector: bool = False) -> None:
        angles = compute_angles(now, smooth_sweep=self.smooth_sweep)
        vm = self._view_matrix

        m_hour = build_hand_matrix(vm, angles.hour)
        m_min = build_hand_matrix(vm, angles.minute)
        m_sec = build_hand_matrix(vm, angles.second)

        shadow_offset = max(2.0, self._radius * 0.016)

        h_shadow, h_pts = polygon_with_shadow(
            m_hour, HOUR_HAND_LOCAL, shadow_offset, shadow_offset
        )
        m_shadow, m_pts = polygon_with_shadow(
            m_min, MINUTE_HAND_LOCAL, shadow_offset, shadow_offset
        )
        s_shadow, s_pts = polygon_with_shadow(
            m_sec, SECOND_HAND_LOCAL, shadow_offset * 0.85, shadow_offset * 0.85
        )

        self.canvas.coords(self._hand_items["hour_shadow"], *flatten_points(h_shadow))
        self.canvas.coords(self._hand_items["hour_hand"], *flatten_points(h_pts))
        self.canvas.coords(
            self._hand_items["hour_inlay"],
            *flatten_points(apply_many(m_hour, HOUR_INLAY_LOCAL)),
        )

        self.canvas.coords(self._hand_items["min_shadow"], *flatten_points(m_shadow))
        self.canvas.coords(self._hand_items["min_hand"], *flatten_points(m_pts))
        self.canvas.coords(
            self._hand_items["min_inlay"],
            *flatten_points(apply_many(m_min, MINUTE_INLAY_LOCAL)),
        )

        self.canvas.coords(self._hand_items["sec_shadow"], *flatten_points(s_shadow))
        self.canvas.coords(self._hand_items["sec_hand"], *flatten_points(s_pts))
        self.canvas.coords(
            self._hand_items["sec_ring"],
            *flatten_points(apply_many(m_sec, self._sec_ring_local)),
        )

        second_changed = now.second != self._last_second
        if second_changed or force_inspector:
            self._last_second = now.second
            if self._digital_item is not None:
                self.canvas.itemconfigure(
                    self._digital_item, text=now.strftime("%H:%M:%S")
                )
            if self._date_item is not None:
                self.canvas.itemconfigure(
                    self._date_item, text=now.strftime("%a %d %b").upper()
                )

        # Update matrix inspector (~10 Hz in sweep mode, 1 Hz in tick mode)
        timestamp = now.timestamp()
        interval = 0.1 if self.smooth_sweep else 0.0
        if self.show_inspector and (
            force_inspector
            or (self.smooth_sweep and timestamp - self._last_matrix_update >= interval)
            or (not self.smooth_sweep and second_changed)
        ):
            self._last_matrix_update = timestamp
            self._update_inspector(angles.hour, angles.minute, angles.second, m_sec)

    def _update_inspector(
        self,
        hour_rad: float,
        min_rad: float,
        sec_rad: float,
        m_sec: Matrix3x3,
    ) -> None:
        self.insp_view_var.set(format_matrix(self._view_matrix, decimals=1))

        self.insp_hour_header.configure(
            text=f"R(-θ_hour)   θ = {math.degrees(hour_rad):6.2f}°"
        )
        self.insp_hour_var.set(format_matrix(rotation(-hour_rad), decimals=3))

        self.insp_min_header.configure(
            text=f"R(-θ_minute) θ = {math.degrees(min_rad):6.2f}°"
        )
        self.insp_min_var.set(format_matrix(rotation(-min_rad), decimals=3))

        self.insp_sec_header.configure(
            text=f"R(-θ_second) θ = {math.degrees(sec_rad):6.2f}°"
        )
        self.insp_sec_var.set(format_matrix(rotation(-sec_rad), decimals=3))

        tip_screen = apply(m_sec, (0.0, 0.89))
        self.insp_tip_var.set(
            f"local  : (  0.00,   0.89)\n"
            f"screen : ({tip_screen[0]:6.1f}, {tip_screen[1]:6.1f}) px"
        )

    def _tick(self) -> None:
        now = datetime.now()
        self._render_frame(now)
        delay_ms = 16 if self.smooth_sweep else max(50, 1000 - now.microsecond // 1000)
        self._after_id = self.root.after(delay_ms, self._tick)

    def toggle_sweep(self) -> None:
        self.smooth_sweep = not self.smooth_sweep
        label = "Sweep" if self.smooth_sweep else "Tick"
        self.btn_sweep.configure(text=f"Mode: {label} (S)")
        self._render_frame(datetime.now(), force_inspector=True)

    def toggle_theme(self) -> None:
        self.theme = LIGHT_THEME if self.theme is DARK_THEME else DARK_THEME
        self._apply_theme()
        self._rebuild_scene()
        self._render_frame(datetime.now(), force_inspector=True)

    def toggle_inspector(self) -> None:
        self.show_inspector = not self.show_inspector
        if self.show_inspector:
            self.inspector_border.pack(side=tk.LEFT, fill=tk.Y)
            self.inspector.pack(side=tk.LEFT, fill=tk.Y)
            self.btn_inspector.configure(text="Matrices: On (M)")
            self._render_frame(datetime.now(), force_inspector=True)
        else:
            self.inspector_border.pack_forget()
            self.inspector.pack_forget()
            self.btn_inspector.configure(text="Matrices: Off (M)")

    def close(self) -> None:
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None
        self.root.destroy()


def main() -> None:
    _enable_dpi_awareness()
    root = tk.Tk()
    AnalogClockApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
