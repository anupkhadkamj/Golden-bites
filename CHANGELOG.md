# Golden Bite Website — Change Log (Chronological History)

This file records every change made to the **Golden Bite Family Restaurant, Cafe & Cocktails** project over time, in order from the original starter template to the current production-ready Django platform.

---

## Stage 0 — Initial Repository Starter (`2026-11-23`, Commit `d8ca261`)

- Started with a 3-file static HTML placeholder demo (`index.html`, `css/style.css`, `README.md`).

---

## Stage 1 — Full Django Website, CMS, SEO & Installable PWA (`2026-11-23`)

### Backend & Configuration
- Replaced the static placeholder with a full Django 5.1 project (`goldenbite/` + `restaurant/`).
- Configured environment-driven settings (`goldenbite/settings.py`, `.env`, `.env.example`, `.gitignore`) supporting SQLite in development and PostgreSQL (`DATABASE_URL`) in production.
- Added HTTPS & production security middleware (`SecurityMiddleware`, `WhiteNoiseMiddleware`, `SecurityHeadersMiddleware`, `X_FRAME_OPTIONS = "DENY"`, HSTS, `Secure`/`HttpOnly` cookies).
- Added a guarded Python 3.14 compatibility shim in `goldenbite/__init__.py` for Django 5.1's `BaseContext.__copy__`.

### Database CMS & Automatic WebP Optimization
- Created initial migration `restaurant/migrations/0001_initial.py` with 15 CMS models:
  - Singletons: `RestaurantInfo`, `HomePageContent`, `AboutPageContent`
  - Operations & Content: `OpeningHour`, `SocialLink`, `MenuCategory`, `MenuItem`, `GalleryCategory`, `GalleryImage`, `VideoItem`, `Promotion`, `Testimonial`, `Reservation`, `ContactEnquiry`, `LegalPage`
- Built `restaurant/utils.py` with automatic Pillow `.webp` image conversion (`optimize_image_to_webp`), EXIF orientation correction, resizing, and safe URL parsers for YouTube/Vimeo and Google Maps embeds.
- Created `seed_cms` management command to initialize verified restaurant details, legal policies, and editorial photography without inventing fake business info.

### 14 Required Pages, Forms & PWA
- Built all 14 pages with reusable templates (`templates/base.html`, `header.html`, `footer.html`, `lightbox.html`):
  Home, About Us, Food Menu, Gallery (with accessible lightbox), Video Gallery (MP4/WebM + click-to-load YouTube/Vimeo), Reservation, Contact Us, Thank You, Custom 404 & 500, Privacy Policy, Terms & Conditions, Cookie Policy, Offline Page, HTML Sitemap + `/sitemap.xml` + `/robots.txt`.
- Built spam-protected `ReservationForm` and `ContactEnquiryForm` (CSRF, honeypot field, minimum-fill-time check, per-IP rate limiting).
- Added PWA support: `/manifest.webmanifest`, root-scoped Service Worker (`/sw.js`), offline fallback (`/offline/`), and generated PNG app icons (`static/icons/`).
- Added initial 11-test suite (`restaurant/tests.py`).

---

## Stage 2 — Interactive Menu Page, Nepali Pricing, Ratings & Order Card (`2026-11-24`)

- Created migration `0002_menuitem_rating_menuitem_rating_count_foodorder_and_more.py`:
  - Added `rating` (1.0–5.0) and `rating_count` fields to `MenuItem`.
  - Added `FoodOrder` and `FoodOrderItem` models for database-persisted customer orders (`GBO-YYMMDD-XXXX`).
- Added Nepali Rupee currency formatter (`format_nepali_currency` -> `रु. 260`, `रु. 1,250`, `रु. 1,25,000`).
- Added server-validated `POST /menu/order/` endpoint that recalculates authoritative prices and availability directly from the database (ignoring any client-tampered prices).
- Upgraded `/menu/` with category selection pills, dish ratings (`★`), Nepali Rupee prices, inline `+ Order` / `− qty +` steppers, sticky Order Card (desktop) + mobile bottom Order Bar & drawer, and itemized order receipts on `/thank-you/`.
- Registered `FoodOrderAdmin` with inline items, status badges, and bulk status actions.
- Created `seed_menu_demo` management command seeding 5 editable categories and 16 dishes.
- Expanded test suite to 15 passing tests.

---

## Stage 3 — Flat Design, Nepal PAN/VAT Billing + PDF Scanner, Real Dish Photos & Real-Time Search (`2026-11-24`)

### Design Simplification
- Removed all `backdrop-filter` glassmorphism and translucent header blur from `static/css/style.css` in favor of solid warm ivory surfaces and crisp hairline borders.
- Removed unnecessary hover zoom transforms, sliding animations, and heavy shadows.

### Nepal PAN/VAT Billing & PDF Invoice Scanner
- Installed `pypdf` (`requirements.txt`).
- Created migration `0003_restaurantinfo_billing_footer_note_and_more.py`:
  - Added Nepal PAN/VAT registration fields to `RestaurantInfo` (`pan_number`, `vat_number`, `business_registration_no`, `vat_registered`, `default_vat_rate`, `billing_footer_note`).
  - Added `BillingRecord` and `BillingLineItem` models (`GBB-YYMMDD-XXXX`).
- Built `restaurant/pdf_scanner.py` (`POST /billing/scan-pdf/`) to extract Nepal 9-digit PAN Card numbers, Invoice numbers, dates, customer/vendor details, line items, subtotal, discount, 13% VAT, grand total, and payment method from uploaded PDF bills.
- Built `/billing/` page and embedded the PDF Scanner auto-fill tool directly inside Django Admin (`templates/admin/restaurant/billingrecord/change_form.html`).

### Real Food Photography & Real-Time Menu Search
- Downloaded 16 authentic Wikimedia Commons photographs for all 16 menu dishes and auto-optimized every photo to `.webp` in `media/menu/items/`.
- Added instant keystroke search with clear (`×`) button, live result count, `Escape` shortcut, and `GET /menu/search/` JSON API.
- Expanded test suite to 19 passing tests.

---

## Stage 4 — Compact Site-Wide Cart, Homepage Menu Upgrade & Real-Time Billing PDF Export (`2026-11-24`)

- Added live **Cart (`0`)** counter button in the site header (`templates/partials/header.html`) synced via `localStorage` across every page.
- Created shared compact Cart partial (`templates/partials/cart_card.html`) used on both the Homepage and `/menu/`.
- Replaced the long static Homepage Menu Preview (`templates/restaurant/home.html`) with a compact, interactive category-tabbed Menu + Real-Time Search + Cart workspace (defaulting to the first category tab).
- Made `/menu/` dish cards and Cart layout more compact (`76×76` thumbnails, `330px` sticky Cart card, 2-column compact checkout inputs).
- Swapped the `Mint & Ginger Cooler` image for a clean single-glass real Virgin Mojito photograph.
- Built pure-Python A4 PDF generator (`restaurant/pdf_generator.py`) powering:
  - `POST /billing/download-pdf/` (instant real PDF download from live form state).
  - `GET /billing/<id>/pdf/` (staff-protected PDF download for saved bills, linked from Admin).
- Upgraded `/billing/` into a 2-column **Real-Time Live Bill Preview** where every keystroke updates the printable Nepal PAN/VAT invoice sheet immediately, with dedicated **Download PDF** and **Print PDF** controls.
- Cleared a stale background Python process on port `8000` and started a clean auto-reloading server.
- Expanded test suite to 20 passing tests.

---

## Stage 5 — Ultra-Simple Visual Admin UX, Upgraded Thank You & Custom 404, Documentation (`2026-11-24`)

- Upgraded **Thank You** (`templates/restaurant/thank_you.html`) with visual checkmark header, printable receipts for Food Orders and Table Reservations, Contact confirmations, and helpful quick-action cards when visited directly.
- Upgraded **Custom 404** (`templates/404.html`) with large serif `404` display and quick-navigation cards, and added a `/404/` preview route (`restaurant/urls.py`) so the custom 404 page can be inspected anytime even when `DJANGO_DEBUG=True`.
- Redesigned **Django Admin (`/admin/`)** into an ultra-simple, kid-friendly **Easy Manager Dashboard** (`templates/admin/index.html`, `templates/admin/base_site.html`, `static/css/admin-theme.css`):
  - Live big-number snapshot cards (New Food Orders, Pending Table Bookings, Unread Messages, Live Dishes).
  - 4 plain-English visual task cards (*Menu, Prices & Photos*, *Orders, Bookings & Messages*, *Billing, PAN Card & PDFs*, *Photos, Videos, Hours & Text*).
  - Top bar quick shortcuts (`Dashboard`, `Menu Dishes`, `Food Orders`, `Table Bookings`, `Bills & PAN`, `Scan PDF Bill ↗`, `Open Website ↗`).
  - Plain-English 3-Step Guide and inline tip banner on the Menu Dishes list (`templates/admin/restaurant/menuitem/change_list.html`).
- Created `CHANGELOG.md` (this chronological history) and `HOW_IT_WORKS.md` (separate architecture & working guide).

---

## Stage 6 — Real-Time Live Menu Sync, Sort, Search Highlighting & Staff Quick-Edit (`2026-11-24`)

- Upgraded `GET /menu/search/` (`restaurant/views.py`) to return full live dish metadata, category counts, and real-time sorting (`default`, `price_asc`, `price_desc`, `rating_desc`).
- Added staff-only `POST /menu/quick-update/<id>/` (`restaurant/views.py`, `restaurant/urls.py`) allowing logged-in staff to search any dish directly in the Menu section and edit its Name, Nepali Rupee price (`रु.`), Rating, or Availability live inline.
- Upgraded `static/js/main.js` so both `/menu/` and Homepage `#home-menu` dynamically sync from `/menu/search/` on every keystroke/filter/sort (with `<mark>` search highlighting), auto-refresh on tab return (`visibilitychange`) and every 15 seconds while open, and keep Cart totals synced with live prices.
- Expanded test suite to 21 passing tests.

---

## Stage 7 — Thank You Page SVG Checkmark & Entrance Animation (`2026-11-24`)

- Added a refined, scoped SVG checkmark stroke-draw animation, subtle single brass halo ring pulse, and gentle card entrance fade-in on `/thank-you/` (`templates/restaurant/thank_you.html`, `static/css/style.css`), respecting `prefers-reduced-motion`.
