"""Root URL configuration for Golden Bite."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from restaurant import views as restaurant_views
from restaurant.sitemaps import StaticPagesSitemap

sitemaps = {
    "pages": StaticPagesSitemap,
}

urlpatterns = [
    # Staff-only Billing & PDF Scanner Workspace inside Django Admin
    path(
        "admin/billing/",
        admin.site.admin_view(restaurant_views.admin_billing),
        name="admin_billing",
    ),
    path(
        "admin/billing/scan-pdf/",
        admin.site.admin_view(restaurant_views.scan_billing_pdf),
        name="admin_scan_billing_pdf",
    ),
    path(
        "admin/billing/download-pdf/",
        admin.site.admin_view(restaurant_views.download_live_billing_pdf),
        name="admin_download_live_billing_pdf",
    ),
    path(
        "admin/billing/<int:pk>/pdf/",
        admin.site.admin_view(restaurant_views.download_saved_billing_pdf),
        name="admin_download_saved_billing_pdf",
    ),
    path("admin/", admin.site.urls),
    path(
        "sitemap.xml",
        sitemap,
        {"sitemaps": sitemaps},
        name="django.contrib.sitemaps.views.sitemap",
    ),
    path("", include("restaurant.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = "restaurant.views.custom_404"
handler500 = "restaurant.views.custom_500"
