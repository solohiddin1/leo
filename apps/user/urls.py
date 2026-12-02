from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from apps.user.api.views.device_add import DeviceAddView
from apps.user.api.views.device_delete import DeviceDeleteView
from apps.user.api.views.job import JobsAPIView
from apps.user.api.views.login import LoginAPIView
from apps.user.api.views.logout import LogoutAPIView
from apps.user.api.views.profile import (
    ProfileAPIView,
    ProfileUpdateAPIView,
    UserLangUpdateAPIView,
)
from apps.user.api.views.profile_image import UserUpdateProfileImage
from apps.user.api.views.register import RegisterAPIView
from apps.user.api.views.set_password import SetPasswordAPIView
from apps.user.api.views.store import UserRedeemedStoreListView
from apps.user.api.views.telegram_otp import (
    TelegramOtpPollView,
    TelegramOtpVerifyView,
    TelegramOtpView,
    TelegramWebhookView,
)

urlpatterns = [
    # path("register/", RegisterAPIView.as_view(), name="index"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("telegram_otp_request/", TelegramOtpView.as_view(), name="telegram_otp"),
    path("telegram_webhook/", TelegramWebhookView.as_view(), name="telegram_webhook"),
    path("telegram_otp_poll/", TelegramOtpPollView.as_view(), name="telegram_otp_poll"),
    path("telegram_otp_verify/", TelegramOtpVerifyView.as_view(), name="telegram_otp_verify"),
    path("login/", LoginAPIView.as_view(), name="login"),
    path("logout/", LogoutAPIView.as_view(), name="logout"),
    path("set_password/", SetPasswordAPIView.as_view(), name="set_password"),
    path("profile/", ProfileAPIView.as_view(), name="profile"),
    path("update_profile/", ProfileUpdateAPIView.as_view(), name="profile_update"),
    path("update_lang/", UserLangUpdateAPIView.as_view(), name="update_lang"),
    path("jobs/", JobsAPIView.as_view(), name="jobs"),
    path("redeemed-stores/", UserRedeemedStoreListView.as_view(), name="redeemed_stores"),
    path("devices/add/", DeviceAddView.as_view(), name="device_add"),
    path("devices/<int:device_id>/delete/", DeviceDeleteView.as_view(), name="device_delete"),
    path("update_image/", UserUpdateProfileImage.as_view(), name="update_profile_image"),
]
