"""Coaster Lab: a small Tkinter roller-coaster designer and ride simulator."""
from __future__ import annotations

import csv
import math
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from dataclasses import dataclass
from bisect import bisect_right
from PIL import Image, ImageDraw, ImageFont

G = 9.81
C_RR = 0.005
AIR_DENSITY = 1.225
DRAG_AREA = 0.8
CART_MASS = 225.0
M_TO_MPH = 2.2369362921
WORLD_X = (0.0, 100.0)
WORLD_Y = (0.0, 45.0)
CART_HALF_LENGTH_PX = 20.0
FINISH_CROSSING_TOLERANCE_M = 0.02

BG = "#f5f7f1"
CARD = "#ffffff"
INK = "#203b36"
MUTED = "#70827b"
MINT = "#b4dfcf"
GREEN = "#31795f"
DARK_GREEN = "#205845"
CORAL = "#d57663"
GRID = "#e6ece6"
YELLOW = "#e9b968"

CART_COLORS = {
    "Forest green": "#315f4e",
    "Ocean blue": "#2878a0",
    "Sunset orange": "#d8793c",
    "Berry purple": "#80529d",
}

STARTER_TRACK = [
    (0.0, 14.0), (12.0, 17.0), (24.0, 10.0), (39.0, 14.0),
    (54.0, 8.0), (69.0, 15.0), (84.0, 11.0), (100.0, 14.0),
]


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def unit_distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return max(1e-5, math.sqrt(max(1e-10, distance(a, b))))


def catmull_rom_segments(points: list[tuple[float, float]]) -> list[tuple[tuple[float, float], ...]]:
    """Return cubic Bezier spans for a centripetal Catmull-Rom spline."""
    spans = []
    for i in range(len(points) - 1):
        p0 = points[max(0, i - 1)]
        p1 = points[i]
        p2 = points[i + 1]
        p3 = points[min(len(points) - 1, i + 2)]
        d01 = unit_distance(p0, p1) if i > 0 else unit_distance(p1, p2)
        d12 = unit_distance(p1, p2)
        d23 = unit_distance(p2, p3) if i + 2 < len(points) else d12
        m1 = tuple(d12 * ((p1[k] - p0[k]) / d01 - (p2[k] - p0[k]) / (d01 + d12) + (p2[k] - p1[k]) / d12) for k in (0, 1))
        m2 = tuple(d12 * ((p2[k] - p1[k]) / d12 - (p3[k] - p1[k]) / (d12 + d23) + (p3[k] - p2[k]) / d23) for k in (0, 1))
        c1 = (p1[0] + m1[0] / 3, p1[1] + m1[1] / 3)
        c2 = (p2[0] - m2[0] / 3, p2[1] - m2[1] / 3)
        spans.append((p1, c1, c2, p2))
    return spans


def sample_track(points: list[tuple[float, float]], per_span: int = 36) -> list[dict[str, float]]:
    raw: list[tuple[float, float]] = []
    spans = catmull_rom_segments(points)
    for span_index, (p0, p1, p2, p3) in enumerate(spans):
        for j in range(per_span + 1):
            if span_index and j == 0:
                continue
            t = j / per_span
            u = 1.0 - t
            x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
            y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
            raw.append((x, y))
    if len(raw) < 2:
        return []
    cumulative = [0.0]
    for a, b in zip(raw, raw[1:]):
        cumulative.append(cumulative[-1] + distance(a, b))
    angles: list[float] = []
    for i in range(len(raw)):
        a, b = raw[max(0, i - 1)], raw[min(len(raw) - 1, i + 1)]
        angles.append(math.atan2(b[1] - a[1], b[0] - a[0]))
    for i in range(1, len(angles)):
        while angles[i] - angles[i - 1] > math.pi:
            angles[i] -= 2 * math.pi
        while angles[i] - angles[i - 1] < -math.pi:
            angles[i] += 2 * math.pi
    result = []
    for i, (x, y) in enumerate(raw):
        lo, hi = max(0, i - 1), min(len(raw) - 1, i + 1)
        ds = max(1e-6, cumulative[hi] - cumulative[lo])
        dtheta = angles[hi] - angles[lo]
        result.append({"x": x, "y": y, "s": cumulative[i], "theta": angles[i], "k": dtheta / ds})
    return result


def interpolate_sample(samples: list[dict[str, float]], s: float) -> dict[str, float]:
    if not samples:
        return {"x": 0, "y": 0, "s": 0, "theta": 0, "k": 0}
    s = clamp(s, 0, samples[-1]["s"])
    i = min(len(samples) - 2, max(0, bisect_right(samples, s, key=lambda p: p["s"]) - 1))
    a, b = samples[i], samples[i + 1]
    f = (s - a["s"]) / max(1e-9, b["s"] - a["s"])
    return {key: a[key] + (b[key] - a[key]) * f for key in ("x", "y", "s", "theta", "k")}


def local_maximum(samples: list[dict[str, float]], after_s: float = 0.0) -> dict[str, float] | None:
    start = next((i for i, p in enumerate(samples) if p["s"] >= after_s), 1)
    for i in range(max(1, start), len(samples) - 1):
        if samples[i]["y"] >= samples[i - 1]["y"] and samples[i]["y"] >= samples[i + 1]["y"]:
            return samples[i]
    return None


@dataclass
class Validation:
    valid: bool
    message: str
    samples: list[dict[str, float]]
    lift: bool
    release_s: float
    unsafe: dict[str, float] | None = None


def inspect_track(points: list[tuple[float, float]]) -> Validation:
    if len(points) < 2:
        return Validation(False, "Add at least two distinct control points.", [], False, 0)
    if any(not (WORLD_X[0] <= x <= WORLD_X[1] and WORLD_Y[0] <= y <= WORLD_Y[1]) for x, y in points):
        return Validation(False, "Track points must stay inside the 0–100 m by 0–45 m design area.", [], False, 0)
    if any(points[i + 1][0] - points[i][0] < 2.0 for i in range(len(points) - 1)):
        return Validation(False, "Track points need at least 2 m of horizontal spacing.", [], False, 0)
    samples = sample_track(points)
    if not samples or samples[-1]["s"] <= 0.01:
        return Validation(False, "The track must have nonzero length.", samples, False, 0)
    if any(p["x"] < -0.01 or p["x"] > 100.01 or p["y"] < -0.01 or p["y"] > 45.01 for p in samples):
        return Validation(False, "The smooth track curve leaves the design area. Move or spread the control points.", samples, False, 0)
    lift = points[0][1] < points[1][1]
    crest = local_maximum(samples, after_s=0.1) if lift else None
    if lift and (crest is None or crest["s"] >= samples[-1]["s"] - 0.5):
        return Validation(False, "An uphill start needs a clear crest before the finish.", samples, True, 0)
    release_s = crest["s"] if crest else 0.0
    h0 = crest["y"] if lift and crest else points[0][1]
    for p in samples:
        if lift and p["s"] <= release_s:
            v = 5.0
        elif lift:
            v = math.sqrt(max(0.0, 3.0**2 + 2 * G * (h0 - p["y"])))
        else:
            v = math.sqrt(max(0.0, 2 * G * (h0 - p["y"])))
        if not lift and p["y"] > h0 + 1e-4:
            continue
        if lift and p["s"] > release_s and p["y"] > h0 + 3**2 / (2 * G) + 1e-4:
            continue
        n = math.cos(p["theta"]) + v * v * p["k"] / G
        if n > 4.0 or n < -1.0:
            return Validation(False, f"Predicted unsafe G-force ({n:+.1f} g) near {p['x']:.1f} m. Widen this valley or crest, or reduce the drop before it.", samples, lift, release_s, p)
    return Validation(True, "Track ready · within the −1 g to +4 g limits.", samples, lift, release_s)


class CoasterApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Coaster Lab — Roller Coaster Designer")
        root.geometry("1220x850")
        root.minsize(900, 680)
        root.configure(bg=BG)
        self.points = list(STARTER_TRACK)
        self.selected = 1
        self.rider_mass = tk.IntVar(value=75)
        self.cart_color = tk.StringVar(value="Forest green")
        self.view = "editor"
        self.validation: Validation | None = None
        self._dragging = False
        self._sim_job: str | None = None
        self.running = False
        self.paused = False
        self.outcome = ""
        self.marker_s: float | None = None
        self.samples: list[dict[str, float]] = []
        self.position_s = 0.0
        self.velocity = 0.0
        self.phase = "gravity"
        self.hist_speed: list[tuple[float, float]] = []
        self.hist_g: list[tuple[float, float]] = []
        self.ride_elapsed = 0.0
        self.last_tick = 0.0
        self._build_styles()
        self._build_shell()
        self._build_editor()
        self._build_ride()
        self.rider_mass.trace_add("write", self._mass_changed)
        self.root.bind("<Escape>", lambda _e: self.show_view("editor"))
        self.root.bind("<Control-z>", lambda _e: self.reset_track())
        self.refresh_track()
        self.show_view("editor")

    def _build_styles(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=CARD)
        style.configure("TLabel", background=BG, foreground=INK, font=("Helvetica", 10))
        style.configure("Card.TLabel", background=CARD, foreground=INK, font=("Helvetica", 10))
        style.configure("Muted.Card.TLabel", background=CARD, foreground=MUTED, font=("Helvetica", 9))
        style.configure("Title.TLabel", background=BG, foreground=INK, font=("Helvetica", 22, "bold"))
        style.configure("Eyebrow.TLabel", background=BG, foreground=GREEN, font=("Helvetica", 9, "bold"))
        style.configure("Metric.TLabel", background=CARD, foreground=INK, font=("Helvetica", 20, "bold"))
        style.configure("MetricTitle.TLabel", background=CARD, foreground=MUTED, font=("Helvetica", 8, "bold"))
        style.configure("Primary.TButton", background=GREEN, foreground="white", font=("Helvetica", 10, "bold"), padding=(14, 9))
        style.map("Primary.TButton", background=[("active", DARK_GREEN), ("disabled", "#a9beb4")])
        style.configure("Secondary.TButton", background="#edf3ee", foreground=INK, padding=(10, 7), font=("Helvetica", 9, "bold"))
        style.map("Secondary.TButton", background=[("active", "#ddebe2")])

    def _build_shell(self) -> None:
        self.shell = ttk.Frame(self.root, padding=(22, 12, 22, 18))
        self.shell.pack(fill="both", expand=True)
        header = ttk.Frame(self.shell)
        header.pack(fill="x", pady=(0, 14))
        brand = tk.Label(header, text="↗  COASTER LAB", bg=BG, fg=DARK_GREEN, font=("Helvetica", 14, "bold"))
        brand.pack(side="left")
        tk.Label(header, text="A LITTLE THEME PARK", bg=BG, fg=MUTED, font=("Helvetica", 9, "bold")).pack(side="right")
        heading = ttk.Frame(self.shell)
        heading.pack(fill="x", pady=(0, 14))
        titlebox = ttk.Frame(heading)
        titlebox.pack(side="left")
        ttk.Label(titlebox, text="YOUR LITTLE THEME PARK", style="Eyebrow.TLabel").pack(anchor="w")
        ttk.Label(titlebox, text="Roller Coaster Designer", style="Title.TLabel").pack(anchor="w", pady=(2, 0))
        ttk.Label(titlebox, text="Shape a track, then see what the ride feels like.").pack(anchor="w", pady=(3, 0))
        tabs = ttk.Frame(heading)
        tabs.pack(side="right", anchor="s")
        self.editor_tab = ttk.Button(tabs, text="✎  Track editor", style="Secondary.TButton", command=lambda: self.show_view("editor"))
        self.ride_tab = ttk.Button(tabs, text="▶  Ride view", style="Secondary.TButton", command=lambda: self.show_view("ride"))
        self.editor_tab.pack(side="left", padx=(0, 6))
        self.ride_tab.pack(side="left")
        self.content = ttk.Frame(self.shell)
        self.content.pack(fill="both", expand=True)
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)
        footer = tk.Frame(self.shell, bg=BG)
        footer.pack(fill="x", pady=(12, 0))
        tk.Label(footer, text="COASTER LAB", bg=BG, fg=MUTED, font=("Helvetica", 8, "bold")).pack(side="left")
        tk.Label(footer, text="A little physics. A lot of fun.", bg=BG, fg=MUTED, font=("Helvetica", 8)).pack(side="right")

    def _card(self, parent: tk.Widget, padding: int = 14) -> ttk.Frame:
        frame = ttk.Frame(parent, style="Card.TFrame", padding=padding, relief="solid", borderwidth=1)
        return frame

    def _metric(self, parent: tk.Widget, title: str, unit: str, key: str) -> tuple[ttk.Frame, ttk.Label, ttk.Label]:
        card = self._card(parent, 10)
        ttk.Label(card, text=title.upper(), style="MetricTitle.TLabel").pack(anchor="w")
        row = ttk.Frame(card, style="Card.TFrame")
        row.pack(fill="x", pady=(5, 2))
        value = ttk.Label(row, text="—", style="Metric.TLabel")
        value.pack(side="left")
        ttk.Label(row, text=unit, style="Muted.Card.TLabel").pack(side="left", padx=(5, 0), anchor="s", pady=(0, 3))
        caption = ttk.Label(card, text="", style="Muted.Card.TLabel", wraplength=225)
        caption.pack(anchor="w")
        setattr(self, key, value)
        return card, value, caption

    def _build_editor(self) -> None:
        self.editor_frame = ttk.Frame(self.content)
        self.editor_frame.grid_rowconfigure(1, weight=1)
        self.editor_frame.grid_columnconfigure(0, weight=1)
        ttk.Label(self.editor_frame, text="DESIGN MODE", style="Eyebrow.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
        body = ttk.Frame(self.editor_frame)
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=4, minsize=500)
        body.grid_columnconfigure(1, weight=1, minsize=250)
        left = self._card(body, 12)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        left.grid_rowconfigure(2, weight=1)
        left.grid_columnconfigure(0, weight=1)
        toolbar = ttk.Frame(left, style="Card.TFrame")
        toolbar.grid(row=0, column=0, sticky="ew")
        ttk.Label(toolbar, text="● TRACK CANVAS", style="Muted.Card.TLabel").pack(side="left")
        ttk.Label(toolbar, text="Drag points to shape your ride", style="Muted.Card.TLabel").pack(side="right")
        metrics = ttk.Frame(left, style="Card.TFrame")
        metrics.grid(row=1, column=0, sticky="ew", pady=(10, 8))
        for i in range(4):
            metrics.grid_columnconfigure(i, weight=1, uniform="em")
        self.editor_metrics = []
        for i, (title, unit, key) in enumerate((("Speed", "mph", "e_speed"), ("Rider G-force", "g", "e_g"), ("Potential energy", "kJ", "e_pe"), ("Ideal speed", "mph", "e_ideal"))):
            card, value, caption = self._metric(metrics, title, unit, key)
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 4, 0 if i == 3 else 4))
            self.editor_metrics.append((value, caption))
        self.editor_canvas = tk.Canvas(left, bg="#f7faf6", highlightthickness=0, height=400)
        self.editor_canvas.grid(row=2, column=0, sticky="nsew")
        self.editor_canvas.bind("<Configure>", lambda _e: self.draw_track(self.editor_canvas, edit=True))
        self.editor_canvas.bind("<Button-1>", self._canvas_press)
        self.editor_canvas.bind("<B1-Motion>", self._canvas_drag)
        self.editor_canvas.bind("<ButtonRelease-1>", lambda _e: setattr(self, "_dragging", False))
        self.editor_canvas.bind("<Key>", self._canvas_key)
        self.editor_canvas.bind("<Delete>", lambda _e: self.remove_point())
        footer = ttk.Frame(left, style="Card.TFrame")
        footer.grid(row=3, column=0, sticky="ew", pady=(7, 0))
        self.validation_label = ttk.Label(footer, text="", style="Muted.Card.TLabel", wraplength=500)
        self.validation_label.pack(side="left", fill="x", expand=True)
        ttk.Label(footer, text="WORLD: 0–100 m × 0–45 m", style="Muted.Card.TLabel").pack(side="right")

        side = self._card(body, 14)
        side.grid(row=0, column=1, sticky="nsew")
        ttk.Label(side, text="TRACK TOOLS", style="MetricTitle.TLabel").pack(anchor="w")
        ttk.Label(side, text="Edit your layout", style="Card.TLabel", font=("Helvetica", 15, "bold")).pack(anchor="w", pady=(2, 5))
        ttk.Label(side, text="Move the start and finish vertically; they stay at the horizontal bounds and cannot be removed.", style="Muted.Card.TLabel", wraplength=260).pack(anchor="w", pady=(0, 12))
        row = ttk.Frame(side, style="Card.TFrame")
        row.pack(fill="x")
        ttk.Button(row, text="＋ Add point", style="Secondary.TButton", command=self.add_point).pack(side="left", fill="x", expand=True, padx=(0, 4))
        ttk.Button(row, text="− Remove", style="Secondary.TButton", command=self.remove_point).pack(side="left", fill="x", expand=True, padx=(4, 0))
        ttk.Separator(side).pack(fill="x", pady=13)
        massrow = ttk.Frame(side, style="Card.TFrame")
        massrow.pack(fill="x")
        ttk.Label(massrow, text="RIDER MASS", style="MetricTitle.TLabel").pack(side="left")
        self.mass_output = ttk.Label(massrow, text="75 kg", style="Card.TLabel", font=("Helvetica", 10, "bold"))
        self.mass_output.pack(side="right")
        self.mass_scale = ttk.Scale(side, from_=20, to=200, variable=self.rider_mass, command=lambda _v: self._mass_changed())
        self.mass_scale.pack(fill="x", pady=(10, 2))
        ttk.Label(side, text="20 kg                                            200 kg", style="Muted.Card.TLabel").pack(anchor="w")
        ttk.Label(side, text="Cart mass: 225 kg. Rider mass changes potential energy; ideal speed and normalized G-force are mass independent.", style="Muted.Card.TLabel", wraplength=260).pack(anchor="w", pady=(5, 10))
        colorrow = ttk.Frame(side, style="Card.TFrame")
        colorrow.pack(fill="x", pady=(0, 9))
        ttk.Label(colorrow, text="CART COLOR", style="MetricTitle.TLabel").pack(side="left")
        self.cart_color_select = ttk.Combobox(
            colorrow,
            textvariable=self.cart_color,
            values=tuple(CART_COLORS),
            state="readonly",
            width=14,
        )
        self.cart_color_select.pack(side="right")
        self.cart_color_select.bind("<<ComboboxSelected>>", self._cart_color_changed)
        self.selected_label = ttk.Label(side, text="Selected point: 2", style="Card.TLabel", font=("Helvetica", 9, "bold"))
        self.selected_label.pack(anchor="w", pady=(2, 9))
        ttk.Label(side, text="Drag points or use arrow keys. Start and finish move vertically only and cannot be deleted; interior points stay ordered.", style="Muted.Card.TLabel", wraplength=260).pack(anchor="w", pady=(0, 10))
        self.start_button = ttk.Button(side, text="Start ride  →", style="Primary.TButton", command=self.start_ride)
        self.start_button.pack(fill="x", pady=(4, 7))
        ttk.Label(side, text="Keep predicted G-force between −1 g and +4 g. An uphill start uses a powered 5 m/s lift and a 3 m/s push at the first crest.", style="Muted.Card.TLabel", wraplength=260).pack(anchor="w")
        ttk.Button(side, text="↻  Start over", style="Secondary.TButton", command=self.reset_track).pack(fill="x", pady=(12, 0))

    def _build_ride(self) -> None:
        self.ride_frame = ttk.Frame(self.content)
        self.ride_frame.grid_rowconfigure(1, weight=1)
        self.ride_frame.grid_columnconfigure(0, weight=1)
        title = ttk.Frame(self.ride_frame)
        title.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(title, text="RIDE MODE", style="Eyebrow.TLabel").pack(side="left")
        ttk.Button(title, text="← Back to editor", style="Secondary.TButton", command=lambda: self.show_view("editor")).pack(side="right")
        body = ttk.Frame(self.ride_frame)
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=3, minsize=430)
        body.grid_columnconfigure(1, weight=2, minsize=330)
        left = self._card(body, 12)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        left.grid_rowconfigure(1, weight=1)
        left.grid_columnconfigure(0, weight=1)
        top = ttk.Frame(left, style="Card.TFrame")
        top.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(top, text="● TRACK VIEW", style="Muted.Card.TLabel").pack(side="left")
        self.ride_status_label = ttk.Label(top, text="READY", style="Card.TLabel", font=("Helvetica", 9, "bold"))
        self.ride_status_label.pack(side="right")
        self.ride_canvas = tk.Canvas(left, bg="#f7faf6", highlightthickness=0, height=470)
        self.ride_canvas.grid(row=1, column=0, sticky="nsew")
        self.ride_canvas.bind("<Configure>", lambda _e: self.draw_track(self.ride_canvas, edit=False))
        ttk.Button(left, text="✎  Edit current track", style="Secondary.TButton", command=self.edit_current).grid(row=2, column=0, sticky="w", pady=(8, 0))
        self.outcome_label = ttk.Label(left, text="Start a ride to begin.", style="Card.TLabel", wraplength=650)
        self.outcome_label.grid(row=3, column=0, sticky="ew", pady=(7, 0))
        right = ttk.Frame(body)
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(2, weight=1)
        right.grid_columnconfigure(0, weight=1)
        right.grid_columnconfigure(1, weight=1)
        self.ride_metrics = []
        for i, (title, unit, key) in enumerate((("Speed", "mph", "r_speed"), ("Rider G-force", "g", "r_g"), ("Potential energy", "kJ", "r_pe"), ("Ideal speed", "mph", "r_ideal"))):
            card, value, caption = self._metric(right, title, unit, key)
            card.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0 if i % 2 == 0 else 5, 5 if i % 2 == 0 else 0), pady=(0, 8))
            self.ride_metrics.append((value, caption))
        chart = self._card(right, 12)
        chart.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(1, 8))
        chart_header = ttk.Frame(chart, style="Card.TFrame")
        chart_header.pack(fill="x")
        ttk.Label(chart_header, text="RIDE MEASUREMENTS", style="MetricTitle.TLabel").pack(side="left")
        self.export_graphs_button = ttk.Button(
            chart_header,
            text="Save graphs JPG",
            style="Secondary.TButton",
            command=self.export_graphs,
            state="disabled",
        )
        self.export_graphs_button.pack(side="right")
        ttk.Label(chart, text="Ride data along track", style="Card.TLabel", font=("Helvetica", 13, "bold")).pack(anchor="w", pady=(2, 4))
        self.speed_plot = tk.Canvas(chart, height=140, bg=CARD, highlightthickness=0)
        self.speed_plot.pack(fill="x", expand=True)
        self.g_plot = tk.Canvas(chart, height=140, bg=CARD, highlightthickness=0)
        self.g_plot.pack(fill="x", expand=True, pady=(4, 0))
        self.chart_caption = ttk.Label(chart, text="Distance along track (m) · Cart position: — m", style="Muted.Card.TLabel")
        self.chart_caption.pack(anchor="w", pady=(4, 0))
        controls = ttk.Frame(right)
        controls.grid(row=3, column=0, columnspan=2, sticky="ew")
        self.pause_button = ttk.Button(controls, text="Ⅱ  Pause", style="Secondary.TButton", command=self.toggle_pause, state="disabled")
        self.pause_button.pack(side="left", padx=(0, 6))
        self.reset_button = ttk.Button(controls, text="↻  Reset", style="Secondary.TButton", command=self.reset_ride, state="disabled")
        self.reset_button.pack(side="left")
        self.export_button = ttk.Button(
            controls,
            text="Export results",
            style="Secondary.TButton",
            command=self.export_results,
            state="disabled",
        )
        self.export_button.pack(side="right")
        self._draw_plot(self.speed_plot, [], "SPEED (MPH)", GREEN, 0, 30, None)
        self._draw_plot(self.g_plot, [], "RIDER G-FORCE (G)", CORAL, -1, 4, None)

    def show_view(self, view: str) -> None:
        self.view = view
        self.editor_frame.grid_forget()
        self.ride_frame.grid_forget()
        frame = self.editor_frame if view == "editor" else self.ride_frame
        frame.grid(row=0, column=0, sticky="nsew")
        self.editor_tab.state(["disabled"] if view == "editor" else ["!disabled"])
        self.ride_tab.state(["disabled"] if view == "ride" else ["!disabled"])
        if view == "ride":
            self.draw_track(self.ride_canvas, edit=False)
            self.refresh_readouts()

    def _world_to_canvas(self, canvas: tk.Canvas, x: float, y: float) -> tuple[float, float]:
        w, h = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
        mx, my = 38, 28
        return mx + x / 100 * (w - 2 * mx), h - my - y / 45 * (h - 2 * my)

    def _canvas_to_world(self, canvas: tk.Canvas, x: float, y: float) -> tuple[float, float]:
        w, h = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
        mx, my = 38, 28
        return clamp((x - mx) / max(1, w - 2 * mx) * 100, 0, 100), clamp((h - my - y) / max(1, h - 2 * my) * 45, 0, 45)

    def draw_track(self, canvas: tk.Canvas, edit: bool) -> None:
        if not canvas.winfo_exists():
            return
        canvas.delete("all")
        w, h = max(1, canvas.winfo_width()), max(1, canvas.winfo_height())
        mx, my = 38, 28
        for yv in range(0, 46, 5):
            _x0, yy = self._world_to_canvas(canvas, 0, yv)
            canvas.create_line(mx, yy, w - mx, yy, fill=GRID, dash=(2, 4))
            canvas.create_text(22, yy, text=str(yv), fill=MUTED, font=("Helvetica", 8))
        x0, y0 = self._world_to_canvas(canvas, 0, 0)
        xf, yf = self._world_to_canvas(canvas, 100, 0)
        canvas.create_line(x0, my, x0, h - my, fill="#d9e2db", dash=(3, 4))
        canvas.create_line(xf, my, xf, h - my, fill="#d9e2db", dash=(3, 4))
        canvas.create_text(x0 + 2, h - 9, text="START", anchor="sw", fill=MUTED, font=("Helvetica", 8, "bold"))
        canvas.create_text(xf - 2, h - 9, text="FINISH", anchor="se", fill=MUTED, font=("Helvetica", 8, "bold"))
        validation = inspect_track(self.points)
        self.validation = validation
        samples = validation.samples or sample_track(self.points)
        if samples:
            coords = [self._world_to_canvas(canvas, p["x"], p["y"]) for p in samples]
            fill = [coords[0][0], h - my] + [c for xy in coords for c in xy] + [coords[-1][0], h - my]
            canvas.create_polygon(*fill, fill="#e7f3ec", outline="", smooth=False)
            for p in samples[::max(1, len(samples) // 12)]:
                cx, cy = self._world_to_canvas(canvas, p["x"], p["y"])
                canvas.create_line(cx, cy + 11, cx, h - my, fill="#b4c7bd", width=2)
            coords_flat = [c for xy in coords for c in xy]
            canvas.create_line(*coords_flat, fill="#245542", width=7, smooth=True, splinesteps=12, capstyle="round", joinstyle="round")
            canvas.create_line(*coords_flat, fill="#72b79a", width=2, smooth=True, splinesteps=12, capstyle="round", joinstyle="round")
        # Finish marker
        fx, fy = self._world_to_canvas(canvas, 100, self.points[-1][1])
        canvas.create_line(fx, fy, fx, fy - 48, fill=CORAL, width=3)
        canvas.create_polygon(fx, fy - 48, fx + 33, fy - 48, fx + 25, fy - 38, fx + 33, fy - 28, fx, fy - 28, fill=CORAL, outline="")
        if edit:
            for i, (x, y) in enumerate(self.points):
                cx, cy = self._world_to_canvas(canvas, x, y)
                color = GREEN if i == self.selected else (YELLOW if i in (0, len(self.points) - 1) else "#ffffff")
                canvas.create_oval(cx - 8, cy - 8, cx + 8, cy + 8, fill=color, outline=GREEN, width=2, tags=(f"point-{i}", "control-point"))
                if i not in (0, len(self.points) - 1):
                    canvas.create_text(cx, cy - 17, text=str(i + 1), fill=INK, font=("Helvetica", 8, "bold"))
            self._draw_cart(canvas, samples, 0.0)
            self.validation_label.configure(text=("✓  " if validation.valid else "⚠  ") + validation.message)
            self.selected_label.configure(text=f"Selected point: {self._point_name(self.selected)}")
            self.start_button.configure(state="normal" if validation.valid else "disabled")
        else:
            if samples:
                self._draw_cart(canvas, samples, self.position_s)
            if self.marker_s is not None and samples:
                marker = interpolate_sample(samples, self.marker_s)
                mxp, myp = self._world_to_canvas(canvas, marker["x"], marker["y"])
                g_failure = "G-force" in self.outcome
                rollback = "rollback" in self.outcome or "rolled backward" in self.outcome
                color = CORAL if g_failure else YELLOW if rollback else GREEN
                canvas.create_oval(mxp - 13, myp - 13, mxp + 13, myp + 13, outline=color, width=3)
                canvas.create_text(mxp, myp - 24, text="!" if g_failure else "↶" if rollback else "✓", fill=color, font=("Helvetica", 15, "bold"))
            canvas.create_text(48, 13, text=f"{self.position_s:.1f} m along track", fill=MUTED, anchor="w", font=("Helvetica", 9, "bold"))

    def _draw_cart(self, canvas: tk.Canvas, samples: list[dict[str, float]], position_s: float) -> None:
        point = interpolate_sample(samples, position_s)
        x_scale = (max(1, canvas.winfo_width()) - 76) / 100
        y_scale = (max(1, canvas.winfo_height()) - 56) / 45

        def frame_at(sample: dict[str, float]) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
            anchor = self._world_to_canvas(canvas, sample["x"], sample["y"])
            tangent_x = x_scale * math.cos(sample["theta"])
            tangent_y = -y_scale * math.sin(sample["theta"])
            tangent_length = max(1e-9, math.hypot(tangent_x, tangent_y))
            tangent = (tangent_x / tangent_length, tangent_y / tangent_length)
            normal = (tangent[1], -tangent[0])
            return anchor, tangent, normal

        def local_point(along: float, above: float) -> tuple[float, float]:
            (anchor_x, anchor_y), (tangent_x, tangent_y), (normal_x, normal_y) = frame_at(point)
            return anchor_x + along * tangent_x + above * normal_x, anchor_y + along * tangent_y + above * normal_y

        wheel_radius = 4.5
        rail_half_width = 3.5
        half_wheelbase = 15.5

        for along in (-half_wheelbase, half_wheelbase):
            center_x, center_y = local_point(along, wheel_radius + rail_half_width)
            canvas.create_oval(
                center_x - wheel_radius,
                center_y - wheel_radius,
                center_x + wheel_radius,
                center_y + wheel_radius,
                fill="#203b36",
                outline="#b4dfcf",
                width=1.5,
                tags=("cart-wheel",),
            )
            canvas.create_oval(
                center_x - 1.5,
                center_y - 1.5,
                center_x + 1.5,
                center_y + 1.5,
                fill="#e9b968",
                outline="",
            )

        hull = [
            (-CART_HALF_LENGTH_PX, 10), (-CART_HALF_LENGTH_PX, 18), (-15, 22), (15, 22),
            (CART_HALF_LENGTH_PX, 18), (CART_HALF_LENGTH_PX, 10),
            (13, 13), (11, 18), (-11, 18), (-13, 13),
        ]
        canvas.create_polygon(
            *(coordinate for point_xy in hull for coordinate in local_point(*point_xy)),
            fill=CART_COLORS[self.cart_color.get()],
            outline="#203b36",
            width=2,
            joinstyle="round",
            tags=("cart-body",),
        )
        seat_back = [local_point(-9, 13), local_point(-9, 18)]
        seat = [local_point(-9, 13), local_point(8, 13)]
        canvas.create_line(*[coordinate for xy in seat_back for coordinate in xy], fill="#b4dfcf", width=3, tags=("cart-seat",))
        canvas.create_line(*[coordinate for xy in seat for coordinate in xy], fill="#b4dfcf", width=3, tags=("cart-seat",))

        head_x, head_y = local_point(-3, 24)
        canvas.create_oval(
            head_x - 4.5, head_y - 4.5, head_x + 4.5, head_y + 4.5,
            fill="#d89671", outline=INK, width=1.5, tags=("cart-rider",),
        )
        eye_x, eye_y = local_point(-1, 24)
        canvas.create_oval(eye_x - 0.7, eye_y - 0.7, eye_x + 0.7, eye_y + 0.7, fill=INK, outline="", tags=("cart-rider",))

        def draw_person_line(
            points: list[tuple[float, float]],
            color: str = INK,
            width: int = 2,
            tag: str = "cart-rider",
        ) -> None:
            canvas.create_line(
                *(coordinate for point_xy in points for coordinate in local_point(*point_xy)),
                fill=color,
                width=width,
                capstyle="round",
                joinstyle="round",
                tags=(tag,),
            )

        draw_person_line([(-3, 19), (0, 15)], "#d57663", 4)
        draw_person_line([(-3, 18), (-7, 16), (-9, 14)])
        draw_person_line([(-2, 18), (4, 17), (8, 15)])
        draw_person_line([(0, 15), (5, 13), (9, 13)])
        draw_person_line([(0, 15), (4, 14), (7, 13)])
        draw_person_line([(-10, 14), (10, 14)], "#e9b968", 3, "cart-restraint")

    def _cart_color_changed(self, _event: tk.Event) -> None:
        self.draw_track(self.editor_canvas, edit=True)
        self.draw_track(self.ride_canvas, edit=False)

    def _point_name(self, index: int) -> str:
        if index == 0:
            return "Start"
        if index == len(self.points) - 1:
            return "Finish"
        return f"Point {index + 1}"

    def _canvas_press(self, event: tk.Event) -> None:
        self.editor_canvas.focus_set()
        best = None
        best_dist = 17
        for i, point in enumerate(self.points):
            px, py = self._world_to_canvas(self.editor_canvas, *point)
            d = math.hypot(event.x - px, event.y - py)
            if d < best_dist:
                best, best_dist = i, d
        if best is not None:
            self.selected = best
            self._dragging = True
            self.selected_label.configure(text=f"Selected point: {self._point_name(best)}")
            self.draw_track(self.editor_canvas, edit=True)

    def _canvas_drag(self, event: tk.Event) -> None:
        if not self._dragging:
            return
        x, y = self._canvas_to_world(self.editor_canvas, event.x, event.y)
        if self.selected == 0:
            x = self.points[0][0]
        elif self.selected == len(self.points) - 1:
            x = self.points[-1][0]
        else:
            x = clamp(x, self.points[self.selected - 1][0] + 2.0, self.points[self.selected + 1][0] - 2.0)
        self.points[self.selected] = (x, y)
        self.refresh_track()

    def _canvas_key(self, event: tk.Event) -> str | None:
        is_endpoint = self.selected in (0, len(self.points) - 1)
        if is_endpoint and event.keysym in ("Left", "Right"):
            return "break"
        step = 2.0 if event.state & 0x0001 else 1.0
        x, y = self.points[self.selected]
        if event.keysym == "Left":
            x = max(self.points[self.selected - 1][0] + 2, x - step)
        elif event.keysym == "Right":
            x = min(self.points[self.selected + 1][0] - 2, x + step)
        elif event.keysym == "Up":
            y = min(45, y + step)
        elif event.keysym == "Down":
            y = max(0, y - step)
        elif event.keysym in ("Delete", "BackSpace"):
            self.remove_point()
            return "break"
        else:
            return None
        self.points[self.selected] = (x, y)
        self.refresh_track()
        return "break"

    def add_point(self) -> None:
        if len(self.points) >= 12:
            messagebox.showinfo("Track is full", "Keep the track to 12 control points or fewer for smooth editing.", parent=self.root)
            return
        i = self.selected
        if i == len(self.points) - 1:
            i -= 1
        left, right = self.points[i], self.points[i + 1]
        if right[0] - left[0] < 4:
            messagebox.showinfo("Not enough room", "There is not enough horizontal room to add another point here.", parent=self.root)
            return
        self.points.insert(i + 1, ((left[0] + right[0]) / 2, (left[1] + right[1]) / 2))
        self.selected = i + 1
        self.refresh_track()

    def remove_point(self) -> None:
        if self.selected in (0, len(self.points) - 1):
            messagebox.showinfo("Fixed endpoint", "The start and finish points cannot be removed. Select an interior point first.", parent=self.root)
            return
        del self.points[self.selected]
        self.selected = min(self.selected, len(self.points) - 2)
        self.refresh_track()

    def reset_track(self) -> None:
        if not messagebox.askyesno("Start over?", "Restore the starter track? This will stop any current ride.", parent=self.root):
            return
        self.stop_simulation()
        self.points = list(STARTER_TRACK)
        self.selected = 1
        self.reset_ride_state()
        self.refresh_track()
        self.show_view("editor")

    def _mass_changed(self, *_args: object) -> None:
        try:
            mass = int(round(float(self.rider_mass.get())))
        except (ValueError, tk.TclError):
            return
        self.mass_output.configure(text=f"{mass} kg")
        self.refresh_readouts()

    def refresh_track(self) -> None:
        self.validation = inspect_track(self.points)
        self.draw_track(self.editor_canvas, edit=True)
        if hasattr(self, "ride_canvas"):
            self.draw_track(self.ride_canvas, edit=False)
        self.refresh_readouts()

    def _ideal_speed(self, point: dict[str, float]) -> float:
        val = self.validation or inspect_track(self.points)
        if val.lift:
            if point["s"] <= val.release_s:
                return 5.0
            rel = interpolate_sample(val.samples, val.release_s)
            return math.sqrt(max(0, 3**2 + 2 * G * (rel["y"] - point["y"])))
        return math.sqrt(max(0, 2 * G * (self.points[0][1] - point["y"])))

    def _readout_state(self) -> tuple[float, float, float, float]:
        val = self.validation or inspect_track(self.points)
        if self.view == "ride" and self.samples:
            p = interpolate_sample(self.samples, self.position_s)
            speed = abs(self.velocity)
            ideal = self._ideal_speed(p)
        else:
            p = val.samples[0] if val.samples else {"x": 0, "y": self.points[0][1], "s": 0, "theta": 0, "k": 0}
            speed = 0.0
            ideal = self._ideal_speed(p)
        ng = math.cos(p["theta"]) + speed * speed * p["k"] / G
        low_point = min((sample["y"] for sample in val.samples), default=min(y for _, y in self.points))
        pe = (CART_MASS + float(self.rider_mass.get())) * G * (p["y"] - low_point) / 1000
        return speed, ng, pe, ideal

    def refresh_readouts(self) -> None:
        if not hasattr(self, "editor_metrics"):
            return
        speed, ng, pe, ideal = self._readout_state()
        data = (f"{speed * M_TO_MPH:.1f}", f"{ng:+.2f}", f"{pe:.1f}", f"{ideal * M_TO_MPH:.1f}")
        for (value, caption), text in zip(self.editor_metrics, data):
            value.configure(text=text)
        for (value, caption), text in zip(self.ride_metrics, data):
            value.configure(text=text)
        total = CART_MASS + float(self.rider_mass.get())
        self.editor_metrics[2][1].configure(text=f"Rider {self.rider_mass.get()} kg · total {total:.0f} kg · above track low point")
        self.ride_metrics[2][1].configure(text=f"Rider {self.rider_mass.get()} kg · total {total:.0f} kg · above track low point")
        self.chart_caption.configure(text=f"Distance along track (m) · Cart position: {self.position_s:.1f} m")

    def start_ride(self) -> None:
        val = inspect_track(self.points)
        self.validation = val
        if not val.valid:
            self.validation_label.configure(text="⚠  " + val.message)
            return
        self.stop_simulation()
        self.samples = val.samples
        self.position_s = 0.0
        self.velocity = 5.0 if val.lift else 0.0
        self.phase = "lift" if val.lift else "gravity"
        self.outcome = ""
        self.marker_s = None
        self.hist_speed = [(0.0, self.velocity * M_TO_MPH)]
        initial = interpolate_sample(self.samples, 0.0)
        initial_g = math.cos(initial["theta"]) + self.velocity**2 * initial["k"] / G
        self.hist_g = [(0.0, initial_g)]
        self.ride_elapsed = 0.0
        self.running = True
        self.paused = False
        self.pause_button.configure(state="normal", text="Ⅱ  Pause")
        self.reset_button.configure(state="normal")
        self.export_button.configure(state="normal")
        self.export_graphs_button.configure(state="normal")
        self.outcome_label.configure(text=("Powered lift engaged · 5 m/s to the first crest, then a 3 m/s push." if val.lift else "Ride started from rest at the first point."))
        self.ride_status_label.configure(text="LIFT" if val.lift else "RUNNING")
        self.show_view("ride")
        self.last_tick = time.perf_counter()
        self._sim_tick()

    def _projected_stop_point(self, start_s: float, start_v: float) -> float:
        """Project a terrain-aware stop with at least 4 m/s² net deceleration."""
        s = start_s
        v = max(0.0, start_v)
        dt = 0.08
        end_s = self.samples[-1]["s"]
        for _ in range(500):
            if v <= 0.01 or s >= end_s:
                break
            p = interpolate_sample(self.samples, s)
            base_a = -G * math.sin(p["theta"])
            base_a -= C_RR * G * max(0.0, math.cos(p["theta"]))
            base_a -= 0.5 * AIR_DENSITY * DRAG_AREA * v * v / (CART_MASS + self.rider_mass.get())
            brake_a = -max(0.0, 4.0 + base_a)
            next_v = max(0.0, v + (base_a + brake_a) * dt)
            s += (v + next_v) * 0.5 * dt
            v = next_v
        return s

    def _cart_front_offset_s(self, point: dict[str, float]) -> float:
        width, height = self.ride_canvas.winfo_width(), self.ride_canvas.winfo_height()
        if width <= 76 or height <= 56:
            return 2.5
        x_scale = (width - 76) / 100
        y_scale = (height - 56) / 45
        pixels_per_meter = math.hypot(
            x_scale * math.cos(point["theta"]),
            y_scale * math.sin(point["theta"]),
        )
        return CART_HALF_LENGTH_PX / max(1e-9, pixels_per_meter)

    def _sim_tick(self) -> None:
        if not self.running or self.paused:
            return
        now = time.perf_counter()
        if self.last_tick <= 0:
            self.last_tick = now - 1.0 / 60.0
        elapsed = max(0.0, now - self.last_tick)
        self.last_tick = now
        if elapsed > 0:
            step_count = max(1, math.ceil(elapsed * 60))
            dt = elapsed / step_count
            for _ in range(step_count):
                self._advance_simulation(dt)
                if not self.running:
                    break
        self.draw_track(self.ride_canvas, edit=False)
        self.refresh_readouts()
        self._draw_plot(self.speed_plot, self.hist_speed, "SPEED (MPH)", GREEN, 0, max(30, max((v for _, v in self.hist_speed), default=0) * 1.15), self.position_s)
        self._draw_plot(self.g_plot, self.hist_g, "RIDER G-FORCE (G)", CORAL, -1, 4, self.position_s)
        if not self.running:
            self._finish_run()
            return
        self._sim_job = self.root.after(16, self._sim_tick)

    def _advance_simulation(self, dt: float) -> None:
        self.ride_elapsed += dt
        val = self.validation or inspect_track(self.points)
        finish_crossed = False
        if self.phase == "lift" and self.position_s < val.release_s:
            self.position_s = min(val.release_s, self.position_s + 5.0 * dt)
            self.velocity = 5.0
            if self.position_s >= val.release_s:
                self.phase = "gravity"
                self.velocity = 3.0
                self.ride_status_label.configure(text="RUNNING")
                self.outcome_label.configure(text="Lift released at the first crest with a 3 m/s forward push.")
        else:
            p = interpolate_sample(self.samples, self.position_s)
            v = self.velocity
            base_a = -G * math.sin(p["theta"])
            friction = C_RR * G * max(0.0, math.cos(p["theta"]))
            if abs(v) > 0.02:
                base_a -= math.copysign(friction + 0.5 * AIR_DENSITY * DRAG_AREA * v * v / (CART_MASS + self.rider_mass.get()), v)
            elif abs(base_a) < friction:
                base_a = 0.0
            end_s = self.samples[-1]["s"]
            braking = (
                v > 0
                and self._projected_stop_point(self.position_s, v) + self._cart_front_offset_s(p) >= end_s
            )
            a = base_a
            if braking:
                a += -max(0.0, 4.0 + base_a)
            old_v = self.velocity
            self.velocity += a * dt
            if braking and self.velocity < 0:
                self.velocity = 0.0
            self.position_s += (old_v + self.velocity) * 0.5 * dt
            if self.position_s >= end_s and self.velocity > 0:
                self.position_s = end_s
                self.velocity = max(0.0, self.velocity - 4.0 * dt)
            elif self.position_s < 0:
                self.position_s = 0
                self.velocity = 0
            front_s = self.position_s + self._cart_front_offset_s(
                interpolate_sample(self.samples, self.position_s)
            )
            finish_crossed = front_s >= end_s - FINISH_CROSSING_TOLERANCE_M
            if finish_crossed and front_s < end_s:
                self.position_s = end_s - self._cart_front_offset_s(
                    interpolate_sample(self.samples, self.position_s)
                )
                self.velocity = 0.0
            if old_v >= 0 and self.velocity < 0 and not braking and not finish_crossed:
                self.position_s = clamp(self.position_s, 0, end_s)
                self.marker_s = self.position_s
                self.outcome = "The cart rolled backward. It did not have enough velocity to clear the next hill. Raise the starting point to increase the drop, or lower the next crest."
                self.running = False
        p = interpolate_sample(self.samples, self.position_s)
        gforce = math.cos(p["theta"]) + self.velocity * self.velocity * p["k"] / G
        if self.running and (gforce > 4.0 or gforce < -1.0):
            self.marker_s = self.position_s
            self.outcome = f"G-force failure · {gforce:+.2f} g exceeded the safety limits. Widen the nearby valley or crest, or reduce the drop before it."
            self.running = False
        if self.running and finish_crossed:
            self.marker_s = self.samples[-1]["s"]
            self.outcome = "Ride completed · the front of the cart crossed the finish line."
            self.running = False
        self.hist_speed.append((self.position_s, abs(self.velocity) * M_TO_MPH))
        self.hist_g.append((self.position_s, gforce))

    def _finish_run(self) -> None:
        self.running = False
        self.pause_button.configure(state="disabled")
        self.reset_button.configure(state="normal")
        self.ride_status_label.configure(text="COMPLETE" if "completed" in self.outcome else "ROLLBACK" if "rolled backward" in self.outcome else "G-FAILURE")
        self.outcome_label.configure(text=self.outcome)
        self.draw_track(self.ride_canvas, edit=False)

    def export_results(self) -> None:
        if not self.hist_speed or not self.hist_g:
            messagebox.showinfo("No ride data", "Start a ride before exporting results.", parent=self.root)
            return
        if len(self.hist_speed) != len(self.hist_g):
            messagebox.showerror(
                "Unable to export",
                "Ride speed and G-force samples do not align. Reset and run the ride again before exporting.",
                parent=self.root,
            )
            return

        path = filedialog.asksaveasfilename(
            title="Export ride results",
            initialfile="rollercoaster-ride-results.csv",
            defaultextension=".csv",
            filetypes=(("CSV files", "*.csv"), ("All files", "*.*")),
        )
        if not path:
            return

        rider_mass = float(self.rider_mass.get())
        total_mass = CART_MASS + rider_mass
        track_low = min(sample["y"] for sample in self.samples)
        energy_history = []
        for distance_s, _speed in self.hist_speed:
            point = interpolate_sample(self.samples, distance_s)
            energy = total_mass * G * (point["y"] - track_low) / 1000
            energy_history.append((distance_s, energy))

        fastest = max(self.hist_speed, key=lambda sample: sample[1])
        slowest = min(self.hist_speed, key=lambda sample: sample[1])
        highest_g = max(self.hist_g, key=lambda sample: sample[1])
        lowest_g = min(self.hist_g, key=lambda sample: sample[1])
        highest_energy = max(energy_history, key=lambda sample: sample[1])
        lowest_energy = min(energy_history, key=lambda sample: sample[1])
        summary = [
            ("Outcome", self.outcome or "In progress", ""),
            ("Ride duration", f"{self.ride_elapsed:.3f}", "s"),
            ("Rider mass", f"{rider_mass:.1f}", "kg"),
            ("Total vehicle mass", f"{total_mass:.1f}", "kg"),
            ("Track length", f"{self.samples[-1]['s']:.3f}", "m"),
            ("Highest speed", f"{fastest[1]:.3f}", "mph"),
            ("Highest speed at", f"{fastest[0]:.3f}", "m"),
            ("Lowest speed", f"{slowest[1]:.3f}", "mph"),
            ("Lowest speed at", f"{slowest[0]:.3f}", "m"),
            ("Highest G-force", f"{highest_g[1]:+.3f}", "g"),
            ("Highest G-force at", f"{highest_g[0]:.3f}", "m"),
            ("Lowest G-force", f"{lowest_g[1]:+.3f}", "g"),
            ("Lowest G-force at", f"{lowest_g[0]:.3f}", "m"),
            ("Highest potential energy", f"{highest_energy[1]:.3f}", "kJ"),
            ("Highest potential energy at", f"{highest_energy[0]:.3f}", "m"),
            ("Lowest potential energy", f"{lowest_energy[1]:.3f}", "kJ"),
            ("Lowest potential energy at", f"{lowest_energy[0]:.3f}", "m"),
        ]

        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as results_file:
                writer = csv.writer(results_file)
                writer.writerow(("Ride results",))
                writer.writerow(("Metric", "Value", "Units"))
                writer.writerows(summary)
                writer.writerow(())
                writer.writerow(("Sample", "Distance (m)", "Speed (mph)", "G-force (g)", "Potential energy (kJ)"))
                for index, (speed, g_force, energy) in enumerate(
                    zip(self.hist_speed, self.hist_g, energy_history),
                    start=1,
                ):
                    writer.writerow((index, f"{speed[0]:.3f}", f"{speed[1]:.3f}", f"{g_force[1]:+.3f}", f"{energy[1]:.3f}"))
        except OSError as error:
            messagebox.showerror("Export failed", f"Could not save ride results:\n{error}", parent=self.root)
            return

        messagebox.showinfo("Export complete", f"Ride results saved to:\n{path}", parent=self.root)

    def export_graphs(self) -> None:
        if not self.hist_speed or not self.hist_g or not self.samples:
            messagebox.showinfo("No ride data", "Start a ride before saving graph images.", parent=self.root)
            return
        if len(self.hist_speed) != len(self.hist_g):
            messagebox.showerror(
                "Unable to save graphs",
                "Ride speed and G-force samples do not align. Reset and run the ride again before saving.",
                parent=self.root,
            )
            return

        path = filedialog.asksaveasfilename(
            title="Save ride graphs",
            initialfile="rollercoaster-graphs.jpg",
            defaultextension=".jpg",
            filetypes=(("JPEG images", "*.jpg *.jpeg"), ("All files", "*.*")),
        )
        if not path:
            return

        width, height = 1200, 780
        panel_height = 310
        image = Image.new("RGB", (width, height), BG)
        drawing = ImageDraw.Draw(image)
        title_font = ImageFont.load_default(size=24)
        panel_font = ImageFont.load_default(size=18)
        label_font = ImageFont.load_default(size=14)
        total_distance = self.samples[-1]["s"]

        drawing.text((50, 20), "Coaster Lab ride graphs", fill=INK, font=title_font)
        drawing.text(
            (50, 55),
            f"Cart position: {self.position_s:.1f} m | Track length: {total_distance:.1f} m",
            fill=MUTED,
            font=label_font,
        )

        def draw_graph(
            top: int,
            history: list[tuple[float, float]],
            title: str,
            color: str,
            ymin: float,
            ymax: float,
        ) -> None:
            left, right = 110, width - 45
            plot_top, plot_bottom = top + 48, top + panel_height - 58
            drawing.rounded_rectangle(
                (45, top, width - 35, top + panel_height),
                radius=12,
                fill=CARD,
                outline=GRID,
                width=2,
            )
            drawing.text((left, top + 14), title, fill=INK, font=panel_font)
            for fraction in (0.0, 0.5, 1.0):
                y = plot_bottom - fraction * (plot_bottom - plot_top)
                value = ymin + fraction * (ymax - ymin)
                drawing.line((left, y, right, y), fill=GRID, width=1)
                drawing.text((left - 12, y - 9), f"{value:.1f}", fill=MUTED, font=label_font, anchor="ra")
            drawing.line((left, plot_top, left, plot_bottom), fill=MUTED, width=2)
            drawing.line((left, plot_bottom, right, plot_bottom), fill=MUTED, width=2)
            drawing.text((left, plot_bottom + 12), "0 m", fill=MUTED, font=label_font)
            drawing.text((right, plot_bottom + 12), f"{total_distance:.1f} m", fill=MUTED, font=label_font, anchor="ra")
            axis_label = "Distance along track (m)"
            axis_box = drawing.textbbox((0, 0), axis_label, font=label_font)
            axis_width = axis_box[2] - axis_box[0]
            drawing.text(((width - axis_width) / 2, top + panel_height - 24), axis_label, fill=MUTED, font=label_font)

            def point_for(distance_s: float, value: float) -> tuple[float, float]:
                x = left + clamp(distance_s / max(total_distance, 0.01), 0, 1) * (right - left)
                y = plot_bottom - clamp((value - ymin) / max(1e-6, ymax - ymin), 0, 1) * (plot_bottom - plot_top)
                return x, y

            graph_points = [point_for(distance_s, value) for distance_s, value in history]
            if len(graph_points) > 1:
                drawing.line(graph_points, fill=color, width=3, joint="curve")
            if graph_points:
                cursor_x, cursor_y = point_for(self.position_s, history[-1][1])
                for dash_y in range(plot_top, plot_bottom, 12):
                    drawing.line((cursor_x, dash_y, cursor_x, min(dash_y + 6, plot_bottom)), fill=CORAL, width=2)
                drawing.ellipse(
                    (cursor_x - 5, cursor_y - 5, cursor_x + 5, cursor_y + 5),
                    fill=color,
                    outline=CARD,
                    width=2,
                )

        speed_max = max(30.0, max(value for _, value in self.hist_speed) * 1.15)
        draw_graph(100, self.hist_speed, "SPEED (MPH)", GREEN, 0.0, speed_max)
        draw_graph(430, self.hist_g, "RIDER G-FORCE (G)", CORAL, -1.0, 4.0)

        try:
            image.save(path, format="JPEG", quality=95)
        except OSError as error:
            messagebox.showerror("Graph export failed", f"Could not save graph image:\n{error}", parent=self.root)
            return

        messagebox.showinfo("Graph export complete", f"Ride graphs saved to:\n{path}", parent=self.root)

    def toggle_pause(self) -> None:
        if not self.running and not self.paused:
            return
        self.paused = not self.paused
        if self.paused:
            if self._sim_job:
                self.root.after_cancel(self._sim_job)
                self._sim_job = None
            self.pause_button.configure(text="▶  Resume")
            self.ride_status_label.configure(text="PAUSED")
        else:
            self.pause_button.configure(text="Ⅱ  Pause")
            self.ride_status_label.configure(text="RUNNING")
            self.last_tick = time.perf_counter()
            self._sim_tick()

    def reset_ride_state(self) -> None:
        self.stop_simulation()
        self.last_tick = 0.0
        self.position_s = 0
        self.velocity = 0
        self.phase = "gravity"
        self.ride_elapsed = 0.0
        self.hist_speed.clear()
        self.hist_g.clear()
        self.outcome = ""
        self.marker_s = None
        self.paused = False
        if hasattr(self, "pause_button"):
            self.pause_button.configure(state="disabled", text="Ⅱ  Pause")
            self.reset_button.configure(state="disabled")
            self.export_button.configure(state="disabled")
            self.export_graphs_button.configure(state="disabled")
            self.ride_status_label.configure(text="READY")
            self.outcome_label.configure(text="Start a ride to begin.")
            self._draw_plot(self.speed_plot, [], "SPEED (MPH)", GREEN, 0, 30, None)
            self._draw_plot(self.g_plot, [], "RIDER G-FORCE (G)", CORAL, -1, 4, None)
            self.refresh_readouts()

    def reset_ride(self) -> None:
        self.reset_ride_state()
        self.show_view("editor")
        self.refresh_track()

    def edit_current(self) -> None:
        self.reset_ride_state()
        self.show_view("editor")
        self.refresh_track()

    def stop_simulation(self) -> None:
        self.running = False
        self.paused = False
        if self._sim_job:
            try:
                self.root.after_cancel(self._sim_job)
            except tk.TclError:
                pass
            self._sim_job = None

    def _draw_plot(self, canvas: tk.Canvas, history: list[tuple[float, float]], title: str, color: str, ymin: float, ymax: float, cursor_s: float | None) -> None:
        canvas.delete("all")
        w, h = max(canvas.winfo_width(), 260), max(canvas.winfo_height(), 110)
        left, right, top, bottom = 38, w - 12, 22, h - 26
        canvas.create_text(left, 7, text=title, anchor="nw", fill=MUTED, font=("Helvetica", 8, "bold"))
        for frac in (0, .5, 1):
            y = bottom - frac * (bottom - top)
            canvas.create_line(left, y, right, y, fill=GRID)
            label = ymin + frac * (ymax - ymin)
            canvas.create_text(left - 5, y, text=f"{label:.1f}", anchor="e", fill=MUTED, font=("Helvetica", 8))
        canvas.create_line(left, top, left, bottom, fill="#9aaca2")
        canvas.create_line(left, bottom, right, bottom, fill="#9aaca2")
        canvas.create_text(left, h - 8, text="START", anchor="sw", fill=MUTED, font=("Helvetica", 7, "bold"))
        canvas.create_text(right, h - 8, text="FINISH", anchor="se", fill=MUTED, font=("Helvetica", 7, "bold"))
        total = (self.samples[-1]["s"] if self.samples else 1.0)
        if history:
            coords = []
            for s, value in history:
                x = left + clamp(s / max(total, 0.01), 0, 1) * (right - left)
                y = bottom - clamp((value - ymin) / max(1e-6, ymax - ymin), 0, 1) * (bottom - top)
                coords.extend((x, y))
            if len(coords) >= 4:
                canvas.create_line(*coords, fill=color, width=2, smooth=True, splinesteps=8)
            if cursor_s is not None:
                x = left + clamp(cursor_s / max(total, 0.01), 0, 1) * (right - left)
                canvas.create_line(x, top, x, bottom, fill=CORAL, dash=(3, 3))
                last = history[-1][1]
                y = bottom - clamp((last - ymin) / max(1e-6, ymax - ymin), 0, 1) * (bottom - top)
                canvas.create_oval(x - 4, y - 4, x + 4, y + 4, fill=color, outline="white", width=1)
        else:
            canvas.create_text((left + right) / 2, (top + bottom) / 2, text="Start a ride to see live data", fill=MUTED, font=("Helvetica", 9))

    def mainloop(self) -> None:
        self.root.mainloop()


def main() -> None:
    root = tk.Tk()
    CoasterApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
