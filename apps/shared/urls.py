from django.urls import path

from apps.shared.api.views.app_info import GetAppInfoAPIView
from apps.shared.api.views.banner import GetBannerListAPIView
from apps.shared.api.views.catalog_banner import GetCatalogBannerListAPIView
from apps.shared.api.views.regions import GetRegionsAPIView
from apps.shared.api.views.training_video import (
    GetTrainingVideoListAPIView,
    TrainingVideoUploadAPIView,
)

urlpatterns = [
    path("regions/", GetRegionsAPIView.as_view(), name="regions"),
    path("banners/", GetBannerListAPIView.as_view(), name="banner-list"),
    path("catalog-banners/", GetCatalogBannerListAPIView.as_view(), name="catalog-banner-list"),
    path("app-info/", GetAppInfoAPIView.as_view(), name="app-info"),
    path("training-videos/", GetTrainingVideoListAPIView.as_view(), name="training-video-list"),
    path("training-videos/upload/", TrainingVideoUploadAPIView.as_view(), name="training-video-upload"),
]
