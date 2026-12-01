"""Minimal Excellon (NC drill) reader: tools, hits, units, plated/non-plated."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .geometry import BBox, MM_PER_INCH


@dataclass
class DrillHit:
    x: float  # mm
    y: float  # mm
    diameter: float  # mm


@dataclass
class DrillFile:
    path: str
    units: str = "mm"
    plated: bool | None = None
    tools: dict[int, float] = field(default_factory=dict)  # tool -> diameter in mm
    hits: list[DrillHit] = field(default_factory=list)
    slots: int = 0
    bbox: BBox = field(default_factory=BBox)

    def min_drill_mm(self) -> float | None:
        used = {h.diameter for h in self.hits}
        return min(used) if used else None

    def max_drill_mm(self) -> float | None:
        used = {h.diameter for h in self.hits}
        return max(used) if used else None

    def tool_usage(self) -> dict[float, int]:
        out: dict[float, int] = {}
        for h in self.hits:
            out[h.diameter] = out.get(h.diameter, 0) + 1
        return dict(sorted(out.items()))


_TOOL_DEF = re.compile(r"^T(\d+)(?:F\d+)?(?:S\d+)?C([\d.]+)")
_TOOL_SEL = re.compile(r"^T(\d+)$")
_COORD = re.compile(r"X([+-]?[\d.]+)|Y([+-]?[\d.]+)")


def _coord(raw: str, units: str, lz: bool) -> float:
    if "." in raw:
        return float(raw)
    # Implicit decimal: assume 3.3 (mm) or 2.4 (inch) with leading/trailing zeros
    sign = -1 if raw.startswith("-") else 1
    digits = raw.lstrip("+-")
    int_d, dec_d = (3, 3) if units == "mm" else (2, 4)
    if lz:  # leading zeros kept → trailing omitted
        digits = digits.ljust(int_d + dec_d, "0")
        return sign * float(f"{digits[:int_d]}.{digits[int_d:]}")
    return sign * int(digits) / (10**dec_d)


def parse_excellon(text: str, path: str = "<memory>") -> DrillFile:
    d = DrillFile(path=path)
    in_header = False
    current: int | None = None
    x = y = 0.0
    lz = False

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        upper = line.upper()
        if upper.startswith(";"):
            if "TYPE=PLATED" in upper or "PLATED THROUGH" in upper:
                d.plated = True
            elif "NON_PLATED" in upper or "TYPE=NON_PLATED" in upper or "NPTH" in upper:
                d.plated = False
            continue
        if upper == "M48":
            in_header = True
            continue
        if upper in ("%", "M95"):
            in_header = False
            continue
        if upper.startswith("METRIC"):
            d.units = "mm"
            lz = ",LZ" in upper
            continue
        if upper.startswith("INCH"):
            d.units = "in"
            lz = ",LZ" in upper
            continue
        if upper in ("M71", "M72"):  # legacy unit commands: M71 metric, M72 inch
            d.units = "mm" if upper == "M71" else "in"
            continue
        if upper in ("M30", "M00"):
            break

        scale = 1.0 if d.units == "mm" else MM_PER_INCH
        if m := _TOOL_DEF.match(upper):
            d.tools[int(m.group(1))] = float(m.group(2)) * scale
            continue
        if in_header:
            continue
        if m := _TOOL_SEL.match(upper):
            current = int(m.group(1))
            continue
        if "G85" in upper:  # slot: X..Y..G85X..Y..
            d.slots += 1
            continue
        if upper.startswith(("X", "Y")) and current is not None:
            for gx, gy in _COORD.findall(upper):
                if gx:
                    x = _coord(gx, d.units, lz)
                if gy:
                    y = _coord(gy, d.units, lz)
            dia = d.tools.get(current, 0.0)
            hx, hy = x * scale, y * scale
            d.hits.append(DrillHit(hx, hy, dia))
            d.bbox.add_point(hx, hy, dia / 2)

    return d


def read_excellon(path: str | Path) -> DrillFile:
    p = Path(path)
    return parse_excellon(p.read_text(errors="replace"), str(p))
