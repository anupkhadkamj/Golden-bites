"""Owner-friendly Django Admin CMS configuration for Golden Bite."""

from django.contrib import admin
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.html import format_html

from .models import (
    AboutPageContent,
    BillingLineItem,
    BillingRecord,
    ContactEnquiry,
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
    Reservation,
    RestaurantInfo,
    SocialLink,
    Testimonial,
    TikTokReel,
    VideoItem,
)

admin.site.site_header = "Golden Bite — Easy Restaurant Manager"
admin.site.site_title = "Golden Bite Manager"
admin.site.index_title = "Restaurant Control Center"

# Inject live friendly dashboard metrics into Django Admin index context
_original_each_context = admin.site.each_context


def _goldenbite_admin_context(request):
    ctx = _original_each_context(request)
    if request.user.is_authenticated and request.user.is_staff:
        try:
            ctx["gb_stats"] = {
                "pending_orders": FoodOrder.objects.filter(status="pending").count(),
                "total_orders": FoodOrder.objects.count(),
                "pending_reservations": Reservation.objects.filter(status="pending").count(),
                "new_enquiries": ContactEnquiry.objects.filter(status="new").count(),
                "live_dishes": MenuItem.objects.filter(is_available=True).count(),
                "total_dishes": MenuItem.objects.count(),
                "total_bills": BillingRecord.objects.count(),
                "total_photos": GalleryImage.objects.filter(is_active=True).count(),
                "pan_configured": bool(RestaurantInfo.load().pan_number),
            }
        except Exception:
            ctx["gb_stats"] = None
    return ctx


admin.site.each_context = _goldenbite_admin_context


class SingletonAdmin(admin.ModelAdmin):
    """Redirect changelist straight to the single editable CMS record."""

    def has_add_permission(self, request):
        return not self.model.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = self.model.load()
        url = reverse(
            f"admin:{self.model._meta.app_label}_{self.model._meta.model_name}_change",
            args=[obj.pk],
        )
        return HttpResponseRedirect(url)


def image_thumb(image_field, size: int = 56):
    if image_field:
        return format_html(
            '<img src="{}" alt="" style="width:{}px;height:{}px;object-fit:cover;border-radius:3px;border:1px solid #d9d2c7;" />',
            image_field.url,
            size,
            size,
        )
    return "—"


@admin.register(RestaurantInfo)
class RestaurantInfoAdmin(SingletonAdmin):
    fieldsets = (
        (
            "Brand & Identity",
            {
                "fields": ("name", "short_name", "tagline", "logo", "logo_dark"),
            },
        ),
        (
            "Verified Contact Details",
            {
                "fields": ("phone", "secondary_phone", "email", "whatsapp_number"),
                "description": "Enter verified restaurant contact details. Blank fields are hidden automatically on the public website.",
            },
        ),
        (
            "Verified Location & Google Maps",
            {
                "fields": (
                    "address_line",
                    ("city", "district"),
                    ("province", "country", "postal_code"),
                    ("latitude", "longitude"),
                    "google_maps_embed_url",
                    "google_maps_directions_url",
                    "location_video_url",
                ),
            },
        ),
        (
            "Dining & Reservations",
            {
                "fields": (
                    "cuisine_types",
                    ("price_range", "currency_symbol"),
                    "accepts_reservations",
                    "reservation_note",
                ),
            },
        ),
        (
            "Nepal PAN / VAT & Billing Registration",
            {
                "fields": (
                    ("pan_number", "vat_number"),
                    "business_registration_no",
                    ("vat_registered", "default_vat_rate"),
                    "billing_footer_note",
                ),
                "description": "Manage Golden Bite's Nepal PAN card, VAT registration, and default billing settings.",
            },
        ),
        (
            "Default SEO & Open Graph",
            {
                "fields": ("default_meta_title", "default_meta_description", "default_og_image"),
            },
        ),
        (
            "Footer & Privacy Cookie Notice",
            {
                "fields": ("footer_note", "enable_cookie_notice", "cookie_notice_text"),
            },
        ),
    )


@admin.register(OpeningHour)
class OpeningHourAdmin(admin.ModelAdmin):
    list_display = ("day_of_week", "is_closed", "open_time", "close_time", "note")
    list_editable = ("is_closed", "open_time", "close_time", "note")
    ordering = ("day_of_week",)


@admin.register(SocialLink)
class SocialLinkAdmin(admin.ModelAdmin):
    list_display = ("platform", "display_label", "url", "display_order", "is_active")
    list_editable = ("display_order", "is_active")
    list_filter = ("platform", "is_active")


@admin.register(HomePageContent)
class HomePageContentAdmin(SingletonAdmin):
    fieldsets = (
        (
            "Hero Section",
            {
                "fields": (
                    "hero_eyebrow",
                    "hero_title",
                    "hero_subtitle",
                    "hero_image",
                    "hero_image_alt",
                    ("hero_primary_cta_text", "hero_secondary_cta_text"),
                ),
            },
        ),
        (
            "Restaurant Introduction",
            {
                "fields": (
                    "intro_eyebrow",
                    "intro_heading",
                    "intro_body",
                    "intro_image",
                    "intro_image_alt",
                ),
            },
        ),
        (
            "Featured Dishes & Menu Preview Copy",
            {
                "fields": (
                    ("featured_eyebrow", "featured_heading"),
                    "featured_subtitle",
                    ("menu_preview_eyebrow", "menu_preview_heading"),
                    "menu_preview_subtitle",
                ),
            },
        ),
        (
            "About Preview",
            {
                "fields": (
                    "about_eyebrow",
                    "about_heading",
                    "about_body",
                    "about_image",
                    "about_image_alt",
                ),
            },
        ),
        (
            "Gallery Preview Copy",
            {
                "fields": ("gallery_eyebrow", "gallery_heading", "gallery_subtitle"),
            },
        ),
        (
            "Restaurant Introduction Video",
            {
                "fields": (
                    "video_eyebrow",
                    "video_heading",
                    "video_description",
                    "intro_video_file",
                    "intro_video_embed_url",
                    "video_poster_image",
                    "video_poster_alt",
                ),
                "description": "Upload an MP4/WebM video file or paste a YouTube/Vimeo link.",
            },
        ),
        (
            "Reservation Call-to-Action",
            {
                "fields": (
                    "reservation_cta_eyebrow",
                    "reservation_cta_heading",
                    "reservation_cta_body",
                    "reservation_cta_image",
                ),
            },
        ),
        (
            "Contact & Location Section",
            {
                "fields": ("location_eyebrow", "location_heading", "location_body"),
            },
        ),
        (
            "SEO Overrides",
            {
                "fields": ("meta_title", "meta_description"),
                "classes": ("collapse",),
            },
        ),
    )


@admin.register(AboutPageContent)
class AboutPageContentAdmin(SingletonAdmin):
    fieldsets = (
        (
            "Header",
            {"fields": ("page_title", "subtitle", "hero_image", "hero_image_alt")},
        ),
        (
            "Our Story",
            {"fields": ("story_eyebrow", "story_heading", "story_body", "story_image", "story_image_alt")},
        ),
        (
            "Three Pillars (Kitchen, Cafe & Cocktails)",
            {
                "fields": (
                    ("philosophy_eyebrow", "philosophy_heading"),
                    ("pillar_one_title", "pillar_one_text"),
                    ("pillar_two_title", "pillar_two_text"),
                    ("pillar_three_title", "pillar_three_text"),
                )
            },
        ),
        (
            "The Dining Room",
            {"fields": ("space_eyebrow", "space_heading", "space_body", "space_image", "space_image_alt")},
        ),
        (
            "SEO Overrides",
            {"fields": ("meta_title", "meta_description"), "classes": ("collapse",)},
        ),
    )


class MenuItemInline(admin.TabularInline):
    model = MenuItem
    extra = 0
    fields = ("name", "price", "is_available", "is_featured", "is_vegetarian", "display_order")


@admin.register(MenuCategory)
class MenuCategoryAdmin(admin.ModelAdmin):
    list_display = ("thumb", "name", "display_order", "is_active", "show_on_homepage", "item_count")
    list_display_links = ("thumb", "name")
    list_editable = ("display_order", "is_active", "show_on_homepage")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "description")
    inlines = [MenuItemInline]

    @admin.display(description="Image")
    def thumb(self, obj):
        return image_thumb(obj.image, 44)

    @admin.display(description="Items")
    def item_count(self, obj):
        return obj.items.count()


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = (
        "thumb",
        "name",
        "category",
        "price",
        "rating",
        "is_available",
        "is_featured",
        "is_vegetarian",
        "is_signature",
        "display_order",
    )
    list_display_links = ("thumb", "name")
    list_editable = ("price", "rating", "is_available", "is_featured", "display_order")
    list_filter = ("category", "is_available", "is_featured", "is_vegetarian", "is_signature", "is_spicy")
    search_fields = ("name", "description", "category__name")
    prepopulated_fields = {"slug": ("name",)}
    actions = ("mark_available", "mark_unavailable", "mark_featured")

    @admin.display(description="Photo")
    def thumb(self, obj):
        return image_thumb(obj.image, 48)

    @admin.action(description="Mark selected dishes as available")
    def mark_available(self, request, queryset):
        queryset.update(is_available=True)

    @admin.action(description="Mark selected dishes as temporarily unavailable")
    def mark_unavailable(self, request, queryset):
        queryset.update(is_available=False)

    @admin.action(description="Feature selected dishes on homepage")
    def mark_featured(self, request, queryset):
        queryset.update(is_featured=True)


@admin.register(GalleryCategory)
class GalleryCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "display_order", "is_active", "photo_count")
    list_editable = ("display_order", "is_active")
    prepopulated_fields = {"slug": ("name",)}

    @admin.display(description="Photos")
    def photo_count(self, obj):
        return obj.images.count()


@admin.register(GalleryImage)
class GalleryImageAdmin(admin.ModelAdmin):
    list_display = ("thumb", "title", "category", "is_featured", "is_active", "display_order", "uploaded_at")
    list_display_links = ("thumb", "title")
    list_editable = ("is_featured", "is_active", "display_order")
    list_filter = ("category", "is_featured", "is_active")
    search_fields = ("title", "caption", "alt_text")

    @admin.display(description="Preview")
    def thumb(self, obj):
        return image_thumb(obj.image, 56)


@admin.register(VideoItem)
class VideoItemAdmin(admin.ModelAdmin):
    list_display = ("thumb", "title", "category", "source_type", "duration_label", "is_featured", "is_active", "display_order")
    list_display_links = ("thumb", "title")
    list_editable = ("is_featured", "is_active", "display_order")
    list_filter = ("category", "is_featured", "is_active")
    search_fields = ("title", "description")
    prepopulated_fields = {"slug": ("title",)}

    @admin.display(description="Poster")
    def thumb(self, obj):
        return image_thumb(obj.thumbnail, 56)

    @admin.display(description="Source")
    def source_type(self, obj):
        if obj.video_file:
            return "Uploaded Video"
        if obj.resolved_embed_url:
            return "YouTube / Vimeo Embed"
        return "Unconfigured"


@admin.register(TikTokReel)
class TikTokReelAdmin(admin.ModelAdmin):
    list_display = (
        "thumb",
        "title",
        "views_label",
        "is_pinned",
        "show_overlay_badges",
        "has_video",
        "display_order",
        "is_active",
    )
    list_display_links = ("thumb", "title")
    list_editable = ("views_label", "is_pinned", "show_overlay_badges", "display_order", "is_active")
    list_filter = ("is_pinned", "is_active")
    search_fields = ("title", "tiktok_url")

    @admin.display(description="Cover")
    def thumb(self, obj):
        return image_thumb(obj.poster_image, 52)

    @admin.display(boolean=True, description="MP4 Video")
    def has_video(self, obj):
        return bool(obj.video_file)


@admin.register(FAQItem)
class FAQItemAdmin(admin.ModelAdmin):
    list_display = ("question", "display_order", "is_active")
    list_editable = ("display_order", "is_active")
    list_filter = ("is_active",)
    search_fields = ("question", "answer")


@admin.register(Promotion)
class PromotionAdmin(admin.ModelAdmin):
    list_display = ("thumb", "title", "valid_from", "valid_until", "is_active", "display_order")
    list_display_links = ("thumb", "title")
    list_editable = ("is_active", "display_order")
    list_filter = ("is_active",)
    search_fields = ("title", "description")

    @admin.display(description="Image")
    def thumb(self, obj):
        return image_thumb(obj.image, 48)


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ("guest_name", "guest_context", "rating", "is_verified", "is_active", "display_order", "created_at")
    list_editable = ("is_verified", "is_active", "display_order")
    list_filter = ("is_verified", "is_active", "rating")
    search_fields = ("guest_name", "quote", "guest_context")


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = (
        "reference_code",
        "full_name",
        "phone",
        "reservation_date",
        "reservation_time",
        "guest_count",
        "status_badge",
        "status",
        "created_at",
    )
    list_editable = ("status",)
    list_filter = ("status", "reservation_date", "seating_preference")
    search_fields = ("reference_code", "full_name", "phone", "email", "special_requests")
    readonly_fields = ("reference_code", "created_at", "updated_at")
    date_hierarchy = "reservation_date"
    actions = ("confirm_reservations", "mark_completed", "cancel_reservations")

    fieldsets = (
        (
            "Booking Overview",
            {
                "fields": (
                    "reference_code",
                    "status",
                    ("reservation_date", "reservation_time", "guest_count"),
                    "seating_preference",
                )
            },
        ),
        (
            "Guest Details",
            {"fields": ("full_name", "phone", "email", "special_requests")},
        ),
        (
            "Restaurant Staff Notes",
            {"fields": ("staff_notes", "created_at", "updated_at")},
        ),
    )

    @admin.display(description="Status")
    def status_badge(self, obj):
        colors = {
            "pending": ("#8C6D3F", "#FBF6EC"),
            "confirmed": ("#2C5E3B", "#EDF7F0"),
            "seated": ("#2E4D6B", "#EDF3F8"),
            "completed": ("#4A4640", "#F2EFEA"),
            "cancelled": ("#8A3B3B", "#FBEEEE"),
            "no_show": ("#7A4B3A", "#F8F0EC"),
        }
        fg, bg = colors.get(obj.status, ("#333", "#eee"))
        return format_html(
            '<span style="display:inline-block;padding:2px 8px;border-radius:2px;font-size:11px;font-weight:600;letter-spacing:0.04em;color:{};background:{};border:1px solid {}33;">{}</span>',
            fg,
            bg,
            fg,
            obj.get_status_display(),
        )

    @admin.action(description="Confirm selected reservations")
    def confirm_reservations(self, request, queryset):
        queryset.update(status="confirmed")

    @admin.action(description="Mark selected reservations as completed")
    def mark_completed(self, request, queryset):
        queryset.update(status="completed")

    @admin.action(description="Cancel selected reservations")
    def cancel_reservations(self, request, queryset):
        queryset.update(status="cancelled")


@admin.register(ContactEnquiry)
class ContactEnquiryAdmin(admin.ModelAdmin):
    list_display = ("full_name", "email", "phone", "subject", "status", "created_at")
    list_editable = ("status",)
    list_filter = ("status", "created_at")
    search_fields = ("full_name", "email", "phone", "subject", "message")
    readonly_fields = ("created_at", "updated_at")
    actions = ("mark_replied", "mark_archived")

    @admin.action(description="Mark selected enquiries as replied")
    def mark_replied(self, request, queryset):
        queryset.update(status="replied")

    @admin.action(description="Archive selected enquiries")
    def mark_archived(self, request, queryset):
        queryset.update(status="archived")


class FoodOrderItemInline(admin.TabularInline):
    model = FoodOrderItem
    extra = 0
    readonly_fields = ("dish_name", "unit_price", "quantity", "line_total")
    can_delete = False


@admin.register(FoodOrder)
class FoodOrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_code",
        "customer_name",
        "phone",
        "order_type",
        "display_total",
        "status_badge",
        "status",
        "created_at",
    )
    list_editable = ("status",)
    list_filter = ("status", "order_type", "created_at")
    search_fields = ("order_code", "customer_name", "phone", "table_number", "delivery_address", "notes")
    readonly_fields = ("order_code", "subtotal", "created_at", "updated_at")
    inlines = [FoodOrderItemInline]
    actions = ("mark_confirmed", "mark_preparing", "mark_ready", "mark_completed", "mark_cancelled")

    fieldsets = (
        (
            "Order Overview",
            {"fields": ("order_code", "status", "order_type", "subtotal")},
        ),
        (
            "Guest & Fulfillment Details",
            {"fields": ("customer_name", "phone", "table_number", "delivery_address", "notes")},
        ),
        (
            "Kitchen & Staff Notes",
            {"fields": ("staff_notes", "created_at", "updated_at")},
        ),
    )

    @admin.display(description="Total (NPR)")
    def display_total(self, obj):
        return obj.nepali_subtotal

    @admin.display(description="Status")
    def status_badge(self, obj):
        colors = {
            "pending": ("#8C6D3F", "#FBF6EC"),
            "confirmed": ("#2C5E3B", "#EDF7F0"),
            "preparing": ("#2E4D6B", "#EDF3F8"),
            "ready": ("#5B4B8A", "#F3F0FA"),
            "completed": ("#4A4640", "#F2EFEA"),
            "cancelled": ("#8A3B3B", "#FBEEEE"),
        }
        fg, bg = colors.get(obj.status, ("#333", "#eee"))
        return format_html(
            '<span style="display:inline-block;padding:2px 8px;border-radius:2px;font-size:11px;font-weight:600;letter-spacing:0.04em;color:{};background:{};border:1px solid {}33;">{}</span>',
            fg,
            bg,
            fg,
            obj.get_status_display(),
        )

    @admin.action(description="Confirm selected orders")
    def mark_confirmed(self, request, queryset):
        queryset.update(status="confirmed")

    @admin.action(description="Mark selected orders as preparing")
    def mark_preparing(self, request, queryset):
        queryset.update(status="preparing")

    @admin.action(description="Mark selected orders as ready")
    def mark_ready(self, request, queryset):
        queryset.update(status="ready")

    @admin.action(description="Mark selected orders as completed")
    def mark_completed(self, request, queryset):
        queryset.update(status="completed")

    @admin.action(description="Cancel selected orders")
    def mark_cancelled(self, request, queryset):
        queryset.update(status="cancelled")


class BillingLineItemInline(admin.TabularInline):
    model = BillingLineItem
    extra = 1
    fields = ("description", "quantity", "rate", "amount")


@admin.register(BillingRecord)
class BillingRecordAdmin(admin.ModelAdmin):
    list_display = (
        "bill_code",
        "invoice_number",
        "bill_type",
        "party_name",
        "party_pan",
        "bill_date",
        "display_grand_total",
        "payment_method",
        "payment_status_badge",
        "payment_status",
        "pdf_download_link",
    )
    list_editable = ("payment_status",)
    list_filter = ("bill_type", "payment_status", "payment_method", "bill_date")
    search_fields = (
        "bill_code",
        "invoice_number",
        "party_name",
        "party_pan",
        "party_phone",
        "party_address",
        "notes",
    )
    readonly_fields = ("bill_code", "created_at", "updated_at")
    date_hierarchy = "bill_date"
    inlines = [BillingLineItemInline]
    actions = ("mark_paid", "mark_pending", "mark_cancelled")

    fieldsets = (
        (
            "Bill & Invoice Identification",
            {
                "fields": (
                    ("bill_code", "bill_type"),
                    ("invoice_number", "bill_date"),
                    "source_pdf",
                ),
            },
        ),
        (
            "Customer / Supplier & PAN Card Details",
            {
                "fields": (
                    ("party_name", "party_pan"),
                    ("party_phone", "party_address"),
                ),
            },
        ),
        (
            "Amounts in Nepali Rupees (NPR / रु.)",
            {
                "fields": (
                    ("subtotal", "discount_amount"),
                    ("vat_percent", "vat_amount"),
                    "grand_total",
                ),
            },
        ),
        (
            "Payment & Audit Notes",
            {
                "fields": (
                    ("payment_method", "payment_status"),
                    "notes",
                    "extracted_text",
                    ("created_at", "updated_at"),
                ),
            },
        ),
    )

    @admin.display(description="Grand Total")
    def display_grand_total(self, obj):
        return obj.nepali_grand_total

    @admin.display(description="PDF")
    def pdf_download_link(self, obj):
        return format_html(
            '<a href="/admin/billing/{}/pdf/" target="_blank" rel="noopener">Download PDF</a>',
            obj.pk,
        )

    @admin.display(description="Status")
    def payment_status_badge(self, obj):
        colors = {
            "paid": ("#2C5E3B", "#EDF7F0"),
            "pending": ("#8C6D3F", "#FBF6EC"),
            "partial": ("#2E4D6B", "#EDF3F8"),
            "cancelled": ("#8A3B3B", "#FBEEEE"),
        }
        fg, bg = colors.get(obj.payment_status, ("#333", "#eee"))
        return format_html(
            '<span style="display:inline-block;padding:2px 8px;border-radius:2px;font-size:11px;font-weight:600;color:{};background:{};border:1px solid {}33;">{}</span>',
            fg,
            bg,
            fg,
            obj.get_payment_status_display(),
        )

    @admin.action(description="Mark selected bills as Paid")
    def mark_paid(self, request, queryset):
        queryset.update(payment_status="paid")

    @admin.action(description="Mark selected bills as Pending")
    def mark_pending(self, request, queryset):
        queryset.update(payment_status="pending")

    @admin.action(description="Mark selected bills as Cancelled")
    def mark_cancelled(self, request, queryset):
        queryset.update(payment_status="cancelled")


@admin.register(LegalPage)
class LegalPageAdmin(admin.ModelAdmin):
    list_display = ("title", "page_type", "last_updated")
    list_filter = ("page_type",)
    search_fields = ("title", "content")
