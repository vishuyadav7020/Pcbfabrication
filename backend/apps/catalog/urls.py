from django.urls import path

from . import views

urlpatterns = [
    path("site/", views.site),
    path("capabilities/", views.capabilities),
    path("faqs/", views.faqs),
]
