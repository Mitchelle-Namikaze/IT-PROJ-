from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FrontendContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / 'frontend' / 'index.html').read_text(encoding='utf-8')
        cls.js = (ROOT / 'frontend' / 'app.js').read_text(encoding='utf-8')
        cls.css = (ROOT / 'frontend' / 'styles.css').read_text(encoding='utf-8') + (ROOT / 'frontend' / 'styles_v43.css').read_text(encoding='utf-8')

    def test_admin_and_settings_are_sidebar_navigation_items(self):
        self.assertIn('id="users-nav"', self.html)
        self.assertIn('data-page="users"', self.html)
        self.assertIn('id="settings-nav"', self.html)
        self.assertIn('data-page="settings"', self.html)
        self.assertIn("$('.sidebar').addEventListener('click'", self.js)
        self.assertIn("$$('.sidebar .nav-item').forEach(b=>b.classList.toggle('active'", self.js)

    def test_sidebar_access_is_role_filtered(self):
        self.assertIn("$$('.sidebar .nav-item').forEach(b=>b.classList.toggle('hidden'", self.js)
        self.assertIn("'Owner':['dashboard','inventory','pos','sales','orders','deliveries','tracking','customers','invoices','quotations','balances','returns','expenses','suppliers','purchases','supplier-payments','finance','reports','users','settings','profile']", self.js)
        self.assertIn("'Delivery Rider':['dashboard','orders','deliveries','tracking','profile']", self.js)

    def test_splash_minimum_is_three_seconds_including_fade(self):
        self.assertIn('const splashMs=3000;', self.js)
        self.assertIn('const fadeMs=450;', self.js)
        self.assertIn('splashMs-fadeMs-', self.js)

    def test_profile_upload_product_upload_and_theme_controls_exist(self):
        self.assertIn('data-page="profile"', self.html)
        self.assertIn('id="theme-toggle"', self.html)
        self.assertIn('function renderProfile()', self.js)
        self.assertIn('save_uploaded_image', self.js)
        self.assertIn('id="product-photo"', self.js)
        self.assertIn('id="profile-photo"', self.js)

    def test_dispatch_tracking_screen_and_rider_sharing_exist(self):
        self.assertIn('data-page="tracking"', self.html)
        self.assertIn('navigator.geolocation.getCurrentPosition', self.js)
        self.assertIn('rider_locations', self.js)

    def test_glassmorphism_and_borteh_palette_exist(self):
        self.assertIn('.glass{', self.css)
        self.assertIn('backdrop-filter:blur(22px)', self.css)
        for color in ('--bg:#211722', '--copper:#d77f9f', '--gold:#ebd2a4'):
            self.assertIn(color, self.css)
        self.assertIn('html[data-theme="light"]', self.css)
        self.assertIn('body[data-theme="light"]', self.css)

    def test_supplier_purchase_and_google_maps_modules_exist(self):
        self.assertIn('data-page="suppliers"', self.html)
        self.assertIn('data-page="purchases"', self.html)
        self.assertIn('function renderSuppliers()', self.js)
        self.assertIn('function renderPurchases()', self.js)
        self.assertIn('maps.googleapis.com/maps/api/js', self.js)
        self.assertIn('name="maps_api_key"', self.js)

    def test_topbar_signout_and_square_product_images(self):
        self.assertIn('id="top-signout"', self.html)
        self.assertIn("$('#top-signout').addEventListener", self.js)
        self.assertIn('aspect-ratio:1/1', self.css)

    def test_accounting_screens_and_refund_cashflow_are_present(self):
        for page in ('invoices','quotations','balances','returns','supplier-payments','finance'):
            self.assertIn(f'data-page="{page}"', self.html)
        self.assertIn('Customer refunds paid', self.js)
        self.assertIn('cash_refunds', self.js)

    def test_layout_has_stable_avatar_and_invoice_print_styles(self):
        self.assertIn('.top-user .avatar.small', self.css)
        self.assertIn('.image-upload-row img{width:124px;height:124px', self.css)
        self.assertIn('@media print', self.css)
        self.assertIn('borteh_fragrance_display.webp', self.css)



if __name__ == '__main__':
    unittest.main()
