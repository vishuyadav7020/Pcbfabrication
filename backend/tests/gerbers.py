"""Build Gerber ZIPs in memory for tests, using pcbfab's example board generator."""

import importlib.util
import io
import tempfile
import zipfile
from pathlib import Path

from django.conf import settings

_path = settings.REPO_ROOT / "packages" / "pcbfab" / "examples" / "make_blinky.py"
_spec = importlib.util.spec_from_file_location("make_blinky", _path)
make_blinky = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(make_blinky)


def blinky_zip(trace_mm: float = 0.25, drop: tuple[str, ...] = (), extra: dict[str, bytes] | None = None,
               prefix: str = "") -> bytes:
    """2-layer 50 × 30 mm board, KiCad naming."""
    with tempfile.TemporaryDirectory() as tmp:
        out = make_blinky.write(Path(tmp), trace_mm=trace_mm)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in sorted(out.iterdir()):
                if not any(d in f.name for d in drop):
                    zf.write(f, prefix + f.name)
            for name, data in (extra or {}).items():
                zf.writestr(name, data)
        return buf.getvalue()


def zip_of(entries: dict[str, bytes], compression=zipfile.ZIP_DEFLATED) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()
