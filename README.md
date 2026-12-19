# PIYUSH ELECTRONICS

**Tagline:** *Powering Innovation, Connecting Ideas.*  
**Brand Owner:** Piyush Rathod

An original, full-stack Indian electronics e-commerce platform built with **Django**, **Django REST Framework**, **Bootstrap 5**, **Chart.js**, **Razorpay (Test Mode)**, and **SQLite / PostgreSQL**.

---

## Key Features

- **Original Dark Navy + Electric Blue + Cyan Identity** with custom SVG microchip logo (`static/img/logo.svg`) and original generated showcase imagery.
- **Catalogue of 704+ Demonstration Products across 24 Categories** (Arduino Boards, ESP32 Boards, Raspberry Pi, Sensors, RFID Modules, Displays, Motors & Drivers, Robotics, Power Supply, Passives, ICs, Relays, Prototyping, Soldering, Tools, IoT, Dev Kits & Accessories). Every demo entry is transparently labeled `DEMO`, with **zero fake customer reviews**.
- **Live Search & Multi-Faceted Filtering** (search by name/SKU/category/brand, filter by price, category, brand, availability, rating, discount, and sort order).
- **Database-Synchronized Shopping Cart** supporting both guest and authenticated shoppers, automatic cart merge on login, coupon codes (`MAKER10`, `FIRST100`), stock capping, and configurable shipping/GST totals.
- **Complete Customer Authentication**: registration, login, logout, email verification tokens, forgot/reset password, profile editing, address book, wishlist, order history, and password change.
- **Checkout & Razorpay Official Integration**: test-mode enforced by default, backend HMAC-SHA256 signature verification, zero card/CVV/UPI PIN storage, COD workflow, and order confirmation.
- **Order & GST Invoice Management**: 9 order statuses, status history timeline, real DB order tracking (`/orders/track/`), cancellation rules with automatic stock restoration, and printable GST-compatible invoices (CGST/SGST or IGST applied only when enabled in admin settings).
- **Custom Protected Admin Dashboard (`/manage/`)**: separate login (`/manage/login/`), role-based access control, Chart.js revenue & category charts, full Product CRUD with multi-image upload, **CSV Import & Export**, Inventory restock & audit log, Order management, Customer management, Banner/Coupon/Site Settings editor, and security Audit Logs.
- **SEO & Support**: SEO-friendly slugs, Product JSON-LD structured data, `/sitemap.xml`, `/robots.txt`, custom `404`/`500` pages, Contact Us form (DB-backed), FAQ, and legal policies.
- **DRF REST API** (`/api/products/`, `/api/categories/`, `/api/brands/`, `/api/my-orders/`, `/api/admin/stats/`).

---

## Local Development Setup

```bash
# 1. Activate virtual environment
.venv\Scripts\activate      # Windows PowerShell/CMD
# source .venv/bin/activate # Linux/macOS

# 2. Configure environment
copy .env.example .env

# 3. Run migrations & seed 690+ demonstration products (already completed in this workspace)
python manage.py migrate
python manage.py seed_demo_catalog --target 690

# 4. Create your own secure administrator account (no hardcoded passwords!)
python manage.py createsuperuser

# 5. Start the development server
python manage.py runserver
```

- **Storefront:** http://127.0.0.1:8000/
- **Custom Admin Portal:** http://127.0.0.1:8000/manage/login/
- **Django Admin:** http://127.0.0.1:8000/admin/

---

## Running Automated Tests

```bash
python manage.py test tests
```

---

## Important Compliance & Safety Notes

1. **Demonstration Catalogue:** Seeded entries carry `is_demo=True` and a visible `DEMO` badge. Replace with verified live inventory before opening real customer orders.
2. **Razorpay Test Mode:** Set `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` (starting with `rzp_test_`) in `.env` to test online payments. Do **not** set `RAZORPAY_LIVE_ENABLED=True` until business registration, KYC, payment-provider approval, and tax compliance are completed.
3. **Contact Info & GST:** Configure your official business email, WhatsApp number, address, GSTIN, and tax rate inside `/manage/website/` (no personal phone numbers are hardcoded).

---

## Deploying to PythonAnywhere (with PostgreSQL)

1. Upload or clone this repository into `/home/<username>/piyush_electronics`.
2. Create a Python virtualenv on PythonAnywhere and install dependencies:
   ```bash
   pip install -r requirements.txt
   pip install psycopg2-binary
   ```
3. Configure `.env` with production values:
   - `DJANGO_DEBUG=False`
   - `DJANGO_SECRET_KEY=<long-random-secret>`
   - `DJANGO_ALLOWED_HOSTS=<your-domain>.com,<username>.pythonanywhere.com`
   - `DJANGO_CSRF_TRUSTED_ORIGINS=https://<your-domain>.com`
   - `DB_ENGINE=postgresql` + `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`
   - Real SMTP email settings (`EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`).
4. Run migrations, collect static files, seed only if desired, and create your superuser:
   ```bash
   python manage.py migrate
   python manage.py collectstatic --noinput
   python manage.py createsuperuser
   ```
5. Point PythonAnywhere's **WSGI configuration file** to `config.wsgi.application` and add static/media mappings:
   - `/static/` → `/home/<username>/piyush_electronics/staticfiles`
   - `/media/` → `/home/<username>/piyush_electronics/media`
6. Enable **Force HTTPS** under Web → Security on PythonAnywhere.
