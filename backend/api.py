from __future__ import annotations
from pathlib import Path
import base64, binascii, re, uuid
from .store import Store, ASSETS

class BortehAPI:
    def __init__(self):
        self.store=Store()
        self.user=None

    def _require(self, *roles):
        if not self.user: raise PermissionError('Please sign in to continue.')
        if roles and self.user['role'] not in roles: raise PermissionError('Your account does not have permission for this action.')

    def bootstrap(self):
        return {'has_users':self.store.has_users(),'user':self.user,'settings':self.store.settings(),'app_name':'Borteh_001','version':'4.3.0'}

    def setup_owner(self, payload):
        if self.store.has_users(): return {'ok':False,'message':'An Owner account has already been created. Please sign in.'}
        try:
            self.store.create_user(payload.get('username',''),payload.get('full_name',''),'Owner',payload.get('password',''))
            self.user=self.store.authenticate(payload.get('username',''),payload.get('password',''))
            return {'ok':True,'user':self.user,'message':'Owner account created successfully.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def login(self, payload):
        u=self.store.authenticate(payload.get('username',''),payload.get('password',''))
        if not u: return {'ok':False,'message':'The username or password is incorrect.'}
        self.user=u
        return {'ok':True,'user':u,'message':f"Welcome back, {u['full_name'].split()[0]}.", 'data':self.dashboard()}

    def logout(self):
        self.user=None
        return {'ok':True}

    def state(self):
        if not self.user: return {'ok':False,'message':'Not signed in.'}
        try: return {'ok':True,'user':self.user,'settings':self.store.settings(),'dashboard':self.store.dashboard()}
        except Exception as e: return {'ok':False,'message':str(e)}

    def dashboard(self): self._require('Owner','Manager','Sales Staff','Delivery Rider'); return self.store.dashboard()

    def products(self, payload=None):
        self._require('Owner','Manager','Sales Staff')
        payload=payload or {}
        return {'items':self.store.list_products(payload.get('search',''),payload.get('category','All'),bool(payload.get('low_only')))}

    def save_product(self, payload):
        self._require('Owner','Manager')
        try:
            pid=self.store.save_product(payload,self.user['id']); return {'ok':True,'id':pid,'message':'Product saved.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def adjust_stock(self,payload):
        self._require('Owner','Manager')
        try:
            bal=self.store.adjust_stock(payload.get('product_id'),payload.get('quantity',0),payload.get('movement_type','Adjustment'),payload.get('note',''),self.user['id'])
            return {'ok':True,'balance':bal,'message':'Stock updated.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def stock_history(self): self._require('Owner','Manager'); return self.store.stock_history()

    def set_stock_count(self,payload):
        self._require('Owner','Manager')
        try:
            result=self.store.set_stock_count(payload.get('product_id'),payload.get('quantity'),payload.get('note','Physical count'),self.user['id'])
            return {'ok':True,**result,'message':'Physical stock count saved.'}
        except Exception as e: return {'ok':False,'message':str(e)}


    def customers(self,payload=None):
        self._require('Owner','Manager','Sales Staff')
        return {'items':self.store.list_customers((payload or {}).get('search',''))}

    def save_customer(self,payload):
        self._require('Owner','Manager','Sales Staff')
        try: return {'ok':True,'id':self.store.save_customer(payload),'message':'Customer saved.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def create_sale(self,payload):
        self._require('Owner','Manager','Sales Staff')
        try: return {'ok':True,**self.store.create_sale(payload,self.user),'message':'Sale completed and stock updated.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def sales(self,payload=None):
        self._require('Owner','Manager','Sales Staff')
        return {'items':self.store.list_sales((payload or {}).get('search',''))}

    def collect_sale_payment(self,payload):
        self._require('Owner','Manager','Sales Staff')
        try: return {'ok':True,**self.store.collect_sale_payment(payload.get('sale_id'),payload.get('amount'),payload.get('method','Cash'),payload.get('note','Balance payment'),self.user),'message':'Payment recorded.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def orders(self,payload=None):
        self._require('Owner','Manager','Sales Staff','Delivery Rider')
        items=self.store.list_orders((payload or {}).get('search',''))
        if self.user['role']=='Delivery Rider': items=[x for x in items if x.get('rider_id')==self.user['id']]
        return {'items':items}

    def create_order(self,payload):
        self._require('Owner','Manager','Sales Staff')
        try: return {'ok':True,**self.store.create_order(payload,self.user),'message':'Customer order created.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def update_order(self,payload):
        self._require('Owner','Manager','Sales Staff','Delivery Rider')
        try:
            oid=payload.get('order_id'); values=payload.get('values') or {}
            if self.user['role']=='Delivery Rider':
                orders=self.store.list_orders(); o=next((x for x in orders if x['id']==oid and x.get('rider_id')==self.user['id']),None)
                if not o: raise PermissionError('This delivery is not assigned to your account.')
                status=values.get('status')
                if status not in ('Picked up','Delivered','Failed'): raise PermissionError('Riders can only update pickup and delivery status.')
            self.store.update_order(oid,values,self.user)
            return {'ok':True,'message':'Order updated.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def collect_order_payment(self,payload):
        self._require('Owner','Manager','Sales Staff')
        try: return {'ok':True,**self.store.collect_order_payment(payload.get('order_id'),payload.get('amount'),payload.get('method','Cash'),payload.get('note','Order balance payment'),self.user),'message':'Order payment recorded.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def export_sales(self):
        self._require('Owner','Manager')
        try: return {'ok':True,'path':self.store.export_sales(),'message':'Sales export created.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def riders(self): self._require('Owner','Manager','Sales Staff'); return {'items':self.store.list_riders()}

    def expenses(self,payload=None):
        self._require('Owner','Manager'); return {'items':self.store.list_expenses()}

    def save_expense(self,payload):
        self._require('Owner','Manager')
        try: self.store.save_expense(payload,self.user); return {'ok':True,'message':'Expense recorded.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def reports(self,payload=None):
        self._require('Owner','Manager'); return self.store.reports((payload or {}).get('period','month'))

    def users(self): self._require('Owner'); return {'items':self.store.list_users()}

    def create_user(self,payload):
        self._require('Owner')
        try:
            uid=self.store.create_user(payload.get('username',''),payload.get('full_name',''),payload.get('role','Sales Staff'),payload.get('password',''))
            return {'ok':True,'id':uid,'message':'User account created.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def update_user(self,payload):
        self._require('Owner')
        try: self.store.update_user(payload.get('id'),payload.get('values') or {}); return {'ok':True,'message':'User updated.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def reset_password(self,payload):
        self._require('Owner')
        try: self.store.reset_password(payload.get('id'),payload.get('password','')); return {'ok':True,'message':'Password reset.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def save_uploaded_image(self, payload):
        self._require('Owner','Manager','Sales Staff','Delivery Rider')
        kind=payload.get('kind','profile')
        if kind not in ('profile','product'): raise ValueError('Unsupported image type.')
        if kind=='product': self._require('Owner','Manager')
        data_url=payload.get('data_url','')
        match=re.fullmatch(r'data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)',data_url)
        if not match: raise ValueError('Choose a JPG, PNG or WEBP image.')
        mime,encoded=match.groups()
        try: raw=base64.b64decode(encoded,validate=True)
        except (binascii.Error,ValueError): raise ValueError('The selected image could not be read.')
        limit=3*1024*1024 if kind=='profile' else 5*1024*1024
        if not raw or len(raw)>limit: raise ValueError(f'Image must be smaller than {limit//(1024*1024)} MB.')
        # Basic file signature validation prevents renamed non-image content.
        signatures={'image/jpeg':raw.startswith(b'\xff\xd8\xff'),'image/png':raw.startswith(b'\x89PNG\r\n\x1a\n'),'image/webp':raw.startswith(b'RIFF') and raw[8:12]==b'WEBP'}
        if not signatures.get(mime): raise ValueError('The image file contents do not match its format.')
        ext={'image/jpeg':'jpg','image/png':'png','image/webp':'webp'}[mime]
        from .store import data_dir
        rel=f'uploads/{kind}/{uuid.uuid4().hex}.{ext}'
        target=data_dir()/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(raw)
        return {'ok':True,'path':rel,'message':'Image uploaded.'}

    def save_my_profile(self,payload):
        self._require('Owner','Manager','Sales Staff','Delivery Rider')
        try:
            values={'full_name':payload.get('full_name',''),'username':payload.get('username',''),'avatar':payload.get('avatar',self.user.get('avatar',''))}
            if payload.get('new_password'):
                values['new_password']=payload.get('new_password')
                values['current_password']=payload.get('current_password','')
            self.user=self.store.update_my_profile(self.user['id'],values)
            return {'ok':True,'user':self.user,'message':'Your profile was updated.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def set_theme(self,payload):
        self._require('Owner','Manager','Sales Staff','Delivery Rider')
        theme=payload.get('theme')
        if theme not in ('light','dark'): return {'ok':False,'message':'Choose light or dark theme.'}
        self.store.save_settings({'theme':theme})
        return {'ok':True,'theme':theme,'message':f'{theme.title()} theme enabled.'}

    def rider_locations(self):
        self._require('Owner','Manager')
        return {'items':self.store.list_rider_locations()}

    def save_rider_location(self,payload):
        self._require('Delivery Rider')
        try:
            data=self.store.update_rider_location(self.user['id'],payload.get('latitude'),payload.get('longitude'),payload.get('accuracy',0),payload.get('note',''))
            return {'ok':True,**data,'message':'Your latest location was shared.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def save_settings(self,payload):
        self._require('Owner','Manager')
        try: self.store.save_settings(payload); return {'ok':True,'settings':self.store.settings(),'message':'Settings saved.'}
        except Exception as e: return {'ok':False,'message':str(e)}


    def suppliers(self):
        self._require('Owner','Manager'); return {'items':self.store.list_suppliers()}

    def save_supplier(self,payload):
        self._require('Owner','Manager')
        try: return {'ok':True,'id':self.store.save_supplier(payload),'message':'Supplier saved.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def purchases(self):
        self._require('Owner','Manager'); return {'items':self.store.list_purchases()}

    def create_purchase(self,payload):
        self._require('Owner','Manager')
        try: return {'ok':True,**self.store.create_purchase(payload,self.user),'message':'Purchase order created.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def receive_purchase(self,payload):
        self._require('Owner','Manager')
        try: self.store.receive_purchase(payload.get('id'),self.user); return {'ok':True,'message':'Goods received. Inventory quantities have been updated.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def quotations(self, payload=None):
        self._require('Owner','Manager','Sales Staff')
        return {'items':self.store.list_quotations((payload or {}).get('search',''))}

    def create_quotation(self, payload):
        self._require('Owner','Manager','Sales Staff')
        try: return {'ok':True,**self.store.create_quotation(payload,self.user),'message':'Quotation created.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def update_quotation_status(self, payload):
        self._require('Owner','Manager','Sales Staff')
        try: self.store.update_quotation_status(payload.get('id'),payload.get('status')); return {'ok':True,'message':'Quotation status updated.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def convert_quotation(self, payload):
        self._require('Owner','Manager','Sales Staff')
        try: return {'ok':True,**self.store.convert_quotation(payload.get('id'),self.user),'message':'Quotation converted to sale and stock deducted.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def invoice_detail(self, payload):
        self._require('Owner','Manager','Sales Staff')
        try: return {'ok':True,'item':self.store.invoice_detail(payload.get('id'))}
        except Exception as e: return {'ok':False,'message':str(e)}

    def customer_balances(self):
        self._require('Owner','Manager','Sales Staff')
        return {'items':self.store.customer_balances()}

    def financial_summary(self, payload=None):
        self._require('Owner','Manager')
        return self.store.financial_summary((payload or {}).get('period','month'))

    def supplier_payments(self):
        self._require('Owner','Manager')
        return {'items':self.store.list_supplier_payments()}

    def collect_supplier_payment(self, payload):
        self._require('Owner','Manager')
        try: return {'ok':True,**self.store.collect_supplier_payment(payload.get('purchase_id'),payload.get('amount'),payload.get('method','Cash'),payload.get('note','Supplier balance payment'),self.user),'message':'Supplier payment recorded.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def sale_returns(self):
        self._require('Owner','Manager')
        return {'items':self.store.list_returns()}

    def create_sale_return(self, payload):
        self._require('Owner','Manager')
        try: return {'ok':True,**self.store.create_sale_return(payload,self.user),'message':'Sale return recorded.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def backup(self):
        self._require('Owner','Manager')
        try: return {'ok':True,'path':self.store.backup(),'message':'Backup created.'}
        except Exception as e: return {'ok':False,'message':str(e)}

    def export_products(self):
        self._require('Owner','Manager')
        try: return {'ok':True,'path':self.store.export_products(),'message':'Product export created.'}
        except Exception as e: return {'ok':False,'message':str(e)}
