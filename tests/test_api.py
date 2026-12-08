import tempfile
import unittest
from pathlib import Path

from backend.api import BortehAPI
from backend.store import Store


class BortehAPITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.api = object.__new__(BortehAPI)
        self.api.store = Store(Path(self.tmp.name) / 'api.sqlite3')
        self.api.user = None

    def tearDown(self):
        self.tmp.cleanup()

    def test_first_owner_setup_and_login(self):
        result = self.api.setup_owner({'username': 'owner', 'full_name': 'Test Owner', 'password': 'SecurePass123!'})
        self.assertTrue(result['ok'])
        self.assertEqual(result['user']['role'], 'Owner')
        self.api.logout()
        login = self.api.login({'username': 'owner', 'password': 'SecurePass123!'})
        self.assertTrue(login['ok'])

    def test_unauthenticated_user_cannot_read_inventory(self):
        with self.assertRaises(PermissionError):
            self.api.products()

    def test_sales_staff_cannot_access_user_admin(self):
        uid = self.api.store.create_user('seller', 'Sales User', 'Sales Staff', 'SecurePass123!')
        self.api.user = self.api.store.authenticate('seller', 'SecurePass123!')
        with self.assertRaises(PermissionError):
            self.api.users()
        self.assertTrue(uid)

    def test_rider_cannot_access_business_reports(self):
        self.api.store.create_user('rider', 'Delivery User', 'Delivery Rider', 'SecurePass123!')
        self.api.user = self.api.store.authenticate('rider', 'SecurePass123!')
        with self.assertRaises(PermissionError):
            self.api.reports({'period': 'month'})

    def test_owner_can_update_profile_but_role_is_preserved(self):
        self.api.setup_owner({'username':'owner','full_name':'Test Owner','password':'SecurePass123!'})
        result=self.api.save_my_profile({'full_name':'New Owner','username':'newowner','avatar':''})
        self.assertTrue(result['ok'])
        self.assertEqual(result['user']['role'],'Owner')
        self.assertEqual(result['user']['username'],'newowner')

    def test_only_owner_can_create_staff_accounts(self):
        self.api.setup_owner({'username':'owner','full_name':'Test Owner','password':'SecurePass123!'})
        created=self.api.create_user({'username':'dispatch1','full_name':'Dispatch One','role':'Delivery Rider','password':'TempPassword123!'})
        self.assertTrue(created['ok'])
        self.api.user=self.api.store.authenticate('dispatch1','TempPassword123!')
        with self.assertRaises(PermissionError):
            self.api.create_user({'username':'dispatch2','full_name':'Dispatch Two','role':'Delivery Rider','password':'TempPassword123!'})

    def test_rider_can_share_location_owner_can_view(self):
        rider_id=self.api.store.create_user('rider','Rider Person','Delivery Rider','SecurePass123!')
        self.api.user=self.api.store.authenticate('rider','SecurePass123!')
        shared=self.api.save_rider_location({'latitude':8.48,'longitude':-13.23,'accuracy':9,'note':'Test point'})
        self.assertTrue(shared['ok'])
        self.api.user=self.api.store.authenticate('rider','SecurePass123!')
        with self.assertRaises(PermissionError):
            self.api.rider_locations()
        self.api.user=self.api.store.authenticate('owner','SecurePass123!') if self.api.store.authenticate('owner','SecurePass123!') else None
        if not self.api.user:
            self.api.store.create_user('owner','Owner Person','Owner','SecurePass123!')
            self.api.user=self.api.store.authenticate('owner','SecurePass123!')
        self.assertEqual(len(self.api.rider_locations()['items']),1)


    def test_owner_can_save_google_maps_key_in_settings(self):
        self.api.setup_owner({'username':'owner','full_name':'Test Owner','password':'SecurePass123!'})
        result=self.api.save_settings({'maps_api_key':'test-maps-key'})
        self.assertTrue(result['ok'])
        self.assertEqual(result['settings']['maps_api_key'],'test-maps-key')

    def test_theme_change_is_limited_to_supported_values(self):
        self.api.setup_owner({'username':'owner','full_name':'Test Owner','password':'SecurePass123!'})
        result=self.api.set_theme({'theme':'light'})
        self.assertTrue(result['ok'])
        invalid=self.api.set_theme({'theme':'sepia'})
        self.assertFalse(invalid['ok'])

    def test_uploaded_profile_image_is_validated_and_saved(self):
        import base64
        import os
        import tempfile
        from unittest.mock import patch
        self.api.setup_owner({'username':'owner','full_name':'Test Owner','password':'SecurePass123!'})
        # Valid 1x1 transparent PNG signature and payload.
        png=base64.b64encode(bytes.fromhex('89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000b49444154789c636000020000050001a5f645400000000049454e44ae426082')).decode()
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'XDG_DATA_HOME':tmp}):
            result=self.api.save_uploaded_image({'kind':'profile','data_url':'data:image/png;base64,'+png})
            self.assertTrue(result['ok'])
            self.assertTrue((Path(tmp)/'Borteh_001_Desktop_2'/result['path']).is_file())
            with self.assertRaises(ValueError):
                self.api.save_uploaded_image({'kind':'profile','data_url':'data:image/png;base64,SGVsbG8='})


if __name__ == '__main__':
    unittest.main()
