from django.core.cache import cache
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.product.api.serializers.products import ProductListSerializer
from apps.product.repositories.product_repo import ProductRepo
from apps.shared.cache_utils import CATALOG_CACHE_NS, PUBLIC_CACHE_TTL, get_cache_version
from apps.shared.security import GeneralThrottle
from apps.shared.utils.paginator import CustomPagination


class ProductListApiView(GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = ProductListSerializer
    throttle_classes = [GeneralThrottle]
    pagination_class = CustomPagination

    @extend_schema(
        operation_id="product_products_list",
        parameters=[
            OpenApiParameter(
                name='subcategory',
                type=int,
                location=OpenApiParameter.QUERY,
                description='Filter or page number',
                required=False
            )
        ]
    )
    def get(self, request, *args, **kwargs):
        subcategory_id = request.query_params.get("subcategory")
        if subcategory_id is not None and not subcategory_id.isdigit():
            subcategory_id = None

        page_num = request.query_params.get("page", "1")
        page_size = request.query_params.get("page_size", "default")
        ver = get_cache_version(CATALOG_CACHE_NS)
        cache_key = (
            f"products:v{ver}:{request.get_host()}:"
            f"sub{subcategory_id or 'all'}:p{page_num}:ps{page_size}"
        )
        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached)

        products = ProductRepo.get_active_list(
            subcategory_id=int(subcategory_id) if subcategory_id else None
        )
        page = self.paginate_queryset(products)
        serializer = self.get_serializer(page, many=True)
        resp = self.get_paginated_response(serializer.data)
        cache.set(cache_key, resp.data, PUBLIC_CACHE_TTL)
        return resp
