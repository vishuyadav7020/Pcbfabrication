from django.urls import path

from . import views

urlpatterns = [
    path("quote/options/", views.options),
    path("quote/price/", views.price),
    path("quotes/", views.save_quote),
    path("quotes/<str:pk>/", views.get_quote),
    path("quotes/<str:pk>/download/", views.quote_download),
    path("uploads/", views.create_upload),
    path("uploads/<str:pk>/complete/", views.complete_upload),
    path("uploads/<str:pk>/download/", views.upload_download),
]
