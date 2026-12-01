"""pcbfab — tooling for preparing and checking PCB fabrication packages."""

from .package import FabPackage, load_package
from .dfm import run_dfm, Finding, Severity
from .profiles import FabProfile, load_profile, list_profiles
from .quote import estimate_cost
from .panel import plan_panel

__all__ = [
    "FabPackage",
    "load_package",
    "run_dfm",
    "Finding",
    "Severity",
    "FabProfile",
    "load_profile",
    "list_profiles",
    "estimate_cost",
    "plan_panel",
]

__version__ = "0.1.0"
