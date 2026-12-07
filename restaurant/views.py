"""Views for all 14 Golden Bite pages, SEO endpoints, and PWA assets."""

from __future__ import annotations

import json
import re
from decimal import Decimal

from django.core.cache import cache
from django.db import transaction
from django.db.models import Prefetch, Q
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .forms import BillingRecordForm, ContactEnquiryForm, PHONE_RE, ReservationForm
from .models import (
    AboutPageContent,
    BillingLineItem,
    BillingRecord,
    FAQItem,
    FoodOrder,
    FoodOrderItem,
    GalleryCategory,
    GalleryImage,
    HomePageContent,
    LegalPage,
    MenuCategory,
    MenuItem,
    OpeningHour,
    Promotion,
    RestaurantInfo,
    SocialLink,
    Testimonial,
    TikTokReel,
    VideoItem,
)
from .pdf_generator import generate_billing_pdf_bytes
from .pdf_scanner import extract_billing_data_from_pdf
from .utils import format_nepali_currency


def _client_ip(request: HttpRequest) -> str:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")


def _is_rate_limited(request: HttpRequest, bucket: str, limit: int = 8, window_sec: int = 600) -> bool:
    """Lightweight per-IP submission rate limiter."""
    key = f"rl:{bucket}:{_client_ip(request)}"
    count = cache.get(key, 0)
    if count >= limit:
        return True
    cache.set(key, count + 1, timeout=window_sec)
    return False


def _build_restaurant_schema(request: HttpRequest) -> str:
    """
    Build schema.org Restaurant JSON-LD strictly from verified/populated database fields.
    Unconfigured fields (such as phone or opening hours) are omitted rather than invented.
    """
    info = RestaurantInfo.load()
    base_url = request.build_absolute_uri("/")

    address: dict[str, str] = {
        "@type": "PostalAddress",
        "addressLocality": info.city or "Mahendranagar",
        "addressRegion": info.district or "Kanchanpur",
        "addressCountry": "NP",
    }
    if info.address_line:
        address["streetAddress"] = info.address_line
    if info.postal_code:
        address["postalCode"] = info.postal_code

    schema: dict = {
        "@context": "https://schema.org",
        "@type": "Restaurant",
        "name": info.name,
        "url": base_url,
        "address": address,
        "acceptsReservations": info.accepts_reservations,
        "hasMenu": request.build_absolute_uri(reverse("restaurant:menu")),
    }

    if info.tagline:
        schema["description"] = info.default_meta_description or info.tagline
    if info.phone:
        schema["telephone"] = info.phone
    if info.email:
        schema["email"] = info.email
    if info.price_range:
        schema["priceRange"] = info.price_range
    if info.cuisine_types:
        cuisines = [c.strip() for c in info.cuisine_types.split(",") if c.strip()]
        if cuisines:
            schema["servesCuisine"] = cuisines
    if info.latitude is not None and info.longitude is not None:
        schema["geo"] = {
            "@type": "GeoCoordinates",
            "latitude": float(info.latitude),
            "longitude": float(info.longitude),
        }
    if info.default_og_image:
        schema["image"] = request.build_absolute_uri(info.default_og_image.url)
    elif info.logo:
        schema["image"] = request.build_absolute_uri(info.logo.url)

    same_as = [
        s.url for s in SocialLink.objects.filter(is_active=True) if s.url
    ]
    if same_as:
        schema["sameAs"] = same_as

    hours_specs = []
    for hour in OpeningHour.objects.filter(is_closed=False):
        if hour.open_time and hour.close_time:
            hours_specs.append(
                {
                    "@type": "OpeningHoursSpecification",
                    "dayOfWeek": OpeningHour.SCHEMA_DAYS[hour.day_of_week],
                    "opens": hour.open_time.strftime("%H:%M"),
                    "closes": hour.close_time.strftime("%H:%M"),
                }
            )
    if hours_specs:
        schema["openingHoursSpecification"] = hours_specs

    return json.dumps(schema, ensure_ascii=False)


def home(request: HttpRequest) -> HttpResponse:
    home_content = HomePageContent.load()
    today = timezone.localdate()

    featured_items = list(
        MenuItem.objects.filter(
            is_featured=True,
            is_available=True,
            category__is_active=True,
        )
        .select_related("category")
        .order_by("display_order", "name")[:6]
    )

    available_items_prefetch = Prefetch(
        "items",
        queryset=MenuItem.objects.order_by("display_order", "name"),
        to_attr="all_items",
    )
    menu_preview_categories = [
        cat
        for cat in MenuCategory.objects.filter(is_active=True).prefetch_related(
            available_items_prefetch
        )
        if cat.all_items
    ]
    total_menu_dishes = sum(len(cat.all_items) for cat in menu_preview_categories)
    first_menu_category_slug = (
        menu_preview_categories[0].slug if menu_preview_categories else "all"
    )

    gallery_preview = list(
        GalleryImage.objects.filter(
            is_active=True, is_featured=True, category__is_active=True
        )
        .select_related("category")
        .order_by("display_order", "-uploaded_at")[:6]
    )

    featured_video = (
        VideoItem.objects.filter(is_active=True, is_featured=True).first()
        or VideoItem.objects.filter(is_active=True).first()
    )

    promotions = list(
        Promotion.objects.filter(is_active=True)
        .filter(Q(valid_from__isnull=True) | Q(valid_from__lte=today))
        .filter(Q(valid_until__isnull=True) | Q(valid_until__gte=today))[:3]
    )

    testimonials = list(
        Testimonial.objects.filter(is_active=True, is_verified=True)[:3]
    )

    tiktok_reels = list(
        TikTokReel.objects.filter(is_active=True).order_by("display_order", "-created_at")[:6]
    )
    tiktok_profile_link = SocialLink.objects.filter(platform="tiktok", is_active=True).first()
    tiktok_profile_url = (
        tiktok_profile_link.url
        if tiktok_profile_link
        else "https://www.tiktok.com/@golden.bite95?is_from_webapp=1&sender_device=pc"
    )

    context = {
        "home": home_content,
        "tiktok_reels": tiktok_reels,
        "tiktok_profile_url": tiktok_profile_url,
        "featured_items": featured_items,
        "menu_preview_categories": menu_preview_categories,
        "total_menu_dishes": total_menu_dishes,
        "first_menu_category_slug": first_menu_category_slug,
        "gallery_preview": gallery_preview,
        "featured_video": featured_video,
        "promotions": promotions,
        "testimonials": testimonials,
        "meta_title": home_content.meta_title,
        "meta_description": home_content.meta_description,
        "restaurant_json_ld": _build_restaurant_schema(request),
    }
    return render(request, "restaurant/home.html", context)


def about(request: HttpRequest) -> HttpResponse:
    content = AboutPageContent.load()
    info = RestaurantInfo.load()
    story_paragraphs = [
        p.strip()
        for p in (content.story_body or "").replace("\r\n", "\n").split("\n\n")
        if p.strip()
    ]
    context = {
        "about": content,
        "story_paragraphs": story_paragraphs,
        "meta_title": content.meta_title or f"About Us | {info.name}",
        "meta_description": content.meta_description or content.subtitle,
    }
    return render(request, "restaurant/about.html", context)


def menu(request: HttpRequest) -> HttpResponse:
    info = RestaurantInfo.load()
    selected_category = request.GET.get("category", "").strip()

    items_prefetch = Prefetch(
        "items",
        queryset=MenuItem.objects.order_by("display_order", "name"),
        to_attr="all_items",
    )
    categories = list(
        MenuCategory.objects.filter(is_active=True).prefetch_related(items_prefetch)
    )
    active_categories = [cat for cat in categories if cat.all_items]
    total_dishes = sum(len(cat.all_items) for cat in active_categories)

    context = {
        "categories": active_categories,
        "selected_category": selected_category,
        "has_any_items": total_dishes > 0,
        "total_dishes": total_dishes,
        "meta_title": f"Food, Cafe & Cocktail Menu | {info.name}",
        "meta_description": f"Explore the dynamic food, cafe, and cocktail menu with Nepali Rupee prices and online ordering at {info.name} in {info.short_location}.",
    }
    return render(request, "restaurant/menu.html", context)


@never_cache
@require_POST
def place_order(request: HttpRequest) -> JsonResponse:
    """
    Accept a CSRF-protected JSON food order from the Menu page Order Card.
    Authoritative prices and dish availability are always recomputed server-side.
    """
    if _is_rate_limited(request, "food_order", limit=12, window_sec=600):
        return JsonResponse(
            {
                "ok": False,
                "error": "Too many order attempts from this connection. Please wait a few minutes and try again.",
            },
            status=429,
        )

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"ok": False, "error": "Invalid order payload."}, status=400)

    # Honeypot spam check
    if str(payload.get("website", "")).strip():
        return JsonResponse({"ok": False, "error": "Unable to process order."}, status=400)

    customer_name = str(payload.get("customer_name", "")).strip()
    phone = str(payload.get("phone", "")).strip()
    order_type = str(payload.get("order_type", "dine_in")).strip()
    table_number = str(payload.get("table_number", "")).strip()[:30]
    delivery_address = str(payload.get("delivery_address", "")).strip()[:240]
    notes = str(payload.get("notes", "")).strip()[:600]
    raw_items = payload.get("items")

    errors: list[str] = []
    if len(customer_name) < 2:
        errors.append("Please enter your full name.")
    phone_digits = [c for c in phone if c.isdigit()]
    if not PHONE_RE.match(phone) or len(phone_digits) < 7:
        errors.append("Please enter a valid contact phone number.")

    valid_types = {choice[0] for choice in FoodOrder.ORDER_TYPE_CHOICES}
    if order_type not in valid_types:
        errors.append("Please select a valid order type.")
    if order_type == "delivery" and len(delivery_address) < 5:
        errors.append("Please enter your delivery address in Mahendranagar.")

    if not isinstance(raw_items, list) or not raw_items:
        errors.append("Your order card is empty. Please add at least one dish.")
    elif len(raw_items) > 40:
        errors.append("Orders are limited to 40 distinct items at a time.")

    if errors:
        return JsonResponse({"ok": False, "error": " ".join(errors)}, status=400)

    # Aggregate requested quantities by MenuItem ID
    requested_qty: dict[int, int] = {}
    for entry in raw_items:
        if not isinstance(entry, dict):
            return JsonResponse({"ok": False, "error": "Malformed item entry."}, status=400)
        try:
            item_id = int(entry.get("id"))
            qty = int(entry.get("qty", 1))
        except (TypeError, ValueError):
            return JsonResponse({"ok": False, "error": "Invalid dish ID or quantity."}, status=400)
        if qty < 1 or qty > 30:
            return JsonResponse(
                {"ok": False, "error": "Quantity per dish must be between 1 and 30."},
                status=400,
            )
        requested_qty[item_id] = min(30, requested_qty.get(item_id, 0) + qty)

    db_items = {
        item.pk: item
        for item in MenuItem.objects.filter(
            pk__in=requested_qty.keys(),
            is_available=True,
            category__is_active=True,
            price__isnull=False,
        ).select_related("category")
    }

    missing_ids = [item_id for item_id in requested_qty if item_id not in db_items]
    if missing_ids:
        return JsonResponse(
            {
                "ok": False,
                "error": "One or more selected dishes are currently unavailable. Please refresh your order card.",
            },
            status=400,
        )

    with transaction.atomic():
        order = FoodOrder.objects.create(
            order_type=order_type,
            customer_name=customer_name,
            phone=phone,
            table_number=table_number if order_type == "dine_in" else "",
            delivery_address=delivery_address if order_type == "delivery" else "",
            notes=notes,
            subtotal=Decimal("0.00"),
        )
        running_total = Decimal("0.00")
        receipt_items = []
        for item_id, qty in requested_qty.items():
            dish = db_items[item_id]
            line_total = dish.price * qty
            running_total += line_total
            FoodOrderItem.objects.create(
                order=order,
                menu_item=dish,
                dish_name=dish.name,
                unit_price=dish.price,
                quantity=qty,
                line_total=line_total,
            )
            receipt_items.append(
                {
                    "name": dish.name,
                    "qty": qty,
                    "unit_price": format_nepali_currency(dish.price),
                    "line_total": format_nepali_currency(line_total),
                }
            )
        order.subtotal = running_total
        order.save(update_fields=["subtotal", "updated_at"])

    request.session["submission_receipt"] = {
        "kind": "order",
        "order_code": order.order_code,
        "full_name": order.customer_name,
        "phone": order.phone,
        "order_type": order.get_order_type_display(),
        "table_number": order.table_number,
        "delivery_address": order.delivery_address,
        "notes": order.notes,
        "items": receipt_items,
        "subtotal": format_nepali_currency(order.subtotal),
    }

    return JsonResponse(
        {
            "ok": True,
            "order_code": order.order_code,
            "redirect_url": reverse("restaurant:thank_you"),
        }
    )


@never_cache
@require_GET
def menu_search_api(request: HttpRequest) -> JsonResponse:
    """Real-time live JSON search, filter, sort & sync endpoint for the Menu section."""
    q = (request.GET.get("q") or "").strip()
    category_slug = (request.GET.get("category") or "").strip()
    diet = (request.GET.get("diet") or "all").strip()
    sort = (request.GET.get("sort") or "default").strip()

    base_qs = MenuItem.objects.filter(category__is_active=True).select_related("category")
    total_all = base_qs.count()

    # Category counts across all active dishes
    categories_data = []
    for cat in MenuCategory.objects.filter(is_active=True).prefetch_related("items"):
        cnt = cat.items.count()
        if cnt > 0:
            categories_data.append(
                {
                    "slug": cat.slug,
                    "name": cat.name,
                    "description": cat.description,
                    "count": cnt,
                }
            )

    qs = base_qs
    # When searching by text, search across ALL categories in real time
    if not q and category_slug and category_slug != "all":
        qs = qs.filter(category__slug=category_slug)
    if diet == "veg":
        qs = qs.filter(is_vegetarian=True)
    elif diet == "signature":
        qs = qs.filter(is_signature=True)
    elif diet == "available":
        qs = qs.filter(is_available=True)
    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(description__icontains=q)
            | Q(category__name__icontains=q)
            | Q(allergens__icontains=q)
        )

    if sort == "price_asc":
        qs = qs.order_by("price", "name")
    elif sort == "price_desc":
        qs = qs.order_by("-price", "name")
    elif sort == "rating_desc":
        qs = qs.order_by("-rating", "-rating_count", "name")
    else:
        qs = qs.order_by("category__display_order", "display_order", "name")

    results = [
        {
            "id": item.pk,
            "name": item.name,
            "category": item.category.name,
            "category_slug": item.category.slug,
            "category_description": item.category.description,
            "description": item.description,
            "price": str(item.price) if item.price is not None else "",
            "nepali_price": item.nepali_price,
            "rating": str(item.rating) if item.rating is not None else "",
            "rating_count": item.rating_count,
            "is_available": item.is_available,
            "can_order": item.can_order,
            "is_vegetarian": item.is_vegetarian,
            "is_vegan": item.is_vegan,
            "is_signature": item.is_signature,
            "is_spicy": item.is_spicy,
            "allergens": item.allergens,
            "image_url": item.image.url if item.image else "",
            "image_alt": item.image_alt or item.name,
        }
        for item in qs[:80]
    ]
    return JsonResponse(
        {
            "ok": True,
            "count": len(results),
            "total_all": total_all,
            "is_staff": bool(request.user.is_authenticated and request.user.is_staff),
            "categories": categories_data,
            "items": results,
        }
    )


@never_cache
@require_POST
def quick_update_menu_item(request: HttpRequest, pk: int) -> JsonResponse:
    """
    Staff-only real-time inline dish editor ("search to change"):
    allows logged-in restaurant staff to edit dish name, Nepali price, rating,
    or availability directly from the Menu section.
    """
    if not (request.user.is_authenticated and request.user.is_staff):
        return JsonResponse(
            {"ok": False, "error": "Staff login required to edit menu dishes."},
            status=403,
        )

    item = get_object_or_404(MenuItem.objects.select_related("category"), pk=pk)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"ok": False, "error": "Invalid update payload."}, status=400)

    name = str(payload.get("name", item.name)).strip()
    if len(name) < 2:
        return JsonResponse({"ok": False, "error": "Dish name must be at least 2 characters."}, status=400)

    raw_price = payload.get("price", item.price)
    if raw_price in ("", None):
        price_val = None
    else:
        try:
            price_val = Decimal(str(raw_price))
            if price_val < 0:
                raise ValueError("negative")
        except Exception:
            return JsonResponse({"ok": False, "error": "Enter a valid non-negative price in NPR."}, status=400)

    raw_rating = payload.get("rating", item.rating)
    if raw_rating in ("", None):
        rating_val = None
    else:
        try:
            rating_val = Decimal(str(raw_rating)).quantize(Decimal("0.1"))
            if rating_val < Decimal("1.0") or rating_val > Decimal("5.0"):
                raise ValueError("out of range")
        except Exception:
            return JsonResponse({"ok": False, "error": "Rating must be between 1.0 and 5.0."}, status=400)

    item.name = name[:140]
    item.price = price_val
    item.rating = rating_val
    if "is_available" in payload:
        item.is_available = bool(payload["is_available"])
    if "description" in payload:
        item.description = str(payload["description"]).strip()
    item.save()

    return JsonResponse(
        {
            "ok": True,
            "item": {
                "id": item.pk,
                "name": item.name,
                "price": str(item.price) if item.price is not None else "",
                "nepali_price": item.nepali_price,
                "rating": str(item.rating) if item.rating is not None else "",
                "rating_count": item.rating_count,
                "is_available": item.is_available,
                "can_order": item.can_order,
                "description": item.description,
            },
        }
    )


@never_cache
def billing(request: HttpRequest) -> HttpResponse:
    """Dedicated Nepal PAN/VAT Billing page with PDF scanning & auto-fill."""
    info = RestaurantInfo.load()
    saved_bill = None

    if request.method == "POST":
        form = BillingRecordForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                bill = form.save(commit=False)

                # Parse dynamic line items from POST arrays if provided
                descs = request.POST.getlist("item_description[]")
                qtys = request.POST.getlist("item_quantity[]")
                rates = request.POST.getlist("item_rate[]")

                parsed_rows = []
                row_subtotal = Decimal("0.00")
                for desc, raw_qty, raw_rate in zip(descs, qtys, rates):
                    clean_desc = (desc or "").strip()[:200]
                    if not clean_desc:
                        continue
                    try:
                        qty_val = max(Decimal("0.01"), Decimal(str(raw_qty or "1")))
                        rate_val = max(Decimal("0.00"), Decimal(str(raw_rate or "0")))
                    except Exception:
                        continue
                    line_amt = (qty_val * rate_val).quantize(Decimal("0.01"))
                    row_subtotal += line_amt
                    parsed_rows.append((clean_desc, qty_val, rate_val, line_amt))

                if parsed_rows:
                    bill.subtotal = row_subtotal

                discount = min(bill.subtotal, bill.discount_amount or Decimal("0.00"))
                taxable = max(Decimal("0.00"), bill.subtotal - discount)
                vat_pct = bill.vat_percent or Decimal("0.00")
                if vat_pct > 0:
                    bill.vat_amount = (taxable * vat_pct / Decimal("100")).quantize(
                        Decimal("0.01")
                    )
                else:
                    bill.vat_amount = bill.vat_amount or Decimal("0.00")
                bill.grand_total = (taxable + bill.vat_amount).quantize(Decimal("0.01"))
                bill.save()

                for desc, qty_val, rate_val, line_amt in parsed_rows:
                    BillingLineItem.objects.create(
                        bill=bill,
                        description=desc,
                        quantity=qty_val,
                        rate=rate_val,
                        amount=line_amt,
                    )

                saved_bill = bill
                # Reset clean form after successful save
                initial_vat = info.default_vat_rate if info.vat_registered else Decimal("0.00")
                form = BillingRecordForm(
                    initial={
                        "bill_date": timezone.localdate(),
                        "vat_percent": initial_vat,
                    }
                )
    else:
        initial_vat = info.default_vat_rate if info.vat_registered else Decimal("0.00")
        form = BillingRecordForm(
            initial={
                "bill_date": timezone.localdate(),
                "vat_percent": initial_vat,
            }
        )

    recent_bills = []
    if request.user.is_authenticated and request.user.is_staff:
        recent_bills = list(
            BillingRecord.objects.prefetch_related("line_items").order_by("-created_at")[:12]
        )

    context = {
        "form": form,
        "saved_bill": saved_bill,
        "recent_bills": recent_bills,
        "meta_title": f"Billing & PDF Invoice Scanner | {info.name}",
        "meta_description": f"Scan PDF bills, auto-fill Nepal PAN/VAT details, and manage restaurant invoices at {info.name}.",
        "noindex": True,
    }
    return render(request, "restaurant/billing.html", context)


@never_cache
@require_POST
def scan_billing_pdf(request: HttpRequest) -> JsonResponse:
    """Scan an uploaded PDF invoice/bill and return extracted Nepal PAN/VAT fields as JSON."""
    if _is_rate_limited(request, "pdf_scan", limit=20, window_sec=600):
        return JsonResponse(
            {"ok": False, "error": "Too many PDF scan requests. Please wait a few minutes."},
            status=429,
        )

    uploaded = request.FILES.get("pdf_file")
    if not uploaded:
        return JsonResponse({"ok": False, "error": "Please select a PDF file to scan."}, status=400)

    if not uploaded.name.lower().endswith(".pdf"):
        return JsonResponse({"ok": False, "error": "Only PDF (.pdf) files are supported."}, status=400)

    try:
        result = extract_billing_data_from_pdf(uploaded.read())
    except ValueError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)
    except Exception:
        return JsonResponse(
            {"ok": False, "error": "Could not read this PDF file. Please verify it is not password-protected or corrupted."},
            status=400,
        )

    return JsonResponse({"ok": True, **result})


@never_cache
@require_POST
def download_live_billing_pdf(request: HttpRequest) -> HttpResponse:
    """Generate and download a real A4 Nepal PAN/VAT PDF directly from live form fields."""
    info = RestaurantInfo.load()

    bill_type_map = dict(BillingRecord.BILL_TYPE_CHOICES)
    method_map = dict(BillingRecord.PAYMENT_METHOD_CHOICES)
    status_map = dict(BillingRecord.PAYMENT_STATUS_CHOICES)

    descs = request.POST.getlist("item_description[]")
    qtys = request.POST.getlist("item_quantity[]")
    rates = request.POST.getlist("item_rate[]")

    parsed_items = []
    row_sub = Decimal("0.00")
    for desc, raw_qty, raw_rate in zip(descs, qtys, rates):
        clean_desc = (desc or "").strip()[:200]
        if not clean_desc:
            continue
        try:
            q = max(Decimal("0.01"), Decimal(str(raw_qty or "1")))
            r = max(Decimal("0.00"), Decimal(str(raw_rate or "0")))
        except Exception:
            continue
        amt = (q * r).quantize(Decimal("0.01"))
        row_sub += amt
        parsed_items.append({"description": clean_desc, "quantity": q, "rate": r, "amount": amt})

    def _dec(key: str, default: str = "0") -> Decimal:
        try:
            return max(Decimal("0.00"), Decimal(str(request.POST.get(key) or default)))
        except Exception:
            return Decimal("0.00")

    subtotal = row_sub if parsed_items else _dec("subtotal")
    discount = min(subtotal, _dec("discount_amount"))
    taxable = max(Decimal("0.00"), subtotal - discount)
    vat_pct = min(Decimal("100.00"), _dec("vat_percent"))
    vat_amt = (
        (taxable * vat_pct / Decimal("100")).quantize(Decimal("0.01"))
        if vat_pct > 0
        else _dec("vat_amount")
    )
    grand_total = (taxable + vat_amt).quantize(Decimal("0.01"))

    inv_no = (request.POST.get("invoice_number") or "").strip() or "DRAFT"
    safe_filename = re.sub(r"[^A-Za-z0-9_\-]+", "-", inv_no).strip("-") or "Bill"

    pdf_bytes = generate_billing_pdf_bytes(
        restaurant_name=info.name,
        restaurant_address=info.full_address,
        restaurant_phone=info.phone,
        restaurant_pan=info.pan_number,
        restaurant_vat=info.vat_number,
        footer_note=info.billing_footer_note,
        bill_type_label=bill_type_map.get(request.POST.get("bill_type", "sale"), "Customer Sale Bill"),
        invoice_number=inv_no,
        bill_date=(request.POST.get("bill_date") or timezone.localdate().isoformat()).strip(),
        party_name=(request.POST.get("party_name") or "Walk-in Guest").strip(),
        party_pan=(request.POST.get("party_pan") or "").strip(),
        party_phone=(request.POST.get("party_phone") or "").strip(),
        party_address=(request.POST.get("party_address") or "").strip(),
        payment_method_label=method_map.get(request.POST.get("payment_method", "cash"), "Cash"),
        payment_status_label=status_map.get(request.POST.get("payment_status", "paid"), "Paid"),
        line_items=parsed_items,
        subtotal=subtotal,
        discount_amount=discount,
        vat_percent=vat_pct,
        vat_amount=vat_amt,
        grand_total=grand_total,
        notes=(request.POST.get("notes") or "").strip(),
    )

    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="GoldenBite-{safe_filename}.pdf"'
    return response


@never_cache
@require_GET
def download_saved_billing_pdf(request: HttpRequest, pk: int) -> HttpResponse:
    """Download A4 PDF for a saved BillingRecord (staff-only for privacy)."""
    if not (request.user.is_authenticated and request.user.is_staff):
        return redirect(f"/admin/login/?next={request.path}")

    info = RestaurantInfo.load()
    bill = get_object_or_404(BillingRecord.objects.prefetch_related("line_items"), pk=pk)
    items = [
        {
            "description": li.description,
            "quantity": li.quantity,
            "rate": li.rate,
            "amount": li.amount,
        }
        for li in bill.line_items.all()
    ]
    safe_ref = re.sub(r"[^A-Za-z0-9_\-]+", "-", bill.invoice_number or bill.bill_code)

    pdf_bytes = generate_billing_pdf_bytes(
        restaurant_name=info.name,
        restaurant_address=info.full_address,
        restaurant_phone=info.phone,
        restaurant_pan=info.pan_number,
        restaurant_vat=info.vat_number,
        footer_note=info.billing_footer_note,
        bill_code=bill.bill_code,
        bill_type_label=bill.get_bill_type_display(),
        invoice_number=bill.invoice_number,
        bill_date=bill.bill_date.isoformat(),
        party_name=bill.party_name,
        party_pan=bill.party_pan,
        party_phone=bill.party_phone,
        party_address=bill.party_address,
        payment_method_label=bill.get_payment_method_display(),
        payment_status_label=bill.get_payment_status_display(),
        line_items=items,
        subtotal=bill.subtotal,
        discount_amount=bill.discount_amount,
        vat_percent=bill.vat_percent,
        vat_amount=bill.vat_amount,
        grand_total=bill.grand_total,
        notes=bill.notes,
    )

    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="GoldenBite-{safe_ref}.pdf"'
    return response


def gallery(request: HttpRequest) -> HttpResponse:
    info = RestaurantInfo.load()
    categories = list(GalleryCategory.objects.filter(is_active=True))
    images = list(
        GalleryImage.objects.filter(is_active=True, category__is_active=True)
        .select_related("category")
        .order_by("display_order", "-uploaded_at")
    )
    context = {
        "categories": categories,
        "images": images,
        "meta_title": f"Gallery | {info.name}",
        "meta_description": f"Photographs of the dining room, culinary craft, cafe counter, and evening cocktail lounge at {info.name}.",
    }
    return render(request, "restaurant/gallery.html", context)


def videos(request: HttpRequest) -> HttpResponse:
    info = RestaurantInfo.load()
    home_content = HomePageContent.load()
    video_items = list(
        VideoItem.objects.filter(is_active=True).order_by("display_order", "-created_at")
    )
    used_categories = []
    seen = set()
    for v in video_items:
        if v.category not in seen:
            seen.add(v.category)
            used_categories.append((v.category, v.get_category_display()))

    context = {
        "videos": video_items,
        "video_categories": used_categories,
        "home_video": home_content,
        "meta_title": f"Video Gallery | {info.name}",
        "meta_description": f"Watch short films showcasing the dining room, kitchen, cafe, and hospitality of {info.name} in {info.short_location}.",
    }
    return render(request, "restaurant/videos.html", context)


@never_cache
def reservation(request: HttpRequest) -> HttpResponse:
    info = RestaurantInfo.load()
    rate_limit_error = ""

    if request.method == "POST":
        form = ReservationForm(request.POST)
        if _is_rate_limited(request, "reservation", limit=8, window_sec=600):
            rate_limit_error = (
                "Too many reservation attempts from this connection. Please wait a few minutes and try again."
            )
        elif form.is_valid():
            booking = form.save()
            request.session["submission_receipt"] = {
                "kind": "reservation",
                "reference_code": booking.reference_code,
                "full_name": booking.full_name,
                "date": booking.reservation_date.strftime("%B %d, %Y"),
                "time": booking.reservation_time.strftime("%I:%M %p").lstrip("0"),
                "guest_count": booking.guest_count,
                "seating": booking.get_seating_preference_display(),
            }
            return redirect("restaurant:thank_you")
    else:
        form = ReservationForm()

    context = {
        "form": form,
        "rate_limit_error": rate_limit_error,
        "meta_title": f"Reserve a Table | {info.name}",
        "meta_description": f"Reserve a table online at {info.name} in {info.short_location} for family dining, cafe gatherings, and evening cocktails.",
    }
    return render(request, "restaurant/reservation.html", context)


@never_cache
def contact(request: HttpRequest) -> HttpResponse:
    info = RestaurantInfo.load()
    rate_limit_error = ""

    if request.method == "POST":
        form = ContactEnquiryForm(request.POST)
        if _is_rate_limited(request, "contact", limit=8, window_sec=600):
            rate_limit_error = (
                "Too many messages sent recently. Please wait a few minutes before submitting again."
            )
        elif form.is_valid():
            enquiry = form.save()
            request.session["submission_receipt"] = {
                "kind": "contact",
                "full_name": enquiry.full_name,
                "subject": enquiry.subject,
            }
            return redirect("restaurant:thank_you")
    else:
        form = ContactEnquiryForm()

    faqs = list(FAQItem.objects.filter(is_active=True).order_by("display_order", "id"))

    context = {
        "form": form,
        "faqs": faqs,
        "rate_limit_error": rate_limit_error,
        "meta_title": f"Contact & Location | {info.name}",
        "meta_description": f"Contact {info.name} in {info.short_location}. View verified location directions, opening hours, FAQs, and send an enquiry.",
    }
    return render(request, "restaurant/contact.html", context)


@never_cache
def thank_you(request: HttpRequest) -> HttpResponse:
    info = RestaurantInfo.load()
    receipt = request.session.pop("submission_receipt", None)
    context = {
        "receipt": receipt,
        "meta_title": f"Thank You | {info.name}",
        "meta_description": f"Thank you for reaching out to {info.name}.",
        "noindex": True,
    }
    return render(request, "restaurant/thank_you.html", context)


def legal_page(request: HttpRequest, page_type: str) -> HttpResponse:
    info = RestaurantInfo.load()
    defaults_map = {
        "privacy": (
            "Privacy Policy",
            "How we collect, protect, and use information submitted through our website.",
        ),
        "terms": (
            "Terms and Conditions",
            "Dining reservation guidelines and website terms of use.",
        ),
        "cookies": (
            "Cookie Policy",
            "Transparent details on the minimal cookies used to operate this website.",
        ),
    }
    default_title, default_subtitle = defaults_map[page_type]
    page, _ = LegalPage.objects.get_or_create(
        page_type=page_type,
        defaults={
            "title": default_title,
            "subtitle": default_subtitle,
            "content": "Policy details are managed directly by the restaurant administration.",
        },
    )
    context = {
        "page": page,
        "meta_title": page.meta_title or f"{page.title} | {info.name}",
        "meta_description": page.meta_description or page.subtitle,
    }
    return render(request, "restaurant/legal.html", context)


def offline(request: HttpRequest) -> HttpResponse:
    info = RestaurantInfo.load()
    context = {
        "meta_title": f"Offline | {info.name}",
        "meta_description": "You appear to be offline. Reconnect to continue browsing Golden Bite.",
        "noindex": True,
    }
    return render(request, "restaurant/offline.html", context)


def html_sitemap(request: HttpRequest) -> HttpResponse:
    info = RestaurantInfo.load()
    menu_categories = list(MenuCategory.objects.filter(is_active=True))
    gallery_categories = list(GalleryCategory.objects.filter(is_active=True))
    context = {
        "menu_categories": menu_categories,
        "gallery_categories": gallery_categories,
        "meta_title": f"Sitemap | {info.name}",
        "meta_description": f"Complete page directory for {info.name}.",
    }
    return render(request, "restaurant/sitemap.html", context)


@require_GET
def robots_txt(request: HttpRequest) -> HttpResponse:
    sitemap_url = request.build_absolute_uri("/sitemap.xml")
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /thank-you/",
        "Disallow: /offline/",
        "",
        f"Sitemap: {sitemap_url}",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")


@require_GET
def manifest_webmanifest(request: HttpRequest) -> JsonResponse:
    info = RestaurantInfo.load()
    manifest = {
        "name": info.name,
        "short_name": info.short_name or "Golden Bite",
        "description": info.default_meta_description,
        "start_url": "/?source=pwa",
        "scope": "/",
        "display": "standalone",
        "orientation": "portrait-primary",
        "background_color": "#F7F4EF",
        "theme_color": "#1E1C1A",
        "lang": "en",
        "categories": ["food", "lifestyle"],
        "icons": [
            {
                "src": static("icons/icon-192.png"),
                "sizes": "192x192",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": static("icons/icon-512.png"),
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any",
            },
            {
                "src": static("icons/icon-maskable-512.png"),
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
    }
    response = JsonResponse(manifest)
    response["Content-Type"] = "application/manifest+json; charset=utf-8"
    return response


@require_GET
def service_worker(request: HttpRequest) -> HttpResponse:
    """Serve service worker from root '/' scope so offline fallback controls all routes."""
    context = {
        "css_url": static("css/style.css"),
        "js_url": static("js/main.js"),
        "icon_192_url": static("icons/icon-192.png"),
        "icon_512_url": static("icons/icon-512.png"),
    }
    response = render(
        request,
        "restaurant/sw.js",
        context,
        content_type="application/javascript; charset=utf-8",
    )
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response


def custom_404(request: HttpRequest, exception=None) -> HttpResponse:
    info = RestaurantInfo.load()
    return render(
        request,
        "404.html",
        {
            "meta_title": f"Page Not Found | {info.name}",
            "noindex": True,
        },
        status=404,
    )


def custom_500(request: HttpRequest) -> HttpResponse:
    from django.template.loader import render_to_string

    html = render_to_string("500.html")
    return HttpResponse(html, status=500, content_type="text/html; charset=utf-8")
