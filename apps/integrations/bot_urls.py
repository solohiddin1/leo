from django.urls import path

from apps.integrations.bot_views import (
    BotBonusView,
    BotCartItemView,
    BotCartListView,
    BotCategoryListView,
    BotInfoView,
    BotOrderConfirmView,
    BotOrderView,
    BotProductDetailView,
    BotProductListView,
    BotRegionListView,
    BotSendSmsView,
    BotStoreListView,
    BotUserCheckView,
    BotUserView,
    BotVerifyPhoneView,
)

urlpatterns = [
    # User & Bot endpoints
    path("user/send-sms/", BotSendSmsView.as_view(), name="bot-send-sms"),
    path("user/verify/", BotVerifyPhoneView.as_view(), name="bot-verify"),
    path("user/check/<int:chat_id>/", BotUserCheckView.as_view(), name="bot-user-check"),
    path("user/regions/", BotRegionListView.as_view(), name="bot-regions"),
    path("user/info/", BotInfoView.as_view(), name="bot-info"),
    path("user/bonus/<str:code>/", BotBonusView.as_view(), name="bot-bonus"),
    path("user/stores/<int:chat_id>/", BotStoreListView.as_view(), name="bot-stores"),
    path("user/<int:chat_id>/", BotUserView.as_view(), name="bot-user-detail"),
    # Product / Cart / Order endpoints (Telegram WebApp front)
    path("product/categories/", BotCategoryListView.as_view(), name="bot-categories"),
    path("product/products/<int:subcategory_id>/<int:chat_id>/", BotProductListView.as_view(), name="bot-products"),
    path("product/<int:pk>/<int:chat_id>/", BotProductDetailView.as_view(), name="bot-product-detail"),
    path("product/my-cart/<int:chat_id>/", BotCartListView.as_view(), name="bot-cart"),
    path("product/my-cart/<int:chat_id>/<int:product_id>/", BotCartItemView.as_view(), name="bot-cart-item"),
    path("product/order/<int:chat_id>/", BotOrderView.as_view(), name="bot-order"),
    path("product/order/<int:chat_id>/<int:order_id>/confirm/", BotOrderConfirmView.as_view(), name="bot-order-confirm"),
]
