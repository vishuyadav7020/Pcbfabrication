from django.db import connection
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET


@require_GET
def health(request):
    try:
        connection.ensure_connection()
        connection.connection.admin.command("ping")
        db = "ok"
    except Exception:  # pragma: no cover - only when Mongo is down
        db = "down"
    return JsonResponse({"status": "ok" if db == "ok" else "degraded", "db": db}, status=200 if db == "ok" else 503)


@require_GET
@ensure_csrf_cookie
def csrf(request):
    """Sets the csrftoken cookie; the SPA sends it back as X-CSRFToken."""
    return JsonResponse({"ok": True})
