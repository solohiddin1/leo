from datetime import timedelta
from os import getenv
from pathlib import Path

from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = getenv("SECRET_KEY")

DEBUG = "True"

ALLOWED_HOSTS = ["*"]

BASE = [
    "apps.shared",
    "jazzmin",
    "modeltranslation",
    # "django.contrib.admin",
    "root.admin_site.MyAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

LIBS = [
    "rest_framework",
    "drf_spectacular",
    "rest_framework_simplejwt.token_blacklist"
]

APPS = [
    "apps.user",
    "apps.product",
    "apps.order",
    "apps.transaction",
    "apps.notification",
    "apps.integrations",
]

INSTALLED_APPS = BASE + LIBS + APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.shared.middleware.middleware.RequestResponseLoggingMiddleware",
]

ROOT_URLCONF = "root.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        }
    },
]

WSGI_APPLICATION = "root.wsgi.application"


# Database
# https://docs.djangoproject.com/en/6.0/ref/settings/#databases

# DATABASES = {
#     "default": {
#         "ENGINE": "django.db.backends.sqlite3",
#         "NAME": BASE_DIR / "db.sqlite3",
#         "OPTIONS": {
#             "timeout": 20,
#             "init_command": (
#                 "PRAGMA journal_mode=WAL;"
#                 "PRAGMA synchronous=NORMAL;"
#                 "PRAGMA busy_timeout=5000;"
#             ),
#         },
#     }
# }

DATABASES = {
    'default': {
        'ENGINE': getenv('DB_ENGINE'),
        'NAME': getenv('DB_NAME'),
        'USER': getenv('DB_USER'),
        'PASSWORD': getenv('DB_PASSWORD'),
        'HOST': getenv('DB_HOST'),
        'PORT': getenv('DB_PORT'),

        'CONN_MAX_AGE': int(getenv('DB_CONN_MAX_AGE', default=300)),
        'CONN_HEALTH_CHECKS': True,
    }
}

AUTH_USER_MODEL = "user.User"

# Password validation
# https://docs.djangoproject.com/en/6.0/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization
# https://docs.djangoproject.com/en/6.0/topics/i18n/

LANGUAGE_CODE = "uz"

TIME_ZONE = "Asia/Tashkent"

USE_I18N = True

USE_TZ = True


STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "static"
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"

SPECTACULAR_SETTINGS = {
    "TITLE": "Leo API",
    "VERSION": "1.0.0",
    "DESCRIPTION": "Leo API documentation",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "SWAGGER_UI_SETTINGS": {
        "tagsSorter": "none",
        "operationsSorter": "none",
    },
}

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.shared.core.exceptions.custom_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "1000/day",  # no auth
        "user": "10000/day",  # with auth
        "dashboard_auth": "3/5min",
        "otp": "5/hour",
        "login": "10/hour",
        "general": "100/hour",
        "ip_rate": "100/hour",
    },
}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": "redis://127.0.0.1:6379/1",
        "OPTIONS": {
            # "CLIENT_CLASS": "django_redis.client.DefaultClient",
            # "SOCKET_CONNECT_TIMEOUT": 5,
            # "SOCKET_TIMEOUT": 5,
            "socket_connect_timeout": 5,
            "socket_timeout": 5,
        }
    }
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(days=7),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}

PASSWORD_HASHERS = [
    "apps.shared.security.TunedArgon2Hasher",
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    # "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]

# LOGGING = {
#     "version": 1,
#     "handlers": {"console": {"class": "logging.StreamHandler"}},
#     "loggers": {"django.db.backends": {"handlers": ["console"], "level": "DEBUG"}},
# }

MODELTRANSLATION_DEFAULT_LANGUAGE = "uz"
MODELTRANSLATION_LANGUAGES = ("uz", "ru")
MODELTRANSLATION_FALLBACK_LANGUAGES = ("uz", "ru")

LANGUAGES = (
    ("uz", "O'zbekcha"),
    ("ru", "Русский"),
)

TELEGRAM_BOT_USERNAME = getenv("TELEGRAM_BOT_USERNAME")
TELEGRAM_BOT_TOKEN = getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_LOGIN_TOKEN_TTL_MINUTES = int(getenv("TELEGRAM_LOGIN_TOKEN_TTL_MINUTES", "5"))
TELEGRAM_LOGIN_RETURN_URL = getenv(
    "TELEGRAM_LOGIN_RETURN_URL", "http://localhost:8000/"
)

# for admin
# TELEGRAM_BOT_TOKEN is for client
TELEGRAM_ADMIN_BOT_TOKEN = getenv("TELEGRAM_ADMIN_BOT_TOKEN")
TELEGRAM_ADMIN_CHAT_ID = getenv("TELEGRAM_ADMIN_CHAT_ID")

FIREBASE_CREDENTIALS_FILE = getenv(
    "FIREBASE_CREDENTIALS_FILE", str("firebase/leo-usta-firebase-adminsdk-fbsvc-41b6970f3f.json")
)

INTERNAL_API_TOKEN = getenv("INTERNAL_API_TOKEN")

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
DATA_UPLOAD_MAX_NUMBER_FIELDS = 2500000
