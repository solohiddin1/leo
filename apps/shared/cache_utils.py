from django.core.cache import cache

CATALOG_CACHE_NS = "catalog"
BANNER_CACHE_NS = "banner"
PUBLIC_CACHE_TTL = 60 * 15  # 15 minutes


def _version_key(namespace: str) -> str:
    return f"cache_version:{namespace}"


def get_cache_version(namespace: str) -> int:
    key = _version_key(namespace)
    ver = cache.get(key)
    if ver is None:
        ver = 1
        cache.set(key, ver, timeout=None)
    return int(ver)


def bump_cache_version(namespace: str) -> None:
    key = _version_key(namespace)
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 2, timeout=None)
