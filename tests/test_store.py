import tempfile
import unittest
from pathlib import Path

from backend.store import Store


class BortehStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'test.sqlite3')
        self.uid = self.store.create_user('owner', 'Test Owner', 'Owner', 'SecurePass123!')
        self.user = self.store.authenticate('owner', 'SecurePass123!')
        self.products = self.store.list_products()

    def tearDown(self):
        self.tmp.cleanup()

    def test_catalogue_seeded_from_named_price_list(self):
        self.assertEqual(len(self.products), 107)
        self.assertTrue(all(p['category'] == 'Perfumes' for p in self.products))
        self.assertTrue(all(p['stock_qty'] == 0 for p in self.products))
        self.assertTrue(all(p['stock_counted'] == 0 for p in self.products))
        self.assertTrue(all(p['wholesale_price'] >= 0 for p in self.products))
        self.assertTrue(all(p['retail_price'] is None for p in self.products))


    def test_supplier_purchase_order_receipt_updates_stock_ledger(self):
        supplier_id=self.store.save_supplier({'name':'Test Fragrance Supplier','phone':'12345'})
        p=self.products[0]
        po=self.store.create_purchase({'supplier_id':supplier_id,'items':[{'product_id':p['id'],'quantity':7,'unit_cost':250}], 'amount_paid':500},self.user)
        self.assertEqual(self.store.product(p['id'])['stock_qty'],0)
        listed=self.store.list_purchases()
        self.assertEqual(listed[0]['reference'],po['reference'])
        self.store.receive_purchase(po['id'],self.user)
        self.assertEqual(self.store.product(p['id'])['stock_qty'],7)
        with self.assertRaises(ValueError): self.store.receive_purchase(po['id'],self.user)
        supplier=self.store.list_suppliers()[0]
        self.assertEqual(supplier['purchase_count'],1)
        self.assertEqual(supplier['balance'],1250)

    def test_password_hash_and_authentication(self):
        self.assertIsNotNone(self.user)
        self.assertIsNone(self.store.authenticate('owner', 'wrong-password'))
        self.assertNotIn('password_hash', self.user)

    def test_physical_stock_count_accepts_zero_and_clears_pending_state(self):
        p = self.products[0]
        before = self.store.dashboard()
        self.assertEqual(before['uncounted_stock'], 107)
        self.assertEqual(before['low_stock'], 0)
        result = self.store.set_stock_count(p['id'], 0, 'Counted on shelf', self.uid)
        self.assertEqual(result['balance'], 0)
        self.assertEqual(self.store.product(p['id'])['stock_counted'], 1)
        after = self.store.dashboard()
        self.assertEqual(after['uncounted_stock'], 106)
        self.assertEqual(after['low_stock'], 1)

    def test_stock_movement_rejects_negative_balance(self):
        p = self.products[0]
        self.store.adjust_stock(p['id'], 12, 'Stock received', 'test intake', self.uid)
        self.assertEqual(self.store.product(p['id'])['stock_qty'], 12)
        with self.assertRaises(ValueError):
            self.store.adjust_stock(p['id'], -13, 'Damage', 'too much', self.uid)
        self.assertEqual(self.store.product(p['id'])['stock_qty'], 12)

    def test_sale_deducts_stock_and_balance_payment_updates_ledger(self):
        p = self.products[0]
        self.store.adjust_stock(p['id'], 10, 'Stock received', 'test intake', self.uid)
        self.store.save_product({'id': p['id'], 'name': p['name'], 'category': p['category'],
                                 'wholesale_price': p['wholesale_price'], 'retail_price': 1500,
                                 'reorder_level': 3}, self.uid)
        result = self.store.create_sale({'items': [{'product_id': p['id'], 'quantity': 2}],
                                         'price_type': 'Retail', 'amount_paid': 1000,
                                         'payment_method': 'Cash'}, self.user)
        self.assertEqual(self.store.product(p['id'])['stock_qty'], 8)
        self.assertEqual(result['balance'], 2000)
        payment = self.store.collect_sale_payment(result['id'], 2000, 'Mobile Money', 'balance', self.user)
        self.assertEqual(payment['payment_status'], 'Paid')
        self.assertEqual(payment['balance'], 0)
        sale = self.store.list_sales()[0]
        self.assertEqual(len(sale['payments']), 2)

    def test_order_confirmation_deducts_and_cancellation_returns_stock(self):
        p = self.products[0]
        self.store.adjust_stock(p['id'], 8, 'Stock received', 'test intake', self.uid)
        order = self.store.create_order({'items': [{'product_id': p['id'], 'quantity': 3, 'unit_price': 1200}],
                                         'customer_name': 'Test Customer', 'amount_paid': 0}, self.user)
        self.assertEqual(self.store.product(p['id'])['stock_qty'], 8)
        self.store.update_order(order['id'], {'status': 'Confirmed'}, self.user)
        self.assertEqual(self.store.product(p['id'])['stock_qty'], 5)
        self.store.update_order(order['id'], {'status': 'Cancelled'}, self.user)
        self.assertEqual(self.store.product(p['id'])['stock_qty'], 8)

    def test_sale_with_duplicate_lines_cannot_oversell(self):
        p = self.products[0]
        self.store.adjust_stock(p['id'], 5, 'Stock received', 'test intake', self.uid)
        self.store.save_product({'id': p['id'], 'name': p['name'], 'category': p['category'],
                                 'wholesale_price': p['wholesale_price'], 'retail_price': 600,
                                 'reorder_level': 3}, self.uid)
        with self.assertRaises(ValueError):
            self.store.create_sale({'items': [
                {'product_id': p['id'], 'quantity': 3},
                {'product_id': p['id'], 'quantity': 3}
            ], 'price_type': 'Retail', 'amount_paid': 0}, self.user)
        self.assertEqual(self.store.product(p['id'])['stock_qty'], 5)

    def test_order_with_duplicate_lines_cannot_oversell(self):
        p = self.products[0]
        self.store.adjust_stock(p['id'], 5, 'Stock received', 'test intake', self.uid)
        with self.assertRaises(ValueError):
            self.store.create_order({'items': [
                {'product_id': p['id'], 'quantity': 3, 'unit_price': 500},
                {'product_id': p['id'], 'quantity': 3, 'unit_price': 500}
            ], 'customer_name': 'Test Customer'}, self.user)
        self.assertEqual(self.store.product(p['id'])['stock_qty'], 5)

    def test_order_balance_payment_is_recorded(self):
        p = self.products[0]
        self.store.adjust_stock(p['id'], 5, 'Stock received', 'test intake', self.uid)
        order = self.store.create_order({'items': [{'product_id': p['id'], 'quantity': 1, 'unit_price': 1000}],
                                         'customer_name': 'Test Customer', 'amount_paid': 200}, self.user)
        paid = self.store.collect_order_payment(order['id'], 800, 'Bank Transfer', 'settlement', self.user)
        self.assertEqual(paid['payment_status'], 'Paid')
        self.assertEqual(paid['balance'], 0)

    def test_expenses_and_reports(self):
        self.store.save_expense({'title': 'Packaging', 'category': 'Supplies', 'amount': 350,
                                 'payment_method': 'Cash'}, self.user)
        report = self.store.reports('all')
        self.assertEqual(report['expenses'], 350)
        self.assertEqual(report['net_cash'], -350)


    def test_sale_return_restock_reverses_cogs_and_refund_is_cash_outflow(self):
        p = self.products[0]
        self.store.adjust_stock(p['id'], 5, 'Stock received', 'initial', self.uid)
        self.store.save_product({'id': p['id'], 'name': p['name'], 'category': p['category'],
                                 'wholesale_price': p['wholesale_price'], 'retail_price': 500,
                                 'cost_price': 100, 'reorder_level': 2}, self.uid)
        sale = self.store.create_sale({'items': [{'product_id': p['id'], 'quantity': 2, 'unit_price': 500}],
                                       'price_type': 'Retail', 'amount_paid': 1000,
                                       'payment_method': 'Cash'}, self.user)
        self.assertEqual(self.store.product(p['id'])['stock_qty'], 3)
        item = self.store.list_sales()[0]['items'][0]
        returned = self.store.create_sale_return({'sale_id': sale['id'],
            'items': [{'sale_item_id': item['id'], 'quantity': 1}], 'restock': True,
            'note': 'Customer exchange'}, self.user)
        self.assertEqual(returned['amount'], 500)
        self.assertEqual(self.store.product(p['id'])['stock_qty'], 4)
        self.store.save_expense({'title': 'Packaging', 'category': 'Supplies', 'amount': 100,
                                 'payment_method': 'Cash'}, self.user)
        summary = self.store.financial_summary('all')
        self.assertEqual(summary['sales'], 1000)
        self.assertEqual(summary['refunds'], 500)
        self.assertEqual(summary['net_revenue'], 500)
        self.assertEqual(summary['cost_of_goods_sold'], 100)
        self.assertEqual(summary['gross_profit'], 400)
        self.assertEqual(summary['net_profit'], 300)
        self.assertEqual(summary['cash_in'], 1000)
        self.assertEqual(summary['cash_refunds'], 500)
        self.assertEqual(summary['cash_out'], 600)
        self.assertEqual(summary['net_cash_flow'], 400)

    def test_quotation_conversion_creates_sale_and_deducts_stock(self):
        p = self.products[0]
        self.store.adjust_stock(p['id'], 5, 'Stock received', 'initial', self.uid)
        self.store.save_product({'id': p['id'], 'name': p['name'], 'category': p['category'],
                                 'wholesale_price': p['wholesale_price'], 'retail_price': 700,
                                 'reorder_level': 2}, self.uid)
        q = self.store.create_quotation({'customer_name': 'Quotation Customer', 'segment': 'Retail',
            'items': [{'product_id': p['id'], 'quantity': 2, 'unit_price': 700}], 'discount': 100}, self.user)
        result = self.store.convert_quotation(q['id'], self.user)
        self.assertTrue(result['reference'].startswith('SAL-'))
        self.assertEqual(self.store.product(p['id'])['stock_qty'], 3)
        self.assertEqual(self.store.list_quotations()[0]['status'], 'Converted')

    def test_supplier_payment_ledger_reduces_purchase_balance(self):
        supplier_id = self.store.save_supplier({'name': 'Supplier Ledger Test', 'phone': '555'})
        p = self.products[0]
        po = self.store.create_purchase({'supplier_id': supplier_id,
            'items': [{'product_id': p['id'], 'quantity': 2, 'unit_cost': 300}],
            'amount_paid': 200}, self.user)
        self.store.receive_purchase(po['id'], self.user)
        paid = self.store.collect_supplier_payment(po['id'], 400, 'Bank Transfer', 'Settlement', self.user)
        self.assertEqual(paid['balance'], 0)
        ledger = self.store.list_supplier_payments()
        self.assertEqual(sum(x['amount'] for x in ledger), 600)

    def test_exports_create_csv_files(self):
        sales_path = Path(self.store.export_sales())
        products_path = Path(self.store.export_products())
        self.assertTrue(sales_path.is_file())
        self.assertTrue(products_path.is_file())
        self.assertIn('reference', sales_path.read_text(encoding='utf-8-sig'))
        self.assertIn('sku', products_path.read_text(encoding='utf-8-sig'))

    def test_profile_update_keeps_role_and_changes_avatar(self):
        updated = self.store.update_my_profile(self.uid, {
            'full_name':'Updated Owner','username':'owner_new','avatar':'uploads/profile/a.png'
        })
        self.assertEqual(updated['full_name'],'Updated Owner')
        self.assertEqual(updated['username'],'owner_new')
        self.assertEqual(updated['role'],'Owner')
        self.assertEqual(updated['avatar'],'uploads/profile/a.png')

    def test_rider_location_is_saved_and_listed_for_owner(self):
        rider_id=self.store.create_user('riderone','Rider One','Delivery Rider','SecurePass123!')
        result=self.store.update_rider_location(rider_id,8.4840,-13.2299,12,'Near Jui junction')
        self.assertAlmostEqual(result['latitude'],8.4840)
        rows=self.store.list_rider_locations()
        row=next(x for x in rows if x['user_id']==rider_id)
        self.assertEqual(row['note'],'Near Jui junction')
        self.assertAlmostEqual(row['longitude'],-13.2299)

    def test_rider_location_rejects_invalid_coordinates(self):
        rider_id=self.store.create_user('riderbad','Rider Bad','Delivery Rider','SecurePass123!')
        with self.assertRaises(ValueError):
            self.store.update_rider_location(rider_id,120,0)

    def test_product_photo_can_be_updated_without_changing_stock(self):
        product=self.products[0]
        self.store.adjust_stock(product['id'],7,'Stock received','initial',self.uid)
        self.store.save_product({'id':product['id'],'name':product['name'],'category':product['category'],
          'wholesale_price':product['wholesale_price'],'retail_price':1000,'reorder_level':3,'image':'uploads/products/photo.png'},self.uid)
        updated=self.store.product(product['id'])
        self.assertEqual(updated['image'],'uploads/products/photo.png')
        self.assertEqual(updated['stock_qty'],7)


if __name__ == '__main__':
    unittest.main()
