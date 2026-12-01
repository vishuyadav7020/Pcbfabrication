"""Design-for-manufacturing checks of a FabPackage against a FabProfile."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from enum import Enum

from .layers import Layer
from .package import FabPackage
from .profiles import FabProfile


class Severity(str, Enum):
    ERROR = "error"  # fab will reject or the board will not work
    WARNING = "warning"  # likely problem / extra cost
    INFO = "info"


@dataclass
class Finding:
    code: str
    severity: Severity
    message: str
    file: str | None = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["severity"] = self.severity.value
        return d


def _check_files(pkg: FabPackage, prof: FabProfile) -> list[Finding]:
    out: list[Finding] = []
    for f in pkg.files:
        if f.error:
            out.append(Finding("FILE_PARSE", Severity.ERROR, f.error, f.name))
    if not pkg.has(Layer.TOP_COPPER) and not pkg.has(Layer.BOTTOM_COPPER):
        out.append(Finding("NO_COPPER", Severity.ERROR, "no copper layers found"))
    if prof.requires_outline and not pkg.has(Layer.OUTLINE):
        out.append(Finding("NO_OUTLINE", Severity.ERROR, "board outline (Edge.Cuts / .GKO) missing"))
    if not pkg.drills:
        out.append(Finding("NO_DRILL", Severity.WARNING, "no drill file — board has no holes?"))
    for side, cu, mask, silk in (
        ("top", Layer.TOP_COPPER, Layer.TOP_MASK, Layer.TOP_SILK),
        ("bottom", Layer.BOTTOM_COPPER, Layer.BOTTOM_MASK, Layer.BOTTOM_SILK),
    ):
        if pkg.has(cu) and prof.requires_mask and not pkg.has(mask):
            out.append(Finding("NO_MASK", Severity.WARNING, f"{side} copper present but no {side} soldermask"))
        if pkg.has(cu) and prof.requires_silk and not pkg.has(silk):
            out.append(Finding("NO_SILK", Severity.WARNING, f"{side} silkscreen missing"))
    for kind in (Layer.TOP_COPPER, Layer.BOTTOM_COPPER, Layer.OUTLINE):
        if len(pkg.by_layer(kind)) > 1:
            names = ", ".join(f.name for f in pkg.by_layer(kind))
            out.append(Finding("DUP_LAYER", Severity.ERROR, f"multiple files classified as {kind.value}: {names}"))
    if pkg.has(Layer.BOTTOM_COPPER) != pkg.has(Layer.TOP_COPPER) and pkg.by_layer(Layer.INNER_COPPER):
        out.append(Finding("STACKUP", Severity.ERROR, "inner layers present but only one outer layer"))
    return out


def _check_units(pkg: FabPackage) -> list[Finding]:
    units = {g.units for g in pkg.gerbers}
    if len(units) > 1:
        return [Finding("MIXED_UNITS", Severity.INFO, "Gerbers mix inch and mm (legal, but double-check)")]
    return []


def _check_layers(pkg: FabPackage, prof: FabProfile) -> list[Finding]:
    n = pkg.copper_layer_count
    out = []
    if n > prof.max_layers:
        out.append(Finding("LAYER_COUNT", Severity.ERROR, f"{n} copper layers exceeds {prof.name} max {prof.max_layers}"))
    if n > 2 and n % 2:
        out.append(Finding("ODD_LAYERS", Severity.WARNING, f"odd copper layer count ({n}) — most fabs build even stackups"))
    return out


def _check_size(pkg: FabPackage, prof: FabProfile) -> list[Finding]:
    w, h = pkg.board_size_mm()
    out = []
    if w == 0 or h == 0:
        return [Finding("SIZE_UNKNOWN", Severity.ERROR, "could not determine board size")]
    if min(w, h) < prof.min_board_mm:
        out.append(Finding("BOARD_SMALL", Severity.ERROR, f"board {w}x{h} mm below minimum {prof.min_board_mm} mm (panelize it)"))
    long_, short = max(w, h), min(w, h)
    pmax_l, pmax_s = max(prof.max_board_w_mm, prof.max_board_h_mm), min(prof.max_board_w_mm, prof.max_board_h_mm)
    if long_ > pmax_l or short > pmax_s:
        out.append(Finding("BOARD_LARGE", Severity.ERROR, f"board {w}x{h} mm exceeds max {pmax_s}x{pmax_l} mm"))
    return out


def _check_copper(pkg: FabPackage, prof: FabProfile) -> list[Finding]:
    out = []
    eps = 1e-6
    for f in pkg.files:
        if not f.gerber or f.layer not in (Layer.TOP_COPPER, Layer.BOTTOM_COPPER, Layer.INNER_COPPER):
            continue
        w = f.gerber.min_draw_width_mm()
        if w is not None and w + eps < prof.min_trace_mm:
            out.append(Finding("TRACE_WIDTH", Severity.ERROR, f"min trace {w:.3f} mm < {prof.min_trace_mm} mm", f.name))
        elif w is not None and w + eps < prof.min_trace_mm * 1.2:
            out.append(Finding("TRACE_TIGHT", Severity.INFO, f"min trace {w:.3f} mm is within 20% of the fab limit", f.name))
    return out


def _check_drills(pkg: FabPackage, prof: FabProfile) -> list[Finding]:
    out = []
    eps = 1e-6
    bb = pkg.board_bbox()
    for f in pkg.files:
        d = f.drill
        if not d:
            continue
        undefined = {h.diameter for h in d.hits if h.diameter <= 0}
        if undefined:
            out.append(Finding("DRILL_TOOL", Severity.ERROR, "hits reference undefined tools", f.name))
        lo, hi = d.min_drill_mm(), d.max_drill_mm()
        if lo is not None and lo > 0 and lo + eps < prof.min_drill_mm:
            out.append(Finding("DRILL_SMALL", Severity.ERROR, f"drill {lo:.3f} mm < min {prof.min_drill_mm} mm", f.name))
        if hi is not None and hi > prof.max_drill_mm + eps:
            out.append(Finding("DRILL_LARGE", Severity.WARNING, f"drill {hi:.3f} mm > {prof.max_drill_mm} mm — will be routed", f.name))
        if d.slots:
            out.append(Finding("SLOTS", Severity.INFO, f"{d.slots} routed slot(s)", f.name))
        if not bb.empty:
            outside = [h for h in d.hits if not (bb.min_x <= h.x <= bb.max_x and bb.min_y <= h.y <= bb.max_y)]
            if outside:
                out.append(Finding("DRILL_OUTSIDE", Severity.ERROR, f"{len(outside)} hole(s) outside the board outline", f.name))
            edge = min(
                (min(h.x - bb.min_x, bb.max_x - h.x, h.y - bb.min_y, bb.max_y - h.y) - h.diameter / 2 for h in d.hits),
                default=math.inf,
            )
            if 0 <= edge < 0.3:
                out.append(Finding("DRILL_EDGE", Severity.WARNING, f"hole within {edge:.2f} mm of board edge (<0.3 mm)", f.name))
        # duplicate hits (same place, same tool) — usually an export mistake
        seen: set[tuple[int, int, float]] = set()
        dups = 0
        for h in d.hits:
            key = (round(h.x * 1000), round(h.y * 1000), h.diameter)
            dups += key in seen
            seen.add(key)
        if dups:
            out.append(Finding("DRILL_DUP", Severity.WARNING, f"{dups} duplicate drill hit(s)", f.name))
    return out


CHECKS = (_check_files, _check_layers, _check_size, _check_copper, _check_drills)


def run_dfm(pkg: FabPackage, prof: FabProfile) -> list[Finding]:
    findings: list[Finding] = []
    for check in CHECKS:
        findings.extend(check(pkg, prof))
    findings.extend(_check_units(pkg))
    order = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}
    return sorted(findings, key=lambda f: (order[f.severity], f.code))


def passed(findings: list[Finding]) -> bool:
    return not any(f.severity == Severity.ERROR for f in findings)
