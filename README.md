# Pcbfabrication

`pcbfab` — a Python toolkit for checking PCB fabrication packages (Gerber RS-274X + Excellon drill).

- Detects layers (KiCad / Altium / Eagle naming and Gerber X2 attributes)
- Measures board size, copper layer count, min trace width, hole count and drill sizes
- DFM checks against fab capability profiles (`prototype`, `standard`, `advanced`, or your own TOML)
- Bare-board cost estimate and production-panel planning

## Quick start

```bash
pip install -e ".[dev]"
python examples/make_blinky.py          # regenerate the example package
pcbfab inspect examples/blinky
pcbfab dfm examples/blinky -p prototype
pcbfab quote examples/blinky -q 25
pcbfab panel examples/blinky
pytest
```

Cost figures are illustrative estimates only.
