from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import manage_admin as m
from . import orders_admin as o

router = SimpleRouter(trailing_slash=True)
router.register("couriers", m.CourierViewSet, basename="admin-couriers")
router.register("fabs", m.PartnerFabViewSet, basename="admin-fabs")
router.register("capabilities", m.CapabilityViewSet, basename="admin-capabilities")
router.register("faqs", m.FAQViewSet, basename="admin-faqs")
router.register("holidays", m.HolidayViewSet, basename="admin-holidays")
router.register("messages", m.MessageViewSet, basename="admin-messages")

urlpatterns = [
    path("dashboard/", o.dashboard),
    path("orders/", o.order_list),
    path("orders.csv", o.orders_csv),
    path("orders/<str:ref>/", o.order_view),
    path("orders/<str:ref>/status/", o.order_status),
    path("orders/<str:ref>/comments/", o.order_comment),
    path("orders/<str:ref>/attachments/", o.attachment_upload),
    path("orders/<str:ref>/fab/", o.order_fab),
    path("orders/<str:ref>/shipping/", o.order_shipping),
    path("orders/<str:ref>/payment/", o.order_payment),
    path("orders/<str:ref>/rating/", o.order_rating),
    path("orders/<str:ref>/files/<str:upload_id>/", o.order_file),
    path("ratecards/", m.rate_cards),
    path("ratecards/<str:version>/", m.rate_card_detail),
    path("quotes/manual/", m.manual_quotes),
    path("quotes/<str:pk>/manual-price/", m.manual_price),
    path("customers/", m.customers),
    path("customers/<str:pk>/", m.customer_patch),
    path("site/", m.site_settings),
    path("", include(router.urls)),
]
