"""A deliberately small RS-274X (extended Gerber) reader.

It is not a renderer. It extracts the facts a fab-readiness check needs:
units, coordinate format, aperture table, bounding box, the smallest aperture
used to draw (≈ minimum trace width), flash count and region usage.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from .geometry import BBox, MM_PER_INCH


class GerberError(ValueError):
    pass


@dataclass
class Aperture:
    code: int
    shape: str  # C, R, O, P or a macro name
    params: list[float]

    def size(self) -> float:
        """Characteristic size in file units (diameter or smallest side)."""
        if not self.params:
            return 0.0
        if self.shape in ("R", "O"):
            return min(self.params[:2]) if len(self.params) >= 2 else self.params[0]
        return self.params[0]


@dataclass
class GerberFile:
    path: str
    units: str = "mm"  # "mm" or "in"
    int_digits: int = 3
    dec_digits: int = 6
    zero_omission: str = "L"
    apertures: dict[int, Aperture] = field(default_factory=dict)
    bbox: BBox = field(default_factory=BBox)  # includes aperture extent
    path_bbox: BBox = field(default_factory=BBox)  # geometry centre-lines only (for outlines)
    arcs: int = 0
    draws: int = 0
    flashes: int = 0
    regions: int = 0
    used_draw_apertures: set[int] = field(default_factory=set)
    file_function: str | None = None  # from %TF.FileFunction,...*%
    polarity_changes: int = 0

    @property
    def scale_to_mm(self) -> float:
        return 1.0 if self.units == "mm" else MM_PER_INCH

    def min_draw_width_mm(self) -> float | None:
        """Smallest aperture used with D01 — a good proxy for min trace width."""
        sizes = [
            self.apertures[c].size() * self.scale_to_mm
            for c in self.used_draw_apertures
            if c in self.apertures and self.apertures[c].size() > 0
        ]
        return min(sizes) if sizes else None


_FS_RE = re.compile(r"%FS([LT])([AI])X(\d)(\d)Y(\d)(\d)\*%")
_AD_RE = re.compile(r"%ADD(\d+)([A-Za-z_][A-Za-z0-9_.]*),?([^*]*)\*%")
_COORD_RE = re.compile(r"([XYIJ])([+-]?\d+)")
_DCODE_RE = re.compile(r"D0*(\d+)\*?$")
_TF_RE = re.compile(r"%TF\.FileFunction,([^*]*)\*%")


def _parse_number(raw: str, int_digits: int, dec_digits: int, zero_omission: str) -> float:
    sign = -1.0 if raw.startswith("-") else 1.0
    digits = raw.lstrip("+-")
    total = int_digits + dec_digits
    if zero_omission == "T":  # trailing zeros omitted → pad on the right
        digits = digits.ljust(total, "0")
    else:  # leading zeros omitted (the norm) → pad on the left
        digits = digits.rjust(total, "0")
    return sign * float(f"{digits[:-dec_digits] or '0'}.{digits[-dec_digits:]}")


def _tokenize(text: str):
    """Yield extended-command blocks (%...%) and word blocks (...*)."""
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch in " \r\n\t":
            i += 1
            continue
        if ch == "%":
            end = text.find("%", i + 1)
            if end == -1:
                raise GerberError("unterminated extended command")
            block = text[i : end + 1].replace("\n", "").replace("\r", "")
            # A single %...% can hold several commands: split them
            for part in block.strip("%").split("*"):
                if part:
                    yield f"%{part}*%"
            i = end + 1
        else:
            end = text.find("*", i)
            if end == -1:
                break
            yield text[i : end + 1].strip()
            i = end + 1


def _arc_extremes(x0, y0, x1, y1, cx, cy, clockwise: bool, scale: float) -> list[tuple[float, float]]:
    """Points where an arc reaches its extreme x/y (cardinal angles inside the sweep)."""
    r = math.hypot(x0 - cx, y0 - cy)
    if r == 0:
        return []
    a0 = math.atan2(y0 - cy, x0 - cx)
    a1 = math.atan2(y1 - cy, x1 - cx)
    if clockwise:
        a0, a1 = a1, a0  # walk counter-clockwise from end to start instead
    sweep = (a1 - a0) % (2 * math.pi)
    if sweep == 0:  # start == end: full circle
        sweep = 2 * math.pi
    out = []
    for k in range(4):
        ang = k * math.pi / 2
        if (ang - a0) % (2 * math.pi) <= sweep + 1e-12:
            out.append(((cx + r * math.cos(ang)) * scale, (cy + r * math.sin(ang)) * scale))
    return out


def parse_gerber(text: str, path: str = "<memory>") -> GerberFile:
    g = GerberFile(path=path)
    x = y = 0.0
    current_ap: int | None = None
    in_region = False
    interp = 1  # 1 linear, 2 clockwise arc, 3 counter-clockwise arc
    multi_quadrant = True
    saw_end = False

    for tok in _tokenize(text):
        if tok.startswith("%"):
            if m := _FS_RE.match(tok):
                g.zero_omission = m.group(1)
                g.int_digits, g.dec_digits = int(m.group(3)), int(m.group(4))
            elif tok.startswith("%MOMM"):
                g.units = "mm"
            elif tok.startswith("%MOIN"):
                g.units = "in"
            elif m := _AD_RE.match(tok):
                code, shape, raw = int(m.group(1)), m.group(2), m.group(3)
                params = [float(p) for p in raw.split("X") if p.strip()] if raw else []
                g.apertures[code] = Aperture(code, shape, params)
            elif m := _TF_RE.match(tok):
                g.file_function = m.group(1)
            elif tok.startswith("%LP"):
                g.polarity_changes += 1
            continue

        word = tok.rstrip("*")
        if not word or word.startswith("G04"):  # comment
            continue
        if word == "M02" or word == "M00":
            saw_end = True
            break
        if word.startswith("G36"):
            in_region = True
            g.regions += 1
            continue
        if word.startswith("G37"):
            in_region = False
            continue
        # Legacy unit codes (pre-2012 files use these instead of %MOIN*% / %MOMM*%)
        if word in ("G70", "G71"):
            g.units = "in" if word == "G70" else "mm"
            continue
        # leading mode words: G01/G02/G03 interpolation, G74/G75 quadrant mode
        while m := re.match(r"^G0?([123]|7[45])(?!\d)", word):
            code = int(m.group(1))
            if code in (1, 2, 3):
                interp = code
            else:
                multi_quadrant = code == 75
            word = word[m.end():]
        if word.startswith("G54"):
            word = word[3:]

        coords = dict((k, v) for k, v in _COORD_RE.findall(word))
        d = _DCODE_RE.search(word)
        dcode = int(d.group(1)) if d else None

        if dcode is not None and dcode >= 10 and not coords:
            current_ap = dcode
            continue

        nx = _parse_number(coords["X"], g.int_digits, g.dec_digits, g.zero_omission) if "X" in coords else x
        ny = _parse_number(coords["Y"], g.int_digits, g.dec_digits, g.zero_omission) if "Y" in coords else y
        sx, sy = nx * g.scale_to_mm, ny * g.scale_to_mm
        pad = 0.0
        if current_ap is not None and current_ap in g.apertures and not in_region:
            pad = g.apertures[current_ap].size() * g.scale_to_mm / 2

        if dcode == 1:
            if not in_region:
                g.draws += 1
                if current_ap is not None:
                    g.used_draw_apertures.add(current_ap)
            pts = [(x * g.scale_to_mm, y * g.scale_to_mm), (sx, sy)]
            if interp in (2, 3) and ("I" in coords or "J" in coords):
                g.arcs += 1
                if multi_quadrant:
                    ci = _parse_number(coords.get("I", "0"), g.int_digits, g.dec_digits, g.zero_omission)
                    cj = _parse_number(coords.get("J", "0"), g.int_digits, g.dec_digits, g.zero_omission)
                    pts += _arc_extremes(x, y, nx, ny, x + ci, y + cj, clockwise=interp == 2, scale=g.scale_to_mm)
            for px, py in pts:
                g.bbox.add_point(px, py, pad)
                g.path_bbox.add_point(px, py)
        elif dcode == 3:
            g.flashes += 1
            g.bbox.add_point(sx, sy, pad)
            g.path_bbox.add_point(sx, sy)
        x, y = nx, ny

    if not saw_end:
        raise GerberError(f"{path}: missing M02 end-of-file")
    return g


def read_gerber(path: str | Path) -> GerberFile:
    p = Path(path)
    return parse_gerber(p.read_text(errors="replace"), str(p))
