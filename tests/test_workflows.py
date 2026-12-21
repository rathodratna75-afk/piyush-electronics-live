import hashlib
import hmac
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from cart.models import Cart, CartItem
from catalog.models import Brand, Category, Coupon, InventoryHistory, Product
from orders.models import Order
from orders.services import verify_razorpay_signature
from storefront.models import SiteSettings

User = get_user_model()


class PiyushElectronicsWorkflowTests(TestCase):
    def setUp(self):
        self.site = SiteSettings.get_solo()
        self.cat = Category.objects.create(name='ESP32 Boards', icon_class='bi-wifi')
        self.brand = Brand.objects.create(name='Espressif')
        self.p1 = Product.objects.create(
            name='ESP32-WROOM-32 DevKit',
            sku='TEST-ESP-01',
            category=self.cat,
            brand=self.brand,
            description='Test microcontroller board',
            price=Decimal('450.00'),
            mrp=Decimal('600.00'),
            stock_qty=10,
            is_featured=True,
            is_demo=True,
        )
        self.p_oos = Product.objects.create(
            name='Out Of Stock Sensor',
            sku='TEST-OOS-01',
            category=self.cat,
            brand=self.brand,
            description='Zero inventory item',
            price=Decimal('199.00'),
            mrp=Decimal('250.00'),
            stock_qty=0,
            is_demo=True,
        )
        self.coupon = Coupon.objects.create(
            code='TEST10',
            discount_type=Coupon.DISCOUNT_PERCENT,
            value=Decimal('10.00'),
            min_order_amount=Decimal('400.00'),
        )
        self.customer = User.objects.create_user(
            username='maker', email='maker@example.com', password='StrongPassword123!'
        )
        self.admin = User.objects.create_superuser(
            username='boss', email='boss@example.com', password='AdminStrongPassword123!'
        )

    def test_public_pages_load(self):
        for url_name in ('storefront:home', 'storefront:about', 'storefront:contact', 'storefront:faq', 'catalog:product_list', 'catalog:categories', 'storefront:robots_txt'):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f'{url_name} returned {resp.status_code}')
        self.assertEqual(self.client.get('/sitemap.xml').status_code, 200)
        self.assertEqual(self.client.get(self.p1.get_absolute_url()).status_code, 200)
        self.assertEqual(self.client.get(reverse('storefront:policy', args=['privacy'])).status_code, 200)

    def test_live_search_and_filters(self):
        resp = self.client.get(reverse('catalog:search_suggestions'), {'q': 'TEST-ESP-01'})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data['results']), 1)
        self.assertEqual(data['results'][0]['sku'], 'TEST-ESP-01')

        res_filter = self.client.get(reverse('catalog:product_list'), {'availability': 'out_of_stock'})
        self.assertContains(res_filter, 'Out Of Stock Sensor')
        self.assertNotContains(res_filter, 'ESP32-WROOM-32 DevKit')

    def test_cart_stock_enforcement_and_coupon(self):
        # Cannot add out-of-stock item
        resp = self.client.post(reverse('cart:add', args=[self.p_oos.pk]), {'quantity': 1}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(resp.status_code, 400)

        # Adding more than stock caps safely
        self.client.post(reverse('cart:add', args=[self.p1.pk]), {'quantity': 15})
        cart = Cart.objects.first()
        item = CartItem.objects.get(cart=cart, product=self.p1)
        self.assertEqual(item.quantity, 10)

        # Set qty to 2 and apply coupon TEST10
        self.client.post(reverse('cart:update', args=[item.pk]), {'quantity': 2})
        self.client.post(reverse('cart:apply_coupon'), {'code': 'TEST10'})
        cart.refresh_from_db()
        totals = cart.get_totals(self.site)
        self.assertEqual(totals['subtotal'], Decimal('900.00'))
        self.assertEqual(totals['discount'], Decimal('90.00'))

    def test_cod_checkout_inventory_deduction_and_cancellation_restore(self):
        self.client.force_login(self.customer)
        self.client.post(reverse('cart:add', args=[self.p1.pk]), {'quantity': 3})
        resp = self.client.post(reverse('orders:checkout'), {
            'full_name': 'Test Maker',
            'email': 'maker@example.com',
            'phone': '9000000001',
            'address_line1': '123 Lab Street',
            'address_line2': 'Near Tech Park',
            'city': 'Pune',
            'state': 'Maharashtra',
            'pin_code': '411001',
            'payment_method': Order.PAYMENT_COD,
        })
        self.assertEqual(resp.status_code, 302)
        order = Order.objects.first()
        self.assertIsNotNone(order)
        self.assertEqual(order.status, Order.STATUS_CONFIRMED)
        self.assertTrue(order.inventory_deducted)

        self.p1.refresh_from_db()
        self.assertEqual(self.p1.stock_qty, 7)
        self.assertTrue(InventoryHistory.objects.filter(product=self.p1, reason=InventoryHistory.REASON_ORDER).exists())

        # GST invoice loads
        inv = self.client.get(reverse('orders:invoice', args=[order.order_number]))
        self.assertEqual(inv.status_code, 200)
        self.assertContains(inv, order.order_number)

        # Track order lookup works
        track = self.client.post(reverse('orders:track'), {'order_number': order.order_number, 'email': 'maker@example.com'})
        self.assertContains(track, order.order_number)

        # Cancel order restores stock atomically
        self.client.post(reverse('orders:cancel', args=[order.order_number]))
        self.p1.refresh_from_db()
        self.assertEqual(self.p1.stock_qty, 10)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.STATUS_CANCELLED)
        self.assertTrue(order.inventory_restored)

    @override_settings(RAZORPAY_KEY_SECRET='test_secret_value')
    def test_razorpay_signature_verification(self):
        rp_order = 'order_Test123'
        rp_pay = 'pay_Test456'
        valid_sig = hmac.new(
            b'test_secret_value', f'{rp_order}|{rp_pay}'.encode('utf-8'), hashlib.sha256
        ).hexdigest()
        self.assertTrue(verify_razorpay_signature(rp_order, rp_pay, valid_sig))
        self.assertFalse(verify_razorpay_signature(rp_order, rp_pay, 'tampered_sig'))

    def test_admin_dashboard_protection_and_csv_export(self):
        # Anonymous redirects to /manage/login/
        anon = self.client.get(reverse('dashboard:home'))
        self.assertEqual(anon.status_code, 302)
        self.assertIn('/manage/login/', anon['Location'])

        # Regular customer is denied access to admin dashboard & admin API
        self.client.force_login(self.customer)
        cust_dash = self.client.get(reverse('dashboard:home'))
        self.assertEqual(cust_dash.status_code, 302)
        cust_api = self.client.get(reverse('api:admin_stats'))
        self.assertEqual(cust_api.status_code, 403)

        # Superuser can access dashboard, inventory, website, and export CSV
        self.client.force_login(self.admin)
        for name in ('dashboard:home', 'dashboard:products', 'dashboard:orders', 'dashboard:inventory', 'dashboard:customers', 'dashboard:website', 'dashboard:audit_logs'):
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 200, f'{name} failed for admin')
        csv_resp = self.client.get(reverse('dashboard:products_export_csv'))
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn('TEST-ESP-01', csv_resp.content.decode('utf-8'))

    def test_drf_public_apis(self):
        self.assertEqual(self.client.get(reverse('api:products')).status_code, 200)
        self.assertEqual(self.client.get(reverse('api:categories')).status_code, 200)
        self.assertEqual(self.client.get(reverse('api:brands')).status_code, 200)
        self.assertEqual(self.client.get(reverse('api:my_orders')).status_code, 403)

    def test_add_material_with_image_auto_sku_and_light_mode(self):
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile

        # Verify storefront renders light mode
        home = self.client.get(reverse('storefront:home'))
        self.assertEqual(home.status_code, 200)
        self.assertContains(home, 'data-bs-theme="light"')

        # Non-admin redirected from Add Material
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('dashboard:add_material')).status_code, 302)

        # Admin opens Add Material page & uploads new material with image + inline category
        self.client.force_login(self.admin)
        page = self.client.get(reverse('dashboard:add_material'))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'data-bs-theme="light"')
        self.assertContains(page, 'Add New Material')

        buf = io.BytesIO()
        Image.new('RGB', (40, 40), color=(2, 132, 199)).save(buf, format='PNG')
        img_file = SimpleUploadedFile('copper_pcb.png', buf.getvalue(), content_type='image/png')

        resp = self.client.post(reverse('dashboard:add_material'), {
            'name': 'FR-4 Copper Clad Laminate Sheet',
            'sku': '',
            'new_category': 'PCB Substrates',
            'new_brand': 'MakerLab',
            'short_description': 'Single-sided copper clad FR-4 sheet for etching.',
            'description': 'High-grade FR-4 laminate board ideal for custom DIY PCB prototyping.',
            'specifications_text': '{"Thickness": "1.6mm", "Copper": "35um"}',
            'price': '120.00',
            'mrp': '',
            'hsn_code': '7410',
            'stock_qty': '25',
            'low_stock_threshold': '5',
            'is_active': 'on',
            'image': img_file,
        })
        self.assertEqual(resp.status_code, 302)

        mat = Product.objects.get(name='FR-4 Copper Clad Laminate Sheet')
        self.assertTrue(mat.sku.startswith('MAT-'))
        self.assertEqual(mat.category.name, 'PCB Substrates')
        self.assertEqual(mat.brand.name, 'MakerLab')
        self.assertEqual(mat.mrp, Decimal('120.00'))
        self.assertEqual(mat.specifications.get('Thickness'), '1.6mm')
        self.assertTrue(bool(mat.image))
        self.assertTrue(InventoryHistory.objects.filter(product=mat, reason=InventoryHistory.REASON_INITIAL).exists())

        # Verify material immediately renders on storefront product detail page
        detail = self.client.get(mat.get_absolute_url())
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, 'FR-4 Copper Clad Laminate Sheet')
        self.assertContains(detail, '1.6mm')
        # Clean up uploaded test file
        mat.image.delete(save=False)

    def test_add_material_with_pasted_image_url(self):
        self.client.force_login(self.admin)

        # Reject unsafe URL scheme
        bad = self.client.post(reverse('dashboard:add_material'), {
            'name': 'Bad Scheme Item',
            'new_category': 'Sensors',
            'description': 'Should fail URL validation',
            'price': '50.00',
            'stock_qty': '5',
            'is_active': 'on',
            'image_url': 'javascript:alert(1)',
        })
        self.assertEqual(bad.status_code, 200)
        self.assertFalse(Product.objects.filter(name='Bad Scheme Item').exists())

        # Accept valid HTTPS image link
        img_url = 'https://example.com/images/oled-display.png'
        ok = self.client.post(reverse('dashboard:add_material'), {
            'name': '0.96 OLED I2C Display',
            'new_category': 'Displays',
            'description': '128x64 monochrome OLED screen',
            'price': '210.00',
            'stock_qty': '12',
            'is_active': 'on',
            'image_url': img_url,
        })
        self.assertEqual(ok.status_code, 302)
        oled = Product.objects.get(name='0.96 OLED I2C Display')
        self.assertEqual(oled.display_image_url, img_url)
        detail = self.client.get(oled.get_absolute_url())
        self.assertContains(detail, img_url)

    def test_pwa_endpoints_and_100_materials_seed_with_14_gst(self):
        from django.core.management import call_command

        m = self.client.get(reverse('storefront:manifest'))
        self.assertEqual(m.status_code, 200)
        self.assertIn('application/manifest+json', m['Content-Type'])
        self.assertContains(m, 'PIYUSH ELECTRONICS')
        self.assertContains(m, 'icon-512.png')

        sw = self.client.get(reverse('storefront:service_worker'))
        self.assertEqual(sw.status_code, 200)
        self.assertEqual(sw['Service-Worker-Allowed'], '/')

        off = self.client.get(reverse('storefront:offline'))
        self.assertEqual(off.status_code, 200)

        call_command('seed_100_materials')
        # Re-run to confirm idempotency
        call_command('seed_100_materials')
        self.assertEqual(Product.objects.filter(sku__startswith='PE-').count(), 100)
        site = SiteSettings.get_solo()
        self.assertTrue(site.gst_enabled)
        self.assertEqual(site.gst_rate, Decimal('14.00'))
        sample = Product.objects.get(sku='PE-001')
        self.assertEqual(sample.effective_gst_rate, Decimal('14.00'))
        self.assertEqual(sample.price_with_gst, (sample.price * Decimal('1.14')).quantize(Decimal('0.01')))
