from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.generics import ListAPIView

from apps.shared.models import Store
from apps.shared.permission.client import ClientPermission
from apps.shared.utils.utils import success_response
from apps.user.api.serializers.store import StoreSerializer


@extend_schema(
    parameters=[
        OpenApiParameter(
            name="all_stores",
            type=bool,
            location=OpenApiParameter.QUERY,
            description="Fetch all stores regardless of bonus code claims",
            required=False,
        )
    ]
)
class UserRedeemedStoreListView(ListAPIView):
    permission_classes = [ClientPermission]
    serializer_class = StoreSerializer

    def get_queryset(self):
        user = self.request.user
        base_stores = (
            Store.objects.filter(region_id=user.region_id)
            if user.region_id
            else Store.objects.all()
        )

        all_stores = self.request.query_params.get("all_stores", "").lower() == "true"
        if all_stores:
            return base_stores

        user_stores = base_stores.filter(bonus_claims__user=user).distinct()
        if not user_stores.exists():
            return base_stores
        return user_stores

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return success_response(serializer.data)
