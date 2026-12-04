"""
Optional demo menu seeding command so the Menu page and Order Card can be
previewed immediately. All seeded categories, dishes, Nepali Rupee prices,
and ratings live in Django Admin and can be edited or replaced anytime.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand
from django.utils.text import slugify

from restaurant.models import MenuCategory, MenuItem

SAMPLE_MENU = [
    (
        "Starters & Momo",
        "Hand-folded Himalayan momos and warm shared plates prepared fresh to order.",
        1,
        [
            {
                "name": "Steam Chicken Momo",
                "description": "Hand-pleated dumplings filled with spiced minced chicken, served with roasted sesame-tomato achar.",
                "price": Decimal("260.00"),
                "rating": Decimal("4.8"),
                "rating_count": 64,
                "is_featured": True,
                "is_signature": True,
            },
            {
                "name": "Jhol Veg Momo",
                "description": "Steamed seasonal vegetable dumplings served in a warm, nutty soybean and Timur pepper broth.",
                "price": Decimal("240.00"),
                "rating": Decimal("4.7"),
                "rating_count": 48,
                "is_vegetarian": True,
                "is_spicy": True,
            },
            {
                "name": "Paneer Tikka Skewers",
                "description": "Cottage cheese marinated in hung curd, Kashmiri chili, and roasted cumin, char-grilled with bell peppers.",
                "price": Decimal("420.00"),
                "rating": Decimal("4.6"),
                "rating_count": 35,
                "is_vegetarian": True,
                "is_featured": True,
            },
            {
                "name": "Crispy Mustang Aloo",
                "description": "Wok-tossed baby potatoes finished with Timur, roasted garlic, and spring scallions.",
                "price": Decimal("280.00"),
                "rating": Decimal("4.7"),
                "rating_count": 41,
                "is_vegetarian": True,
                "is_vegan": True,
                "is_spicy": True,
            },
        ],
    ),
    (
        "Family Mains & Thali",
        "Comforting Nepali and North Indian classics crafted for shared family tables.",
        2,
        [
            {
                "name": "Golden Bite Thakali Khana Set",
                "description": "Steamed local rice, slow-simmered black dal, seasonal saag, gundruk achar, crispy papad, and choice of chicken or paneer curry.",
                "price": Decimal("580.00"),
                "rating": Decimal("4.9"),
                "rating_count": 92,
                "is_featured": True,
                "is_signature": True,
            },
            {
                "name": "Slow-Simmered Butter Chicken",
                "description": "Char-grilled chicken folded into a velvety tomato-cashew gravy finished with fenugreek leaves.",
                "price": Decimal("560.00"),
                "rating": Decimal("4.8"),
                "rating_count": 57,
                "is_featured": True,
            },
            {
                "name": "Dal Makhani & Garlic Naan",
                "description": "Whole black lentils simmered overnight with fresh cream and butter, paired with crisp tandoor-baked garlic naan.",
                "price": Decimal("440.00"),
                "rating": Decimal("4.7"),
                "rating_count": 39,
                "is_vegetarian": True,
            },
            {
                "name": "Kanchanpur Mutton Sekuwa Platter",
                "description": "Smoky charcoal-grilled spiced goat meat served with beaten rice (chiura), spiced radish pickle, and fresh greens.",
                "price": Decimal("690.00"),
                "rating": Decimal("4.9"),
                "rating_count": 73,
                "is_signature": True,
                "is_spicy": True,
            },
        ],
    ),
    (
        "Cafe & Coffee",
        "Freshly pulled Himalayan Arabica espresso, soothing teas, and light cafe plates.",
        3,
        [
            {
                "name": "Himalayan Arabica Cappuccino",
                "description": "Double-shot Nepali highland espresso topped with velvety steamed microfoam.",
                "price": Decimal("210.00"),
                "rating": Decimal("4.8"),
                "rating_count": 51,
                "is_vegetarian": True,
                "is_featured": True,
            },
            {
                "name": "Iced Caramel Latte",
                "description": "Chilled espresso poured over cold milk and house-made toasted caramel over crystal ice.",
                "price": Decimal("260.00"),
                "rating": Decimal("4.6"),
                "rating_count": 33,
                "is_vegetarian": True,
            },
            {
                "name": "Ilam Masala Chiya Pot",
                "description": "Orthodox Ilam black tea brewed slowly with crushed cardamom, fresh ginger, and cinnamon.",
                "price": Decimal("180.00"),
                "rating": Decimal("4.9"),
                "rating_count": 68,
                "is_vegetarian": True,
                "is_signature": True,
            },
        ],
    ),
    (
        "Cocktails & Mocktails",
        "Balanced evening classics and zero-proof botanical infusions poured to order.",
        4,
        [
            {
                "name": "Smoked Citrus Old Fashioned",
                "description": "Aged bourbon stirred slowly with aromatic bitters, brown sugar, and expressed orange zest.",
                "price": Decimal("680.00"),
                "rating": Decimal("4.8"),
                "rating_count": 29,
                "is_signature": True,
                "is_featured": True,
            },
            {
                "name": "Himalayan Timur Gin & Tonic",
                "description": "Botanical dry gin infused with subtle mountain peppercorn, crisp tonic, and fresh lime wheel.",
                "price": Decimal("620.00"),
                "rating": Decimal("4.7"),
                "rating_count": 24,
            },
            {
                "name": "Mint & Ginger Cooler (Zero-Proof)",
                "description": "Fresh garden mint, cold-pressed ginger, lime juice, and sparkling soda.",
                "price": Decimal("240.00"),
                "rating": Decimal("4.7"),
                "rating_count": 44,
                "is_vegetarian": True,
                "is_vegan": True,
            },
        ],
    ),
    (
        "Desserts",
        "Warm, understated sweets to close a family meal.",
        5,
        [
            {
                "name": "Warm Gulab Jamun with Pistachio",
                "description": "Soft milk dumplings steeped in rose and green cardamom syrup, finished with crushed pistachios.",
                "price": Decimal("220.00"),
                "rating": Decimal("4.8"),
                "rating_count": 46,
                "is_vegetarian": True,
            },
            {
                "name": "House Vanilla Bean Panna Cotta",
                "description": "Silky cream custard delicately scented with vanilla bean and seasonal berry compote.",
                "price": Decimal("320.00"),
                "rating": Decimal("4.6"),
                "rating_count": 21,
                "is_vegetarian": True,
            },
        ],
    ),
]


class Command(BaseCommand):
    help = "Seed editable sample menu categories and dishes (with Nepali Rupee prices & ratings) for preview."

    def handle(self, *args, **options):
        created_cats = 0
        created_items = 0

        dishes_dir = Path(settings.BASE_DIR) / "assets_raw" / "dishes"
        attached_photos = 0

        for cat_name, cat_desc, order, dishes in SAMPLE_MENU:
            category, cat_created = MenuCategory.objects.get_or_create(
                name=cat_name,
                defaults={
                    "description": cat_desc,
                    "display_order": order,
                    "is_active": True,
                    "show_on_homepage": order <= 4,
                },
            )
            if cat_created:
                created_cats += 1

            for idx, dish in enumerate(dishes, start=1):
                item, item_created = MenuItem.objects.get_or_create(
                    category=category,
                    name=dish["name"],
                    defaults={
                        "description": dish["description"],
                        "price": dish["price"],
                        "rating": dish.get("rating"),
                        "rating_count": dish.get("rating_count", 0),
                        "is_available": True,
                        "is_featured": dish.get("is_featured", False),
                        "is_vegetarian": dish.get("is_vegetarian", False),
                        "is_vegan": dish.get("is_vegan", False),
                        "is_spicy": dish.get("is_spicy", False),
                        "is_signature": dish.get("is_signature", False),
                        "display_order": idx,
                    },
                )
                if item_created:
                    created_items += 1

                # Attach real dish photograph from assets_raw/dishes/<slug>.jpg if not yet attached
                if not item.image and dishes_dir.exists():
                    slug_key = item.slug or slugify(item.name)
                    for ext in ("jpg", "jpeg", "png", "webp"):
                        candidate = dishes_dir / f"{slug_key}.{ext}"
                        if candidate.exists() and candidate.stat().st_size > 5000:
                            with candidate.open("rb") as fh:
                                item.image.save(candidate.name, File(fh), save=False)
                            item.save()
                            attached_photos += 1
                            break

        self.stdout.write(
            self.style.SUCCESS(
                f"Sample menu ready ({created_cats} new categories, {created_items} new dishes, "
                f"{attached_photos} real WebP dish photos attached). Edit anytime in /admin/."
            )
        )
