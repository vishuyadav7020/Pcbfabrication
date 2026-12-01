from django.contrib import admin
from django.urls import include, path

from .views import csrf, health

urlpatterns = [
    path("django-admin/", admin.site.urls),  # emergency superuser access; the real admin is the React /admin
    path("api/health/", health),
    path("api/csrf/", csrf),
    path("api/", include("apps.catalog.urls")),
    path("api/", include("apps.contact.urls")),
    path("api/", include("apps.quotes.urls")),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.orders.urls")),
    path("api/admin/", include("apps.staff.urls")),
]
