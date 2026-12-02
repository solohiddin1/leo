from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.shared.cache_utils import BANNER_CACHE_NS, bump_cache_version
from apps.shared.models import Banner, CatalogBanner


@receiver([post_save, post_delete], sender=Banner)
@receiver([post_save, post_delete], sender=CatalogBanner)
def invalidate_banner_cache(sender, **kwargs):
    bump_cache_version(BANNER_CACHE_NS)
