# How Golden Bite Works — Architecture & Plain-English Guide

This guide explains **how every part of the Golden Bite website works**, both in simple everyday terms for restaurant staff and technically for developers.

---

## 1. Big Picture: How a Page Loads

Golden Bite uses **Python + Django** on the backend and clean **HTML, CSS, and Vanilla JavaScript** (no heavy frameworks) on the frontend.

```text
Browser Request (e.g. /menu/)
   ↓
goldenbite/urls.py  →  restaurant/urls.py
   ↓
restaurant/views.py  (queries SQLite/PostgreSQL via Django ORM)
   ↓
restaurant/context_processors.py  (injects RestaurantInfo, OpeningHours, SocialLinks)
   ↓
templates/base.html  +  templates/restaurant/<page>.html
   ↓
Fast HTML + Solid Flat CSS (style.css) + Vanilla JS (main.js) + WebP Images
```

- **Shared Data on Every Page**: `restaurant/context_processors.py` caches `RestaurantInfo`, `OpeningHour`, and `SocialLink` for 5 minutes and automatically clears the cache whenever the owner clicks **Save** in Django Admin. That means changing a phone number, PAN card, or opening hour updates the Header, Footer, Contact page, Billing page, and Google structured data immediately.

---

## 2. How the Menu, Real-Time Search & Compact Cart Work

### Files Involved
- Models: `restaurant/models.py` (`MenuCategory`, `MenuItem`, `FoodOrder`, `FoodOrderItem`)
- Views: `restaurant/views.py` (`home`, `menu`, `menu_search_api`, `place_order`)
- Templates: `templates/restaurant/home.html`, `templates/restaurant/menu.html`, `templates/partials/cart_card.html`, `templates/partials/header.html`
- Logic: `static/js/main.js`

### Step-by-Step Flow
1. **Dynamic Catalog**: Every category, dish name, Nepali Rupee price (`रु.`), rating (`★`), availability switch, and WebP photo comes from the database.
2. **Real-Time Search & Category Filtering**:
   - Clicking a category tab shows dishes in that category instantly without reloading the page.
   - Typing in the search bar filters across **all categories** on every keystroke and updates `"Showing X of Y dishes"` live.
   - A JSON search endpoint (`GET /menu/search/?q=...&category=...&diet=...`) is also available for API access.
3. **Site-Wide Compact Cart (`localStorage`)**:
   - Clicking **`+ Add`** on any dish (on either the Homepage or `/menu/`) saves `{ orderType, items: { dishId: qty } }` in `localStorage` under `gb_food_order_v1`.
   - The button turns into a `− [qty] +` stepper, the Cart Card updates totals using Nepali Rupee comma grouping (`रु. 1,250`), and the **Header Cart (`N`)** badge updates across the entire site.
4. **Secure Order Placement (`POST /menu/order/`)**:
   - When the guest clicks **Place Order**, `main.js` sends a CSRF-protected JSON POST containing only dish IDs, quantities, and guest contact details.
   - **Security rule**: The server **never trusts prices from the browser**. `place_order()` fetches each dish from the database, verifies `is_available=True`, computes `unit_price × quantity` and `subtotal` server-side inside `transaction.atomic()`, generates an order reference (`GBO-YYMMDD-XXXX`), saves `FoodOrder` + `FoodOrderItem`, stores a sanitized summary in the Django session, clears the browser cart, and redirects to `/thank-you/`.

---

## 3. How Billing, PDF Scanning, Real-Time Preview & PDF Download Work

### Files Involved
- Models: `restaurant/models.py` (`RestaurantInfo` PAN/VAT fields, `BillingRecord`, `BillingLineItem`)
- PDF Scanner: `restaurant/pdf_scanner.py`
- PDF Generator: `restaurant/pdf_generator.py`
- Views: `restaurant/views.py` (`billing`, `scan_billing_pdf`, `download_live_billing_pdf`, `download_saved_billing_pdf`)
- Templates: `templates/restaurant/billing.html`, `templates/admin/restaurant/billingrecord/change_form.html`

### Step-by-Step Flow
1. **Scanning a PDF (`POST /billing/scan-pdf/`)**:
   - The user chooses a `.pdf` invoice and clicks **Scan PDF & Fill**.
   - The server checks the `%PDF` magic bytes and 15 MB limit, extracts text via `pypdf.PdfReader`, and runs Nepal-aware regex/line heuristics to detect:
     - 9-digit Nepal **PAN / VAT Number**
     - **Invoice / Bill Number** and **Date**
     - **Customer / Vendor Name**, **Phone**, and **Address**
     - Tabular **Particulars / Line Items** (`Description`, `Qty`, `Rate`, `Amount`)
     - **Subtotal**, **Discount**, **VAT (13%)**, **Grand Total**, and **Payment Method** (`Cash`, `eSewa`, `Khalti`, `Fonepay`, `Card`, `Bank Transfer`).
   - The browser receives JSON and immediately auto-fills every input, rebuilds the Particulars table, attaches the scanned PDF to the form's file field, and refreshes the Live Preview.
2. **Real-Time Live Bill Preview**:
   - Every keystroke inside the Billing form fires `recalcTotals()` and `syncLivePreview()` in `static/js/main.js`, immediately recalculating line amounts, Subtotal, Discount, VAT, and Grand Total (`रु.`) and updating the printable invoice sheet on the right.
3. **Downloading & Printing PDFs**:
   - **Download PDF (`POST /billing/download-pdf/`)**: Sends the live form values to `generate_billing_pdf_bytes()` (`restaurant/pdf_generator.py`), which constructs a real standards-compliant A4 PDF 1.4 invoice in pure Python and streams it with `Content-Disposition: attachment`.
   - **Print PDF**: Triggers `window.print()`. CSS `@media print` hides navigation, forms, and buttons so only the formatted Nepal PAN/VAT invoice sheet prints cleanly.
   - **Saved Bill PDF (`GET /billing/<id>/pdf/`)**: Staff-only route letting logged-in managers download a clean PDF for any saved bill directly from `/billing/` or Django Admin.

---

## 4. How the Easy Restaurant Manager (`/admin/`) Works

### Files Involved
- `restaurant/admin.py` (registers all models, thumbnails, status badges, bulk actions, and live dashboard stats `gb_stats`)
- `templates/admin/index.html` (4-card plain-English dashboard + live counters + 3-step guide)
- `templates/admin/base_site.html` & `static/css/admin-theme.css` (top shortcut bar & warm ivory flat theme)

### How Staff Use It (No Technical Knowledge Needed)
1. Sign in at `/admin/` → land on the **Golden Bite Control Center**.
2. Top counters immediately show **New Food Orders Waiting**, **Table Bookings to Confirm**, **Unread Guest Messages**, and **Dishes Available on Menu**.
3. Pick one of the 4 big plain-English cards:
   - **Menu, Prices & Photos** → edit prices/ratings/availability directly in the table or click **+ Add New Dish**.
   - **Orders, Bookings & Messages** → change statuses (`Pending → Confirmed → Completed`) using dropdowns or bulk actions.
   - **Billing, PAN Card & PDFs** → upload/scan PDF bills, manage PAN/VAT numbers, and download PDFs.
   - **Photos, Videos, Hours & Text** → edit restaurant info, Google Maps embed, opening hours, homepage text, gallery photos, and videos.
4. Click **Save** — changes go live on the public website immediately.

---

## 5. How Image Optimization, Forms, Errors & PWA Work

- **Automatic WebP Conversion (`restaurant/utils.py`)**: Whenever any photo is uploaded (dish photo, gallery photo, hero photo, logo), Pillow corrects EXIF rotation, resizes oversized images, saves an optimized `.webp` file, and deletes the temporary uncompressed upload.
- **Spam & Security Protection**:
  - All POST forms use Django CSRF tokens (`{% csrf_token %}`).
  - Reservation and Contact forms include an invisible honeypot field (`website`), minimum fill-time check, server-side validation, and per-IP cache rate limiting.
  - Production mode (`DJANGO_DEBUG=False`) enforces HTTPS redirect, HSTS, `Secure` session/CSRF cookies, and `X_FRAME_OPTIONS = "DENY"`.
- **Thank You (`/thank-you/`) & Custom 404 (`/404/` & `templates/404.html`)**:
  - After submitting a Food Order, Reservation, or Contact Enquiry, the server stores a one-time summary in `request.session["submission_receipt"]` and redirects to `/thank-you/` (so sensitive guest info is never exposed in URLs).
  - Unmatched URLs render `templates/404.html` in production (`DEBUG=False`), and `/404/` lets you preview the exact custom 404 page locally even while `DEBUG=True`.
- **Progressive Web App (PWA)**:
  - `/manifest.webmanifest` dynamically reads `RestaurantInfo` to make the site installable on phones and desktops.
  - `/sw.js` registers from root `/` scope, pre-caches core assets and `/offline/`, uses network-first for public pages with `/offline/` fallback, and never caches `/admin/`, `/billing/`, `/menu/order/`, `/reservation/`, `/contact/`, or `/thank-you/`.

---

## 6. Quick Reference: Key Routes

| Route | Purpose |
| :--- | :--- |
| `/` | Homepage (Hero, Intro, Featured Dishes, Compact Interactive Menu & Cart, About, Gallery, Video, Reservation CTA, Location) |
| `/menu/` | Dedicated Compact Food Menu with Categories, Real-Time Search, Dish Ratings, Nepali `रु.` Prices & Cart |
| `/menu/search/` | Real-time JSON dish search endpoint |
| `/menu/order/` | Server-validated Cart order submission (`POST`) |
| `/billing/` | Nepal PAN/VAT Billing with PDF Scanner, Real-Time Live Preview, Save, Download PDF & Print PDF |
| `/billing/scan-pdf/` | PDF text & PAN/VAT field extraction endpoint (`POST`) |
| `/billing/download-pdf/` | Live A4 PDF invoice generator (`POST`) |
| `/reservation/` | Online Table Reservation form |
| `/contact/` | Contact Enquiry form & Google Maps directions |
| `/thank-you/` | Unified printable Confirmation / Receipt page |
| `/404/` | Custom 404 Page preview (returns HTTP 404) |
| `/admin/` | Easy Restaurant Manager Dashboard (CMS, Menu, Orders, Bookings, Billing & PAN) |
| `/sitemap.xml` & `/robots.txt` | Search engine SEO indexing files |
| `/manifest.webmanifest` & `/sw.js` | Installable PWA manifest & offline service worker |
