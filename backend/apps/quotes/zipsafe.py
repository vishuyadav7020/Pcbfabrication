"""Defensive ZIP extraction for untrusted uploads.

Guards against: non-ZIP data, zip bombs (huge total size, extreme compression
ratios, too many entries), path traversal (../, absolute paths, drive letters),
symlinks, encrypted entries and nested archives. Sizes are counted while
streaming — header values are never trusted.
"""

from __future__ import annotations

import io
import os
import stat
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath


class UnsafeZip(ValueError):
    """Raised with a message that is safe to show to the customer."""


@dataclass
class ZipLimits:
    max_entries: int = 400
    max_total_bytes: int = 300 * 1024 * 1024
    max_file_bytes: int = 150 * 1024 * 1024
    max_ratio: int = 250  # Gerbers compress ~10-30x; bombs are 1000x+


@dataclass
class ExtractResult:
    files: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    total_bytes: int = 0


ZIP_MAGIC = (b"PK\x03\x04", b"PK\x05\x06")  # local header, or empty archive
SKIP_PREFIXES = ("__MACOSX/",)
NESTED = (".zip", ".rar", ".7z", ".tar", ".gz", ".tgz")


def _safe_name(name: str) -> str | None:
    """Return a normalised relative path, or None if it escapes the target."""
    name = name.replace("\\", "/")
    if name.startswith("/") or (len(name) > 1 and name[1] == ":"):
        return None
    parts = PurePosixPath(name).parts
    if any(p == ".." for p in parts) or not parts:
        return None
    return "/".join(p for p in parts if p not in ("", "."))


def safe_extract(data: bytes, dest: Path, limits: ZipLimits | None = None) -> ExtractResult:
    limits = limits or ZipLimits()
    if not data.startswith(ZIP_MAGIC):
        raise UnsafeZip("That file isn't a ZIP archive. Please export your Gerbers as a .zip file.")
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise UnsafeZip("The ZIP file is damaged or incomplete. Please re-export it and try again.") from None

    infos = zf.infolist()
    if len(infos) > limits.max_entries:
        raise UnsafeZip(f"The ZIP has too many files ({len(infos)}). Please include only your fabrication outputs.")

    out = ExtractResult()
    dest = dest.resolve()
    with zf:
        for info in infos:
            if info.is_dir():
                continue
            raw = info.filename
            rel = _safe_name(raw)  # normalise and reject traversal before anything else
            if rel is None:
                raise UnsafeZip("The ZIP contains file paths that aren't allowed. Please re-export it from your PCB tool.")
            if rel.startswith(SKIP_PREFIXES) or PurePosixPath(rel).name.startswith("."):
                out.skipped.append(rel)
                continue
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise UnsafeZip("The ZIP contains links, which aren't allowed. Please re-export it from your PCB tool.")
            if info.flag_bits & 0x1:
                raise UnsafeZip("The ZIP is password-protected. Please upload an unencrypted ZIP.")
            if rel.lower().endswith(NESTED):
                out.skipped.append(rel)
                continue
            if info.compress_size and info.file_size / info.compress_size > limits.max_ratio:
                raise UnsafeZip("The ZIP looks malformed (extreme compression). Please re-export it and try again.")

            target = (dest / rel).resolve()
            if not str(target).startswith(str(dest) + os.sep):
                raise UnsafeZip("The ZIP contains file paths that aren't allowed. Please re-export it from your PCB tool.")
            target.parent.mkdir(parents=True, exist_ok=True)

            written = 0
            with zf.open(info) as src, open(target, "wb") as dst:
                while chunk := src.read(64 * 1024):
                    written += len(chunk)
                    out.total_bytes += len(chunk)
                    if written > limits.max_file_bytes or written > max(info.file_size, 0) + 1024:
                        raise UnsafeZip("A file inside the ZIP is too large or malformed.")
                    if out.total_bytes > limits.max_total_bytes:
                        raise UnsafeZip("The ZIP expands to more data than we accept. Please include only fabrication outputs.")
                    dst.write(chunk)
            if info.compress_size and written / max(info.compress_size, 1) > limits.max_ratio:
                raise UnsafeZip("The ZIP looks malformed (extreme compression). Please re-export it and try again.")
            out.files.append(rel)

    if not out.files:
        raise UnsafeZip("The ZIP is empty.")
    return out
