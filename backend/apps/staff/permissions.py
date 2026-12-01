from rest_framework.permissions import BasePermission


class IsStaffAdmin(BasePermission):
    """Signed in AND role ADMIN. Enforced server-side on every /api/admin/ endpoint."""

    message = "This area is for Tamric PCBs staff only."

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.is_active and getattr(u, "role", "") == "ADMIN")
