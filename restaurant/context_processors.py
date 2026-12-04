"""Global template context processor loading dynamic restaurant CMS data."""

from django.core.cache import cache
from django.utils import timezone

from .models import (
    OpeningHour,
    RestaurantInfo,
    SITE_CONTEXT_CACHE_KEY,
    SocialLink,
)


def _load_shared_site_data() -> dict:
    cached = cache.get(SITE_CONTEXT_CACHE_KEY)
    if cached is not None:
        return cached

    site_info = RestaurantInfo.load()
    opening_hours = list(OpeningHour.objects.all())
    social_links = list(SocialLink.objects.filter(is_active=True))

    payload = {
        "site_info": site_info,
        "opening_hours": opening_hours,
        "social_links": social_links,
    }
    cache.set(SITE_CONTEXT_CACHE_KEY, payload, timeout=300)
    return payload


def site_context(request) -> dict:
    data = _load_shared_site_data()
    canonical_url = request.build_absolute_uri(request.path)
    return {
        **data,
        "current_year": timezone.localdate().year,
        "canonical_url": canonical_url,
    }
