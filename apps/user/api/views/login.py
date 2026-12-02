from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny

from apps.shared.security import LoginAccountThrottle, LoginIpHourlyThrottle, LoginIpThrottle
from apps.user.api.serializers.login import LoginSerializer
from apps.user.models import User
from apps.user.services.user_service import UserService


class LoginAPIView(GenericAPIView):
    serializer_class = LoginSerializer
    queryset = User.objects.all()
    permission_classes = [AllowAny]
    throttle_classes = [LoginIpThrottle, LoginIpHourlyThrottle, LoginAccountThrottle]

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        username = serializer.validated_data.get("username")
        password = serializer.validated_data.get("password")
        return UserService.login(username, password)
