from django.core.cache import cache
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny

from apps.product.api.serializers.get_categories import SubCategoryDetailSerializer
from apps.product.models import SubCategory
from apps.shared.cache_utils import CATALOG_CACHE_NS, PUBLIC_CACHE_TTL, get_cache_version
from apps.shared.security import GeneralThrottle
from apps.shared.utils.utils import success_response


class SubCategoriesApiView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = SubCategoryDetailSerializer
    throttle_classes = [GeneralThrottle]
    queryset = SubCategory.objects.prefetch_related("subcategory_set").all()

    def get(self, request, *args, **kwargs):
        ver = get_cache_version(CATALOG_CACHE_NS)
        cache_key = f"subcategories:v{ver}:{request.get_host()}"
        cached = cache.get(cache_key)
        if cached is not None:
            return success_response(cached)

        serializer = self.get_serializer(self.get_queryset(), many=True)
        cache.set(cache_key, serializer.data, PUBLIC_CACHE_TTL)
        return success_response(serializer.data)
