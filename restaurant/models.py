"""Database models for Golden Bite Family Restaurant, Cafe & Cocktails CMS."""

from __future__ import annotations

from urllib.parse import quote_plus

from django.core.cache import cache
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from .utils import (
    extract_google_maps_embed_src,
    format_nepali_currency,
    generate_bill_code,
    generate_order_code,
    generate_reservation_code,
    optimize_image_to_webp,
    parse_video_embed_url,
    validate_pdf_file,
    validate_video_file,
)

SITE_CONTEXT_CACHE_KEY = "goldenbite:site_context:v1"


def clear_site_cache() -> None:
    cache.delete(SITE_CONTEXT_CACHE_KEY)


class SingletonModel(models.Model):
    """Base model guaranteeing a single editable CMS record in Django Admin."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        clear_site_cache()

    def delete(self, *args, **kwargs):
        pass

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class RestaurantInfo(SingletonModel):
    """Core restaurant identity, verified location, contact, and SEO defaults."""

    name = models.CharField(
        max_length=160,
        default="Golden Bite Family Restaurant, Cafe & Cocktails",
    )
    short_name = models.CharField(max_length=60, default="Golden Bite")
    tagline = models.CharField(
        max_length=220,
        blank=True,
        default="Family Restaurant, Cafe & Cocktails",
    )
    logo = models.ImageField(
        upload_to="brand/",
        blank=True,
        help_text="Primary restaurant logo (automatically optimized to WebP).",
    )
    logo_dark = models.ImageField(
        upload_to="brand/",
        blank=True,
        help_text="Optional light/monochrome logo variant for dark surfaces.",
    )

    # Contact details (leave blank until verified details are entered in Admin)
    phone = models.CharField(
        max_length=40,
        blank=True,
        help_text="Primary restaurant telephone number (e.g. +977-99-XXXXXX).",
    )
    secondary_phone = models.CharField(max_length=40, blank=True)
    email = models.EmailField(blank=True)
    whatsapp_number = models.CharField(
        max_length=40,
        blank=True,
        help_text="Optional WhatsApp number in international format without spaces.",
    )

    # Location
    address_line = models.CharField(
        max_length=220,
        blank=True,
        help_text="Street address, chowk, or ward number in Mahendranagar.",
    )
    city = models.CharField(max_length=80, default="Mahendranagar")
    district = models.CharField(max_length=80, default="Kanchanpur")
    province = models.CharField(max_length=80, default="Sudurpashchim Province")
    country = models.CharField(max_length=80, default="Nepal")
    postal_code = models.CharField(max_length=20, blank=True)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Verified GPS latitude from Google Maps (optional).",
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Verified GPS longitude from Google Maps (optional).",
    )
    google_maps_embed_url = models.TextField(
        blank=True,
        help_text=(
            "Paste the verified Google Maps Embed URL or full <iframe> snippet from "
            "Google Maps → Share → Embed a map."
        ),
    )
    google_maps_directions_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Direct verified Google Maps Place / Directions link.",
    )
    location_video_url = models.URLField(
        max_length=500,
        blank=True,
        default="https://www.tiktok.com/@golden.bite95/video/7624497683402607893",
        help_text="Optional TikTok / YouTube / Vimeo walkthrough video showing how to reach Golden Bite (displayed beside the Google Map on Contact Us).",
    )

    # Dining metadata
    cuisine_types = models.CharField(
        max_length=200,
        blank=True,
        help_text="Comma-separated verified cuisines (e.g. Nepali, Continental, Cafe).",
    )
    price_range = models.CharField(
        max_length=20,
        blank=True,
        help_text="Optional schema.org priceRange indicator (e.g. $$).",
    )
    currency_symbol = models.CharField(max_length=12, default="NPR")
    accepts_reservations = models.BooleanField(default=True)
    reservation_note = models.TextField(
        blank=True,
        default="Reservations are welcomed for family dining, cafe gatherings, and evening cocktails. For larger groups, please include details in your request.",
    )

    # Tax, PAN Card & Billing Details (Nepal IRD)
    pan_number = models.CharField(
        max_length=20,
        blank=True,
        help_text="Restaurant's 9-digit Nepal PAN card number (displayed on printed bills).",
    )
    vat_number = models.CharField(
        max_length=20,
        blank=True,
        help_text="Optional VAT registration number if VAT-registered.",
    )
    business_registration_no = models.CharField(
        max_length=60,
        blank=True,
        help_text="Optional Municipality / Office of Company Registrar number.",
    )
    vat_registered = models.BooleanField(
        default=False,
        help_text="Enable to apply Nepal 13% VAT by default on new bills.",
    )
    default_vat_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=13.00,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Default VAT percentage (13.00% standard in Nepal).",
    )
    billing_footer_note = models.CharField(
        max_length=240,
        blank=True,
        default="Thank you for dining with Golden Bite Family Restaurant, Cafe & Cocktails.",
    )

    # SEO & Open Graph defaults
    default_meta_title = models.CharField(
        max_length=160,
        default="Golden Bite Family Restaurant, Cafe & Cocktails | Mahendranagar, Nepal",
    )
    default_meta_description = models.TextField(
        max_length=320,
        default="Golden Bite Family Restaurant, Cafe & Cocktails in Mahendranagar, Kanchanpur, Nepal. Warm family dining, freshly brewed cafe pours, and crafted evening cocktails.",
    )
    default_og_image = models.ImageField(
        upload_to="seo/",
        blank=True,
        help_text="Default social sharing image (recommended 1200x630, auto-WebP).",
    )

    # Footer & Cookie notice
    footer_note = models.TextField(
        blank=True,
        default="A calm gathering place for family dining, unhurried cafe mornings, and thoughtfully crafted cocktails in Mahendranagar.",
    )
    enable_cookie_notice = models.BooleanField(default=True)
    cookie_notice_text = models.CharField(
        max_length=300,
        default="We use essential cookies to keep forms secure and remember your preferences. No third-party advertising trackers are used.",
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Restaurant Information"
        verbose_name_plural = "Restaurant Information"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        optimize_image_to_webp(self.logo, max_width=600, quality=88)
        optimize_image_to_webp(self.logo_dark, max_width=600, quality=88)
        optimize_image_to_webp(self.default_og_image, max_width=1200, quality=84)
        super().save(*args, **kwargs)

    @property
    def full_address(self) -> str:
        parts = [
            self.address_line.strip(),
            self.city.strip(),
            self.district.strip(),
            self.country.strip(),
        ]
        return ", ".join(p for p in parts if p)

    @property
    def short_location(self) -> str:
        parts = [self.city.strip(), self.district.strip(), self.country.strip()]
        return ", ".join(p for p in parts if p)

    @property
    def resolved_map_embed_url(self) -> str:
        custom = extract_google_maps_embed_src(self.google_maps_embed_url)
        if custom:
            return custom
        query = quote_plus(self.full_address or "Mahendranagar, Kanchanpur, Nepal")
        return f"https://maps.google.com/maps?q={query}&t=&z=14&ie=UTF8&iwloc=&output=embed"

    @property
    def resolved_directions_url(self) -> str:
        if self.google_maps_directions_url:
            return self.google_maps_directions_url
        query = quote_plus(
            f"{self.name}, {self.full_address or 'Mahendranagar, Kanchanpur, Nepal'}"
        )
        return f"https://www.google.com/maps/search/?api=1&query={query}"

    @property
    def resolved_location_video_embed_url(self) -> str:
        return parse_video_embed_url(self.location_video_url)

    @property
    def clean_phone_href(self) -> str:
        if not self.phone:
            return ""
        cleaned = "".join(ch for ch in self.phone if ch.isdigit() or ch == "+")
        return f"tel:{cleaned}" if cleaned else ""


class OpeningHour(models.Model):
    """Daily opening hours managed in Django Admin."""

    DAY_CHOICES = [
        (0, "Monday"),
        (1, "Tuesday"),
        (2, "Wednesday"),
        (3, "Thursday"),
        (4, "Friday"),
        (5, "Saturday"),
        (6, "Sunday"),
    ]
    SCHEMA_DAYS = {
        0: "Monday",
        1: "Tuesday",
        2: "Wednesday",
        3: "Thursday",
        4: "Friday",
        5: "Saturday",
        6: "Sunday",
    }

    day_of_week = models.PositiveSmallIntegerField(choices=DAY_CHOICES, unique=True)
    is_closed = models.BooleanField(default=False)
    open_time = models.TimeField(null=True, blank=True)
    close_time = models.TimeField(null=True, blank=True)
    note = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["day_of_week"]
        verbose_name = "Opening Hour"
        verbose_name_plural = "Opening Hours"

    def __str__(self) -> str:
        day = self.get_day_of_week_display()
        if self.is_closed:
            return f"{day}: Closed"
        if self.open_time and self.close_time:
            return f"{day}: {self.open_time.strftime('%I:%M %p')} – {self.close_time.strftime('%I:%M %p')}"
        return day

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        clear_site_cache()

    def delete(self, *args, **kwargs):
        super().delete(*args, **kwargs)
        clear_site_cache()

    @property
    def formatted_hours(self) -> str:
        if self.is_closed:
            return "Closed"
        if self.open_time and self.close_time:
            return (
                f"{self.open_time.strftime('%I:%M %p').lstrip('0')} – "
                f"{self.close_time.strftime('%I:%M %p').lstrip('0')}"
            )
        return "Hours by announcement"


class SocialLink(models.Model):
    """Social media and verified external profile links."""

    PLATFORM_CHOICES = [
        ("facebook", "Facebook"),
        ("instagram", "Instagram"),
        ("tiktok", "TikTok"),
        ("youtube", "YouTube"),
        ("tripadvisor", "TripAdvisor"),
        ("whatsapp", "WhatsApp"),
        ("x", "X / Twitter"),
        ("website", "Website"),
    ]

    platform = models.CharField(max_length=30, choices=PLATFORM_CHOICES)
    label = models.CharField(
        max_length=60,
        blank=True,
        help_text="Optional custom link label (defaults to platform name).",
    )
    url = models.URLField(max_length=400)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "id"]
        verbose_name = "Social Link"
        verbose_name_plural = "Social Links"

    def __str__(self) -> str:
        return self.display_label

    @property
    def display_label(self) -> str:
        return self.label.strip() or self.get_platform_display()

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        clear_site_cache()

    def delete(self, *args, **kwargs):
        super().delete(*args, **kwargs)
        clear_site_cache()


class HomePageContent(SingletonModel):
    """All editable homepage copy and photography managed through Django Admin."""

    # Hero
    hero_eyebrow = models.CharField(
        max_length=120,
        default="Mahendranagar, Kanchanpur · Nepal",
    )
    hero_title = models.CharField(
        max_length=180,
        default="Unhurried Family Dining, Cafe Mornings & Crafted Cocktails",
    )
    hero_subtitle = models.TextField(
        default="A warm, composed table in the heart of Mahendranagar — where thoughtful cooking, quiet hospitality, and good company come together.",
    )
    hero_image = models.ImageField(upload_to="home/", blank=True)
    hero_image_alt = models.CharField(
        max_length=180,
        default="Warm candlelit dining room at Golden Bite Family Restaurant, Cafe & Cocktails",
    )
    hero_primary_cta_text = models.CharField(max_length=60, default="Reserve a Table")
    hero_secondary_cta_text = models.CharField(max_length=60, default="Explore the Menu")

    # Introduction
    intro_eyebrow = models.CharField(max_length=80, default="Welcome")
    intro_heading = models.CharField(
        max_length=180,
        default="A Table Designed for Gathering",
    )
    intro_body = models.TextField(
        default=(
            "At Golden Bite Family Restaurant, Cafe & Cocktails, every visit is shaped around "
            "comfort, freshness, and genuine warmth. Whether you join us for a morning coffee, "
            "a relaxed family meal, or an evening cocktail, our dining room is built to feel "
            "both welcoming and timeless."
        ),
    )
    intro_image = models.ImageField(upload_to="home/", blank=True)
    intro_image_alt = models.CharField(
        max_length=180,
        default="Linen table setting and ceramic tableware in natural morning light",
    )

    # Featured & Menu preview copy
    featured_eyebrow = models.CharField(max_length=80, default="From the Kitchen")
    featured_heading = models.CharField(max_length=160, default="Featured Dishes")
    featured_subtitle = models.TextField(
        blank=True,
        default="Seasonal highlights and kitchen favorites updated directly by our culinary team.",
    )

    menu_preview_eyebrow = models.CharField(max_length=80, default="The Menu")
    menu_preview_heading = models.CharField(
        max_length=160,
        default="Thoughtful Plates, Coffee & Cocktails",
    )
    menu_preview_subtitle = models.TextField(
        blank=True,
        default="Explore our live menu categories prepared fresh daily.",
    )

    # About preview
    about_eyebrow = models.CharField(max_length=80, default="Our Story")
    about_heading = models.CharField(
        max_length=180,
        default="Rooted in Mahendranagar Hospitality",
    )
    about_body = models.TextField(
        default=(
            "Created for families, neighbors, and travelers passing through Kanchanpur, "
            "Golden Bite brings together a full-service family kitchen, an artisanal cafe counter, "
            "and a serene evening cocktail bar under one roof. We value honest ingredients, "
            "attentive service, and an atmosphere where conversation flows effortlessly."
        ),
    )
    about_image = models.ImageField(upload_to="home/", blank=True)
    about_image_alt = models.CharField(
        max_length=180,
        default="Sunlit dining lounge and family seating at Golden Bite",
    )

    # Gallery preview
    gallery_eyebrow = models.CharField(max_length=80, default="Atmosphere & Craft")
    gallery_heading = models.CharField(max_length=160, default="Inside Golden Bite")
    gallery_subtitle = models.TextField(
        blank=True,
        default="A quiet look at our dining room, kitchen craft, cafe pours, and evening ambiance.",
    )

    # Restaurant introduction video
    video_eyebrow = models.CharField(max_length=80, default="Film")
    video_heading = models.CharField(
        max_length=160,
        default="Step Inside Our Dining Room",
    )
    video_description = models.TextField(
        blank=True,
        default="Experience the pace of our kitchen, the warmth of the dining space, and the craft behind every pour.",
    )
    intro_video_file = models.FileField(
        upload_to="videos/",
        blank=True,
        validators=[validate_video_file],
        help_text="Optional uploaded MP4/WebM restaurant introduction video (max 50 MB).",
    )
    intro_video_embed_url = models.URLField(
        max_length=400,
        blank=True,
        help_text="Optional YouTube or Vimeo link for the homepage introduction film.",
    )
    video_poster_image = models.ImageField(upload_to="home/", blank=True)
    video_poster_alt = models.CharField(
        max_length=180,
        default="Evening bar and warm dining interior preview frame at Golden Bite",
    )

    # Reservation CTA
    reservation_cta_eyebrow = models.CharField(max_length=80, default="Reservations")
    reservation_cta_heading = models.CharField(
        max_length=160,
        default="Reserve Your Table",
    )
    reservation_cta_body = models.TextField(
        default="Planning a family dinner, birthday gathering, or relaxed evening out? Book your table online in moments.",
    )
    reservation_cta_image = models.ImageField(upload_to="home/", blank=True)

    # Location preview
    location_eyebrow = models.CharField(max_length=80, default="Visit Us")
    location_heading = models.CharField(
        max_length=160,
        default="Find Us in Mahendranagar",
    )
    location_body = models.TextField(
        blank=True,
        default="We look forward to welcoming you and your family to Golden Bite.",
    )

    # SEO overrides
    meta_title = models.CharField(max_length=160, blank=True)
    meta_description = models.TextField(max_length=320, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Homepage Content"
        verbose_name_plural = "Homepage Content"

    def __str__(self) -> str:
        return "Homepage Content"

    def save(self, *args, **kwargs):
        optimize_image_to_webp(self.hero_image, max_width=1920, quality=84)
        optimize_image_to_webp(self.intro_image, max_width=1400, quality=84)
        optimize_image_to_webp(self.about_image, max_width=1400, quality=84)
        optimize_image_to_webp(self.video_poster_image, max_width=1600, quality=84)
        optimize_image_to_webp(self.reservation_cta_image, max_width=1600, quality=82)
        super().save(*args, **kwargs)

    @property
    def resolved_video_embed_url(self) -> str:
        return parse_video_embed_url(self.intro_video_embed_url)


class AboutPageContent(SingletonModel):
    """Editable About Us page content managed through Django Admin."""

    page_title = models.CharField(max_length=140, default="About Golden Bite")
    subtitle = models.TextField(
        default="A family restaurant, cafe, and cocktail lounge built around warm hospitality and quiet elegance in Mahendranagar, Kanchanpur.",
    )
    hero_image = models.ImageField(upload_to="about/", blank=True)
    hero_image_alt = models.CharField(
        max_length=180,
        default="Daytime dining interior of Golden Bite Family Restaurant, Cafe & Cocktails",
    )

    story_eyebrow = models.CharField(max_length=80, default="Our Story")
    story_heading = models.CharField(
        max_length=180,
        default="Hospitality Shaped by Care & Consistency",
    )
    story_body = models.TextField(
        default=(
            "Golden Bite Family Restaurant, Cafe & Cocktails was envisioned as a place in "
            "Mahendranagar where every generation feels genuinely welcome. From unhurried "
            "family lunches to quiet afternoon espresso and evening cocktails with close friends, "
            "we focus on getting the fundamentals right: fresh ingredients, composed flavors, "
            "clean presentation, and attentive service.\n\n"
            "Rather than chasing trends, we believe in enduring quality — a calm room, "
            "thoughtful lighting, comfortable seating, and a kitchen that cooks with patience."
        ),
    )
    story_image = models.ImageField(upload_to="about/", blank=True)
    story_image_alt = models.CharField(
        max_length=180,
        default="Refined table setting with stoneware and linen at Golden Bite",
    )

    philosophy_eyebrow = models.CharField(max_length=80, default="Three Pillars")
    philosophy_heading = models.CharField(
        max_length=160,
        default="Kitchen, Cafe & Cocktails",
    )
    pillar_one_title = models.CharField(max_length=80, default="The Family Kitchen")
    pillar_one_text = models.TextField(
        default="Prepared fresh to order with balanced seasoning and generous hospitality suited for shared family tables and everyday dining.",
    )
    pillar_two_title = models.CharField(max_length=80, default="The Cafe Counter")
    pillar_two_text = models.TextField(
        default="Freshly brewed coffees, soothing teas, and light accompaniments served in a peaceful setting ideal for morning meetings or quiet breaks.",
    )
    pillar_three_title = models.CharField(max_length=80, default="Crafted Cocktails")
    pillar_three_text = models.TextField(
        default="Classic and house-inspired cocktails mixed with fresh garnishes and balanced spirits for relaxed evenings.",
    )

    space_eyebrow = models.CharField(max_length=80, default="The Dining Room")
    space_heading = models.CharField(
        max_length=160,
        default="Designed for Comfort & Conversation",
    )
    space_body = models.TextField(
        default=(
            "Warm natural textures, soft lighting, and thoughtfully spaced tables give every "
            "guest room to relax — whether celebrating a family milestone or dropping in for "
            "a quiet evening meal in Kanchanpur."
        ),
    )
    space_image = models.ImageField(upload_to="about/", blank=True)
    space_image_alt = models.CharField(
        max_length=180,
        default="Evening cocktail bar and lounge interior at Golden Bite",
    )

    meta_title = models.CharField(max_length=160, blank=True)
    meta_description = models.TextField(max_length=320, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "About Page Content"
        verbose_name_plural = "About Page Content"

    def __str__(self) -> str:
        return "About Page Content"

    def save(self, *args, **kwargs):
        optimize_image_to_webp(self.hero_image, max_width=1920, quality=84)
        optimize_image_to_webp(self.story_image, max_width=1400, quality=84)
        optimize_image_to_webp(self.space_image, max_width=1400, quality=84)
        super().save(*args, **kwargs)


class MenuCategory(models.Model):
    """Dynamic food & beverage category managed by the owner in Django Admin."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="menu/categories/", blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    show_on_homepage = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name = "Menu Category"
        verbose_name_plural = "Menu Categories"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        optimize_image_to_webp(self.image, max_width=1200, quality=84)
        super().save(*args, **kwargs)


class MenuItem(models.Model):
    """Dynamic food, cafe, or cocktail menu item managed in Django Admin."""

    category = models.ForeignKey(
        MenuCategory,
        on_delete=models.CASCADE,
        related_name="items",
    )
    name = models.CharField(max_length=140)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=9,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        help_text="Price in the restaurant's configured currency (leave blank if seasonal/ask server).",
    )
    image = models.ImageField(upload_to="menu/items/", blank=True)
    image_alt = models.CharField(max_length=180, blank=True)

    is_available = models.BooleanField(default=True)
    is_featured = models.BooleanField(
        default=False,
        help_text="Highlight this item in the Homepage Featured Dishes section.",
    )
    is_vegetarian = models.BooleanField(default=False)
    is_vegan = models.BooleanField(default=False)
    is_spicy = models.BooleanField(default=False)
    is_signature = models.BooleanField(default=False)
    rating = models.DecimalField(
        max_digits=2,
        decimal_places=1,
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Guest rating from 1.0 to 5.0 (optional).",
    )
    rating_count = models.PositiveIntegerField(
        default=0,
        help_text="Optional number of guest ratings.",
    )
    allergens = models.CharField(
        max_length=180,
        blank=True,
        help_text="Optional allergen note (e.g. Contains nuts, dairy).",
    )

    display_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category__display_order", "display_order", "name"]
        indexes = [
            models.Index(fields=["is_available", "is_featured"]),
            models.Index(fields=["category", "display_order"]),
        ]
        verbose_name = "Menu Item"
        verbose_name_plural = "Menu Items"

    def __str__(self) -> str:
        return f"{self.name} ({self.category.name})"

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or "dish"
            candidate = base_slug
            counter = 2
            while MenuItem.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                candidate = f"{base_slug}-{counter}"
                counter += 1
            self.slug = candidate
        if not self.image_alt and self.name:
            self.image_alt = f"{self.name} at Golden Bite"
        optimize_image_to_webp(self.image, max_width=1000, quality=84)
        super().save(*args, **kwargs)

    @property
    def formatted_price(self) -> str:
        if self.price is None:
            return ""
        if self.price == int(self.price):
            return f"{int(self.price):,}"
        return f"{self.price:,.2f}"

    @property
    def nepali_price(self) -> str:
        return format_nepali_currency(self.price)

    @property
    def can_order(self) -> bool:
        return bool(self.is_available and self.price is not None)


class GalleryCategory(models.Model):
    """Photo gallery category (e.g., Dining Room, Cafe & Cocktails, Culinary Craft)."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=100, unique=True, blank=True)
    description = models.CharField(max_length=220, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name = "Gallery Category"
        verbose_name_plural = "Gallery Categories"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class GalleryImage(models.Model):
    """Categorized restaurant photographs with automatic WebP optimization."""

    category = models.ForeignKey(
        GalleryCategory,
        on_delete=models.CASCADE,
        related_name="images",
    )
    title = models.CharField(max_length=140)
    caption = models.TextField(blank=True)
    image = models.ImageField(upload_to="gallery/")
    alt_text = models.CharField(
        max_length=200,
        help_text="Accessible description of the photograph for screen readers and SEO.",
    )
    is_featured = models.BooleanField(
        default=True,
        help_text="Display in the Homepage gallery showcase.",
    )
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_order", "-uploaded_at"]
        indexes = [models.Index(fields=["is_active", "is_featured"])]
        verbose_name = "Gallery Image"
        verbose_name_plural = "Gallery Images"

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        if not self.alt_text:
            self.alt_text = self.title
        optimize_image_to_webp(self.image, max_width=1600, quality=84)
        super().save(*args, **kwargs)


class VideoItem(models.Model):
    """Restaurant videos supporting uploaded MP4/WebM files or YouTube/Vimeo links."""

    CATEGORY_CHOICES = [
        ("ambiance", "Ambiance & Space"),
        ("kitchen", "Kitchen & Culinary Craft"),
        ("cocktails", "Cafe & Cocktails"),
        ("events", "Gatherings & Celebrations"),
        ("story", "Our Story"),
    ]

    title = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default="ambiance")
    description = models.TextField(blank=True)
    video_file = models.FileField(
        upload_to="videos/gallery/",
        blank=True,
        validators=[validate_video_file],
        help_text="Upload an MP4 or WebM video file (up to 50 MB).",
    )
    embed_url = models.URLField(
        max_length=400,
        blank=True,
        help_text="Or paste a YouTube / Vimeo link (privacy-enhanced embed used automatically).",
    )
    thumbnail = models.ImageField(
        upload_to="videos/thumbnails/",
        blank=True,
        help_text="Poster image shown before playback (auto-optimized to WebP).",
    )
    thumbnail_alt = models.CharField(max_length=180, blank=True)
    duration_label = models.CharField(
        max_length=20,
        blank=True,
        help_text="Optional display duration (e.g. 1:30).",
    )
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_order", "-created_at"]
        verbose_name = "Video"
        verbose_name_plural = "Video Gallery"

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title) or "video"
            candidate = base_slug
            counter = 2
            while VideoItem.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                candidate = f"{base_slug}-{counter}"
                counter += 1
            self.slug = candidate
        if not self.thumbnail_alt:
            self.thumbnail_alt = f"Video preview: {self.title}"
        optimize_image_to_webp(self.thumbnail, max_width=1400, quality=84)
        super().save(*args, **kwargs)

    @property
    def resolved_embed_url(self) -> str:
        return parse_video_embed_url(self.embed_url)

    @property
    def has_playable_source(self) -> bool:
        return bool(self.video_file or self.resolved_embed_url)


class TikTokReel(models.Model):
    """Vertical 9:16 TikTok-style reels displayed below the Homepage Hero."""

    title = models.CharField(max_length=120)
    tiktok_url = models.URLField(
        max_length=400,
        default="https://www.tiktok.com/@golden.bite95?is_from_webapp=1&sender_device=pc",
        help_text="TikTok reel or profile URL opened when a guest clicks this card.",
    )
    video_file = models.FileField(
        upload_to="reels/videos/",
        blank=True,
        validators=[validate_video_file],
        help_text="Optional MP4/WebM vertical clip for muted autoplay directly on the homepage.",
    )
    poster_image = models.ImageField(
        upload_to="reels/posters/",
        blank=True,
        help_text="Vertical 9:16 cover image (auto-converted to WebP).",
    )
    views_label = models.CharField(
        max_length=24,
        blank=True,
        help_text="Optional view count label (e.g. 33.6K, 8,755).",
    )
    is_pinned = models.BooleanField(default=False)
    show_overlay_badges = models.BooleanField(
        default=True,
        help_text="Show Pinned & view-count badges over the card (turn off if cover image already contains them).",
    )
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_order", "-created_at"]
        verbose_name = "TikTok Reel"
        verbose_name_plural = "TikTok Reels"

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        optimize_image_to_webp(self.poster_image, max_width=720, quality=84)
        super().save(*args, **kwargs)


class FAQItem(models.Model):
    """Frequently Asked Questions displayed on the Contact page and managed in Admin."""

    question = models.CharField(max_length=220)
    answer = models.TextField()
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "id"]
        verbose_name = "FAQ"
        verbose_name_plural = "FAQs (Contact Page)"

    def __str__(self) -> str:
        return self.question


class Promotion(models.Model):
    """Seasonal notices, specials, and dining announcements managed in Django Admin."""

    eyebrow = models.CharField(max_length=60, blank=True, default="Seasonal Notice")
    title = models.CharField(max_length=140)
    description = models.TextField()
    image = models.ImageField(upload_to="promotions/", blank=True)
    valid_from = models.DateField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)
    cta_text = models.CharField(max_length=60, blank=True, default="Reserve a Table")
    cta_url = models.CharField(max_length=250, blank=True, default="/reservation/")
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_order", "-created_at"]
        verbose_name = "Promotion & Announcement"
        verbose_name_plural = "Promotions & Announcements"

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        optimize_image_to_webp(self.image, max_width=1200, quality=84)
        super().save(*args, **kwargs)

    @property
    def is_currently_valid(self) -> bool:
        today = timezone.localdate()
        if self.valid_from and today < self.valid_from:
            return False
        if self.valid_until and today > self.valid_until:
            return False
        return self.is_active


class Testimonial(models.Model):
    """Verified guest reviews managed by the owner in Django Admin."""

    guest_name = models.CharField(max_length=100)
    guest_context = models.CharField(
        max_length=120,
        blank=True,
        help_text="Optional context (e.g. Family Dinner · Mahendranagar).",
    )
    quote = models.TextField()
    rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    is_verified = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_order", "-created_at"]
        verbose_name = "Guest Testimonial"
        verbose_name_plural = "Guest Testimonials"

    def __str__(self) -> str:
        return f"{self.guest_name}"


class Reservation(models.Model):
    """Guest table reservations stored in Django with status management for the owner."""

    STATUS_CHOICES = [
        ("pending", "Pending Review"),
        ("confirmed", "Confirmed"),
        ("seated", "Seated"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
        ("no_show", "No Show"),
    ]
    SEATING_CHOICES = [
        ("any", "No Preference"),
        ("family_dining", "Indoor Family Dining"),
        ("cafe_lounge", "Cafe & Lounge"),
        ("cocktail_bar", "Evening Cocktail Lounge"),
        ("outdoor", "Outdoor / Patio (Subject to Weather)"),
    ]

    reference_code = models.CharField(max_length=24, unique=True, editable=False)
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=32)
    email = models.EmailField()
    reservation_date = models.DateField()
    reservation_time = models.TimeField()
    guest_count = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(40)],
    )
    seating_preference = models.CharField(
        max_length=30,
        choices=SEATING_CHOICES,
        default="any",
    )
    special_requests = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending",
        db_index=True,
    )
    staff_notes = models.TextField(
        blank=True,
        help_text="Internal notes for restaurant staff (not shown to guests).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-reservation_date", "-reservation_time", "-created_at"]
        indexes = [
            models.Index(fields=["reservation_date", "status"]),
        ]
        verbose_name = "Reservation"
        verbose_name_plural = "Reservations"

    def __str__(self) -> str:
        return f"{self.reference_code} — {self.full_name} ({self.reservation_date})"

    def save(self, *args, **kwargs):
        if not self.reference_code:
            code = generate_reservation_code()
            while Reservation.objects.filter(reference_code=code).exists():
                code = generate_reservation_code()
            self.reference_code = code
        super().save(*args, **kwargs)


class ContactEnquiry(models.Model):
    """Contact form submissions stored and tracked in Django Admin."""

    STATUS_CHOICES = [
        ("new", "New"),
        ("in_progress", "In Progress"),
        ("replied", "Replied"),
        ("archived", "Archived"),
    ]

    full_name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=32, blank=True)
    subject = models.CharField(max_length=160)
    message = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="new",
        db_index=True,
    )
    staff_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Contact Enquiry"
        verbose_name_plural = "Contact Enquiries"

    def __str__(self) -> str:
        return f"{self.full_name} — {self.subject}"


class FoodOrder(models.Model):
    """Guest food & beverage order submitted from the Menu page and managed in Admin."""

    ORDER_TYPE_CHOICES = [
        ("dine_in", "Dine-In (Table)"),
        ("takeaway", "Takeaway (Pickup)"),
        ("delivery", "Local Delivery (Mahendranagar)"),
    ]
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("preparing", "Preparing"),
        ("ready", "Ready"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    order_code = models.CharField(max_length=24, unique=True, editable=False)
    order_type = models.CharField(
        max_length=20,
        choices=ORDER_TYPE_CHOICES,
        default="dine_in",
    )
    customer_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=32)
    table_number = models.CharField(max_length=30, blank=True)
    delivery_address = models.CharField(max_length=240, blank=True)
    notes = models.TextField(blank=True)

    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending",
        db_index=True,
    )
    staff_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "-created_at"]),
        ]
        verbose_name = "Food Order"
        verbose_name_plural = "Food Orders"

    def __str__(self) -> str:
        return f"{self.order_code} — {self.customer_name} ({self.nepali_subtotal})"

    def save(self, *args, **kwargs):
        if not self.order_code:
            code = generate_order_code()
            while FoodOrder.objects.filter(order_code=code).exists():
                code = generate_order_code()
            self.order_code = code
        super().save(*args, **kwargs)

    @property
    def nepali_subtotal(self) -> str:
        return format_nepali_currency(self.subtotal)


class FoodOrderItem(models.Model):
    """Line item snapshot belonging to a FoodOrder."""

    order = models.ForeignKey(
        FoodOrder,
        on_delete=models.CASCADE,
        related_name="items",
    )
    menu_item = models.ForeignKey(
        MenuItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_items",
    )
    dish_name = models.CharField(max_length=140)
    unit_price = models.DecimalField(max_digits=9, decimal_places=2)
    quantity = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(30)]
    )
    line_total = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "Order Item"
        verbose_name_plural = "Order Items"

    def __str__(self) -> str:
        return f"{self.quantity} × {self.dish_name}"

    @property
    def nepali_unit_price(self) -> str:
        return format_nepali_currency(self.unit_price)

    @property
    def nepali_line_total(self) -> str:
        return format_nepali_currency(self.line_total)


class BillingRecord(models.Model):
    """Nepal PAN/VAT-ready restaurant sale bills and supplier purchase invoices with PDF scan support."""

    BILL_TYPE_CHOICES = [
        ("sale", "Customer Sale Bill"),
        ("purchase", "Supplier / Purchase Invoice"),
    ]
    PAYMENT_METHOD_CHOICES = [
        ("cash", "Cash"),
        ("esewa", "eSewa"),
        ("khalti", "Khalti"),
        ("fonepay", "Fonepay / QR"),
        ("card", "Card / POS"),
        ("bank_transfer", "Bank Transfer"),
        ("credit", "Credit / Due"),
    ]
    PAYMENT_STATUS_CHOICES = [
        ("paid", "Paid"),
        ("pending", "Pending"),
        ("partial", "Partially Paid"),
        ("cancelled", "Cancelled"),
    ]

    bill_code = models.CharField(max_length=24, unique=True, editable=False)
    bill_type = models.CharField(max_length=20, choices=BILL_TYPE_CHOICES, default="sale")
    invoice_number = models.CharField(
        max_length=60,
        blank=True,
        help_text="Printed bill number or vendor invoice number (auto-filled when scanning PDF).",
    )
    bill_date = models.DateField(default=timezone.localdate)

    party_name = models.CharField(
        max_length=160,
        help_text="Customer name (for sale bills) or Supplier/Vendor name (for purchase invoices).",
    )
    party_pan = models.CharField(
        max_length=20,
        blank=True,
        verbose_name="PAN / VAT Number",
        help_text="9-digit Nepal PAN card number of customer or supplier.",
    )
    party_phone = models.CharField(max_length=32, blank=True)
    party_address = models.CharField(max_length=220, blank=True)

    subtotal = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    discount_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    vat_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Nepal standard VAT is 13% (use 0 if non-VAT PAN bill).",
    )
    vat_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    grand_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )

    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHOD_CHOICES,
        default="cash",
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default="paid",
        db_index=True,
    )

    source_pdf = models.FileField(
        upload_to="billing/pdfs/",
        blank=True,
        validators=[validate_pdf_file],
        help_text="Optional uploaded PDF bill/invoice scanned to auto-fill this record.",
    )
    extracted_text = models.TextField(
        blank=True,
        help_text="Raw text extracted from the uploaded PDF for reference.",
    )
    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-bill_date", "-created_at"]
        indexes = [
            models.Index(fields=["bill_type", "payment_status", "-bill_date"]),
            models.Index(fields=["party_pan"]),
        ]
        verbose_name = "Billing & PAN Record"
        verbose_name_plural = "Billing & PAN Records"

    def __str__(self) -> str:
        ref = self.invoice_number or self.bill_code
        return f"{ref} — {self.party_name} ({self.nepali_grand_total})"

    def save(self, *args, **kwargs):
        if not self.bill_code:
            code = generate_bill_code()
            while BillingRecord.objects.filter(bill_code=code).exists():
                code = generate_bill_code()
            self.bill_code = code
        super().save(*args, **kwargs)

    @property
    def nepali_subtotal(self) -> str:
        return format_nepali_currency(self.subtotal)

    @property
    def nepali_vat_amount(self) -> str:
        return format_nepali_currency(self.vat_amount)

    @property
    def nepali_grand_total(self) -> str:
        return format_nepali_currency(self.grand_total)


class BillingLineItem(models.Model):
    """Individual line item inside a BillingRecord."""

    bill = models.ForeignKey(
        BillingRecord,
        on_delete=models.CASCADE,
        related_name="line_items",
    )
    description = models.CharField(max_length=200)
    quantity = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=1,
        validators=[MinValueValidator(0.01)],
    )
    rate = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )

    class Meta:
        verbose_name = "Bill Line Item"
        verbose_name_plural = "Bill Line Items"

    def __str__(self) -> str:
        return f"{self.description} ({self.quantity} × {self.rate})"


class LegalPage(models.Model):
    """Editable legal policy pages (Privacy, Terms, Cookies)."""

    PAGE_TYPES = [
        ("privacy", "Privacy Policy"),
        ("terms", "Terms and Conditions"),
        ("cookies", "Cookie Policy"),
    ]

    page_type = models.CharField(max_length=20, choices=PAGE_TYPES, unique=True)
    title = models.CharField(max_length=140)
    subtitle = models.CharField(max_length=240, blank=True)
    content = models.TextField(
        help_text=(
            "Separate paragraphs with a blank line. Prefix section headings with '## '."
        ),
    )
    last_updated = models.DateField(default=timezone.localdate)
    meta_title = models.CharField(max_length=160, blank=True)
    meta_description = models.TextField(max_length=320, blank=True)

    class Meta:
        ordering = ["page_type"]
        verbose_name = "Legal Page"
        verbose_name_plural = "Legal Pages"

    def __str__(self) -> str:
        return self.title

    @property
    def parsed_blocks(self) -> list[dict[str, str]]:
        """Safely parse lightweight heading ('## ') and paragraph blocks without raw HTML."""
        blocks: list[dict[str, str]] = []
        raw = (self.content or "").replace("\r\n", "\n").strip()
        for chunk in raw.split("\n\n"):
            text = chunk.strip()
            if not text:
                continue
            if text.startswith("## "):
                blocks.append({"type": "heading", "text": text[3:].strip()})
            elif text.startswith("- "):
                items = [
                    line[2:].strip()
                    for line in text.split("\n")
                    if line.strip().startswith("- ")
                ]
                blocks.append({"type": "list", "items": items})
            else:
                blocks.append({"type": "paragraph", "text": text})
        return blocks
