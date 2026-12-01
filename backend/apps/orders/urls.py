from django.urls import path

from . import views

urlpatterns = [
    path("checkout/options/", views.checkout_options),
    path("checkout/price/", views.checkout_price),
    path("orders/", views.orders),
    path("orders/<str:ref>/", views.order_view),
    path("orders/<str:ref>/cancel/", views.cancel),
    path("orders/<str:ref>/approve/", views.approve_as_is),
    path("orders/<str:ref>/reupload/", views.reupload),
    path("orders/<str:ref>/comments/", views.comment),
    path("orders/<str:ref>/reorder/", views.reorder),
    path("account/quotes/", views.my_quotes),
    path("quotes/<str:pk>/refresh/", views.refresh_quote),
]
