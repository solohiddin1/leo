from django.db.models import QuerySet

from apps.shared.models import CatalogBanner


class CatalogBannerRepo:
    @staticmethod
    def get_active_list() -> QuerySet[CatalogBanner]:
        return CatalogBanner.objects.filter(is_active=True)
