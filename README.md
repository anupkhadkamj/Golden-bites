# Golden Bite Family Restaurant, Cafe & Cocktails

Django-powered restaurant website, content management system (CMS), online reservation platform, categorized gallery & video showcase, and installable Progressive Web App (PWA) for **Golden Bite Family Restaurant, Cafe & Cocktails** in Mahendranagar, Kanchanpur, Nepal.

## Key Features

- **Minimal Editorial Hospitality Design**: Warm ivory, charcoal, and muted taupe color system with Playfair Display and Inter typography, generous whitespace, and responsive layouts across mobile, tablet, and desktop.
- **Complete 14-Page Architecture**: Home, About Us, Food Menu, Gallery (with accessible lightbox), Video Gallery (MP4/WebM uploads & privacy-enhanced YouTube/Vimeo embeds), Reservation, Contact Us, Thank You confirmation page, Custom 404 & 500 pages, Privacy Policy, Terms & Conditions, Cookie Policy, Offline fallback page, and HTML + XML Sitemap (`/sitemap/`, `/sitemap.xml`, `/robots.txt`).
- **Dynamic Django Admin CMS**: Manage restaurant info, verified contact details, Google Maps embed & directions, logo, opening hours, social links, homepage & about copy, menu categories & items (prices, dietary tags, live availability), gallery photography, videos, promotions, verified testimonials, legal pages, reservations, and contact enquiries.
- **Automatic WebP Optimization**: Uploaded images are automatically EXIF-corrected, resized, and converted to `.webp` via Pillow with lazy loading.
- **Security & Privacy**: CSRF protection, honeypot & timing spam protection, per-IP rate limiting, server-side form validation, privacy-conscious cookie handling, and HTTPS production headers (`SECURE_SSL_REDIRECT`, HSTS, `Secure`/`HttpOnly` cookies).
- **Installable PWA**: Dynamic `/manifest.webmanifest`, root-scoped `/sw.js` service worker, cached `/offline/` fallback, and install prompt support.

## Local Setup

1. **Install dependencies** (Python 3.12+ recommended):

   ```bash
   pip install -r requirements.txt
   ```

2. **Configure environment variables**:

   Copy `.env.example` to `.env` and adjust values as needed. For local development (`DJANGO_DEBUG=True`), SQLite is used automatically.

3. **Run migrations and initialize verified CMS defaults**:

   ```bash
   python manage.py migrate
   python manage.py seed_cms
   ```

4. **Create a Django Admin account** for the restaurant owner:

   ```bash
   python manage.py createsuperuser
   ```

5. **Run the development server**:

   ```bash
   python manage.py runserver
   ```

   Visit `http://127.0.0.1:8000/` for the website and `http://127.0.0.1:8000/admin/` for the CMS.

## Adding Verified Restaurant Content in Django Admin

No fictional menu items, prices, customer reviews, phone numbers, or opening hours are hardcoded. Sign in to `/admin/` to populate:

1. **Restaurant Information**: Enter verified street address/ward, telephone number, email, logo, and verified Google Maps embed code (`Share → Embed a map`).
2. **Opening Hours & Social Links**: Add daily opening hours and verified social profiles.
3. **Menu Categories & Menu Items**: Create categories (e.g. Starters, Family Mains, Cafe, Cocktails) and dishes with prices, descriptions, photos, and live availability toggles.
4. **Gallery Images & Video Gallery**: Upload restaurant photography (auto-converted to WebP) and MP4/WebM films or YouTube/Vimeo links.
5. **Reservations & Contact Enquiries**: Track incoming guest bookings, update statuses (`Pending → Confirmed → Seated → Completed`), and manage enquiries.

## Production Deployment (PostgreSQL + HTTPS)

1. Set `DJANGO_DEBUG=False`, a strong random `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, and `DATABASE_URL=postgres://...` in environment variables.
2. Run:

   ```bash
   python manage.py migrate
   python manage.py collectstatic --noinput
   python manage.py check --deploy
   ```

3. Serve behind HTTPS with Gunicorn/Uvicorn + Nginx or a managed PaaS; WhiteNoise serves compressed static assets automatically.
