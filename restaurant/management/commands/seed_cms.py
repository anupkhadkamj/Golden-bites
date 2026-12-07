"""
Idempotent CMS initialization command for Golden Bite.
Seeds ONLY verified restaurant identity, authentic legal policies, editorial page copy,
and optional optimized editorial photography. Does NOT fabricate menu items, prices,
customer reviews, phone numbers, street addresses, or opening hours.
"""

from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand
from django.utils import timezone

from restaurant.models import (
    AboutPageContent,
    FAQItem,
    GalleryCategory,
    GalleryImage,
    HomePageContent,
    LegalPage,
    RestaurantInfo,
    SocialLink,
)


PRIVACY_POLICY_CONTENT = """## Overview

Golden Bite Family Restaurant, Cafe & Cocktails ("Golden Bite", "we", "our") in Mahendranagar, Kanchanpur, Nepal respects your privacy and handles personal information transparently and responsibly.

## Information We Collect

When you request a table reservation or send an enquiry through our website, we collect only the details you voluntarily provide:

- Your name, phone number, and email address so our team can confirm reservations or reply to your message.
- Reservation details including preferred date, time, party size, seating preference, and any special requests you share.
- The subject and message content of general enquiries.

## How We Use Your Information

We use submitted details strictly to coordinate your dining reservation, accommodate dietary or seating notes, respond to enquiries, and maintain reliable restaurant service. We never sell, rent, or trade your personal details to third-party marketers.

## Data Storage & Security

All forms use CSRF protection and server-side validation. Reservation and enquiry records are stored securely inside our password-protected restaurant management system and accessed only by authorized hospitality staff.

## Retention & Deletion Requests

We retain reservation and enquiry records only as long as necessary to provide hospitality services and fulfill operational requirements. You may request access to, correction of, or deletion of your personal details at any time via our Contact page.

## Third-Party Services

Embedded maps (Google Maps) and optional embedded videos (YouTube or Vimeo) are provided by external platforms and are subject to their respective privacy policies when loaded or played.

## Updates to This Policy

We may revise this Privacy Policy periodically to reflect operational or legal updates. The effective date at the top of this page indicates the latest revision."""


TERMS_CONTENT = """## Acceptance of Terms

By accessing or using the Golden Bite Family Restaurant, Cafe & Cocktails website, you agree to these Terms and Conditions.

## Table Reservations

Online reservation requests submitted through this website are reviewed by our hospitality team. A reservation is confirmed once acknowledged by the restaurant. If your plans change or your party size differs, please inform us promptly so we may accommodate other guests.

## Menu & Availability

Menu offerings, seasonal dishes, beverages, and prices displayed on this website are managed directly by our kitchen and are subject to seasonal availability and change without prior notice. Please inform our staff of any food allergies or dietary requirements before ordering.

## Age-Restricted Beverages

Cocktails and alcoholic beverages are served responsibly and strictly in accordance with applicable laws of Nepal.

## Website Content & Intellectual Property

All original photography, brand elements, copy, and design published on this website belong to Golden Bite Family Restaurant, Cafe & Cocktails unless otherwise credited, and may not be reproduced commercially without written permission.

## External Links

Links to Google Maps or social platforms are provided for guest convenience. Golden Bite is not responsible for the availability or content of external websites.

## Governing Law

These terms are governed by the applicable laws of Nepal."""


COOKIE_POLICY_CONTENT = """## What Are Cookies?

Cookies are small text files stored by your web browser to help websites operate securely and remember basic preferences.

## Cookies Used on This Website

Golden Bite takes a privacy-conscious approach and avoids intrusive advertising or cross-site tracking cookies. We use only essential technical cookies and local browser storage:

- CSRF Security Cookie (`csrftoken`): Protects reservation and contact forms against cross-site request forgery.
- Session Cookie (`sessionid`): Used temporarily to display your reservation confirmation summary on our Thank You page and to authenticate restaurant staff in the CMS.
- Preference Storage (`localStorage`): Remembers your acknowledgement of our cookie notice so the banner does not reappear unnecessarily.
- Offline Cache (Service Worker): When supported by your browser, caches core stylesheets and the offline fallback page so the site works reliably as an installable Progressive Web App.

## Third-Party Embeds

If you interact with embedded Google Maps or choose to play an embedded YouTube or Vimeo video, those providers may set cookies according to their own policies. Embedded videos are loaded only when you click play and use privacy-enhanced embed domains where supported.

## Managing Cookies

You can control or clear cookies and site storage at any time through your browser settings. Disabling essential security cookies may prevent online reservation and contact forms from submitting properly."""


class Command(BaseCommand):
    help = "Initialize verified Golden Bite CMS singletons, legal pages, and editorial photography."

    def add_arguments(self, parser):
        parser.add_argument(
            "--assets-dir",
            type=str,
            default="",
            help="Optional directory containing raw editorial photos to import and auto-convert to WebP.",
        )

    def handle(self, *args, **options):
        info = RestaurantInfo.load()
        self.stdout.write(self.style.SUCCESS(f"Verified RestaurantInfo ready: {info.name}"))

        home = HomePageContent.load()
        about = AboutPageContent.load()

        # Seed editable legal pages idempotently
        legal_defaults = [
            (
                "privacy",
                "Privacy Policy",
                "How Golden Bite handles reservation and enquiry information with care.",
                PRIVACY_POLICY_CONTENT,
            ),
            (
                "terms",
                "Terms and Conditions",
                "Guidelines for dining reservations, menu availability, and website use.",
                TERMS_CONTENT,
            ),
            (
                "cookies",
                "Cookie Policy",
                "A transparent overview of the minimal essential cookies used on this site.",
                COOKIE_POLICY_CONTENT,
            ),
        ]
        for page_type, title, subtitle, body in legal_defaults:
            LegalPage.objects.get_or_create(
                page_type=page_type,
                defaults={
                    "title": title,
                    "subtitle": subtitle,
                    "content": body,
                    "last_updated": timezone.localdate(),
                },
            )

        # Ensure verified official social media links exist
        verified_socials = [
            ("facebook", "Facebook", "https://www.facebook.com/profile.php?id=61586695733510", 1),
            ("tiktok", "TikTok", "https://www.tiktok.com/@golden.bite95", 2),
        ]
        for platform, label, url, order in verified_socials:
            SocialLink.objects.update_or_create(
                platform=platform,
                defaults={
                    "label": label,
                    "url": url,
                    "display_order": order,
                    "is_active": True,
                },
            )

        # Seed helpful, accurate Contact page FAQs (editable anytime in Django Admin)
        default_faqs = [
            (
                1,
                "How can I reserve a table at Golden Bite?",
                "You can book a table directly through our Reservation page by choosing your preferred date, time, party size, and seating preference. You will receive a personal booking reference immediately and our host desk will confirm your table.",
            ),
            (
                2,
                "Can I place a food order online for dine-in, takeaway, or delivery?",
                "Yes. Visit our Food Menu page, select dishes by category or real-time search, add them to your Cart, choose Dine-In, Takeaway, or Local Delivery in Mahendranagar, and submit your order directly to our kitchen.",
            ),
            (
                3,
                "Where is Golden Bite located in Mahendranagar?",
                "Golden Bite Family Restaurant, Cafe & Cocktails is located in Mahendranagar, Kanchanpur, Nepal. Use the interactive map and 'Open in Google Maps' button on this page for live turn-by-turn directions.",
            ),
            (
                4,
                "Do you offer vegetarian options and accommodate dietary requests?",
                "Yes, our menu includes clearly tagged Vegetarian and Vegan dishes. You can filter by 'Veg' on the Menu page or note any food allergies or spice preferences in your reservation or order notes.",
            ),
            (
                5,
                "Can we host family celebrations, birthdays, or private gatherings?",
                "Yes, we welcome family gatherings, birthdays, and small celebrations. Please send us your preferred date and approximate guest count using the Contact form above so our team can arrange suitable seating.",
            ),
            (
                6,
                "Are official PAN / VAT bills available?",
                "Yes. Please let our staff know at the table or include your PAN details when ordering or enquiring if you need a printed or PDF PAN/VAT bill for your meal or event.",
            ),
        ]
        for order, question, answer in default_faqs:
            FAQItem.objects.get_or_create(
                question=question,
                defaults={"answer": answer, "display_order": order, "is_active": True},
            )

        # Ensure baseline gallery categories exist
        cat_interior, _ = GalleryCategory.objects.get_or_create(
            slug="interior-ambiance",
            defaults={
                "name": "Interior & Ambiance",
                "description": "Our dining room, family tables, and quiet evening atmosphere.",
                "display_order": 1,
            },
        )
        cat_cafe, _ = GalleryCategory.objects.get_or_create(
            slug="cafe-cocktails",
            defaults={
                "name": "Cafe & Cocktails",
                "description": "Freshly brewed coffee pours and evening bar craft.",
                "display_order": 2,
            },
        )
        cat_culinary, _ = GalleryCategory.objects.get_or_create(
            slug="culinary-craft",
            defaults={
                "name": "Culinary Craft",
                "description": "Seasonal plates and table details from our kitchen.",
                "display_order": 3,
            },
        )

        # Import editorial photography if provided and not yet attached
        raw_dir_arg = options.get("assets_dir") or ""
        assets_dir = Path(raw_dir_arg) if raw_dir_arg else (Path(settings.BASE_DIR) / "assets_raw")
        if assets_dir.exists():
            self._attach_media(assets_dir, info, home, about, cat_interior, cat_cafe, cat_culinary)

        self.stdout.write(self.style.SUCCESS("Golden Bite CMS initialization complete."))

    def _find_asset(self, assets_dir: Path, prefix: str) -> Path | None:
        for ext in ("webp", "jpg", "jpeg", "png"):
            exact = assets_dir / f"{prefix}.{ext}"
            if exact.exists():
                return exact
            matches = sorted(assets_dir.glob(f"{prefix}*.{ext}"))
            if matches:
                return matches[0]
        return None

    def _attach_file(self, instance, field_name: str, path: Path | None) -> bool:
        if not path or not path.exists():
            return False
        field = getattr(instance, field_name)
        if field:
            return False
        with path.open("rb") as fh:
            field.save(path.name, File(fh), save=False)
        return True

    def _attach_media(
        self,
        assets_dir: Path,
        info: RestaurantInfo,
        home: HomePageContent,
        about: AboutPageContent,
        cat_interior: GalleryCategory,
        cat_cafe: GalleryCategory,
        cat_culinary: GalleryCategory,
    ) -> None:
        hero_path = self._find_asset(assets_dir, "hero_dining")
        table_path = self._find_asset(assets_dir, "about_table")
        interior_path = self._find_asset(assets_dir, "interior_lounge")
        cafe_path = self._find_asset(assets_dir, "cafe_craft")
        cocktail_path = self._find_asset(assets_dir, "cocktail_bar")
        culinary_path = self._find_asset(assets_dir, "culinary_craft")

        if self._attach_file(info, "default_og_image", hero_path):
            info.save()

        home_changed = False
        home_changed |= self._attach_file(home, "hero_image", hero_path)
        home_changed |= self._attach_file(home, "intro_image", table_path)
        home_changed |= self._attach_file(home, "about_image", interior_path)
        home_changed |= self._attach_file(home, "video_poster_image", cocktail_path or hero_path)
        home_changed |= self._attach_file(home, "reservation_cta_image", hero_path)
        if home_changed:
            home.save()

        about_changed = False
        about_changed |= self._attach_file(about, "hero_image", interior_path)
        about_changed |= self._attach_file(about, "story_image", table_path)
        about_changed |= self._attach_file(about, "space_image", cocktail_path)
        if about_changed:
            about.save()

        gallery_seed = [
            (
                cat_interior,
                "Evening Dining Room",
                "Warm dusk lighting and linen-draped family tables.",
                "Candlelit dining room with dark oak tables and warm plaster walls at Golden Bite",
                hero_path,
                1,
            ),
            (
                cat_interior,
                "Daylight Lounge & Family Seating",
                "Natural daylight filtering across calm timber and banquette seating.",
                "Spacious daytime dining lounge with natural light and comfortable banquettes",
                interior_path,
                2,
            ),
            (
                cat_culinary,
                "Table Craft & Setting",
                "Thoughtful stoneware, natural linen, and unhurried presentation.",
                "Minimal ceramic tableware, linen napkin, and brass cutlery in soft morning light",
                table_path,
                3,
            ),
            (
                cat_culinary,
                "Kitchen Spread",
                "Freshly prepared plates composed for shared family tables.",
                "Artisanal dishes served in matte stoneware bowls on a dark wood dining table",
                culinary_path,
                4,
            ),
            (
                cat_cafe,
                "Morning Cafe Pour",
                "Handcrafted espresso and warm milk served in stoneware.",
                "Freshly brewed cappuccino in a handmade ceramic cup on a sunlit oak table",
                cafe_path,
                5,
            ),
            (
                cat_cafe,
                "Evening Cocktail Bar",
                "Balanced classic cocktails poured in quiet evening light.",
                "Two crafted cocktails in crystal glassware on a honed stone bar counter",
                cocktail_path,
                6,
            ),
        ]

        for category, title, caption, alt_text, img_path, order in gallery_seed:
            if not img_path or GalleryImage.objects.filter(title=title).exists():
                continue
            item = GalleryImage(
                category=category,
                title=title,
                caption=caption,
                alt_text=alt_text,
                is_featured=True,
                is_active=True,
                display_order=order,
            )
            with img_path.open("rb") as fh:
                item.image.save(img_path.name, File(fh), save=False)
            item.save()
