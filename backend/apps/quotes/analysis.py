"""Turn an uploaded Gerber ZIP into the facts the quote form needs.

Uses the pcbfab package for layer identification and Gerber/Excellon parsing.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from pcbfab import load_package
from pcbfab.layers import COPPER_LAYERS, Layer

from .zipsafe import UnsafeZip, ZipLimits, safe_extract


class AnalysisError(ValueError):
    """Message is safe to show to the customer."""


def _round(v: float | None, nd: int = 3) -> float | None:
    return None if v is None else round(v, nd)


def analyse_zip(data: bytes, limits: ZipLimits | None = None) -> dict:
    with tempfile.TemporaryDirectory(prefix="drpcb-gerber-") as tmp:
        try:
            extracted = safe_extract(data, Path(tmp), limits)
        except UnsafeZip as exc:
            raise AnalysisError(str(exc)) from None
        pkg = load_package(tmp)

    gerber_files = [f for f in pkg.files if f.gerber]
    if not gerber_files:
        raise AnalysisError(
            "We couldn't find any Gerber files in this ZIP. Export Gerber (RS-274X) and drill files from your PCB tool and zip them together."
        )

    layers = sorted({f.layer for f in pkg.files} - {Layer.UNKNOWN}, key=lambda l: l.value)
    copper = pkg.copper_layer_count
    width, height = pkg.board_size_mm()
    warnings: list[str] = []
    if not pkg.has_outline:
        warnings.append("No board outline layer found, so the size is estimated from the copper. Please check width and height.")
    if not pkg.drills:
        warnings.append("No drill file found. If your board has holes, add the Excellon drill file to the ZIP.")
    if copper == 0:
        warnings.append("No copper layers were recognised. Check your layer file names.")
    for f in pkg.files:
        if f.error:
            warnings.append(f"Couldn't read {f.name}: {f.error.split(': ', 1)[-1]}")
    dup = [k for k in (Layer.TOP_COPPER, Layer.BOTTOM_COPPER, Layer.OUTLINE) if len(pkg.by_layer(k)) > 1]
    for k in dup:
        warnings.append(f"More than one file looks like the {k.value.replace('_', ' ')} layer. We'll confirm during DFM review.")

    return {
        "copper_layers": copper,
        "width_mm": _round(width, 2),
        "height_mm": _round(height, 2),
        "size_from_outline": pkg.has_outline,
        "min_trace_mm": _round(pkg.min_trace_mm()),
        "min_drill_mm": _round(pkg.min_drill_mm()),
        "max_drill_mm": _round(pkg.max_drill_mm()),
        "holes": pkg.hole_count(),
        "layers_found": [l.value for l in layers],
        "files": [
            {"name": f.name, "layer": f.layer.value, "copper": f.layer in COPPER_LAYERS, "error": f.error}
            for f in pkg.files
        ],
        "ignored": pkg.ignored + extracted.skipped,
        "warnings": warnings,
    }
