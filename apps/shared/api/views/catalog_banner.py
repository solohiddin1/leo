from django.core.cache import cache
from drf_spectacular.utils import extend_schema
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny

from apps.shared.api.serializers.catalog_banner import CatalogBannerSerializer
from apps.shared.cache_utils import BANNER_CACHE_NS, PUBLIC_CACHE_TTL, get_cache_version
from apps.shared.repositories.catalog_banner_repo import CatalogBannerRepo
from apps.shared.security import GeneralThrottle
from apps.shared.utils.utils import success_response


class GetCatalogBannerListAPIView(GenericAPIView):
    permission_classes = [AllowAny]
    throttle_classes = [GeneralThrottle]
    serializer_class = CatalogBannerSerializer

    @extend_schema(operation_id="shared_catalog_banners_list")
    def get(self, request, *args, **kwargs):
        ver = get_cache_version(BANNER_CACHE_NS)
        cache_key = f"catalog_banners:v{ver}:{request.get_host()}"
        cached = cache.get(cache_key)
        if cached is not None:
            return success_response(cached)

        banners = CatalogBannerRepo.get_active_list()
        serializer = self.get_serializer(banners, many=True)
        cache.set(cache_key, serializer.data, PUBLIC_CACHE_TTL)
        return success_response(serializer.data)
