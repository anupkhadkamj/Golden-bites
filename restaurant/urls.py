"""Application URL routes for all 14 Golden Bite pages, SEO, and PWA."""

from django.urls import path

from . import views

app_name = "restaurant"

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("menu/", views.menu, name="menu"),
    path("menu/search/", views.menu_search_api, name="menu_search"),
    path("menu/quick-update/<int:pk>/", views.quick_update_menu_item, name="quick_update_menu_item"),
    path("menu/order/", views.place_order, name="place_order"),
    path("billing/", views.billing, name="billing"),
    path("billing/scan-pdf/", views.scan_billing_pdf, name="scan_billing_pdf"),
    path("billing/download-pdf/", views.download_live_billing_pdf, name="download_live_billing_pdf"),
    path("billing/<int:pk>/pdf/", views.download_saved_billing_pdf, name="download_saved_billing_pdf"),
    path("gallery/", views.gallery, name="gallery"),
    path("videos/", views.videos, name="videos"),
    path("reservation/", views.reservation, name="reservation"),
    path("contact/", views.contact, name="contact"),
    path("thank-you/", views.thank_you, name="thank_you"),
    path(
        "privacy-policy/",
        views.legal_page,
        {"page_type": "privacy"},
        name="privacy",
    ),
    path(
        "terms-and-conditions/",
        views.legal_page,
        {"page_type": "terms"},
        name="terms",
    ),
    path(
        "cookie-policy/",
        views.legal_page,
        {"page_type": "cookies"},
        name="cookies",
    ),
    path("offline/", views.offline, name="offline"),
    path("404/", views.custom_404, name="custom_404"),
    path("sitemap/", views.html_sitemap, name="html_sitemap"),
    path("robots.txt", views.robots_txt, name="robots_txt"),
    path("manifest.webmanifest", views.manifest_webmanifest, name="manifest"),
    path("sw.js", views.service_worker, name="service_worker"),
]
