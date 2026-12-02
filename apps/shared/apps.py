from django.apps import AppConfig


class SharedConfig(AppConfig):
    name = "apps.shared"
    label = "shared"

    def ready(self):
        import apps.shared.signals  # noqa: F401
