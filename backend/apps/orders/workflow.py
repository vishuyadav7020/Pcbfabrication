"""Order status rules. All status changes go through `transition()` so they're logged."""

from __future__ import annotations

from django.db import transaction

from .models import Order, OrderEvent
from .models import OrderStatus as S

ALLOWED: dict[str, set[str]] = {
    S.PENDING_DFM: {S.DFM_ISSUES, S.APPROVED, S.CANCELLED},
    S.DFM_ISSUES: {S.PENDING_DFM, S.APPROVED, S.CANCELLED},
    S.APPROVED: {S.IN_FABRICATION, S.CANCELLED},
    S.IN_FABRICATION: {S.QC_INSPECTION},
    S.QC_INSPECTION: {S.SHIPPED, S.IN_FABRICATION},  # back to fab = remake
    S.SHIPPED: {S.DELIVERED},
    S.DELIVERED: {S.REFUNDED},
    S.CANCELLED: {S.REFUNDED},
    S.REFUNDED: set(),
}

# What customers may do themselves (admins may do anything in ALLOWED).
CUSTOMER_ALLOWED: dict[str, set[str]] = {
    S.PENDING_DFM: {S.CANCELLED},
    S.DFM_ISSUES: {S.PENDING_DFM, S.APPROVED, S.CANCELLED},
}

CANCELLABLE = {S.PENDING_DFM, S.DFM_ISSUES}


class TransitionError(ValueError):
    pass


def requirements(order: Order, to: str) -> list[str]:
    """What must be true before staff can move an order to `to`."""
    missing = []
    if to == S.IN_FABRICATION:
        if not order.partner_fab_id:
            missing.append("Assign a partner fab first.")
        if order.payment_status != "PAID" and not order.user.pay_later_approved:
            missing.append("Mark the payment as received first (or approve the customer for pay-later).")
    if to == S.SHIPPED and not (order.courier and order.tracking_number):
        missing.append("Add the courier and tracking number first.")
    return missing


def can(order: Order, to: str, role: str) -> bool:
    table = CUSTOMER_ALLOWED if role == "CUSTOMER" else ALLOWED
    return to in table.get(order.status, set())


def transition(order: Order, to: str, *, actor=None, role: str = "SYSTEM", note: str = "") -> Order:
    if not can(order, to, role):
        raise TransitionError(
            f"An order that is {S(order.status).label.lower()} can't be changed to {S(to).label.lower()}."
        )
    if role == "ADMIN" and (missing := requirements(order, to)):
        raise TransitionError(" ".join(missing))
    with transaction.atomic():
        OrderEvent.objects.create(order=order, from_status=order.status, to_status=to, note=note[:500],
                                  actor=actor, actor_role=role)
        order.status = to
        order.save(update_fields=["status", "updated_at"])
    return order
