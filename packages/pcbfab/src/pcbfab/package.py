"""Load a directory or .zip of fab outputs into a single FabPackage."""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from .excellon import DrillFile, parse_excellon
from .geometry import BBox
from .gerber import GerberError, GerberFile, parse_gerber
from .layers import COPPER_LAYERS, Layer, classify_filename, classify_x2, is_drill


@dataclass
class LayerFile:
    name: str
    layer: Layer
    gerber: GerberFile | None = None
    drill: DrillFile | None = None
    error: str | None = None


@dataclass
class FabPackage:
    source: str
    files: list[LayerFile] = field(default_factory=list)
    ignored: list[str] = field(default_factory=list)

    # ---- lookups ---------------------------------------------------------
    def by_layer(self, layer: Layer) -> list[LayerFile]:
        return [f for f in self.files if f.layer == layer]

    def has(self, layer: Layer) -> bool:
        return bool(self.by_layer(layer))

    @property
    def gerbers(self) -> list[GerberFile]:
        return [f.gerber for f in self.files if f.gerber]

    @property
    def drills(self) -> list[DrillFile]:
        return [f.drill for f in self.files if f.drill]

    # ---- derived facts ---------------------------------------------------
    @property
    def copper_layer_count(self) -> int:
        return sum(1 for f in self.files if f.layer in COPPER_LAYERS)

    def board_bbox(self) -> BBox:
        """Board extent: the outline if present, else the union of everything."""
        outlines = [f.gerber for f in self.by_layer(Layer.OUTLINE) if f.gerber and not f.gerber.path_bbox.empty]
        bb = BBox()
        if outlines:
            # Outline centre-lines are the cut path: don't add the stroke width.
            for g in outlines:
                bb.merge(g.path_bbox)
            return bb
        for g in self.gerbers:
            bb.merge(g.bbox)
        for d in self.drills:
            bb.merge(d.bbox)
        return bb

    def board_size_mm(self) -> tuple[float, float]:
        bb = self.board_bbox()
        return round(bb.width, 3), round(bb.height, 3)

    def min_trace_mm(self) -> float | None:
        vals = [
            f.gerber.min_draw_width_mm()
            for f in self.files
            if f.gerber and f.layer in COPPER_LAYERS and f.gerber.min_draw_width_mm()
        ]
        return min(vals) if vals else None

    def min_drill_mm(self) -> float | None:
        vals = [d.min_drill_mm() for d in self.drills if d.min_drill_mm()]
        return min(vals) if vals else None

    def max_drill_mm(self) -> float | None:
        vals = [d.max_drill_mm() for d in self.drills if d.max_drill_mm()]
        return max(vals) if vals else None

    def hole_count(self) -> int:
        return sum(len(d.hits) for d in self.drills)

    @property
    def has_outline(self) -> bool:
        return any(f.gerber and not f.gerber.path_bbox.empty for f in self.by_layer(Layer.OUTLINE))

    def summary(self) -> dict:
        w, h = self.board_size_mm()
        return {
            "source": self.source,
            "board_mm": {"width": w, "height": h},
            "copper_layers": self.copper_layer_count,
            "size_from_outline": self.has_outline,
            "layers": {f.name: f.layer.value for f in self.files},
            "min_trace_mm": self.min_trace_mm(),
            "min_drill_mm": self.min_drill_mm(),
            "max_drill_mm": self.max_drill_mm(),
            "holes": self.hole_count(),
            "ignored": self.ignored,
            "errors": {f.name: f.error for f in self.files if f.error},
        }


def _ingest(pkg: FabPackage, name: str, text: str) -> None:
    layer = classify_filename(name)
    if layer == Layer.UNKNOWN and not text.lstrip().startswith(("%", "G04", "M48")):
        pkg.ignored.append(name)
        return
    looks_drill = "M48" in text[:2000] or is_drill(layer)
    lf = LayerFile(name=name, layer=layer)
    try:
        if looks_drill:
            lf.drill = parse_excellon(text, name)
            if lf.layer == Layer.UNKNOWN or (lf.layer == Layer.DRILL and lf.drill.plated is False):
                lf.layer = Layer.DRILL_NPTH if lf.drill.plated is False else Layer.DRILL
        else:
            lf.gerber = parse_gerber(text, name)
            x2 = classify_x2(lf.gerber.file_function)
            if x2 is not None:
                lf.layer = x2
    except GerberError as exc:
        lf.error = str(exc)
    if lf.layer == Layer.UNKNOWN and not lf.error:
        pkg.ignored.append(name)
        return
    pkg.files.append(lf)


def load_package(path: str | Path) -> FabPackage:
    p = Path(path)
    pkg = FabPackage(source=str(p))
    if p.is_dir():
        for f in sorted(p.rglob("*")):
            if f.is_file():
                _ingest(pkg, str(f.relative_to(p)), f.read_text(errors="replace"))
    elif zipfile.is_zipfile(p):
        with zipfile.ZipFile(p) as zf:
            for info in sorted(zf.infolist(), key=lambda i: i.filename):
                if info.is_dir():
                    continue
                with zf.open(info) as fh:
                    text = io.TextIOWrapper(fh, errors="replace").read()
                _ingest(pkg, info.filename, text)
    else:
        raise FileNotFoundError(f"{p} is neither a directory nor a zip archive")
    return pkg
