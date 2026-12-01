"""Identify what each fab output file is, from its name or Gerber X2 attributes.

Covers the common naming conventions of KiCad, Altium/Protel, Eagle and
generic "Gerber job" exports.
"""

from __future__ import annotations

import re
from enum import Enum
from pathlib import PurePath


class Layer(str, Enum):
    TOP_COPPER = "top_copper"
    BOTTOM_COPPER = "bottom_copper"
    INNER_COPPER = "inner_copper"
    TOP_MASK = "top_mask"
    BOTTOM_MASK = "bottom_mask"
    TOP_SILK = "top_silk"
    BOTTOM_SILK = "bottom_silk"
    TOP_PASTE = "top_paste"
    BOTTOM_PASTE = "bottom_paste"
    OUTLINE = "outline"
    DRILL = "drill"
    DRILL_NPTH = "drill_npth"
    UNKNOWN = "unknown"


COPPER_LAYERS = {Layer.TOP_COPPER, Layer.BOTTOM_COPPER, Layer.INNER_COPPER}

# Order matters: more specific patterns first.
_EXT_MAP: list[tuple[str, Layer]] = [
    (r"\.gtl$", Layer.TOP_COPPER),
    (r"\.gbl$", Layer.BOTTOM_COPPER),
    (r"\.g(\d+|p\d+)$", Layer.INNER_COPPER),
    (r"\.gts$", Layer.TOP_MASK),
    (r"\.gbs$", Layer.BOTTOM_MASK),
    (r"\.gto$", Layer.TOP_SILK),
    (r"\.gbo$", Layer.BOTTOM_SILK),
    (r"\.gtp$", Layer.TOP_PASTE),
    (r"\.gbp$", Layer.BOTTOM_PASTE),
    (r"\.(gko|gm1|gml|gmh|oln|mil)$", Layer.OUTLINE),
    # Eagle CAM processor defaults
    (r"\.cmp$", Layer.TOP_COPPER),
    (r"\.sol$", Layer.BOTTOM_COPPER),
    (r"\.ly\d+$", Layer.INNER_COPPER),
    (r"\.stc$", Layer.TOP_MASK),
    (r"\.sts$", Layer.BOTTOM_MASK),
    (r"\.plc$", Layer.TOP_SILK),
    (r"\.pls$", Layer.BOTTOM_SILK),
    (r"\.crc$", Layer.TOP_PASTE),
    (r"\.crs$", Layer.BOTTOM_PASTE),
    (r"\.(drl|xln|exc|txt|nc|drd)$", Layer.DRILL),
]

_NAME_MAP: list[tuple[str, Layer]] = [
    (r"npth", Layer.DRILL_NPTH),
    (r"(edge[._-]?cuts|outline|profile|board[._-]?edge|dimension|mechanical[._-]?1)", Layer.OUTLINE),
    (r"(f[._-]?cu|top[._-]?(layer|copper)|copper[._-]?top)", Layer.TOP_COPPER),
    (r"(b[._-]?cu|bottom[._-]?(layer|copper)|copper[._-]?bottom)", Layer.BOTTOM_COPPER),
    (r"(in\d+[._-]?cu|inner|mid[._-]?layer)", Layer.INNER_COPPER),
    (r"(f[._-]?mask|top[._-]?(solder)?[._-]?mask|soldermask[._-]?top)", Layer.TOP_MASK),
    (r"(b[._-]?mask|bottom[._-]?(solder)?[._-]?mask|soldermask[._-]?bottom)", Layer.BOTTOM_MASK),
    (r"(f[._-]?silk|top[._-]?silk|silkscreen[._-]?top|f[._-]?silks)", Layer.TOP_SILK),
    (r"(b[._-]?silk|bottom[._-]?silk|silkscreen[._-]?bottom)", Layer.BOTTOM_SILK),
    (r"(f[._-]?paste|top[._-]?paste)", Layer.TOP_PASTE),
    (r"(b[._-]?paste|bottom[._-]?paste)", Layer.BOTTOM_PASTE),
    (r"(drill|pth)", Layer.DRILL),
]

_X2_MAP: list[tuple[str, Layer]] = [
    (r"^Copper,L1,Top", Layer.TOP_COPPER),
    (r"^Copper,L\d+,Bot", Layer.BOTTOM_COPPER),
    (r"^Copper,L\d+,Inr", Layer.INNER_COPPER),
    (r"^Soldermask,Top", Layer.TOP_MASK),
    (r"^Soldermask,Bot", Layer.BOTTOM_MASK),
    (r"^Legend,Top", Layer.TOP_SILK),
    (r"^Legend,Bot", Layer.BOTTOM_SILK),
    (r"^Paste,Top", Layer.TOP_PASTE),
    (r"^Paste,Bot", Layer.BOTTOM_PASTE),
    (r"^Profile", Layer.OUTLINE),
]

IGNORED_SUFFIXES = {".gbrjob", ".md", ".pdf", ".csv", ".pos", ".zip", ".json", ".rpt", ".html", ".dri", ".gpi"}


def classify_x2(file_function: str | None) -> Layer | None:
    if not file_function:
        return None
    for pat, layer in _X2_MAP:
        if re.match(pat, file_function, re.IGNORECASE):
            return layer
    return None


def classify_filename(name: str) -> Layer:
    p = PurePath(name)
    lower = p.name.lower()
    if p.suffix.lower() in IGNORED_SUFFIXES:
        return Layer.UNKNOWN
    stem = p.stem.lower()
    for pat, layer in _NAME_MAP:
        if re.search(pat, stem):
            if layer == Layer.DRILL and not re.search(_EXT_MAP[-1][0], lower):
                continue  # "drill" in a gerber name is a drill map, not NC data
            return layer
    for pat, layer in _EXT_MAP:
        if re.search(pat, lower):
            return layer
    return Layer.UNKNOWN


def is_drill(layer: Layer) -> bool:
    return layer in (Layer.DRILL, Layer.DRILL_NPTH)
