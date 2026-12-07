"""Comprehensive test suite for Golden Bite website, CMS, forms, SEO, and PWA."""

from __future__ import annotations

import io
import json
import shutil
import tempfile
import time
from datetime import time as dt_time
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import (
    BillingLineItem,
    BillingRecord,
    ContactEnquiry,
    FAQItem,
    FoodOrder,
    FoodOrderItem,
    GalleryCategory,
    GalleryImage,
    LegalPage,
    MenuCategory,
    MenuItem,
    OpeningHour,
    Promotion,
    Reservation,
    RestaurantInfo,
    Testimonial,
    VideoItem,
)
from .utils import (
    extract_google_maps_embed_src,
    format_nepali_currency,
    parse_video_embed_url,
)


def _make_png_upload(name: str = "sample.png", size=(400, 300)) -> SimpleUploadedFile:
    buf = io.BytesIO()
    Image.new("RGB", size, color=(180, 165, 145)).save(buf, format="PNG")
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type="image/png")


class PagesAndSEOStatusTests(TestCase):
    """Verify all 14 required pages, SEO files, and PWA endpoints."""

    def test_all_required_pages_load(self):
        routes = [
            "restaurant:home",
            "restaurant:about",
            "restaurant:menu",
            "restaurant:gallery",
            "restaurant:videos",
            "restaurant:reservation",
            "restaurant:contact",
            "restaurant:thank_you",
            "restaurant:privacy",
            "restaurant:terms",
            "restaurant:cookies",
            "restaurant:offline",
            "restaurant:html_sitemap",
        ]
        for route in routes:
            with self.subTest(route=route):
                resp = self.client.get(reverse(route))
                self.assertEqual(resp.status_code, 200)
                self.assertContains(resp, "Golden Bite")

    def test_custom_404_page(self):
        resp = self.client.get("/this-page-does-not-exist-anywhere/")
        self.assertEqual(resp.status_code, 404)
        self.assertContains(resp, "Page Not Found", status_code=404)

        preview_resp = self.client.get(reverse("restaurant:custom_404"))
        self.assertEqual(preview_resp.status_code, 404)
        self.assertContains(preview_resp, "We Could Not Find That Page", status_code=404)

    def test_sitemap_xml_and_robots_txt(self):
        xml_resp = self.client.get("/sitemap.xml")
        self.assertEqual(xml_resp.status_code, 200)
        self.assertIn("application/xml", xml_resp["Content-Type"])
        self.assertContains(xml_resp, "/menu/")
        self.assertContains(xml_resp, "/reservation/")

        robots_resp = self.client.get("/robots.txt")
        self.assertEqual(robots_resp.status_code, 200)
        self.assertContains(robots_resp, "Sitemap:")
        self.assertContains(robots_resp, "Disallow: /admin/")

    def test_pwa_manifest_and_service_worker(self):
        manifest_resp = self.client.get("/manifest.webmanifest")
        self.assertEqual(manifest_resp.status_code, 200)
        self.assertIn("application/manifest+json", manifest_resp["Content-Type"])
        data = json.loads(manifest_resp.content)
        self.assertEqual(data["display"], "standalone")
        self.assertEqual(data["scope"], "/")
        self.assertGreaterEqual(len(data["icons"]), 2)

        sw_resp = self.client.get("/sw.js")
        self.assertEqual(sw_resp.status_code, 200)
        self.assertEqual(sw_resp["Service-Worker-Allowed"], "/")
        self.assertContains(sw_resp, "/offline/")


class FormsAndSpamProtectionTests(TestCase):
    """Verify reservation & contact form validation, persistence, and spam protection."""

    def test_valid_reservation_saves_and_redirects(self):
        future_date = (timezone.localdate() + timedelta(days=3)).isoformat()
        payload = {
            "full_name": "Aarav Bhandari",
            "phone": "+977-9848700001",
            "email": "aarav@example.com",
            "reservation_date": future_date,
            "reservation_time": "19:30",
            "guest_count": 4,
            "seating_preference": "family_dining",
            "special_requests": "Corner table if available",
            "website": "",
            "form_loaded_at": str(int(time.time()) - 10),
        }
        resp = self.client.post(reverse("restaurant:reservation"), data=payload, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Reservation.objects.count(), 1)
        booking = Reservation.objects.first()
        self.assertEqual(booking.status, "pending")
        self.assertContains(resp, booking.reference_code)
        self.assertContains(resp, "Aarav Bhandari")

    def test_reservation_rejects_past_date_and_honeypot(self):
        past_date = (timezone.localdate() - timedelta(days=2)).isoformat()
        payload = {
            "full_name": "Test Guest",
            "phone": "9848712345",
            "email": "guest@example.com",
            "reservation_date": past_date,
            "reservation_time": "19:00",
            "guest_count": 2,
            "seating_preference": "any",
            "website": "https://spam.example",
            "form_loaded_at": str(int(time.time()) - 10),
        }
        resp = self.client.post(reverse("restaurant:reservation"), data=payload)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Reservation.objects.count(), 0)

    def test_valid_contact_enquiry_saves_and_redirects(self):
        payload = {
            "full_name": "Pratiksha Joshi",
            "email": "pratiksha@example.com",
            "phone": "9800001122",
            "subject": "Family Celebration Enquiry",
            "message": "Hello, we would like to enquire about seating for 12 family members next Friday.",
            "website": "",
            "form_loaded_at": str(int(time.time()) - 10),
        }
        resp = self.client.post(reverse("restaurant:contact"), data=payload, follow=True)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(ContactEnquiry.objects.count(), 1)
        self.assertContains(resp, "Family Celebration Enquiry")

    def test_contact_rejects_honeypot_spam(self):
        FAQItem.objects.create(
            question="Can we book a family table?",
            answer="Yes, use our Reservation page.",
            display_order=1,
        )
        contact_page = self.client.get(reverse("restaurant:contact"))
        self.assertContains(contact_page, "Frequently Asked Questions")
        self.assertContains(contact_page, "Can we book a family table?")

        payload = {
            "full_name": "Bot User",
            "email": "bot@example.com",
            "subject": "Spam",
            "message": "This is an automated spam test message.",
            "website": "http://spam.invalid",
            "form_loaded_at": str(int(time.time()) - 10),
        }
        resp = self.client.post(reverse("restaurant:contact"), data=payload)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(ContactEnquiry.objects.count(), 0)


class DynamicCMSAndWebPTests(TestCase):
    """Verify dynamic CMS updates reflect live and uploaded images auto-convert to WebP."""

    def setUp(self):
        self._tmp_media = tempfile.mkdtemp(prefix="gb_test_media_")
        self._media_override = override_settings(MEDIA_ROOT=self._tmp_media)
        self._media_override.enable()

    def tearDown(self):
        self._media_override.disable()
        shutil.rmtree(self._tmp_media, ignore_errors=True)

    def test_dynamic_cms_content_and_webp_conversion(self):
        info = RestaurantInfo.load()
        info.phone = "+977-99-520000"
        info.address_line = "Bhimdatta Municipality"
        info.save()

        OpeningHour.objects.create(
            day_of_week=0,
            open_time=dt_time(8, 0),
            close_time=dt_time(22, 0),
        )

        cat = MenuCategory.objects.create(name="Test Kitchen", display_order=1)
        item = MenuItem.objects.create(
            category=cat,
            name="CMS Verification Plate",
            description="Created only inside automated test suite.",
            price=650,
            image=_make_png_upload("plate.png"),
            is_featured=True,
            is_available=True,
            is_vegetarian=True,
        )
        self.assertTrue(item.image.name.endswith(".webp"))

        gcat = GalleryCategory.objects.create(name="Test Space")
        gimg = GalleryImage.objects.create(
            category=gcat,
            title="Test Dining Corner",
            alt_text="Test Dining Corner photo",
            image=_make_png_upload("corner.png"),
        )
        self.assertTrue(gimg.image.name.endswith(".webp"))

        VideoItem.objects.create(
            title="Kitchen Film",
            embed_url="https://youtu.be/dQw4w9WgXcQ",
            is_featured=True,
        )
        Promotion.objects.create(title="Seasonal Gathering", description="Dynamic promo.")
        Testimonial.objects.create(guest_name="Verified Guest", quote="Warm evening hospitality.")

        home_resp = self.client.get(reverse("restaurant:home"))
        self.assertContains(home_resp, "CMS Verification Plate")
        self.assertContains(home_resp, "+977-99-520000")
        self.assertContains(home_resp, "Seasonal Gathering")
        self.assertContains(home_resp, "Verified Guest")
        self.assertContains(home_resp, "youtube-nocookie.com/embed/dQw4w9WgXcQ")

        menu_resp = self.client.get(reverse("restaurant:menu"))
        self.assertContains(menu_resp, "CMS Verification Plate")
        self.assertContains(menu_resp, "रु. 650")

        gallery_resp = self.client.get(reverse("restaurant:gallery"))
        self.assertContains(gallery_resp, "Test Dining Corner")

        video_resp = self.client.get(reverse("restaurant:videos"))
        self.assertContains(video_resp, "Kitchen Film")

        # Cleanup uploaded test files
        item.image.delete(save=False)
        gimg.image.delete(save=False)

    def test_url_parsers_enforce_safety(self):
        self.assertEqual(
            parse_video_embed_url("https://www.youtube.com/watch?v=abc123XYZ00"),
            "https://www.youtube-nocookie.com/embed/abc123XYZ00?rel=0",
        )
        self.assertEqual(
            parse_video_embed_url("https://vimeo.com/123456789"),
            "https://player.vimeo.com/video/123456789?dnt=1",
        )
        self.assertEqual(
            parse_video_embed_url(
                "https://www.tiktok.com/@golden.bite95/video/7624497683402607893?is_from_webapp=1"
            ),
            "https://www.tiktok.com/embed/v2/7624497683402607893",
        )
        self.assertEqual(parse_video_embed_url("javascript:alert(1)"), "")

        embed = extract_google_maps_embed_src(
            '<iframe src="https://www.google.com/maps/embed?pb=!1m18"></iframe>'
        )
        self.assertEqual(embed, "https://www.google.com/maps/embed?pb=!1m18")
        self.assertEqual(
            extract_google_maps_embed_src("https://evil.example/maps/embed"),
            "",
        )

    def test_admin_requires_auth_and_loads_when_authenticated(self):
        resp = self.client.get("/admin/")
        self.assertEqual(resp.status_code, 302)

        User = get_user_model()
        admin_user = User.objects.create_superuser("testadmin", "admin@example.com", "Str0ngPass!2026")
        self.client.force_login(admin_user)

        for admin_path in [
            "/admin/",
            "/admin/restaurant/restaurantinfo/",
            "/admin/restaurant/homepagecontent/",
            "/admin/restaurant/aboutpagecontent/",
            "/admin/restaurant/menucategory/",
            "/admin/restaurant/menuitem/",
            "/admin/restaurant/reservation/",
            "/admin/restaurant/foodorder/",
            "/admin/restaurant/billingrecord/",
            "/admin/restaurant/contactenquiry/",
        ]:
            r = self.client.get(admin_path, follow=True)
            self.assertEqual(r.status_code, 200)

        dash = self.client.get("/admin/")
        self.assertContains(dash, "Golden Bite Control Center")
        self.assertContains(dash, "How This Manager Works")
        self.assertContains(dash, "New Food Orders Waiting")


class MenuOrderingAndNepaliPricingTests(TestCase):
    """Verify category menu, Nepali Rupee prices, ratings, and Order Card API."""

    def setUp(self):
        self.cat_momo = MenuCategory.objects.create(name="Starters & Momo", display_order=1)
        self.cat_cafe = MenuCategory.objects.create(name="Cafe & Coffee", display_order=2)
        self.dish_momo = MenuItem.objects.create(
            category=self.cat_momo,
            name="Steam Chicken Momo",
            description="Served with sesame tomato achar.",
            price=260,
            rating="4.8",
            rating_count=42,
            is_available=True,
            is_signature=True,
        )
        self.dish_coffee = MenuItem.objects.create(
            category=self.cat_cafe,
            name="Himalayan Cappuccino",
            price=210,
            rating="4.7",
            is_available=True,
            is_vegetarian=True,
        )
        self.dish_unavailable = MenuItem.objects.create(
            category=self.cat_momo,
            name="Sold Out Special",
            price=450,
            is_available=False,
        )

    def test_nepali_currency_formatting(self):
        self.assertEqual(format_nepali_currency(260), "रु. 260")
        self.assertEqual(format_nepali_currency(1250), "रु. 1,250")
        self.assertEqual(format_nepali_currency(125000), "रु. 1,25,000")

    def test_menu_renders_categories_nepali_prices_ratings_and_order_card(self):
        resp = self.client.get(reverse("restaurant:menu"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Starters &amp; Momo")
        self.assertContains(resp, "Cafe &amp; Coffee")
        self.assertContains(resp, "Steam Chicken Momo")
        self.assertContains(resp, "रु. 260")
        self.assertContains(resp, "4.8")
        self.assertContains(resp, "data-order-card")
        self.assertContains(resp, f'data-add-to-order="{self.dish_momo.pk}"')

    def test_place_order_computes_authoritative_server_prices_and_receipt(self):
        payload = {
            "customer_name": "Dipak Pant",
            "phone": "+977-9848701122",
            "order_type": "dine_in",
            "table_number": "Table 5",
            "notes": "Less spicy please",
            "website": "",
            "items": [
                {"id": self.dish_momo.pk, "qty": 2, "price": 1},  # Forged price ignored
                {"id": self.dish_coffee.pk, "qty": 1},
            ],
        }
        resp = self.client.post(
            reverse("restaurant:place_order"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertEqual(FoodOrder.objects.count(), 1)

        order = FoodOrder.objects.first()
        # 2 * 260 + 1 * 210 = 730 (authoritative DB calculation)
        self.assertEqual(int(order.subtotal), 730)
        self.assertEqual(order.items.count(), 2)

        thanks = self.client.get(reverse("restaurant:thank_you"))
        self.assertEqual(thanks.status_code, 200)
        self.assertContains(thanks, order.order_code)
        self.assertContains(thanks, "Steam Chicken Momo")
        self.assertContains(thanks, "रु. 730")

    def test_place_order_validates_delivery_address_availability_and_spam(self):
        # Missing delivery address
        r_delivery = self.client.post(
            reverse("restaurant:place_order"),
            data=json.dumps(
                {
                    "customer_name": "Bimala Joshi",
                    "phone": "9848712345",
                    "order_type": "delivery",
                    "delivery_address": "",
                    "items": [{"id": self.dish_momo.pk, "qty": 1}],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(r_delivery.status_code, 400)

        # Unavailable dish rejected
        r_unavail = self.client.post(
            reverse("restaurant:place_order"),
            data=json.dumps(
                {
                    "customer_name": "Bimala Joshi",
                    "phone": "9848712345",
                    "order_type": "takeaway",
                    "items": [{"id": self.dish_unavailable.pk, "qty": 1}],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(r_unavail.status_code, 400)

        # Honeypot spam rejected
        r_spam = self.client.post(
            reverse("restaurant:place_order"),
            data=json.dumps(
                {
                    "customer_name": "Spam Bot",
                    "phone": "9848712345",
                    "order_type": "takeaway",
                    "website": "http://spam.invalid",
                    "items": [{"id": self.dish_momo.pk, "qty": 1}],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(r_spam.status_code, 400)
        self.assertEqual(FoodOrder.objects.count(), 0)

    def test_realtime_menu_search_api(self):
        resp = self.client.get(reverse("restaurant:menu_search"), {"q": "momo", "diet": "available"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["items"][0]["name"], "Steam Chicken Momo")
        self.assertEqual(data["items"][0]["nepali_price"], "रु. 260")

        # Sorting by price ascending
        sorted_resp = self.client.get(reverse("restaurant:menu_search"), {"sort": "price_asc", "diet": "available"})
        sorted_items = sorted_resp.json()["items"]
        self.assertEqual(sorted_items[0]["name"], "Himalayan Cappuccino")
        self.assertEqual(sorted_items[1]["name"], "Steam Chicken Momo")

    def test_staff_quick_update_menu_item_live(self):
        url = reverse("restaurant:quick_update_menu_item", args=[self.dish_momo.pk])
        # Non-staff guest rejected with 403
        unauth = self.client.post(
            url,
            data=json.dumps({"name": "Hacked", "price": "1"}),
            content_type="application/json",
        )
        self.assertEqual(unauth.status_code, 403)

        # Authenticated staff updates price, rating, and availability in real time
        User = get_user_model()
        staff = User.objects.create_superuser("menuadmin", "menu@example.com", "Str0ngPass!2026")
        self.client.force_login(staff)
        res = self.client.post(
            url,
            data=json.dumps(
                {
                    "name": "Special Steam Chicken Momo",
                    "price": "295",
                    "rating": "4.9",
                    "is_available": True,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["item"]["nepali_price"], "रु. 295")

        # Live search API reflects the update immediately
        live = self.client.get(reverse("restaurant:menu_search"), {"q": "Special Steam"}).json()
        self.assertEqual(live["count"], 1)
        self.assertEqual(live["items"][0]["nepali_price"], "रु. 295")
        self.assertEqual(live["items"][0]["rating"], "4.9")


def _make_sample_invoice_pdf_bytes() -> bytes:
    """Create a real, valid, text-selectable PDF invoice in memory for scanner testing."""
    lines = [
        "TAX INVOICE",
        "Invoice No: INV-2083-0199",
        "Date: 2026-11-24",
        "Customer Name: Himal Traders Mahendranagar",
        "Buyer PAN: 601234567",
        "Phone: 9848712345",
        "Address: Bhimdatta-4, Mahendranagar",
        "Steam Chicken Momo    2    260.00    520.00",
        "Thakali Khana Set    1    580.00    580.00",
        "Subtotal: NPR 1100.00",
        "VAT (13%): NPR 143.00",
        "Grand Total: NPR 1243.00",
        "Payment: eSewa",
    ]
    ops = ["BT", "/F1 11 Tf", "50 760 Td", "15 TL"]
    for idx, line in enumerate(lines):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        ops.append(f"({escaped}) Tj" if idx == 0 else f"T* ({escaped}) Tj")
    ops.append("ET")
    stream = "\n".join(ops).encode("latin-1")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        f"5 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n",
    ]
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = []
    for obj in objs:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        buf.write(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.write(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF".encode("latin-1")
    )
    return buf.getvalue()


class BillingAndPDFScannerTests(TestCase):
    """Verify Billing is removed from public site and works strictly inside Django Admin."""

    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_superuser("billadmin", "bill@example.com", "Str0ngPass!2026")

    def test_public_billing_removed_and_admin_billing_requires_staff(self):
        # Public /billing/ is removed (404)
        pub_resp = self.client.get("/billing/")
        self.assertEqual(pub_resp.status_code, 404)

        # Admin billing requires login (302 redirect to /admin/login/)
        unauth = self.client.get(reverse("admin_billing"))
        self.assertEqual(unauth.status_code, 302)

    def test_billing_page_loads_and_saves_bill_with_pan_and_vat(self):
        self.client.force_login(self.staff)
        get_resp = self.client.get(reverse("admin_billing"))
        self.assertEqual(get_resp.status_code, 200)
        self.assertContains(get_resp, "Scan PDF")

        post_resp = self.client.post(
            reverse("admin_billing"),
            data={
                "bill_type": "sale",
                "invoice_number": "INV-2083-101",
                "bill_date": timezone.localdate().isoformat(),
                "party_name": "Kiran Bhatt",
                "party_pan": "601234567",
                "party_phone": "9848709988",
                "party_address": "Mahendranagar",
                "subtotal": "0",
                "discount_amount": "0",
                "vat_percent": "13.00",
                "vat_amount": "0",
                "grand_total": "0",
                "payment_method": "esewa",
                "payment_status": "paid",
                "item_description[]": ["Steam Chicken Momo", "Himalayan Cappuccino"],
                "item_quantity[]": ["2", "1"],
                "item_rate[]": ["260", "210"],
            },
        )
        self.assertEqual(post_resp.status_code, 200)
        self.assertEqual(BillingRecord.objects.count(), 1)
        bill = BillingRecord.objects.first()
        self.assertEqual(bill.party_pan, "601234567")
        # 2*260 + 210 = 730; 13% VAT = 94.90; Grand Total = 824.90
        self.assertEqual(str(bill.subtotal), "730.00")
        self.assertEqual(str(bill.vat_amount), "94.90")
        self.assertEqual(str(bill.grand_total), "824.90")
        self.assertEqual(bill.line_items.count(), 2)

    def test_scan_billing_pdf_extracts_pan_invoice_items_and_totals(self):
        self.client.force_login(self.staff)
        pdf_bytes = _make_sample_invoice_pdf_bytes()
        upload = SimpleUploadedFile("invoice.pdf", pdf_bytes, content_type="application/pdf")
        resp = self.client.post(
            reverse("admin_scan_billing_pdf"),
            data={"pdf_file": upload},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["has_text"])
        fields = data["fields"]
        self.assertEqual(fields["party_pan"], "601234567")
        self.assertEqual(fields["invoice_number"], "INV-2083-0199")
        self.assertEqual(fields["bill_date"], "2026-11-24")
        self.assertEqual(fields["party_name"], "Himal Traders Mahendranagar")
        self.assertEqual(fields["subtotal"], "1100.00")
        self.assertEqual(fields["vat_amount"], "143.00")
        self.assertEqual(fields["grand_total"], "1243.00")
        self.assertEqual(fields["payment_method"], "esewa")
        self.assertGreaterEqual(len(data["line_items"]), 2)

    def test_scan_billing_pdf_rejects_non_pdf_file(self):
        self.client.force_login(self.staff)
        fake = SimpleUploadedFile("notapdf.pdf", b"hello world", content_type="application/pdf")
        resp = self.client.post(reverse("admin_scan_billing_pdf"), data={"pdf_file": fake})
        self.assertEqual(resp.status_code, 400)

    def test_download_live_and_saved_billing_pdf(self):
        self.client.force_login(self.staff)
        # Live PDF download directly from billing form values
        live_resp = self.client.post(
            reverse("admin_download_live_billing_pdf"),
            data={
                "bill_type": "sale",
                "invoice_number": "INV-2083-777",
                "bill_date": "2026-11-24",
                "party_name": "Sita Bohara",
                "party_pan": "601234567",
                "vat_percent": "13.00",
                "item_description[]": ["Steam Chicken Momo"],
                "item_quantity[]": ["2"],
                "item_rate[]": ["260"],
            },
        )
        self.assertEqual(live_resp.status_code, 200)
        self.assertEqual(live_resp["Content-Type"], "application/pdf")
        self.assertTrue(live_resp.content.startswith(b"%PDF-1.4"))
        self.assertIn(b"601234567", live_resp.content)
        self.assertIn(b"INV-2083-777", live_resp.content)

        # Saved bill PDF requires staff auth, then returns valid PDF
        bill = BillingRecord.objects.create(
            invoice_number="INV-SAVED-1",
            party_name="Ramesh Saud",
            party_pan="609876543",
            subtotal=500,
            vat_percent=13,
            vat_amount=65,
            grand_total=565,
        )
        self.client.logout()
        unauth = self.client.get(reverse("admin_download_saved_billing_pdf", args=[bill.pk]))
        self.assertEqual(unauth.status_code, 302)

        self.client.force_login(self.staff)
        saved_resp = self.client.get(reverse("admin_download_saved_billing_pdf", args=[bill.pk]))
        self.assertEqual(saved_resp.status_code, 200)
        self.assertEqual(saved_resp["Content-Type"], "application/pdf")
        self.assertTrue(saved_resp.content.startswith(b"%PDF-1.4"))
        self.assertIn(b"609876543", saved_resp.content)
