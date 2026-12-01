"""Small geometry helpers shared by the parsers."""

from __future__ import annotations

from dataclasses import dataclass

MM_PER_INCH = 25.4


@dataclass
class BBox:
    """Axis-aligned bounding box in millimetres. Starts empty."""

    min_x: float = float("inf")
    min_y: float = float("inf")
    max_x: float = float("-inf")
    max_y: float = float("-inf")

    @property
    def empty(self) -> bool:
        return self.min_x > self.max_x

    def add_point(self, x: float, y: float, pad: float = 0.0) -> None:
        self.min_x = min(self.min_x, x - pad)
        self.min_y = min(self.min_y, y - pad)
        self.max_x = max(self.max_x, x + pad)
        self.max_y = max(self.max_y, y + pad)

    def merge(self, other: "BBox") -> None:
        if other.empty:
            return
        self.add_point(other.min_x, other.min_y)
        self.add_point(other.max_x, other.max_y)

    @property
    def width(self) -> float:
        return 0.0 if self.empty else self.max_x - self.min_x

    @property
    def height(self) -> float:
        return 0.0 if self.empty else self.max_y - self.min_y

    @property
    def area_mm2(self) -> float:
        return self.width * self.height

    def __repr__(self) -> str:  # pragma: no cover - cosmetic
        if self.empty:
            return "BBox(empty)"
        return (
            f"BBox(({self.min_x:.3f}, {self.min_y:.3f}) -> ({self.max_x:.3f}, {self.max_y:.3f}), "
            f"{self.width:.2f} x {self.height:.2f} mm)"
        )
