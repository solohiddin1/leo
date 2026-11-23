from drf_spectacular.utils import extend_schema
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny

from apps.shared.api.serializers.catalog_banner import CatalogBannerSerializer
from apps.shared.repositories.catalog_banner_repo import CatalogBannerRepo
from apps.shared.security import GeneralThrottle
from apps.shared.utils.utils import success_response


class GetCatalogBannerListAPIView(GenericAPIView):
    permission_classes = [AllowAny]
    throttle_classes = [GeneralThrottle]
    serializer_class = CatalogBannerSerializer

    @extend_schema(operation_id="shared_catalog_banners_list")
    def get(self, request, *args, **kwargs):
        banners = CatalogBannerRepo.get_active_list()
        serializer = self.get_serializer(banners, many=True)
        return success_response(serializer.data)
