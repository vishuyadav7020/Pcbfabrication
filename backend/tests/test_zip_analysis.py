import io
import stat
import zipfile

import pytest

from apps.quotes.analysis import AnalysisError, analyse_zip
from apps.quotes.zipsafe import UnsafeZip, ZipLimits, safe_extract

from .gerbers import blinky_zip, zip_of


def test_analyse_blinky():
    a = analyse_zip(blinky_zip())
    assert a["copper_layers"] == 2
    assert (a["width_mm"], a["height_mm"]) == (50.0, 30.0)
    assert a["size_from_outline"] is True
    assert a["min_drill_mm"] == 0.4 and a["holes"] == 7
    assert a["min_trace_mm"] == 0.25
    assert "outline" in a["layers_found"] and "drill" in a["layers_found"]
    assert a["warnings"] == []


def test_analyse_files_in_subfolder_and_ignores_junk():
    a = analyse_zip(blinky_zip(prefix="gerbers/", extra={"__MACOSX/._x": b"junk", "readme.md": b"hi", ".DS_Store": b"x"}))
    assert a["copper_layers"] == 2
    assert "readme.md" in a["ignored"]


def test_analyse_warns_without_outline_and_drill():
    a = analyse_zip(blinky_zip(drop=("Edge_Cuts", ".drl")))
    assert a["size_from_outline"] is False
    assert any("outline" in w for w in a["warnings"]) and any("drill" in w for w in a["warnings"])


def test_no_gerbers_is_a_clear_error():
    with pytest.raises(AnalysisError, match="couldn't find any Gerber"):
        analyse_zip(zip_of({"notes.txt": b"hello", "photo.jpg": b"\xff\xd8"}))


def test_not_a_zip(tmp_path):
    with pytest.raises(UnsafeZip, match="isn't a ZIP"):
        safe_extract(b"%PDF-1.4 not a zip", tmp_path)


def test_truncated_zip(tmp_path):
    data = blinky_zip()
    with pytest.raises(UnsafeZip, match="damaged"):
        safe_extract(data[: len(data) // 2], tmp_path)


@pytest.mark.parametrize("name", ["../evil.gbr", "a/../../evil.gbr", "/etc/passwd", "C:\\win\\evil.gbr", "..\\evil.gbr"])
def test_path_traversal_rejected(tmp_path, name):
    with pytest.raises(UnsafeZip, match="paths"):
        safe_extract(zip_of({name: b"x"}), tmp_path / "out")
    assert not (tmp_path / "evil.gbr").exists()


def test_symlink_rejected(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        info = zipfile.ZipInfo("link.gbr")
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(info, "/etc/passwd")
    with pytest.raises(UnsafeZip, match="links"):
        safe_extract(buf.getvalue(), tmp_path)


def test_zip_bomb_ratio_rejected(tmp_path):
    bomb = zip_of({"bomb.gbr": b"\0" * (20 * 1024 * 1024)})  # ~1000:1
    assert len(bomb) < 100_000
    with pytest.raises(UnsafeZip, match="compression"):
        safe_extract(bomb, tmp_path)


def test_total_size_limit(tmp_path):
    entries = {f"f{i}.gbr": bytes(range(256)) * 400 for i in range(5)}  # 5 × 100 KB, incompressible-ish
    with pytest.raises(UnsafeZip, match="expands"):
        safe_extract(zip_of(entries, zipfile.ZIP_STORED), tmp_path, ZipLimits(max_total_bytes=300_000))


def test_too_many_entries(tmp_path):
    with pytest.raises(UnsafeZip, match="too many files"):
        safe_extract(zip_of({f"f{i}.gbr": b"x" for i in range(20)}), tmp_path, ZipLimits(max_entries=10))


def test_lying_header_size_detected(tmp_path):
    data = bytearray(zip_of({"a.gbr": b"A" * 5000}, zipfile.ZIP_STORED))
    # Patch the central-directory "uncompressed size" of the only entry down to 10 bytes.
    cd = data.rfind(b"PK\x01\x02")
    data[cd + 24 : cd + 28] = (10).to_bytes(4, "little")
    with pytest.raises((UnsafeZip, zipfile.BadZipFile)):
        safe_extract(bytes(data), tmp_path)


def test_nested_archives_skipped(tmp_path):
    res = safe_extract(zip_of({"a.gbr": b"x", "inner.zip": b"PK.."}), tmp_path)
    assert res.files == ["a.gbr"] and res.skipped == ["inner.zip"]


def test_encrypted_rejected(tmp_path):
    data = bytearray(zip_of({"a.gbr": b"hello"}, zipfile.ZIP_STORED))
    for sig in (b"PK\x03\x04", b"PK\x01\x02"):  # set the "encrypted" flag bit in both headers
        i = data.find(sig)
        off = i + (6 if sig == b"PK\x03\x04" else 8)
        data[off] |= 0x1
    with pytest.raises(UnsafeZip, match="password"):
        safe_extract(bytes(data), tmp_path)
