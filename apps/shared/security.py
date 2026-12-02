from django.contrib.auth.hashers import Argon2PasswordHasher
from rest_framework.throttling import SimpleRateThrottle


class TunedArgon2Hasher(Argon2PasswordHasher):
    memory_cost = 46080
    parallelism = 2
    time_cost = 2


class WindowThrottle(SimpleRateThrottle):
    limit = 60
    window = 60

    def get_rate(self):
        return f"{self.limit}/{self.window}"

    def parse_rate(self, rate):
        return self.limit, self.window


class GeneralThrottle(WindowThrottle):

    scope = "general"
    limit, window = 60, 60
    anon_limit, anon_window = 30, 60

    def allow_request(self, request, view):
        if request.user and request.user.is_authenticated:
            self.num_requests, self.duration = self.limit, self.window
        else:
            self.num_requests, self.duration = self.anon_limit, self.anon_window
        return super().allow_request(request, view)

    def get_cache_key(self, request, view):
        user = request.user
        ident = f"user:{user.pk}" if user and user.is_authenticated else f"ip:{self.get_ident(request)}"
        return self.cache_format % {"scope": self.scope, "ident": ident}


class GeneralUserThrottle(GeneralThrottle):
    pass


class IpRateThrottle(WindowThrottle):
    scope = "ip_rate"
    limit, window = 30, 60

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class LoginIpThrottle(WindowThrottle):
    scope = "login_ip"
    limit, window = 5, 60

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class LoginIpHourlyThrottle(LoginIpThrottle):
    scope = "login_ip_hour"
    limit, window = 30, 3600


class LoginAccountThrottle(WindowThrottle):
    scope = "login_account"
    limit, window = 10, 900

    def get_cache_key(self, request, view):
        ident = str(
            request.data.get("username")
            or request.data.get("phone")
            or request.data.get("phone_number")
            or request.data.get("token")
            or ""
        ).lower().strip()
        if not ident:
            return None
        return self.cache_format % {"scope": self.scope, "ident": ident}
