from rest_framework import serializers

from apps.shared.models import CatalogBanner


class CatalogBannerSerializer(serializers.ModelSerializer):
    class Meta:
        model = CatalogBanner
        fields = ["id", "image", "image_compressed", "ordering"]
