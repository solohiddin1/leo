from drf_spectacular.utils import extend_schema
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.shared.security import LoginAccountThrottle, LoginIpHourlyThrottle, LoginIpThrottle
from apps.shared.utils.result_codes import ERROR_CODE_MAP, ResultCodes
from apps.shared.utils.utils import error_response, success_response
from apps.user.api.serializers.telegram_otp_verify import TelegramOtpVerifySerializer
from apps.user.services.telegram import TgOtpService


@extend_schema(tags=['user'])
class TelegramOtpView(GenericAPIView):
    permission_classes = [AllowAny]
    throttle_classes = [LoginIpThrottle, LoginIpHourlyThrottle]
    serializer_class = None

    def post(self, request, *args, **kwargs):
        try:
            return success_response(TgOtpService.request())
        except Exception as e:
            return error_response(
                ResultCodes.UNKNOWN_ERROR, {"en": str(e), "ru": str(e), "uz": str(e)}
            )


@extend_schema(exclude=True)
class TelegramWebhookView(APIView):
    permission_classes = [AllowAny]
    serializer_class = None

    def post(self, request, *args, **kwargs):
        print("Telegram Webhook Data:", request.data)
        TgOtpService.handle_update(request.data)
        return Response({"ok": True})


@extend_schema(exclude=True)
class TelegramOtpPollView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = None

    def get(self, request, *args, **kwargs):
        token = request.query_params.get("token")
        if not token:
            return error_response(
                ResultCodes.UNKNOWN_ERROR,
                {
                    "en": "token required",
                    "ru": "token required",
                    "uz": "token required",
                },
            )
        result = TgOtpService.poll(token)
        return success_response(result)


class TelegramOtpVerifyView(GenericAPIView):
    permission_classes = [AllowAny]
    throttle_classes = [LoginIpThrottle, LoginIpHourlyThrottle, LoginAccountThrottle]
    serializer_class = TelegramOtpVerifySerializer

    def post(self, request, *args, **kwargs):
        token = request.data.get("token")
        otp = request.data.get("otp")
        if not token or not otp:
            return error_response(
                ResultCodes.INVALID_REQUEST,
                {
                    "en": "token and otp required",
                    "ru": "token and otp required",
                    "uz": "token va otp talab qilinadi",
                },
            )
        result = TgOtpService.verify_otp(token, otp)
        if "error" in result:
            error_key = result["error"]
            return error_response(
                ERROR_CODE_MAP.get(error_key, ResultCodes.UNKNOWN_ERROR),
            )
        return success_response(result)
