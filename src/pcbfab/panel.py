"""Panel planning: how many boards fit on a production panel, and how."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PanelPlan:
    board_w: float
    board_h: float
    rotated: bool
    cols: int
    rows: int
    panel_w: float
    panel_h: float
    rail_mm: float
    spacing_mm: float

    @property
    def count(self) -> int:
        return self.cols * self.rows

    @property
    def utilization(self) -> float:
        """Fraction of panel area occupied by boards."""
        if self.panel_w * self.panel_h == 0:
            return 0.0
        return self.count * self.board_w * self.board_h / (self.panel_w * self.panel_h)

    def to_dict(self) -> dict:
        d = self.__dict__.copy()
        d.update(count=self.count, utilization=round(self.utilization, 4))
        return d

    def ascii(self, max_cols: int = 20, max_rows: int = 10) -> str:
        c, r = min(self.cols, max_cols), min(self.rows, max_rows)
        cell = "[##]"
        border = "=" * (len(cell) * c + 2)
        lines = [border] + [f"|{cell * c}|" for _ in range(r)] + [border]
        if c < self.cols or r < self.rows:
            lines.append(f"(showing {c}x{r} of {self.cols}x{self.rows})")
        return "\n".join(lines)


def _fit(avail: float, size: float, spacing: float) -> int:
    if size <= 0 or avail < size:
        return 0
    return int((avail + spacing) // (size + spacing))


def plan_panel(
    board_w: float,
    board_h: float,
    panel_w: float = 300.0,
    panel_h: float = 250.0,
    rail_mm: float = 5.0,
    spacing_mm: float = 2.0,
    allow_rotation: bool = True,
) -> PanelPlan:
    """Pick the orientation that fits the most boards inside the rails."""
    if board_w <= 0 or board_h <= 0:
        raise ValueError("board dimensions must be positive")
    usable_w, usable_h = panel_w - 2 * rail_mm, panel_h - 2 * rail_mm
    options = [(False, board_w, board_h)]
    if allow_rotation and board_w != board_h:
        options.append((True, board_h, board_w))
    best: PanelPlan | None = None
    for rotated, bw, bh in options:
        plan = PanelPlan(
            board_w=bw,
            board_h=bh,
            rotated=rotated,
            cols=_fit(usable_w, bw, spacing_mm),
            rows=_fit(usable_h, bh, spacing_mm),
            panel_w=panel_w,
            panel_h=panel_h,
            rail_mm=rail_mm,
            spacing_mm=spacing_mm,
        )
        if best is None or plan.count > best.count:
            best = plan
    assert best is not None
    return best
