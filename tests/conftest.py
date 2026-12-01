import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

_spec = importlib.util.spec_from_file_location("make_blinky", ROOT / "examples" / "make_blinky.py")
make_blinky = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(make_blinky)


@pytest.fixture
def blinky(tmp_path):
    return make_blinky.write(tmp_path / "blinky")


@pytest.fixture
def blinky_fine(tmp_path):
    """Same board drawn with 0.1 mm traces — too fine for the prototype tier."""
    return make_blinky.write(tmp_path / "fine", trace_mm=0.1)
