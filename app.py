"""Curious Coordinates, a single-page NE 111 plot digitizer."""

import base64
import colorsys
import csv
import hashlib
import io
import math
import os
import re
import warnings
from dataclasses import dataclass, field
from html import escape as html_escape
from pathlib import Path

import pandas as pd
import streamlit as st
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError


st.set_page_config(page_title="Curious Coordinates", page_icon="🍌", layout="wide")

ANCHORS = ("X1", "X2", "Y1", "Y2")
ANCHOR_COLORS = ("#a83d2b", "#a83d2b", "#28675e", "#28675e")
SCALES = ("Linear", "Logarithmic")
STAGES = ("Load plot", "Calibrate axes", "Collect points")
PALETTE = ("#b2432d", "#236a5e", "#68539c", "#246691", "#a06015", "#894065")
IMAGE_EXTENSIONS = ("png", "jpg", "jpeg", "gif", "tif", "tiff", "bmp", "webp")
IMAGE_PIXEL_LIMIT = 36_000_000

APP_CSS = """
<style>
.stApp {
    background: #faf6ed;
    color: #29221b;
    font-family: "Trebuchet MS", system-ui, sans-serif;
    --text-color: #29221b;
    --background-color: #faf6ed;
    --secondary-background-color: #fffaf1;
    --primary-color: #9d381f;
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stMainBlockContainer"] {
    max-width: 1290px;
    padding-top: 3.15rem;
    padding-bottom: 2.7rem;
}
.stApp :is(h1, h2, h3, h4, p, label) { color: #29221b; }
.stApp :is(h1, h2, h3) {
    font-family: Georgia, "Times New Roman", serif;
    letter-spacing: -.035em;
}
.stApp p { line-height: 1.45; }
.hero {
    display: flex;
    position: relative;
    min-height: 142px;
    align-items: center;
    border: 1px solid #d7a130;
    border-radius: 18px;
    overflow: hidden;
    padding: 22px 30px;
    isolation: isolate;
    background-color: #f4c542;
    background-image:
        linear-gradient(90deg, #ffe18a 0%, #f7d164 49%, transparent 84%),
        linear-gradient(#a0641726 1px, transparent 1px),
        linear-gradient(90deg, #a0641726 1px, transparent 1px);
    background-size: auto, 22px 22px, 22px 22px;
}
.hero-copy { position: relative; z-index: 1; }
.course-tag {
    display: inline-block;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: .12em;
    text-transform: uppercase;
    color: #713821;
}
.hero h1 {
    font-size: clamp(2rem, 5.2vw, 4.05rem);
    font-weight: 700;
    margin: 0;
    padding: 2px 0 5px;
    line-height: 1.02;
    color: #332316;
}
.hero p {
    font-size: clamp(.88rem, 2vw, 1.06rem);
    margin: 0;
    color: #473319;
}
.hero-mascot {
    position: absolute;
    width: 275px;
    height: auto;
    right: 21px;
    bottom: -41px;
    pointer-events: none;
}
.stApp [data-testid="stVerticalBlockBorderWrapper"],
.stApp [data-testid="stLayoutWrapper"] > div[data-testid="stVerticalBlock"] {
    --border-color: #e6d9c2;
}
.stApp [data-testid="stVerticalBlock"][style*="border"] {
    background: #fffdf8;
}
.stApp button[kind="primary"] {
    background: #973d25;
    border-color: #973d25;
    color: #fffdf6;
}
.stApp button[kind="primary"] p { color: inherit; }
.stApp button[kind="primary"]:hover { background: #76311f; border-color: #76311f; }
.stApp button[kind="secondary"], .stApp button[kind="secondaryFormSubmit"] {
    background: #fffdf7;
    border-color: #dfd1b8;
    color: #3e2b1c;
}
.stApp button[kind="secondary"]:hover, .stApp button[kind="secondaryFormSubmit"]:hover {
    background: #fff1c5;
    border-color: #ad7530;
    color: #56381e;
}
.stApp button:focus-visible, .stApp input:focus-visible {
    outline: 2px solid #87501b;
    outline-offset: 2px;
}
.stApp [data-testid="stFileUploaderDropzone"] {
    background: #fff8e7;
    border: 1px dashed #c8ae7b;
}
.stApp [data-testid="stFileUploaderDropzoneInstructions"] { display: none; }
.st-key-steps { margin: 2px 0 4px; }
.st-key-steps button {
    min-height: 38px;
    border-radius: 9px;
    font-weight: 700;
}
.st-key-steps button[kind="primary"] {
    background: #f4ca53;
    border-color: #d4a935;
    color: #3b2b1c;
}
.st-key-steps button[kind="primary"]:hover { background: #ffe197; }
.panel-title {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    min-height: 31px;
}
.panel-title h2 {
    font-size: 1.6rem;
    margin: 0;
    padding: 0;
}
.plot-name {
    font: 600 11px ui-monospace, SFMono-Regular, Consolas, monospace;
    color: #644d38;
    overflow-wrap: anywhere;
    text-align: right;
}
.status-label {
    font-size: 12px;
    font-weight: 750;
    color: #385b4a;
    background: #e8f0e6;
    padding: 2px 8px;
    border-radius: 20px;
    white-space: nowrap;
}
.dataset-key {
    display: flex;
    flex-wrap: wrap;
    gap: 5px 15px;
    padding: 4px 0;
    font-size: 13px;
    color: #544234;
}
.dataset-key span { display: inline-flex; gap: 6px; align-items: center; overflow-wrap: anywhere; }
.dataset-key i { width: 9px; height: 9px; border-radius: 100%; flex: 0 0 9px; }
.dataset-key strong { color: #29221b; }
.stApp .points-link {
    color: #833a25;
    font-size: 13px;
    font-weight: 700;
    text-underline-offset: 3px;
}
.st-key-control_panel :is(h2,h3) { margin: 0; padding: 0; }
.st-key-control_panel [data-testid="stMarkdownContainer"] p { font-size: .9rem; }
.st-key-results_panel :is(h2,h3) { margin: 0; padding: 0; }
@media (max-width: 720px) {
    [data-testid="stMainBlockContainer"] { padding: 3rem 1rem 2rem; }
    .hero { min-height: 126px; padding: 16px; }
    .hero-mascot { width: 148px; right: -24px; bottom: -29px; opacity: .76; }
    .hero-copy { max-width: 74%; }
    .st-key-steps [data-testid="stHorizontalBlock"] { flex-wrap: nowrap; }
    .st-key-steps [data-testid="stColumn"] { flex: 1 1 0; min-width: 0; width: auto; }
    .st-key-steps button { padding: .28rem .45rem; }
    .st-key-steps button p { font-size: .82rem; }
    .st-key-workspace_row [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:has(.st-key-load_controls) {
        order: -1;
    }
}
@media (max-width: 390px) {
    .hero-copy { max-width: 83%; }
    .hero-mascot { right: -39px; opacity: .62; }
}
</style>
"""


@dataclass(frozen=True)
class PlotImage:
    name: str
    digest: str
    url: str
    width: int
    height: int
    note: str = ""


@dataclass
class Dataset:
    id: int
    name: str
    color: str
    points: list[tuple[float, float]] = field(default_factory=list)
    editor_version: int = 0


@dataclass
class Workspace:
    image: PlotImage
    stage: int = 0
    revision: int = 0
    anchors: list = field(default_factory=lambda: [None] * 4)
    values: list[str] = field(default_factory=lambda: [""] * 4)
    scales: list[str] = field(default_factory=lambda: ["Linear", "Linear"])
    labels: list[str] = field(default_factory=lambda: ["X", "Y"])
    target_anchor: int = 0
    datasets: list[Dataset] = field(default_factory=list)
    active_id: int = 0
    next_id: int = 1
    dataset_version: int = 0
    upload_token: str = ""
    upload_error: str = ""
    notice: str = ""

    @property
    def active(self) -> Dataset:
        return next(series for series in self.datasets if series.id == self.active_id)

    @property
    def image_key(self) -> str:
        return f"{self.image.digest}-{self.revision}"


def png_url(image: Image.Image) -> str:
    request = io.BytesIO()
    image.save(request, format="PNG")
    return "data:image/png;base64," + base64.b64encode(request.getvalue()).decode("ascii")

def _finite_number(value, description: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{description} must be a finite number.") from None
    if not math.isfinite(number):
        raise ValueError(f"{description} must be a finite number.")
    return number


@dataclass(frozen=True)
class _AxisValues:
    start: float
    end: float
    scaled_start: float
    scaled_end: float
    logarithmic: bool

    def from_fraction(self, fraction: float) -> float:
        if fraction == 0:
            return self.start
        if fraction == 1:
            return self.end

        span = self.scaled_end - self.scaled_start
        value = self.scaled_start + fraction * span
        if not math.isfinite(value):
            value = (1 - fraction) * self.scaled_start + fraction * self.scaled_end
        if self.logarithmic:
            try:
                value = 10.0 ** value
            except OverflowError:
                raise ValueError("This point is beyond the representable logarithmic range.") from None
            if value == 0:
                raise ValueError("This point is beyond the representable logarithmic range.")
        if not math.isfinite(value):
            raise ValueError("This point is beyond the representable axis range.")
        return value

    def to_fraction(self, value: float) -> float:
        value = _finite_number(value, "Coordinate")
        if self.logarithmic and value <= 0:
            raise ValueError("Logarithmic coordinates must be greater than zero.")
        scaled = math.log10(value) if self.logarithmic else value
        numerator = scaled - self.scaled_start
        span = self.scaled_end - self.scaled_start
        if not math.isfinite(numerator) or not math.isfinite(span):
            # Halve before subtracting when a difference of finite values overflows.
            numerator = scaled / 2 - self.scaled_start / 2
            span = self.scaled_end / 2 - self.scaled_start / 2
        if span == 0:
            raise ValueError("This coordinate is beyond the representable axis range.")
        fraction = numerator / span
        if not math.isfinite(fraction):
            raise ValueError("This coordinate is beyond the representable axis range.")
        return fraction


def _axis_values(start, end, scale: str, axis: str) -> _AxisValues:
    start = _finite_number(start, f"{axis}1 value")
    end = _finite_number(end, f"{axis}2 value")
    if scale not in ("Linear", "Logarithmic"):
        raise ValueError(f"Choose a linear or logarithmic scale for the {axis} axis.")

    logarithmic = scale == "Logarithmic"
    if logarithmic and (start <= 0 or end <= 0):
        raise ValueError(f"Both {axis}-axis values must be positive for a logarithmic scale.")
    scaled_start = math.log10(start) if logarithmic else start
    scaled_end = math.log10(end) if logarithmic else end
    if scaled_start == scaled_end:
        raise ValueError(f"Choose two distinct, well-separated {axis}-axis values.")
    return _AxisValues(start, end, scaled_start, scaled_end, logarithmic)


def _cross(first: tuple[float, float], second: tuple[float, float]) -> float:
    return first[0] * second[1] - first[1] * second[0]


def _offset(point: tuple[float, float], origin: tuple[float, float]) -> tuple[float, float]:
    return point[0] - origin[0], point[1] - origin[1]


def _axis_direction(start: tuple[float, float], end: tuple[float, float], axis: str):
    dx, dy = _offset(end, start)
    length = math.hypot(dx, dy)
    if length == 0 or not math.isfinite(length):
        raise ValueError(f"Click two distinct positions on the {axis} axis.")
    return (dx / length, dy / length), length


@dataclass(frozen=True)
class Calibration:
    x_origin: tuple[float, float]
    y_origin: tuple[float, float]
    x_direction: tuple[float, float]
    y_direction: tuple[float, float]
    x_length: float
    y_length: float
    determinant: float
    y_offset: float
    x_values: _AxisValues
    y_values: _AxisValues

    def to_data(self, x: float, y: float) -> tuple[float, float]:
        point = _finite_number(x, "Image X"), _finite_number(y, "Image Y")
        # The other axis supplies the projection direction, including for skewed images.
        x_fraction = _cross(_offset(point, self.x_origin), self.y_direction)
        x_fraction = x_fraction / self.x_length / self.determinant
        y_fraction = _cross(self.x_direction, _offset(point, self.y_origin))
        y_fraction = y_fraction / self.y_length / self.determinant
        return self.x_values.from_fraction(x_fraction), self.y_values.from_fraction(y_fraction)

    def to_pixel(self, x: float, y: float) -> tuple[float, float]:
        x_distance = self.x_values.to_fraction(x) * self.x_length
        y_distance = self.y_values.to_fraction(y) * self.y_length + self.y_offset
        image_x = self.x_origin[0] + x_distance * self.x_direction[0] + y_distance * self.y_direction[0]
        image_y = self.x_origin[1] + x_distance * self.x_direction[1] + y_distance * self.y_direction[1]
        if not math.isfinite(image_x) or not math.isfinite(image_y):
            raise ValueError("These coordinates are beyond the representable image range.")
        return image_x, image_y


def create_calibration(anchors: list[dict], values: list[float], scales: tuple[str, str]) -> Calibration:
    """Build a Cartesian calibration from X1, X2, Y1, and Y2 image points."""
    if len(anchors) != 4 or len(values) != 4 or len(scales) != 2:
        raise ValueError("Set four calibration points, their values, and both axis scales.")

    pixels = []
    for label, anchor in zip(("X1", "X2", "Y1", "Y2"), anchors):
        try:
            x, y = anchor["x"], anchor["y"]
        except (KeyError, TypeError):
            raise ValueError(f"Click a position for {label} on the image.") from None
        pixels.append((_finite_number(x, f"{label} image X"), _finite_number(y, f"{label} image Y")))
    x_origin, x_end, y_origin, y_end = pixels
    x_direction, x_length = _axis_direction(x_origin, x_end, "X")
    y_direction, y_length = _axis_direction(y_origin, y_end, "Y")
    determinant = _cross(x_direction, y_direction)
    if abs(determinant) < 0.001:
        raise ValueError("The selected axes are nearly parallel. Check the four positions.")
    y_offset = _cross(x_direction, _offset(y_origin, x_origin)) / determinant
    if not math.isfinite(y_offset):
        raise ValueError("The selected positions are too far apart to calibrate.")

    return Calibration(
        x_origin=x_origin,
        y_origin=y_origin,
        x_direction=x_direction,
        y_direction=y_direction,
        x_length=x_length,
        y_length=y_length,
        determinant=determinant,
        y_offset=y_offset,
        x_values=_axis_values(values[0], values[1], scales[0], "X"),
        y_values=_axis_values(values[2], values[3], scales[1], "Y"),
    )

def mascot_url() -> str:
    """Draw an original field-guide mascot and return its transparent PNG."""
    scale = 3
    image = Image.new("RGBA", (430 * scale, 308 * scale))
    ink = "#3a251a"
    brown = "#794927"
    sun = "#f8c840"
    cream = "#ffe3aa"
    rust = "#9f3b2b"
    draw = ImageDraw.Draw(image)

    def scaled(points):
        return [(round(x * scale), round(y * scale)) for x, y in points]

    def ellipse(box, fill, outline=None, width=1):
        draw.ellipse(
            tuple(round(value * scale) for value in box),
            fill=fill,
            outline=outline,
            width=width * scale,
        )

    def line(points, color=ink, width=2):
        draw.line(scaled(points), fill=color, width=width * scale, joint="curve")

    def path(start, curves, fill=None, outline=ink, width=3):
        points = [start]
        for c1x, c1y, c2x, c2y, end_x, end_y in curves:
            start_x, start_y = points[-1]
            for step in range(1, 19):
                t = step / 18
                u = 1 - t
                points.append(
                    (
                        u**3 * start_x + 3 * u**2 * t * c1x + 3 * u * t**2 * c2x + t**3 * end_x,
                        u**3 * start_y + 3 * u**2 * t * c1y + 3 * u * t**2 * c2y + t**3 * end_y,
                    )
                )
        if fill:
            draw.polygon(scaled(points), fill=fill)
        if outline:
            line(points, outline, width)

    def glint(x, y, size):
        path(
            (x - size, y),
            [
                (x - size / 3, y - 1, x - 1, y - size / 3, x, y - size),
                (x + 1, y - size / 3, x + size / 3, y - 1, x + size, y),
                (x + size / 3, y + 1, x + 1, y + size / 3, x, y + size),
                (x - 1, y + size / 3, x - size / 3, y + 1, x - size, y),
            ],
            cream,
            None,
        )

    # Paper ground and a looping tail silhouette.
    ellipse((62, 271, 385, 291), "#e2a440")
    tail = [
        (66, 266, 35, 242, 36, 211),
        (37, 184, 67, 175, 76, 193),
        (83, 210, 66, 224, 59, 209),
    ]
    path((143, 244), tail, outline=ink, width=18)
    path((143, 244), tail, outline=brown, width=12)
    ellipse((53, 203, 65, 215), brown)

    # The chart is tilted slightly, with a red pencil line and visible data points.
    chart = [(267, 156), (392, 144), (404, 259), (280, 273), (267, 156)]
    draw.polygon(scaled([(x + 4, y + 5) for x, y in chart]), fill="#b7792d")
    draw.polygon(scaled(chart), fill="#fff4d3")
    line(chart, ink, 3)
    for left, right in [
        ((291, 224), (384, 215)),
        ((289, 204), (382, 195)),
        ((287, 184), (380, 175)),
        ((314, 166), (322, 248)),
        ((335, 164), (343, 246)),
        ((356, 162), (364, 244)),
    ]:
        line([left, right], "#dfc88d", 1)
    line([(285, 171), (293, 251), (389, 241)], ink, 2)
    samples = [(301, 239), (320, 226), (344, 224), (360, 200), (378, 186)]
    line(samples, rust, 3)
    for x, y in samples:
        ellipse((x - 4, y - 4, x + 4, y + 4), rust, "#fff4d3", 1)

    # One planted foot and a small rounded body.
    path(
        (189, 249),
        [
            (212, 245, 226, 254, 234, 265),
            (249, 264, 260, 271, 254, 278),
            (246, 287, 208, 280, 191, 277),
            (181, 271, 180, 256, 189, 249),
        ],
        brown,
    )
    path(
        (129, 194),
        [
            (151, 174, 207, 185, 222, 215),
            (237, 250, 218, 277, 176, 281),
            (137, 286, 101, 271, 101, 245),
            (100, 226, 111, 209, 129, 194),
        ],
        brown,
    )
    ellipse((127, 214, 204, 274), "#c98a58")
    path(
        (126, 249),
        [
            (107, 248, 96, 258, 99, 270),
            (84, 272, 84, 284, 104, 286),
            (125, 288, 149, 285, 153, 274),
            (156, 265, 145, 252, 126, 249),
        ],
        brown,
    )
    line([(99, 276), (99, 282)], ink)
    line([(108, 276), (108, 283)], ink)

    # A reaching arm links the character's gaze and the plotted point.
    path(
        (197, 202),
        [
            (224, 201, 247, 215, 268, 212),
            (277, 209, 284, 205, 292, 207),
            (298, 209, 298, 216, 290, 218),
            (281, 222, 284, 228, 274, 230),
            (244, 240, 218, 231, 199, 226),
        ],
        brown,
    )
    path((263, 214), [(266, 219, 269, 223, 273, 228)], outline="#aa6a3d", width=2)
    path((281, 215), [(286, 213, 288, 214, 291, 215)], outline=ink, width=1)

    # Face, large ears and the yellow field hat.
    ellipse((100, 116, 156, 174), brown, ink, 3)
    ellipse((107, 124, 148, 165), "#d19a6a", ink, 2)
    ellipse((210, 111, 258, 161), brown, ink, 3)
    ellipse((220, 119, 251, 153), "#d19a6a", ink, 2)
    path(
        (114, 124),
        [
            (119, 93, 144, 76, 175, 77),
            (205, 77, 230, 91, 240, 115),
            (249, 136, 248, 165, 236, 186),
            (225, 205, 200, 214, 172, 211),
            (141, 209, 120, 194, 114, 178),
            (106, 158, 108, 142, 114, 124),
        ],
        brown,
    )
    path(
        (126, 152),
        [
            (129, 127, 140, 115, 154, 117),
            (168, 117, 174, 130, 177, 137),
            (180, 126, 187, 113, 201, 113),
            (215, 113, 224, 125, 225, 144),
            (229, 153, 243, 160, 239, 176),
            (233, 198, 197, 205, 176, 202),
            (153, 201, 130, 192, 123, 178),
            (118, 168, 121, 162, 126, 152),
        ],
        cream,
        "#55321e",
        2,
    )
    path((143, 132), [(146, 127, 152, 126, 158, 129)], outline=ink, width=2)
    path((192, 127), [(196, 123, 204, 123, 208, 127)], outline=ink, width=2)
    ellipse((150, 139, 164, 157), "#fff8db", ink, 1)
    ellipse((194, 136, 208, 154), "#fff8db", ink, 1)
    ellipse((155, 143, 164, 155), ink)
    ellipse((199, 140, 208, 152), ink)
    ellipse((158, 143, 160.5, 145.5), "#fff8db")
    ellipse((202, 140, 204.5, 142.5), "#fff8db")
    ellipse((176, 157, 181, 161), ink)
    ellipse((184, 156, 189, 160), ink)
    ellipse((135, 164, 149, 171), "#df9d82")
    ellipse((215, 160, 230, 168), "#df9d82")
    path((158, 174), [(172, 189, 194, 188, 210, 172)], outline=ink, width=2)
    path((174, 191), [(182, 193, 189, 192, 194, 190)], outline="#bd885e", width=2)
    path(
        (120, 100),
        [
            (119, 97, 125, 89, 132, 86),
            (129, 70, 125, 43, 131, 39),
            (149, 31, 174, 26, 194, 29),
            (207, 30, 218, 60, 219, 68),
            (241, 64, 250, 66, 251, 73),
            (248, 82, 215, 90, 192, 97),
            (169, 105, 131, 111, 120, 100),
        ],
        sun,
    )
    path(
        (130, 75),
        [
            (152, 79, 192, 71, 216, 60),
            (217, 64, 218, 66, 219, 71),
            (200, 81, 158, 90, 132, 87),
            (131, 84, 131, 79, 130, 75),
        ],
        rust,
        ink,
        2,
    )
    path((139, 43), [(154, 38, 173, 35, 188, 35)], outline="#fff2a0", width=3)

    # A banana and two small highlights frame the illustration.
    path(
        (303, 83),
        [
            (326, 119, 365, 103, 377, 75),
            (382, 73, 385, 76, 385, 79),
            (382, 115, 344, 144, 313, 119),
            (301, 109, 297, 94, 298, 88),
            (298, 84, 300, 83, 303, 83),
        ],
        "#ffdf5d",
    )
    path((303, 89), [(323, 132, 365, 110, 379, 80)], outline="#bd7a2e", width=2)
    line([(379, 76), (382, 69), (387, 70), (386, 77)], ink, 2)
    glint(74, 126, 10)
    glint(354, 54, 9)
    ellipse((91, 99, 98, 106), "#fff1b1")
    ellipse((362, 125, 368, 131), "#fff1b1")

    return png_url(image.resize((430, 308), Image.Resampling.LANCZOS))

PLOT_CANVAS_HTML = """
<div class="plot-workbench">
  <div class="plot-tools" role="group" aria-label="Plot canvas tools">
    <div class="plot-control-set">
      <button type="button" data-action="out" aria-label="Zoom out" title="Zoom out (−)">−</button>
      <span class="plot-zoom" aria-label="Zoom level">100%</span>
      <button type="button" data-action="in" aria-label="Zoom in" title="Zoom in (+)">+</button>
      <button type="button" data-action="fit" title="Fit the whole plot (0)">Fit</button>
    </div>
    <button type="button" data-action="pan" aria-pressed="false" title="Pan the plot (or hold Space and drag)">Pan</button>
    <span class="plot-size"></span>
  </div>
  <div class="plot-stage">
    <canvas tabindex="0" aria-label="Interactive plot image" aria-describedby="plot-keys">
      Use a browser with canvas support to select positions in your plot.
    </canvas>
    <p class="plot-load-message" hidden></p>
  </div>
  <div class="plot-footer">
    <span class="plot-prompt"></span>
    <span class="plot-position" aria-label="Pixel coordinates"></span>
  </div>
  <span class="plot-visually-hidden" id="plot-keys">
    Move the crosshair with the arrow keys. Hold Shift to move ten pixels.
    Press Enter to select the position. Use plus and minus to zoom, or zero to fit.
  </span>
</div>
"""

PLOT_CANVAS_CSS = """
:host {
  display: block;
  font-family: var(--st-font, sans-serif);
}
.plot-workbench {
  overflow: hidden;
  border: 1px solid #dcd1bd;
  border-radius: 14px;
  color: #29221b;
  background: #fffaf0;
}
.plot-tools, .plot-footer {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 8px 12px;
}
.plot-tools {
  border-bottom: 1px solid #e6dcc9;
}
.plot-control-set {
  display: flex;
  align-items: center;
  gap: 4px;
}
.plot-tools button {
  appearance: none;
  box-sizing: border-box;
  min-width: 33px;
  min-height: 32px;
  padding: 2px 9px;
  display: inline-grid;
  place-items: center;
  border: 1px solid #ded3bf;
  border-radius: 7px;
  background: #fffdf7;
  color: #29221b;
  font: inherit;
  font-size: 14px;
  line-height: 20px;
  cursor: pointer;
}
.plot-tools button[aria-pressed="true"] {
  background: #f4c542;
  border-color: #d4a524;
}
.plot-tools button:hover:not(:disabled) {
  background: #fff0b9;
}
.plot-tools button:disabled {
  opacity: .45;
  cursor: default;
}
.plot-tools button:focus-visible {
  outline: 2px solid #895c09;
  outline-offset: 2px;
}
.plot-zoom, .plot-size, .plot-position {
  font-family: ui-monospace, "SFMono-Regular", Consolas, monospace;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  font-size: 11px;
}
.plot-zoom {
  min-width: 43px;
  text-align: center;
}
.plot-size, .plot-position {
  margin-left: auto;
}
.plot-stage {
  position: relative;
  height: clamp(300px, 57vh, 530px);
  background-color: #f3ebdc;
  background-image: radial-gradient(#d6c9af 1px, transparent 1px);
  background-size: 16px 16px;
}
.plot-stage canvas {
  display: block;
  width: 100%;
  height: 100%;
  outline: none;
  touch-action: pan-y pinch-zoom;
}
.plot-stage canvas:focus-visible {
  outline: 2px solid #8f631d;
  outline-offset: -4px;
}
.plot-stage canvas[data-cursor="pick"] { cursor: crosshair; }
.plot-stage canvas[data-cursor="pan"] { cursor: grab; touch-action: none; }
.plot-stage canvas[data-cursor="drag"] { cursor: grabbing; touch-action: none; }
.plot-stage canvas[data-cursor="wait"] { cursor: progress; }
.plot-load-message {
  position: absolute;
  inset: 0;
  margin: auto;
  height: fit-content;
  padding: 12px;
  text-align: center;
  pointer-events: none;
}
.plot-footer {
  min-height: 18px;
  border-top: 1px solid #e6dcc9;
  color: #654f34;
  font-size: 12px;
}
.plot-visually-hidden {
  position: absolute;
  overflow: hidden;
  clip-path: inset(50%);
  width: 1px;
  height: 1px;
  white-space: nowrap;
}
"""

PLOT_CANVAS_JS = r"""
const plotViews = new WeakMap();
const MIN_ZOOM = 1;
const MAX_ZOOM = 20;
const ZOOM_STEP = 1.35;

function clamp(value, minimum, maximum) {
  return Math.min(Math.max(value, minimum), maximum);
}

function plotColor(value, fallback) {
  return /^#[0-9a-f]{6}$/i.test(value) ? value : fallback;
}

function createPlotView(workbench) {
  const canvas = workbench.querySelector("canvas");
  const context = canvas.getContext("2d");
  const zoomLabel = workbench.querySelector(".plot-zoom");
  const sizeLabel = workbench.querySelector(".plot-size");
  const prompt = workbench.querySelector(".plot-prompt");
  const position = workbench.querySelector(".plot-position");
  const loadMessage = workbench.querySelector(".plot-load-message");
  const zoomOut = workbench.querySelector('[data-action="out"]');
  const zoomIn = workbench.querySelector('[data-action="in"]');
  const fitButton = workbench.querySelector('[data-action="fit"]');
  const panButton = workbench.querySelector('[data-action="pan"]');
  const listeners = new AbortController();
  const surface = { width: 0, height: 0 };
  let data;
  let send;
  let source;
  let zoom = MIN_ZOOM;
  let centerX = 0;
  let centerY = 0;
  let panEnabled = false;
  let spaceHeld = false;
  let gesture;
  let crosshair;
  let pending;
  let pendingTimer;
  let frame = 0;

  function on(element, type, listener, options) {
    element.addEventListener(type, listener, { ...options, signal: listeners.signal });
  }

  function geometry() {
    const pad = Math.min(20, surface.width / 16, surface.height / 16);
    const fitScale = Math.min(
      (surface.width - 2 * pad) / data.width,
      (surface.height - 2 * pad) / data.height,
    );
    const scale = Math.max(0.001, fitScale * zoom);
    return {
      scale,
      x: surface.width / 2 - centerX * scale,
      y: surface.height / 2 - centerY * scale,
    };
  }

  function constrainCenter() {
    const { scale } = geometry();
    const leftLimit = Math.min(data.width / 2, surface.width / (2 * scale));
    const topLimit = Math.min(data.height / 2, surface.height / (2 * scale));
    centerX = clamp(centerX, leftLimit, data.width - leftLimit);
    centerY = clamp(centerY, topLimit, data.height - topLimit);
  }

  function imagePosition(screen, allowOutside = false) {
    const view = geometry();
    const x = (screen.x - view.x) / view.scale;
    const y = (screen.y - view.y) / view.scale;
    if (!allowOutside && (x < 0 || x >= data.width || y < 0 || y >= data.height)) {
      return undefined;
    }
    return { x, y };
  }

  function screenPosition(point, view) {
    return {
      x: view.x + point.x * view.scale,
      y: view.y + point.y * view.scale,
    };
  }

  function pointerPosition(event) {
    const bounds = canvas.getBoundingClientRect();
    return { x: event.clientX - bounds.left, y: event.clientY - bounds.top };
  }

  function updateControls() {
    const ready = source?.complete && source.naturalWidth > 0;
    zoomLabel.textContent = `${Math.round(zoom * 100)}%`;
    zoomOut.disabled = !ready || zoom <= MIN_ZOOM;
    zoomIn.disabled = !ready || zoom >= MAX_ZOOM;
    fitButton.disabled = !ready;
    panButton.disabled = !ready;
    panButton.setAttribute("aria-pressed", String(panEnabled));
    canvas.dataset.cursor = "default";
    if (gesture?.pan) {
      canvas.dataset.cursor = "drag";
    } else if (panEnabled || spaceHeld) {
      canvas.dataset.cursor = "pan";
    } else if (pending) {
      canvas.dataset.cursor = "wait";
    } else if (data.mode !== "view" && ready) {
      canvas.dataset.cursor = "pick";
    }
    const coordinates = crosshair && {
      x: clamp(crosshair.x, 0, data.width - 1),
      y: clamp(crosshair.y, 0, data.height - 1),
    };
    position.textContent = coordinates
      ? `x ${coordinates.x.toFixed(1)}  y ${coordinates.y.toFixed(1)} px`
      : "";
  }

  function drawPoint(point, view) {
    const { x, y } = screenPosition(point, view);
    if (x < -10 || y < -10 || x > surface.width + 10 || y > surface.height + 10) {
      return;
    }
    context.beginPath();
    context.arc(x, y, point.active ? 4.5 : 3.25, 0, 2 * Math.PI);
    context.fillStyle = plotColor(point.color, "#a14030");
    context.strokeStyle = "#fffdf6";
    context.lineWidth = point.active ? 1.7 : 1.25;
    context.globalAlpha = point.active ? 1 : 0.72;
    context.fill();
    context.stroke();
    context.globalAlpha = 1;
  }

  function drawAnchor(anchor, view) {
    const { x, y } = screenPosition(anchor, view);
    if (x < -55 || y < -35 || x > surface.width + 55 || y > surface.height + 35) {
      return;
    }
    context.fillStyle = plotColor(anchor.color, "#a14030");
    context.strokeStyle = "#fffdf6";
    context.lineWidth = 1.8;
    context.beginPath();
    context.moveTo(x, y - 7);
    context.lineTo(x + 7, y);
    context.lineTo(x, y + 7);
    context.lineTo(x - 7, y);
    context.closePath();
    context.fill();
    context.stroke();

    const label = String(anchor.label ?? "");
    if (label) {
      context.font = "700 11px system-ui, sans-serif";
      const labelX = x + context.measureText(label).width + 15 <= surface.width
        ? x + 10
        : Math.max(1, x - context.measureText(label).width - 10);
      const labelY = Math.max(12, y - 9);
      context.lineWidth = 3;
      context.strokeText(label, labelX, labelY);
      context.fillStyle = "#29221b";
      context.fillText(label, labelX, labelY);
    }
  }

  function drawCrosshair(view) {
    if (!crosshair || data.mode === "view" || panEnabled || spaceHeld || gesture?.pan) {
      return;
    }
    const { x, y } = screenPosition(crosshair, view);
    context.save();
    context.beginPath();
    context.rect(view.x, view.y, data.width * view.scale, data.height * view.scale);
    context.clip();
    context.beginPath();
    context.moveTo(view.x, y);
    context.lineTo(view.x + data.width * view.scale, y);
    context.moveTo(x, view.y);
    context.lineTo(x, view.y + data.height * view.scale);
    context.strokeStyle = "#fffdf6";
    context.lineWidth = 2.5;
    context.setLineDash([4, 5]);
    context.stroke();
    context.strokeStyle = "rgba(53, 44, 32, .7)";
    context.lineWidth = 1;
    context.stroke();
    context.setLineDash([]);
    context.beginPath();
    context.arc(x, y, 3.5, 0, 2 * Math.PI);
    context.stroke();
    context.restore();
  }

  function draw() {
    frame = 0;
    const { width, height } = canvas.getBoundingClientRect();
    if (!data || !width || !height) {
      return;
    }
    const resized = width !== surface.width || height !== surface.height;
    surface.width = width;
    surface.height = height;
    if (resized) {
      constrainCenter();
    }
    updateControls();
    const density = Math.min(2, window.devicePixelRatio || 1);
    const pixelWidth = Math.round(width * density);
    const pixelHeight = Math.round(height * density);
    if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
      canvas.width = pixelWidth;
      canvas.height = pixelHeight;
    }
    context.setTransform(pixelWidth / width, 0, 0, pixelHeight / height, 0, 0);
    context.clearRect(0, 0, width, height);
    if (!source?.complete || !source.naturalWidth) {
      return;
    }
    const view = geometry();
    const plotWidth = data.width * view.scale;
    const plotHeight = data.height * view.scale;
    context.fillStyle = "#fff";
    context.fillRect(view.x, view.y, plotWidth, plotHeight);
    context.imageSmoothingEnabled = view.scale < 2;
    context.drawImage(source, view.x, view.y, plotWidth, plotHeight);
    context.strokeStyle = "rgba(89, 69, 39, .26)";
    context.lineWidth = 1;
    context.strokeRect(view.x, view.y, plotWidth, plotHeight);

    data.points.forEach(point => {
      if (!point.active) drawPoint(point, view);
    });
    data.points.forEach(point => {
      if (point.active) drawPoint(point, view);
    });
    data.anchors.forEach(anchor => drawAnchor(anchor, view));
    drawCrosshair(view);
  }

  function scheduleDraw() {
    if (!frame) frame = requestAnimationFrame(draw);
  }

  function resetView() {
    zoom = MIN_ZOOM;
    centerX = data.width / 2;
    centerY = data.height / 2;
    scheduleDraw();
  }

  function changeZoom(nextZoom, anchor) {
    const target = anchor ?? { x: surface.width / 2, y: surface.height / 2 };
    const imageAnchor = imagePosition(target, true);
    zoom = clamp(nextZoom, MIN_ZOOM, MAX_ZOOM);
    const { scale } = geometry();
    centerX = imageAnchor.x - (target.x - surface.width / 2) / scale;
    centerY = imageAnchor.y - (target.y - surface.height / 2) / scale;
    constrainCenter();
    scheduleDraw();
  }

  function clearPending() {
    pending = undefined;
    clearTimeout(pendingTimer);
    scheduleDraw();
  }

  function select(point) {
    if (!point || data.mode === "view" || pending || !source?.naturalWidth) {
      return;
    }
    pending = globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random()}`;
    const payload = {
      x: clamp(point.x, 0, data.width - 1),
      y: clamp(point.y, 0, data.height - 1),
      image_key: data.image_key,
      mode: data.mode,
      event_id: pending,
    };
    pendingTimer = setTimeout(clearPending, 4000);
    scheduleDraw();
    send("pick", payload);
  }

  on(zoomOut, "click", () => changeZoom(zoom / ZOOM_STEP, crosshair && screenPosition(crosshair, geometry())));
  on(zoomIn, "click", () => changeZoom(zoom * ZOOM_STEP, crosshair && screenPosition(crosshair, geometry())));
  on(fitButton, "click", resetView);
  on(panButton, "click", () => {
    panEnabled = !panEnabled;
    scheduleDraw();
  });

  on(canvas, "pointerdown", event => {
    if (gesture || !source?.naturalWidth || (event.button !== 0 && event.button !== 1)) {
      return;
    }
    canvas.focus({ preventScroll: true });
    gesture = {
      id: event.pointerId,
      origin: pointerPosition(event),
      centerX,
      centerY,
      pan: spaceHeld || panEnabled || event.button === 1,
      moved: false,
    };
    canvas.setPointerCapture(event.pointerId);
    scheduleDraw();
  });

  on(canvas, "pointermove", event => {
    const current = pointerPosition(event);
    if (gesture?.id === event.pointerId) {
      const dx = current.x - gesture.origin.x;
      const dy = current.y - gesture.origin.y;
      gesture.moved ||= Math.hypot(dx, dy) > 5;
      if (gesture.pan) {
        const { scale } = geometry();
        centerX = gesture.centerX - dx / scale;
        centerY = gesture.centerY - dy / scale;
        constrainCenter();
      }
    }
    crosshair = imagePosition(current);
    scheduleDraw();
  });

  on(canvas, "pointerup", event => {
    if (gesture?.id !== event.pointerId) return;
    const current = pointerPosition(event);
    gesture.moved ||= Math.hypot(current.x - gesture.origin.x, current.y - gesture.origin.y) > 5;
    if (!gesture.pan && !gesture.moved) {
      crosshair = imagePosition(current);
      select(crosshair);
    }
    gesture = undefined;
    scheduleDraw();
  });

  on(canvas, "lostpointercapture", () => {
    gesture = undefined;
    scheduleDraw();
  });

  on(canvas, "pointerleave", () => {
    if (!gesture) {
      crosshair = undefined;
      scheduleDraw();
    }
  });

  on(canvas, "wheel", event => {
    const root = canvas.getRootNode();
    if (!source?.naturalWidth || (root.activeElement !== canvas && !event.ctrlKey && !event.metaKey)) {
      return;
    }
    event.preventDefault();
    const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? surface.height : 1;
    const amount = clamp(event.deltaY * unit, -200, 200);
    const target = pointerPosition(event);
    changeZoom(zoom * Math.exp(-amount * 0.0035), target);
    crosshair = imagePosition(target);
  }, { passive: false });

  const movements = {
    ArrowLeft: [-1, 0],
    ArrowRight: [1, 0],
    ArrowUp: [0, -1],
    ArrowDown: [0, 1],
  };
  on(canvas, "keydown", event => {
    if (!source?.naturalWidth) return;
    const direction = movements[event.key];
    if (direction) {
      event.preventDefault();
      const step = event.shiftKey ? 10 : 1;
      if (panEnabled || spaceHeld || data.mode === "view") {
        const distance = event.shiftKey ? 100 : 25;
        const { scale } = geometry();
        centerX += direction[0] * distance / scale;
        centerY += direction[1] * distance / scale;
        constrainCenter();
      } else {
        const current = crosshair ?? { x: Math.round(centerX), y: Math.round(centerY) };
        crosshair = {
          x: clamp(current.x + direction[0] * step, 0, data.width - 1),
          y: clamp(current.y + direction[1] * step, 0, data.height - 1),
        };
        const view = geometry();
        const screen = screenPosition(crosshair, view);
        const edge = 18;
        centerX += (screen.x - clamp(screen.x, edge, surface.width - edge)) / view.scale;
        centerY += (screen.y - clamp(screen.y, edge, surface.height - edge)) / view.scale;
        constrainCenter();
      }
      scheduleDraw();
    } else if (event.key === "Enter") {
      event.preventDefault();
      if (!event.repeat && !panEnabled && !spaceHeld) {
        select(crosshair ?? { x: Math.round(centerX), y: Math.round(centerY) });
      }
    } else if (event.key === " ") {
      event.preventDefault();
      spaceHeld = true;
      scheduleDraw();
    } else if (["+", "=", "-", "0"].includes(event.key)) {
      event.preventDefault();
      if (event.key === "0") {
        resetView();
      } else {
        const factor = event.key === "-" ? 1 / ZOOM_STEP : ZOOM_STEP;
        changeZoom(zoom * factor, crosshair && screenPosition(crosshair, geometry()));
      }
    }
  });

  on(canvas, "keyup", event => {
    if (event.key === " ") {
      spaceHeld = false;
      scheduleDraw();
    }
  });
  on(canvas, "blur", () => {
    spaceHeld = false;
    scheduleDraw();
  });

  const resizeObserver = new ResizeObserver(scheduleDraw);
  resizeObserver.observe(canvas);

  return {
    workbench,
    revision: 0,
    update(nextData, setTriggerValue) {
      const changedImage = data?.image_key !== nextData.image_key || data?.image_url !== nextData.image_url;
      data = nextData;
      send = setTriggerValue;
      if (pending === data.ack) clearPending();
      if (changedImage) {
        clearPending();
        crosshair = undefined;
        panEnabled = false;
        resetView();
        loadMessage.hidden = false;
        loadMessage.textContent = "Loading plot…";
        const image = new Image();
        source = image;
        on(image, "load", () => {
          if (source !== image) return;
          loadMessage.hidden = true;
          scheduleDraw();
        });
        on(image, "error", () => {
          if (source !== image) return;
          loadMessage.hidden = false;
          loadMessage.textContent = "The plot image could not be displayed.";
          scheduleDraw();
        });
        image.src = data.image_url;
      }
      sizeLabel.textContent = `${data.width} × ${data.height} px`;
      prompt.textContent = data.prompt;
      scheduleDraw();
    },
    destroy() {
      listeners.abort();
      resizeObserver.disconnect();
      cancelAnimationFrame(frame);
      clearTimeout(pendingTimer);
    },
  };
}

export default function ({ parentElement, data, setTriggerValue }) {
  const workbench = parentElement.querySelector(".plot-workbench");
  if (!workbench || !data) return undefined;
  let view = plotViews.get(parentElement);
  if (view?.workbench !== workbench) {
    view?.destroy();
    view = createPlotView(workbench);
    plotViews.set(parentElement, view);
  }
  const revision = ++view.revision;
  view.update(data, setTriggerValue);
  return () => {
    if (revision === view.revision) {
      view.destroy();
      if (plotViews.get(parentElement) === view) plotViews.delete(parentElement);
    }
  };
}
"""

PLOT_CANVAS_WIDGET = st.components.v2.component(
    "plot_digitizer_canvas",
    html=PLOT_CANVAS_HTML,
    css=PLOT_CANVAS_CSS,
    js=PLOT_CANVAS_JS,
)


def render_plot_canvas(
    image_url: str,
    width: int,
    height: int,
    anchors: list[dict],
    points: list[dict],
    mode: str,
    image_key: str,
    *,
    on_pick=None,
    prompt: str | None = None,
) -> dict | None:
    """Show the plot at its native coordinate scale and return a new point."""
    widget_key = "plot_digitizer_canvas"
    ack_key = "_plot_digitizer_canvas_ack"

    def acknowledge_pick():
        widget = st.session_state.get(widget_key, {})
        event = widget.get("pick")
        if not isinstance(event, dict) or not event.get("event_id"):
            return
        if event["event_id"] == st.session_state.get(ack_key):
            return
        st.session_state[ack_key] = event["event_id"]
        if on_pick and event.get("image_key") == image_key and event.get("mode") == mode:
            on_pick(event)

    if prompt is None:
        prompt = {
            "calibrate": "Click a reference point on the plot.",
            "digitize": "Click the plot to add a data point.",
            "view": "Use the zoom controls to inspect the plot.",
        }[mode]
    result = PLOT_CANVAS_WIDGET(
        key=widget_key,
        data={
            "image_url": image_url,
            "width": width,
            "height": height,
            "anchors": anchors,
            "points": points,
            "mode": mode,
            "image_key": image_key,
            "ack": st.session_state.get(ack_key),
            "prompt": prompt,
        },
        on_pick_change=acknowledge_pick,
    )
    event = result.get("pick")
    if (
        isinstance(event, dict)
        and event.get("image_key") == image_key
        and event.get("mode") == mode
    ):
        return event
    return None

DEMO_NAME = "Banana ripening trial"
DEMO_SIZE = (1140, 700)
DEMO_BOUNDS = (138, 136, 1070, 595)
DEMO_DATA = (
    ("In the sun", ((1, 2), (2, 3.5), (3, 5.1), (4, 6.8), (5, 8.6), (6, 9.8), (7, 10.7))),
    ("In the shade", ((1, 1.3), (2, 2.1), (3, 2.7), (4, 3.9), (5, 4.6), (6, 5.4), (7, 6.2))),
)


def demo_pixel(x: float, y: float) -> tuple[float, float]:
    left, top, right, bottom = DEMO_BOUNDS
    return left + x * (right - left) / 8, bottom - y * (bottom - top) / 12


def plot_font(size: int, *, bold: bool = False):
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


@st.cache_data(show_spinner=False)
def sample_plot_url() -> str:
    image = Image.new("RGB", DEMO_SIZE, "#fffdf7")
    draw = ImageDraw.Draw(image)
    ink = "#3a2f25"
    draw.text((55, 42), DEMO_NAME, font=plot_font(34, bold=True), fill=ink)
    draw.text((56, 92), "Average score over seven days", font=plot_font(18), fill="#645747")
    left, top, right, bottom = DEMO_BOUNDS
    font = plot_font(18)
    for x in range(9):
        px, _ = demo_pixel(x, 0)
        draw.line((px, top, px, bottom), fill="#e6dfd3", width=1)
        draw.line((px, bottom, px, bottom + 7), fill=ink, width=2)
        draw.text((px, bottom + 13), str(x), font=font, fill=ink, anchor="mt")
    for y in range(0, 13, 2):
        _, py = demo_pixel(0, y)
        draw.line((left, py, right, py), fill="#e6dfd3", width=1)
        draw.line((left - 7, py, left, py), fill=ink, width=2)
        draw.text((left - 14, py), str(y), font=font, fill=ink, anchor="rm")
    draw.line(((left, top), (left, bottom), (right, bottom)), fill=ink, width=3)
    draw.text(((left + right) / 2, 654), "Time (days)", font=plot_font(20, bold=True), fill=ink, anchor="mt")

    label = Image.new("RGBA", (190, 31))
    ImageDraw.Draw(label).text((0, 0), "Ripeness score", font=plot_font(20, bold=True), fill=ink)
    label = label.transpose(Image.Transpose.ROTATE_90)
    image.paste(label, (55, round((top + bottom - label.height) / 2)), label)

    for index, (name, values) in enumerate(DEMO_DATA):
        color = ("#8b472e", "#39796b")[index]
        pixels = [demo_pixel(x, y) for x, y in values]
        draw.line(pixels, fill=color, width=3)
        for x, y in pixels:
            draw.ellipse((x - 7, y - 7, x + 7, y + 7), fill="#fffdf7", outline=color, width=3)
        legend_x = 775 + index * 148
        draw.line((legend_x, 90, legend_x + 23, 90), fill=color, width=3)
        draw.ellipse((legend_x + 7, 85, legend_x + 16, 95), fill="#fffdf7", outline=color, width=2)
        draw.text((legend_x + 31, 90), name, font=font, fill=ink, anchor="lm")
    return png_url(image)


def sample_plot() -> PlotImage:
    return PlotImage(f"{DEMO_NAME}.png", "banana-demo", sample_plot_url(), *DEMO_SIZE)


@st.cache_data(show_spinner=False)
def hero_mascot() -> str:
    return mascot_url()


def open_uploaded_plot(raw: bytes, name: str, digest: str) -> PlotImage:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as source:
                if source.width * source.height > IMAGE_PIXEL_LIMIT:
                    raise ValueError("This image is larger than 36 megapixels. Resize it and try again.")
                first_frame = getattr(source, "n_frames", 1) > 1
                frame = ImageOps.exif_transpose(source)
                width, height = frame.size
                frame.thumbnail((5000, 5000), Image.Resampling.LANCZOS)
                if frame.mode in ("I", "F", "I;16", "I;16L", "I;16B", "I;16N"):
                    frame = frame.convert("F")
                    low, high = frame.getextrema()
                    if math.isfinite(low) and math.isfinite(high) and high > low:
                        scale = 255 / (high - low)
                        frame = frame.point(lambda value: value * scale - low * scale)
                    frame = frame.convert("L")
                rgba = frame.convert("RGBA")
                background = Image.new("RGBA", rgba.size, "white")
                background.alpha_composite(rgba)
                url = png_url(background.convert("RGB"))
    except (Image.DecompressionBombWarning, Image.DecompressionBombError):
        raise ValueError("This image is larger than 36 megapixels. Resize it and try again.") from None
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise ValueError("This file could not be opened as an image. Try another copy or export it as PNG.") from None
    note = "Showing the first frame or page of this image." if first_frame else ""
    return PlotImage(name, digest, url, width, height, note)


def dataset_color(index: int) -> str:
    if index < len(PALETTE):
        return PALETTE[index]
    hue = (index * 0.61803398875) % 1.0
    channels = colorsys.hls_to_rgb(hue, 0.40, 0.55)
    return "#" + "".join(f"{round(channel * 255):02x}" for channel in channels)


def reset_workspace(state: Workspace, image: PlotImage, stage: int = 0) -> None:
    state.image = image
    state.revision += 1
    state.stage = stage
    state.anchors = [None] * 4
    state.values = ["0", "8", "0", "12"] if image.digest == "banana-demo" else [""] * 4
    state.scales = ["Linear", "Linear"]
    state.labels = ["Time (days)", "Ripeness score"] if image.digest == "banana-demo" else ["X", "Y"]
    state.target_anchor = 0
    state.datasets = [Dataset(0, "Dataset 1", PALETTE[0])]
    state.active_id = 0
    state.next_id = 1
    state.notice = ""


def workspace() -> Workspace:
    if "plot_workspace" not in st.session_state:
        state = Workspace(sample_plot())
        reset_workspace(state, state.image)
        st.session_state.plot_workspace = state
    return st.session_state.plot_workspace


def activate_upload(state: Workspace) -> None:
    upload = st.session_state.get("plot_upload")
    state.upload_error = ""
    if upload is None:
        state.upload_token = ""
        return
    raw = upload.getvalue()
    digest = hashlib.sha256(raw).hexdigest()
    if digest == state.upload_token:
        return
    try:
        image = open_uploaded_plot(raw, upload.name, digest)
    except ValueError as error:
        state.upload_error = str(error)
        return
    reset_workspace(state, image, stage=1)
    state.upload_token = digest


def load_example(state: Workspace, calibrated: bool) -> None:
    reset_workspace(state, sample_plot(), stage=2 if calibrated else 0)
    state.upload_token = ""
    state.upload_error = ""
    if not calibrated:
        return
    for index, data_point in enumerate(((0, 0), (8, 0), (0, 0), (0, 12))):
        x, y = demo_pixel(*data_point)
        state.anchors[index] = {"x": x, "y": y}
    state.datasets = [
        Dataset(index, name, dataset_color(index), [demo_pixel(*point) for point in values])
        for index, (name, values) in enumerate(DEMO_DATA)
    ]
    state.next_id = len(state.datasets)


def calibration_for(state: Workspace) -> tuple[Calibration | None, str]:
    if any(anchor is None for anchor in state.anchors) or any(not value.strip() for value in state.values):
        return None, ""
    try:
        fit = create_calibration(state.anchors, state.values, tuple(state.scales))
        for series in state.datasets:
            for point in series.points:
                try:
                    fit.to_data(*point)
                except ValueError as error:
                    raise ValueError(f"A saved point in {series.name} is outside the new axis range. {error}") from None
        return fit, ""
    except ValueError as error:
        return None, str(error)


def revise_editors(state: Workspace) -> None:
    for series in state.datasets:
        series.editor_version += 1


def save_calibration_field(state: Workspace, field_name: str, index: int, key: str) -> None:
    getattr(state, field_name)[index] = st.session_state[key]
    revise_editors(state)


def pick_anchor(state: Workspace, event: dict) -> None:
    index = state.target_anchor
    state.anchors[index] = {"x": event["x"], "y": event["y"]}
    revise_editors(state)
    remaining = [choice for choice in range(4) if state.anchors[choice] is None]
    if remaining:
        state.target_anchor = next((choice for choice in remaining if choice > index), remaining[0])


def undo_anchor(state: Workspace) -> None:
    state.anchors = [None] * 4
    state.target_anchor = 0
    revise_editors(state)


def record_pick(state: Workspace, fit: Calibration, event: dict) -> None:
    pixel = float(event["x"]), float(event["y"])
    try:
        fit.to_data(*pixel)
    except ValueError as error:
        state.notice = str(error)
        return
    state.active.points.append(pixel)
    state.active.editor_version += 1
    state.notice = ""


def undo_point(series: Dataset) -> None:
    if series.points:
        series.points.pop()
        series.editor_version += 1


def dataset_picker_key(state: Workspace) -> str:
    return f"dataset_picker_{state.revision}_{state.dataset_version}"


def select_dataset(state: Workspace, key: str) -> None:
    selected = st.session_state[key]
    if key == dataset_picker_key(state) and any(series.id == selected for series in state.datasets):
        state.active_id = selected
        state.notice = ""


def add_dataset(state: Workspace) -> None:
    index = state.next_id
    existing = {series.name for series in state.datasets}
    number = index + 1
    while f"Dataset {number}" in existing:
        number += 1
    state.datasets.append(Dataset(index, f"Dataset {number}", dataset_color(index)))
    state.next_id += 1
    state.active_id = index
    state.dataset_version += 1
    state.notice = ""


def delete_dataset(state: Workspace) -> None:
    index = state.datasets.index(state.active)
    state.datasets.pop(index)
    if not state.datasets:
        add_dataset(state)
    else:
        state.active_id = state.datasets[min(index, len(state.datasets) - 1)].id
        state.dataset_version += 1
    state.notice = ""


def rename_dataset(state: Workspace, series: Dataset, key: str) -> None:
    name = st.session_state[key].strip() or f"Dataset {series.id + 1}"
    if name != series.name:
        series.name = name
        state.dataset_version += 1


def table_changed(state: Workspace, series: Dataset, fit: Calibration, key: str) -> None:
    change = st.session_state[key]
    edits = change["edited_rows"]
    removed = set(change["deleted_rows"])
    revised = []
    state.notice = ""
    try:
        for index, point in enumerate(series.points):
            if index in removed:
                continue
            row = edits.get(index)
            if row:
                x, y = fit.to_data(*point)
                px, py = fit.to_pixel(row.get("x", x), row.get("y", y))
                width, height = state.image.width, state.image.height
                if not (-1e-7 <= px <= width - 1 + 1e-7 and -1e-7 <= py <= height - 1 + 1e-7):
                    raise ValueError(f"Point {index + 1} would fall outside the image.")
                point = min(max(px, 0), width - 1), min(max(py, 0), height - 1)
            revised.append(point)
    except ValueError as error:
        state.notice = f"Table edit reverted. {error}"
    else:
        series.points = revised
    series.editor_version += 1


def csv_bytes(state: Workspace, fit: Calibration, datasets: list[Dataset]) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow([cell for series in datasets for cell in (series.name, "")])
    x_label, y_label = (label.strip() or axis for label, axis in zip(state.labels, ("X", "Y")))
    writer.writerow([x_label, y_label] * len(datasets))
    for index in range(max((len(series.points) for series in datasets), default=0)):
        row = []
        for series in datasets:
            if index >= len(series.points):
                row.extend(("", ""))
            else:
                x, y = fit.to_data(*series.points[index])
                row.extend(format(value, ".15g") if value else "0" for value in (x, y))
        writer.writerow(row)
    return buffer.getvalue().encode("utf-8")


def set_stage(state: Workspace, stage: int) -> None:
    state.stage = stage
    state.notice = ""


def panel_title(title: str, detail: str = "", *, status: bool = False) -> None:
    class_name = "status-label" if status else "plot-name"
    annotation = f'<span class="{class_name}">{html_escape(detail)}</span>' if detail else ""
    st.html(f'<div class="panel-title"><h2>{html_escape(title)}</h2>{annotation}</div>')


def render_header(state: Workspace, fit: Calibration | None) -> None:
    st.html(APP_CSS)
    st.html(
        f"""
        <header class="hero">
          <div class="hero-copy">
            <span class="course-tag">NE 111 · Plot digitizer</span>
            <h1>Curious Coordinates</h1>
            <p>Turn a picture of a graph into data.</p>
          </div>
          <img class="hero-mascot" src="{hero_mascot()}" alt="">
        </header>
        """
    )
    with st.container(key="steps"):
        for index, column in enumerate(st.columns(3, gap="small")):
            column.button(
                f"{index + 1}. {STAGES[index]}",
                key=f"stage_{index}",
                type="primary" if state.stage == index else "secondary",
                width="stretch",
                disabled=index == 2 and fit is None,
                on_click=set_stage,
                args=(state, index),
            )


def render_load_panel(state: Workspace) -> None:
    panel_title("Load a plot")
    if state.image.digest == "banana-demo":
        st.write("Upload a graph or try the banana experiment shown here.")
    else:
        st.write("Upload an image to digitize a different graph.")
    st.file_uploader(
        "Plot image",
        key="plot_upload",
        type=IMAGE_EXTENSIONS,
        label_visibility="collapsed",
        on_change=activate_upload,
        args=(state,),
    )
    st.caption("PNG, JPEG, GIF, TIFF, BMP or WebP · Color or grayscale")
    if state.upload_error:
        st.error(state.upload_error)
    st.button("Calibrate this plot", type="primary", width="stretch", on_click=set_stage, args=(state, 1))
    if state.image.digest == "banana-demo":
        st.button("Try the calibrated example", width="stretch", on_click=load_example, args=(state, True))
    else:
        st.button("Load the banana example", width="stretch", on_click=load_example, args=(state, False))


def render_calibration_panel(state: Workspace, fit: Calibration | None, problem: str) -> None:
    count = sum(anchor is not None for anchor in state.anchors)
    panel_title("Calibrate axes", f"{count} of 4 pinned", status=count == 4)
    st.write("Pick two widely spaced ticks on each axis. Type the printed value at each tick.")
    for axis_index, scale_column in enumerate(st.columns(2, gap="small")):
        key = f"scale_{axis_index}_{state.revision}"
        scale_column.selectbox(
            f"{'XY'[axis_index]} scale",
            SCALES,
            index=SCALES.index(state.scales[axis_index]),
            key=key,
            on_change=save_calibration_field,
            args=(state, "scales", axis_index, key),
        )
    for index, label in enumerate(ANCHORS):
        pin, number = st.columns((1, 2), vertical_alignment="bottom", gap="small")
        selected = index == state.target_anchor
        pin.button(
            f"{'✓ ' if state.anchors[index] else ''}{label}",
            key=f"anchor_{index}_{state.revision}",
            type="primary" if selected else "secondary",
            width="stretch",
            help=f"Pick the image location for {label}",
            on_click=setattr,
            args=(state, "target_anchor", index),
        )
        key = f"anchor_value_{index}_{state.revision}"
        number.text_input(
            f"{label} value", value=state.values[index], key=key, placeholder=f"{label} value",
            label_visibility="collapsed", on_change=save_calibration_field, args=(state, "values", index, key),
        )
    if problem:
        st.error(problem)
    elif fit is None and count == 4:
        st.info("Enter all four tick values to finish calibration.")
    st.button(
        "Start collecting points", type="primary", width="stretch",
        disabled=fit is None, on_click=set_stage, args=(state, 2),
    )
    st.button("Clear calibration pins", width="stretch", disabled=count == 0, on_click=undo_anchor, args=(state,))


def render_digitize_panel(state: Workspace) -> None:
    series = state.active
    panel_title("Collect points")
    st.write("Click a point on the plot to add it to the selected dataset.")
    labels = [item.name for item in state.datasets]
    names = {
        item.id: f"{item.name} (#{item.id + 1})" if labels.count(item.name) > 1 else item.name
        for item in state.datasets
    }
    ids = list(names)
    picker_key = dataset_picker_key(state)
    st.selectbox(
        "Active dataset", ids, format_func=names.get, index=ids.index(state.active_id),
        key=picker_key, on_change=select_dataset, args=(state, picker_key),
    )
    name_key = f"dataset_name_{state.revision}_{series.id}"
    st.text_input(
        "Dataset name", series.name, key=name_key, max_chars=80,
        on_change=rename_dataset, args=(state, series, name_key),
    )
    add, undo = st.columns(2, gap="small")
    add.button("Add dataset", width="stretch", on_click=add_dataset, args=(state,))
    undo.button(
        "Undo last point", width="stretch", disabled=not series.points, on_click=undo_point, args=(series,),
    )
    with st.popover("Delete dataset", width="stretch"):
        st.write(f"Delete {series.name} and its points?")
        st.button("Delete this dataset", type="primary", on_click=delete_dataset, args=(state,))
    if state.notice:
        st.warning(state.notice)
    if any(item.points for item in state.datasets):
        st.html('<a class="points-link" href="#points-and-export">View points and download CSV ↓</a>')


def render_plot(state: Workspace, fit: Calibration | None) -> None:
    panel_title("Plot", state.image.name)
    markers = {}
    for index, pixel in enumerate(state.anchors):
        if pixel is not None:
            position = round(pixel["x"], 2), round(pixel["y"], 2)
            if position in markers:
                markers[position]["label"] += f" / {ANCHORS[index]}"
            else:
                markers[position] = {**pixel, "label": ANCHORS[index], "color": ANCHOR_COLORS[index]}
    points = [
        {"x": x, "y": y, "color": series.color, "active": series.id == state.active_id}
        for series in state.datasets
        for x, y in series.points
    ]
    if state.stage == 1:
        mode = "calibrate"
        prompt = f"Click the tick for {ANCHORS[state.target_anchor]}."
        callback = lambda event: pick_anchor(state, event)
        if fit and all(anchor is not None for anchor in state.anchors):
            prompt = f"Calibration is ready. Click to reposition {ANCHORS[state.target_anchor]}."
    elif state.stage == 2 and fit:
        mode = "digitize"
        prompt = f"Click to add a point to {state.active.name}."
        callback = lambda event: record_pick(state, fit, event)
    else:
        mode = "view"
        prompt = "Zoom in to inspect the graph."
        callback = None
    plot = state.image
    render_plot_canvas(
        plot.url, plot.width, plot.height, list(markers.values()), points, mode, state.image_key,
        on_pick=callback, prompt=prompt,
    )
    if plot.note:
        st.caption(plot.note)
    if state.stage == 2 and fit:
        legend = []
        for series in state.datasets:
            name = html_escape(series.name)
            if series.id == state.active_id:
                name = f"<strong>{name}</strong>"
            legend.append(
                f'<span><i style="background:{series.color}"></i>{name} · {len(series.points)}</span>'
            )
        st.html(f'<div class="dataset-key" aria-label="Dataset markers">{"".join(legend)}</div>')


def render_results(state: Workspace, fit: Calibration) -> None:
    with st.container(border=True, key="results_panel"):
        st.html('<div id="points-and-export"></div>')
        series = state.active
        count = sum(len(item.points) for item in state.datasets)
        preview, export = st.columns((2, 1), gap="large")
        with preview:
            panel_title("Live points", series.name)
            if not series.points:
                st.info("Click the plot to add a point to this dataset.")
            else:
                st.caption("Double-click a cell to edit its coordinates. Select a row and press Delete to remove it.")
                labels = [label.strip() or axis for label, axis in zip(state.labels, ("X", "Y"))]
                table = pd.DataFrame((fit.to_data(*point) for point in series.points), columns=["x", "y"], dtype=float)
                editor_key = f"coordinates_{state.revision}_{series.id}_{series.editor_version}"
                st.data_editor(
                    table,
                    key=editor_key,
                    column_config={
                        "x": st.column_config.NumberColumn(labels[0], required=True, format="%.10g"),
                        "y": st.column_config.NumberColumn(labels[1], required=True, format="%.10g"),
                    },
                    height=min(290, 35 * (len(table) + 1) + 3),
                    row_height=35,
                    width="stretch",
                    num_rows="delete",
                    on_change=table_changed,
                    args=(state, series, fit, editor_key),
                )

        with export:
            panel_title("Export CSV")
            for index, column in enumerate(st.columns(2, gap="small")):
                axis = "XY"[index]
                key = f"axis_label_{state.revision}_{index}"
                column.text_input(
                    f"{axis} label", value=state.labels[index], key=key, max_chars=100,
                    on_change=save_calibration_field, args=(state, "labels", index, key),
                )
            st.caption("Dataset names on row 1, axis labels on row 2.")
            stem = re.sub(r"[^\w-]+", "-", state.image.name.rsplit(".", 1)[0]).strip("-").lower()
            st.download_button(
                "Download CSV",
                data=csv_bytes(state, fit, state.datasets),
                file_name=f"{stem or 'plot'}-data.csv",
                mime="text/csv; charset=utf-8",
                type="primary",
                width="stretch",
                on_click="ignore",
                disabled=count == 0,
            )


def main() -> None:
    state = workspace()
    fit, problem = calibration_for(state)
    if state.stage == 2 and fit is None:
        state.stage = 1
    render_header(state, fit)
    with st.container(key="workspace_row"):
        plot_column, controls = st.columns((2.4, 1), gap="large")
        with plot_column:
            render_plot(state, fit)
        with controls:
            panel_key = "load_controls" if state.stage == 0 else "work_controls"
            with st.container(border=True, key="control_panel"), st.container(key=panel_key):
                if state.stage == 0:
                    render_load_panel(state)
                elif state.stage == 1:
                    render_calibration_panel(state, fit, problem)
                else:
                    render_digitize_panel(state)
    if state.stage == 2 and fit:
        render_results(state, fit)
    if os.environ.get("NE111_PREVIEW_SOURCE_DOWNLOAD") == "1":
        st.download_button(
            "Download app.py", Path(__file__).read_bytes(), file_name="app.py",
            mime="text/x-python", on_click="ignore",
        )


if __name__ == "__main__":
    main()
