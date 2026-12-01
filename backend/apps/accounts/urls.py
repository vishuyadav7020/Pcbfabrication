from django.urls import path

from . import views

urlpatterns = [
    path("auth/otp/request/", views.otp_request),
    path("auth/otp/verify/", views.otp_verify),
    path("auth/me/", views.me),
    path("auth/logout/", views.logout_view),
    path("account/addresses/", views.addresses),
    path("account/addresses/<str:pk>/", views.address_detail),
    path("states/", views.states),
]
