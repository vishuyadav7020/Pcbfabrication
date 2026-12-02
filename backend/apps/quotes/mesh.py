"""3D model analysis for the printing service: STL (binary or ASCII) and OBJ.

Measures what pricing needs (volume, surface area, bounding box) and what an engineer wants
to know (triangle count, watertightness). Units are assumed to be millimetres, the de-facto
standard for STL; a likely inch-scaled or metre-scaled model is flagged.
"""

from __future__ import annotations

import io
import re
import struct

import numpy as np


class ModelError(ValueError):
    """Message is safe to show to the customer."""


MAX_TRIANGLES = 3_000_000
MODEL_EXTENSIONS = (".stl", ".obj")


def _binary_stl(data: bytes) -> np.ndarray | None:
    if len(data) < 84:
        return None
    (count,) = struct.unpack_from("<I", data, 80)
    if 84 + count * 50 != len(data):
        return None
    if count > MAX_TRIANGLES:
        raise ModelError(f"The model has {count:,} triangles; the limit is {MAX_TRIANGLES:,}. Please reduce the mesh.")
    dtype = np.dtype([("normal", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    return np.frombuffer(data, dtype=dtype, count=count, offset=84)["v"].astype(np.float64)


_FLOAT = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_VERTEX_RE = re.compile(rf"vertex\s+({_FLOAT})\s+({_FLOAT})\s+({_FLOAT})", re.IGNORECASE)


def _ascii_stl(text: str) -> np.ndarray:
    nums = _VERTEX_RE.findall(text)
    if not nums or len(nums) % 3:
        raise ModelError("This STL file looks damaged (incomplete triangles). Please export it again.")
    if len(nums) // 3 > MAX_TRIANGLES:
        raise ModelError(f"The model has more than {MAX_TRIANGLES:,} triangles. Please reduce the mesh.")
    return np.array(nums, dtype=np.float64).reshape(-1, 3, 3)


def _obj(text: str) -> np.ndarray:
    verts: list[tuple[float, float, float]] = []
    tris: list[tuple[int, int, int]] = []
    for line in io.StringIO(text):
        if line.startswith("v "):
            p = line.split()
            verts.append((float(p[1]), float(p[2]), float(p[3])))
        elif line.startswith("f "):
            idx = []
            for tok in line.split()[1:]:
                i = int(tok.split("/")[0])
                idx.append(i - 1 if i > 0 else len(verts) + i)
            for k in range(1, len(idx) - 1):  # fan-triangulate polygons
                tris.append((idx[0], idx[k], idx[k + 1]))
            if len(tris) > MAX_TRIANGLES:
                raise ModelError(f"The model has more than {MAX_TRIANGLES:,} triangles. Please reduce the mesh.")
    if not verts or not tris:
        raise ModelError("This OBJ file has no faces. Please export the model as a mesh.")
    v = np.asarray(verts, dtype=np.float64)
    t = np.asarray(tris, dtype=np.int64)
    if t.min() < 0 or t.max() >= len(v):
        raise ModelError("This OBJ file refers to missing vertices. Please export it again.")
    return v[t]


def load_triangles(data: bytes, filename: str) -> np.ndarray:
    name = filename.lower()
    try:
        if name.endswith(".stl"):
            tris = _binary_stl(data)
            if tris is None:
                head = data[:1024].lstrip().lower()
                if not head.startswith(b"solid"):
                    raise ModelError("This isn't a valid STL file. Please export your model as STL (binary or ASCII).")
                tris = _ascii_stl(data.decode("utf-8", errors="replace"))
            return tris
        if name.endswith(".obj"):
            return _obj(data.decode("utf-8", errors="replace"))
    except (ValueError, IndexError, struct.error) as exc:
        if isinstance(exc, ModelError):
            raise
        raise ModelError("We couldn't read this model file. Please export it again as STL.") from None
    raise ModelError("Please upload an STL or OBJ file.")


def _vertex_ids(points: np.ndarray) -> np.ndarray:
    """Integer id per point, equal for coincident points (1 µm grid)."""
    q = np.rint(points * 1000).astype(np.int64)
    q -= q.min(axis=0)
    span = q.max(axis=0)
    if (span < (1 << 21)).all():  # up to ~2 m per axis: pack x,y,z into one int64 (fast 1-D unique)
        keys = (q[:, 0] << 42) | (q[:, 1] << 21) | q[:, 2]
        _, inverse = np.unique(keys, return_inverse=True)
    else:
        _, inverse = np.unique(q, axis=0, return_inverse=True)
    return inverse.ravel()


def _open_edges(tris: np.ndarray) -> int:
    idx = _vertex_ids(tris.reshape(-1, 3)).reshape(-1, 3)
    # Ignore degenerate triangles (two corners at the same point): common in exports, harmless.
    idx = idx[(idx[:, 0] != idx[:, 1]) & (idx[:, 1] != idx[:, 2]) & (idx[:, 2] != idx[:, 0])]
    if not len(idx):
        return 0
    a = np.concatenate([idx[:, 0], idx[:, 1], idx[:, 2]])
    b = np.concatenate([idx[:, 1], idx[:, 2], idx[:, 0]])
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    keys = lo * (int(idx.max()) + 1) + hi  # unique id per undirected edge
    _, counts = np.unique(keys, return_counts=True)
    return int((counts != 2).sum())


def analyse_model(data: bytes, filename: str) -> dict:
    tris = load_triangles(data, filename)
    if not len(tris):
        raise ModelError("The model is empty.")
    if not np.isfinite(tris).all():
        raise ModelError("The model contains invalid coordinates. Please repair and export it again.")

    v0, v1, v2 = tris[:, 0], tris[:, 1], tris[:, 2]
    cross = np.cross(v1 - v0, v2 - v0)
    area_mm2 = float(np.linalg.norm(cross, axis=1).sum() / 2)
    volume_mm3 = float(abs(np.einsum("ij,ij->i", v0, np.cross(v1, v2)).sum() / 6))
    lo, hi = tris.reshape(-1, 3).min(axis=0), tris.reshape(-1, 3).max(axis=0)
    size = (hi - lo).round(2)

    # Watertight check: in a closed manifold mesh every edge is shared by exactly two triangles.
    open_edges = _open_edges(tris)
    watertight = open_edges == 0

    warnings: list[str] = []
    if not watertight:
        warnings.append(
            f"The mesh isn't watertight ({open_edges:,} open or shared edges). We'll repair it before printing; "
            "volume-based pricing may be approximate."
        )
    biggest = float(size.max())
    if biggest < 3:
        warnings.append("The model is under 3 mm. If it was designed in inches or metres, re-export it in millimetres.")
    elif biggest > 2000:
        warnings.append("The model is over 2 m. If it was designed in micrometres, re-export it in millimetres.")
    if volume_mm3 < 1:
        warnings.append("The model has almost no volume. Check that it is a solid, not just a surface.")

    return {
        "kind": "model",
        "format": filename.rsplit(".", 1)[-1].upper(),
        "triangles": int(len(tris)),
        "x_mm": float(size[0]),
        "y_mm": float(size[1]),
        "z_mm": float(size[2]),
        "volume_cm3": round(volume_mm3 / 1000, 3),
        "surface_cm2": round(area_mm2 / 100, 2),
        "watertight": watertight,
        "warnings": warnings,
    }
