from __future__ import annotations
import csv, hashlib, hmac, json, os, secrets, shutil, sqlite3, uuid
from contextlib import contextmanager
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Any

APP_NAME = 'Borteh_001_Desktop_2'
ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'
SEED = ROOT / 'imports' / 'products_seed.json'


def data_dir() -> Path:
    if os.name == 'nt':
        base = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local'))
        p = base / APP_NAME
    else:
        p = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local' / 'share')) / APP_NAME
    p.mkdir(parents=True, exist_ok=True)
    (p / 'backups').mkdir(exist_ok=True)
    return p


def now() -> str:
    return datetime.now().isoformat(timespec='seconds')


def new_id(prefix: str) -> str:
    return f'{prefix}-{uuid.uuid4().hex[:10].upper()}'


def hash_password(password: str, salt: bytes | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 240_000)
    return salt.hex(), dk.hex()


class Store:
    def __init__(self, path: Path | None = None):
        self.path = path or (data_dir() / 'borteh001.sqlite3')
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def connect(self):
        """Yield a configured SQLite connection and always close it."""
        con = sqlite3.connect(self.path, timeout=20)
        con.row_factory = sqlite3.Row
        try:
            con.execute('PRAGMA foreign_keys=ON')
            con.execute('PRAGMA journal_mode=WAL')
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def init_db(self):
        with self.connect() as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS users(
              id TEXT PRIMARY KEY, username TEXT NOT NULL UNIQUE, full_name TEXT NOT NULL,
              role TEXT NOT NULL CHECK(role IN ('Owner','Manager','Sales Staff','Delivery Rider')),
              salt TEXT NOT NULL, password_hash TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
              created_at TEXT NOT NULL, avatar TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS products(
              id TEXT PRIMARY KEY, sku TEXT NOT NULL UNIQUE, barcode TEXT UNIQUE,
              name TEXT NOT NULL, category TEXT NOT NULL, brand TEXT DEFAULT '', variant TEXT DEFAULT '',
              size TEXT DEFAULT '', unit TEXT DEFAULT 'piece', storage_location TEXT DEFAULT '',
              cost_price REAL DEFAULT 0, retail_price REAL, wholesale_price REAL DEFAULT 0,
              stock_qty INTEGER NOT NULL DEFAULT 0, reorder_level INTEGER NOT NULL DEFAULT 3,
              image TEXT DEFAULT '', active INTEGER NOT NULL DEFAULT 1,
              created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS customers(
              id TEXT PRIMARY KEY, name TEXT NOT NULL, phone TEXT DEFAULT '', address TEXT DEFAULT '',
              segment TEXT DEFAULT 'Retail', notes TEXT DEFAULT '', created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sales(
              id TEXT PRIMARY KEY, reference TEXT NOT NULL UNIQUE, customer_id TEXT,
              customer_name TEXT DEFAULT 'Walk-in customer', customer_segment TEXT DEFAULT 'Retail',
              subtotal REAL NOT NULL, discount REAL DEFAULT 0, total REAL NOT NULL,
              payment_method TEXT NOT NULL, amount_paid REAL NOT NULL DEFAULT 0,
              payment_status TEXT NOT NULL, created_by TEXT, created_at TEXT NOT NULL,
              FOREIGN KEY(customer_id) REFERENCES customers(id) ON DELETE SET NULL
            );
            CREATE TABLE IF NOT EXISTS sale_items(
              id TEXT PRIMARY KEY, sale_id TEXT NOT NULL, product_id TEXT NOT NULL,
              product_name TEXT NOT NULL, sku TEXT NOT NULL, quantity INTEGER NOT NULL,
              unit_price REAL NOT NULL, price_type TEXT NOT NULL, line_total REAL NOT NULL, unit_cost REAL NOT NULL DEFAULT 0,
              FOREIGN KEY(sale_id) REFERENCES sales(id) ON DELETE CASCADE,
              FOREIGN KEY(product_id) REFERENCES products(id)
            );
            CREATE TABLE IF NOT EXISTS sale_payments(
              id TEXT PRIMARY KEY, sale_id TEXT NOT NULL, amount REAL NOT NULL,
              method TEXT NOT NULL, note TEXT DEFAULT '', created_by TEXT, created_at TEXT NOT NULL,
              FOREIGN KEY(sale_id) REFERENCES sales(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS orders(
              id TEXT PRIMARY KEY, reference TEXT NOT NULL UNIQUE, customer_id TEXT,
              customer_name TEXT NOT NULL, customer_phone TEXT DEFAULT '', channel TEXT DEFAULT 'WhatsApp',
              fulfilment TEXT DEFAULT 'Delivery', delivery_address TEXT DEFAULT '',
              delivery_fee REAL DEFAULT 0, delivery_cost REAL DEFAULT 0, subtotal REAL NOT NULL,
              discount REAL DEFAULT 0, total REAL NOT NULL, amount_paid REAL DEFAULT 0,
              payment_method TEXT DEFAULT 'Cash', payment_status TEXT DEFAULT 'Unpaid',
              status TEXT DEFAULT 'Pending', rider_id TEXT, notes TEXT DEFAULT '',
              created_by TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, stock_deducted INTEGER NOT NULL DEFAULT 0,
              FOREIGN KEY(customer_id) REFERENCES customers(id) ON DELETE SET NULL,
              FOREIGN KEY(rider_id) REFERENCES users(id) ON DELETE SET NULL
            );
            CREATE TABLE IF NOT EXISTS order_items(
              id TEXT PRIMARY KEY, order_id TEXT NOT NULL, product_id TEXT NOT NULL,
              product_name TEXT NOT NULL, sku TEXT NOT NULL, quantity INTEGER NOT NULL,
              unit_price REAL NOT NULL, line_total REAL NOT NULL,
              FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE,
              FOREIGN KEY(product_id) REFERENCES products(id)
            );
            CREATE TABLE IF NOT EXISTS order_payments(
              id TEXT PRIMARY KEY, order_id TEXT NOT NULL, amount REAL NOT NULL, method TEXT NOT NULL,
              note TEXT DEFAULT '', created_by TEXT, created_at TEXT NOT NULL,
              FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS expenses(
              id TEXT PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL,
              amount REAL NOT NULL, payment_method TEXT DEFAULT 'Cash', note TEXT DEFAULT '',
              created_by TEXT, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS stock_movements(
              id TEXT PRIMARY KEY, product_id TEXT NOT NULL, movement_type TEXT NOT NULL,
              quantity INTEGER NOT NULL, balance_after INTEGER NOT NULL, reference TEXT DEFAULT '',
              note TEXT DEFAULT '', created_by TEXT, created_at TEXT NOT NULL,
              FOREIGN KEY(product_id) REFERENCES products(id)
            );
            CREATE TABLE IF NOT EXISTS suppliers(
              id TEXT PRIMARY KEY, name TEXT NOT NULL, contact_person TEXT DEFAULT '', phone TEXT DEFAULT '',
              email TEXT DEFAULT '', address TEXT DEFAULT '', notes TEXT DEFAULT '', created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS purchase_orders(
              id TEXT PRIMARY KEY, reference TEXT NOT NULL UNIQUE, supplier_id TEXT NOT NULL,
              status TEXT NOT NULL DEFAULT 'Draft', subtotal REAL NOT NULL DEFAULT 0,
              amount_paid REAL NOT NULL DEFAULT 0, notes TEXT DEFAULT '', created_by TEXT, created_at TEXT NOT NULL,
              received_at TEXT DEFAULT '', FOREIGN KEY(supplier_id) REFERENCES suppliers(id)
            );
            CREATE TABLE IF NOT EXISTS purchase_items(
              id TEXT PRIMARY KEY, purchase_id TEXT NOT NULL, product_id TEXT NOT NULL,
              product_name TEXT NOT NULL, quantity INTEGER NOT NULL, unit_cost REAL NOT NULL,
              line_total REAL NOT NULL, FOREIGN KEY(purchase_id) REFERENCES purchase_orders(id) ON DELETE CASCADE,
              FOREIGN KEY(product_id) REFERENCES products(id)
            );
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS rider_locations(
              id TEXT PRIMARY KEY, user_id TEXT NOT NULL UNIQUE, latitude REAL NOT NULL, longitude REAL NOT NULL,
              accuracy REAL DEFAULT 0, note TEXT DEFAULT '', updated_at TEXT NOT NULL,
              FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_rider_locations_updated ON rider_locations(updated_at);
            CREATE TABLE IF NOT EXISTS audit_log(
              id TEXT PRIMARY KEY, user_id TEXT, action TEXT NOT NULL, detail TEXT DEFAULT '', created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);
            CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(created_at);
            CREATE INDEX IF NOT EXISTS idx_orders_date ON orders(created_at);
            CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
            CREATE INDEX IF NOT EXISTS idx_stock_product ON stock_movements(product_id, created_at);
            CREATE TABLE IF NOT EXISTS quotations(
              id TEXT PRIMARY KEY, reference TEXT NOT NULL UNIQUE, customer_id TEXT,
              customer_name TEXT NOT NULL, customer_phone TEXT DEFAULT '', segment TEXT DEFAULT 'Retail',
              subtotal REAL NOT NULL, discount REAL DEFAULT 0, total REAL NOT NULL,
              status TEXT NOT NULL DEFAULT 'Draft', valid_until TEXT DEFAULT '', notes TEXT DEFAULT '',
              converted_sale_id TEXT DEFAULT '', created_by TEXT, created_at TEXT NOT NULL,
              FOREIGN KEY(customer_id) REFERENCES customers(id) ON DELETE SET NULL
            );
            CREATE TABLE IF NOT EXISTS quotation_items(
              id TEXT PRIMARY KEY, quotation_id TEXT NOT NULL, product_id TEXT NOT NULL,
              product_name TEXT NOT NULL, sku TEXT NOT NULL, quantity INTEGER NOT NULL,
              unit_price REAL NOT NULL, line_total REAL NOT NULL,
              FOREIGN KEY(quotation_id) REFERENCES quotations(id) ON DELETE CASCADE,
              FOREIGN KEY(product_id) REFERENCES products(id)
            );
            CREATE TABLE IF NOT EXISTS supplier_payments(
              id TEXT PRIMARY KEY, purchase_id TEXT NOT NULL, supplier_id TEXT NOT NULL,
              amount REAL NOT NULL, method TEXT NOT NULL, note TEXT DEFAULT '',
              created_by TEXT, created_at TEXT NOT NULL,
              FOREIGN KEY(purchase_id) REFERENCES purchase_orders(id) ON DELETE CASCADE,
              FOREIGN KEY(supplier_id) REFERENCES suppliers(id)
            );
            CREATE TABLE IF NOT EXISTS sale_returns(
              id TEXT PRIMARY KEY, reference TEXT NOT NULL UNIQUE, sale_id TEXT NOT NULL,
              amount REAL NOT NULL, restocked INTEGER NOT NULL DEFAULT 0, note TEXT DEFAULT '',
              created_by TEXT, created_at TEXT NOT NULL,
              FOREIGN KEY(sale_id) REFERENCES sales(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS sale_return_items(
              id TEXT PRIMARY KEY, return_id TEXT NOT NULL, sale_item_id TEXT NOT NULL,
              product_id TEXT NOT NULL, product_name TEXT NOT NULL, quantity INTEGER NOT NULL,
              unit_price REAL NOT NULL, line_total REAL NOT NULL,
              FOREIGN KEY(return_id) REFERENCES sale_returns(id) ON DELETE CASCADE,
              FOREIGN KEY(sale_item_id) REFERENCES sale_items(id),
              FOREIGN KEY(product_id) REFERENCES products(id)
            );
            CREATE INDEX IF NOT EXISTS idx_quotations_date ON quotations(created_at);
            CREATE INDEX IF NOT EXISTS idx_supplier_payments_date ON supplier_payments(created_at);
            CREATE INDEX IF NOT EXISTS idx_sale_returns_date ON sale_returns(created_at);
            ''')
            user_columns={r['name'] for r in c.execute('PRAGMA table_info(users)')}
            if 'avatar' not in user_columns:
                c.execute("ALTER TABLE users ADD COLUMN avatar TEXT DEFAULT ''")
            sale_item_columns={r['name'] for r in c.execute('PRAGMA table_info(sale_items)')}
            if 'unit_cost' not in sale_item_columns:
                c.execute('ALTER TABLE sale_items ADD COLUMN unit_cost REAL NOT NULL DEFAULT 0')
            product_columns={r['name'] for r in c.execute('PRAGMA table_info(products)')}
            if 'stock_counted' not in product_columns:
                c.execute('ALTER TABLE products ADD COLUMN stock_counted INTEGER NOT NULL DEFAULT 0')
            defaults = {
              'business_name':'Borteh_001', 'business_address':'Jui, FTC Field, Freetown, Sierra Leone',
              'business_phone':'079701193', 'currency_code':'', 'currency_label':'Not configured',
              'reorder_default':'3', 'tax_enabled':'0', 'receipt_footer':'Thank you for shopping with Borteh_001.',
              'theme':'dark', 'maps_api_key':'', 'catalogue_seeded':'0'
            }
            for k,v in defaults.items(): c.execute('INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)',(k,v))
            count = c.execute('SELECT COUNT(*) n FROM products').fetchone()['n']
            seeded = c.execute("SELECT value FROM settings WHERE key='catalogue_seeded'").fetchone()['value']
            if count == 0 and seeded != '1':
                self.seed_catalogue(c)
                c.execute("UPDATE settings SET value='1' WHERE key='catalogue_seeded'")

    def seed_catalogue(self, c):
        if not SEED.exists(): return
        items = json.loads(SEED.read_text(encoding='utf-8'))
        for p in items:
            img = p.get('image','')
            c.execute('''INSERT OR IGNORE INTO products(id,sku,name,category,brand,variant,wholesale_price,retail_price,stock_qty,reorder_level,image,active,created_at,updated_at)
              VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
              (new_id('PRD'),p['sku'],p['name'],'Perfumes',p.get('brand',''),p.get('variant',''),float(p.get('wholesale_price') or 0),None,0,int(p.get('reorder_level') or 3),img,1,now(),now()))

    def scalar(self, sql, args=()):
        with self.connect() as c: return c.execute(sql,args).fetchone()[0]

    def settings(self):
        with self.connect() as c: return {r['key']:r['value'] for r in c.execute('SELECT key,value FROM settings')}

    def save_settings(self, values):
        allow={'business_name','business_address','business_phone','currency_code','currency_label','reorder_default','receipt_footer','theme','maps_api_key'}
        with self.connect() as c:
            for k,v in values.items():
                if k in allow: c.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(k,str(v)))

    def has_users(self): return self.scalar('SELECT COUNT(*) FROM users') > 0

    def create_user(self, username, full_name, role, password):
        if len(username.strip()) < 3 or len(password) < 10 or not full_name.strip(): raise ValueError('Enter a full name, username (at least 3 characters) and password (at least 10 characters).')
        if role not in ('Owner','Manager','Sales Staff','Delivery Rider'): raise ValueError('Invalid user role.')
        salt, ph = hash_password(password)
        with self.connect() as c:
            uid=new_id('USR')
            c.execute('INSERT INTO users(id,username,full_name,role,salt,password_hash,active,created_at) VALUES(?,?,?,?,?,?,1,?)',(uid,username.strip().lower(),full_name.strip(),role,salt,ph,now()))
        return uid

    def authenticate(self, username, password):
        with self.connect() as c: u=c.execute('SELECT * FROM users WHERE username=? AND active=1',(username.strip().lower(),)).fetchone()
        if not u: return None
        _, ph=hash_password(password,bytes.fromhex(u['salt']))
        if not hmac.compare_digest(ph,u['password_hash']): return None
        return dict(id=u['id'],username=u['username'],full_name=u['full_name'],role=u['role'],avatar=u['avatar'] or '')

    def list_users(self):
        with self.connect() as c: return [dict(r) for r in c.execute('SELECT id,username,full_name,role,active,created_at,avatar FROM users ORDER BY created_at')]

    def update_user(self, uid, values):
        allowed={'full_name','role','active'}
        sets=[]; args=[]
        for k,v in values.items():
            if k in allowed:
                sets.append(f'{k}=?'); args.append(int(v) if k=='active' else v)
        if sets:
            args.append(uid)
            with self.connect() as c: c.execute(f"UPDATE users SET {','.join(sets)} WHERE id=?",args)

    def reset_password(self, uid, password):
        if len(password)<10: raise ValueError('Password must contain at least 10 characters.')
        salt,ph=hash_password(password)
        with self.connect() as c: c.execute('UPDATE users SET salt=?,password_hash=? WHERE id=?',(salt,ph,uid))

    def update_my_profile(self, uid, values):
        full_name=(values.get('full_name') or '').strip()
        username=(values.get('username') or '').strip().lower()
        if not full_name or len(username)<3: raise ValueError('Enter your full name and a username of at least 3 characters.')
        with self.connect() as c:
            c.execute('UPDATE users SET full_name=?,username=?,avatar=? WHERE id=?',(full_name,username,values.get('avatar',''),uid))
            if values.get('new_password'):
                if len(values['new_password'])<10: raise ValueError('New password must contain at least 10 characters.')
                current=c.execute('SELECT salt,password_hash FROM users WHERE id=?',(uid,)).fetchone()
                _, check=hash_password(values.get('current_password',''),bytes.fromhex(current['salt']))
                if not hmac.compare_digest(check,current['password_hash']): raise ValueError('Current password is incorrect.')
                salt,ph=hash_password(values['new_password'])
                c.execute('UPDATE users SET salt=?,password_hash=? WHERE id=?',(salt,ph,uid))
        with self.connect() as c:
            r=c.execute('SELECT id,username,full_name,role,avatar FROM users WHERE id=?',(uid,)).fetchone()
            return dict(r)

    def update_rider_location(self, user_id, latitude, longitude, accuracy=0, note=''):
        lat=float(latitude); lng=float(longitude); acc=max(0,float(accuracy or 0))
        if not (-90 <= lat <= 90 and -180 <= lng <= 180): raise ValueError('Enter valid latitude and longitude coordinates.')
        with self.connect() as c:
            c.execute('''INSERT INTO rider_locations(id,user_id,latitude,longitude,accuracy,note,updated_at)
              VALUES(?,?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET latitude=excluded.latitude,
              longitude=excluded.longitude,accuracy=excluded.accuracy,note=excluded.note,updated_at=excluded.updated_at''',
              (new_id('LOC'),user_id,lat,lng,acc,note,now()))
        return {'latitude':lat,'longitude':lng,'accuracy':acc,'updated_at':now()}

    def list_rider_locations(self):
        with self.connect() as c:
            rows=c.execute('''SELECT u.id user_id,u.full_name,u.username,u.active,l.latitude,l.longitude,l.accuracy,l.note,l.updated_at
              FROM users u LEFT JOIN rider_locations l ON l.user_id=u.id
              WHERE u.role='Delivery Rider' ORDER BY u.full_name COLLATE NOCASE''').fetchall()
            return [dict(r) for r in rows]

    def list_products(self, search='', category='All', low_only=False):
        sql='SELECT * FROM products WHERE active=1'; args=[]
        if search:
            sql+=' AND (name LIKE ? OR sku LIKE ? OR brand LIKE ? OR barcode LIKE ?)'; q=f'%{search}%'; args += [q,q,q,q]
        if category and category!='All': sql+=' AND category=?'; args.append(category)
        if low_only: sql+=' AND stock_qty<=reorder_level'
        sql+=' ORDER BY name COLLATE NOCASE'
        with self.connect() as c: return [dict(r) for r in c.execute(sql,args)]

    def product(self, pid):
        with self.connect() as c:
            r=c.execute('SELECT * FROM products WHERE id=?',(pid,)).fetchone(); return dict(r) if r else None

    def save_product(self, values, uid):
        name=(values.get('name') or '').strip(); category=(values.get('category') or '').strip()
        if not name or not category: raise ValueError('Product name and category are required.')
        def num(k, default=0):
            v=values.get(k,default)
            if v in (None,''): return None if k=='retail_price' else default
            return float(v)
        stock=int(num('stock_qty',0)); reorder=int(num('reorder_level',3))
        stock_counted = 1 if values.get('stock_qty') not in (None, '') else 0
        with self.connect() as c:
            pid=values.get('id')
            if pid:
                existing = c.execute('SELECT image FROM products WHERE id=?',(pid,)).fetchone()
                image_value = values.get('image') or (existing['image'] if existing else '')
                c.execute('''UPDATE products SET barcode=?,name=?,category=?,brand=?,variant=?,size=?,unit=?,storage_location=?,cost_price=?,retail_price=?,wholesale_price=?,reorder_level=?,image=?,updated_at=? WHERE id=?''',
                  (values.get('barcode') or None,name,category,values.get('brand',''),values.get('variant',''),values.get('size',''),values.get('unit','piece'),values.get('storage_location',''),num('cost_price'),num('retail_price'),num('wholesale_price'),reorder,image_value,now(),pid))
                return pid
            sku=(values.get('sku') or '').strip() or new_id('SKU')
            pid=new_id('PRD')
            c.execute('''INSERT INTO products(id,sku,barcode,name,category,brand,variant,size,unit,storage_location,cost_price,retail_price,wholesale_price,stock_qty,reorder_level,image,active,stock_counted,created_at,updated_at)
              VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,?,?,?)''',
              (pid,sku,values.get('barcode') or None,name,category,values.get('brand',''),values.get('variant',''),values.get('size',''),values.get('unit','piece'),values.get('storage_location',''),num('cost_price'),num('retail_price'),num('wholesale_price'),stock,reorder,values.get('image',''),stock_counted,now(),now()))
            if stock_counted:
                c.execute('INSERT INTO stock_movements VALUES(?,?,?,?,?,?,?,?,?)',(new_id('MOV'),pid,'Opening stock count',stock,stock,'Opening','Opening physical stock count',uid,now()))
            return pid

    def adjust_stock(self, pid, quantity, movement_type, note, uid):
        q=int(quantity)
        if q==0: raise ValueError('Quantity cannot be zero.')
        with self.connect() as c:
            p=c.execute('SELECT * FROM products WHERE id=? AND active=1',(pid,)).fetchone()
            if not p: raise ValueError('Product not found.')
            bal=int(p['stock_qty'])+q
            if bal<0: raise ValueError('Stock adjustment would make stock negative.')
            c.execute('UPDATE products SET stock_qty=?,stock_counted=1,updated_at=? WHERE id=?',(bal,now(),pid))
            c.execute('INSERT INTO stock_movements VALUES(?,?,?,?,?,?,?,?,?)',(new_id('MOV'),pid,movement_type,q,bal,'',note,uid,now()))
            return bal

    def set_stock_count(self, pid, quantity, note, uid):
        q=int(quantity)
        if q<0: raise ValueError('Physical stock count cannot be negative.')
        with self.connect() as c:
            p=c.execute('SELECT * FROM products WHERE id=? AND active=1',(pid,)).fetchone()
            if not p: raise ValueError('Product not found.')
            previous=int(p['stock_qty']); difference=q-previous
            c.execute('UPDATE products SET stock_qty=?,stock_counted=1,updated_at=? WHERE id=?',(q,now(),pid))
            c.execute('INSERT INTO stock_movements VALUES(?,?,?,?,?,?,?,?,?)',(new_id('MOV'),pid,'Physical stock count',difference,q,'Count',note or 'Physical stock count',uid,now()))
            return {'previous':previous,'difference':difference,'balance':q}

    def list_customers(self, search=''):
        with self.connect() as c:
            sql='''SELECT c.*,
                   (SELECT COUNT(*) FROM sales s WHERE s.customer_id=c.id) AS purchase_count,
                   (SELECT COALESCE(SUM(s.total),0) FROM sales s WHERE s.customer_id=c.id) AS purchase_total,
                   (SELECT MAX(s.created_at) FROM sales s WHERE s.customer_id=c.id) AS last_purchase
                   FROM customers c'''; args=[]
            if search: sql+=' WHERE c.name LIKE ? OR c.phone LIKE ?'; q=f'%{search}%'; args=[q,q]
            return [dict(r) for r in c.execute(sql+' ORDER BY c.name COLLATE NOCASE',args)]

    def save_customer(self, v):
        if not (v.get('name') or '').strip(): raise ValueError('Customer name is required.')
        with self.connect() as c:
            cid=v.get('id') or new_id('CUS')
            if v.get('id'):
                c.execute('UPDATE customers SET name=?,phone=?,address=?,segment=?,notes=? WHERE id=?',(v['name'].strip(),v.get('phone',''),v.get('address',''),v.get('segment','Retail'),v.get('notes',''),cid))
            else:
                c.execute('INSERT INTO customers VALUES(?,?,?,?,?,?,?)',(cid,v['name'].strip(),v.get('phone',''),v.get('address',''),v.get('segment','Retail'),v.get('notes',''),now()))
            return cid

    def create_sale(self, v, user):
        items=v.get('items') or []
        if not items: raise ValueError('Add at least one item to the sale.')
        price_type=v.get('price_type','Retail')
        with self.connect() as c:
            prepared=[]; subtotal=0; requested={}
            for item in items:
                p=c.execute('SELECT * FROM products WHERE id=? AND active=1',(item.get('product_id'),)).fetchone()
                if not p: raise ValueError('One of the selected products no longer exists.')
                qty=int(item.get('quantity',0))
                if qty<1: raise ValueError('Quantity must be at least one.')
                requested[p['id']]=requested.get(p['id'],0)+qty
                price_field='wholesale_price' if price_type=='Wholesale' else 'retail_price'
                price=item.get('unit_price')
                if price in (None,''): price=p[price_field]
                if price is None or float(price)<=0: raise ValueError(f"Set a valid {price_type.lower()} price for {p['name']} before selling it.")
                line=qty*float(price); subtotal+=line
                prepared.append((p,qty,float(price),line))
            for p,qty in requested.items():
                product=c.execute('SELECT name,stock_qty FROM products WHERE id=?',(p,)).fetchone()
                if int(product['stock_qty'])<qty: raise ValueError(f"Not enough stock for {product['name']}. Available: {product['stock_qty']}.")
            discount=float(v.get('discount') or 0)
            if discount<0 or discount>subtotal: raise ValueError('Discount must be between zero and the subtotal.')
            total=subtotal-discount; paid=float(v.get('amount_paid') or 0)
            if paid<0 or paid>total: raise ValueError('Amount paid cannot exceed the sale total or be negative.')
            sid=new_id('SAL'); ref='SAL-'+datetime.now().strftime('%y%m%d-%H%M%S')+'-'+secrets.token_hex(2).upper()
            method=v.get('payment_method','Cash')
            status='Paid' if paid>=total else ('Partially paid' if paid>0 else 'Unpaid')
            customer=c.execute('SELECT name,segment FROM customers WHERE id=?',(v.get('customer_id'),)).fetchone() if v.get('customer_id') else None
            cname=(customer['name'] if customer else 'Walk-in customer')
            segment=(customer['segment'] if customer else v.get('customer_segment',price_type))
            c.execute('INSERT INTO sales VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(sid,ref,v.get('customer_id'),cname,segment,subtotal,discount,total,method,paid,status,user['id'],now()))
            for p,q,price,line in prepared:
                c.execute('INSERT INTO sale_items(id,sale_id,product_id,product_name,sku,quantity,unit_price,price_type,line_total,unit_cost) VALUES(?,?,?,?,?,?,?,?,?,?)',(new_id('ITM'),sid,p['id'],p['name'],p['sku'],q,price,price_type,line,float(p['cost_price'] or 0)))
                bal=int(p['stock_qty'])-q
                c.execute('UPDATE products SET stock_qty=?,updated_at=? WHERE id=?',(bal,now(),p['id']))
                c.execute('INSERT INTO stock_movements VALUES(?,?,?,?,?,?,?,?,?)',(new_id('MOV'),p['id'],'Sale',-q,bal,ref,'POS sale',user['id'],now()))
            if paid>0: c.execute('INSERT INTO sale_payments VALUES(?,?,?,?,?,?,?)',(new_id('PAY'),sid,paid,method,'Initial payment',user['id'],now()))
            return {'id':sid,'reference':ref,'total':total,'amount_paid':paid,'balance':total-paid,'payment_status':status}

    def list_sales(self, search=''):
        with self.connect() as c:
            sql='SELECT * FROM sales'; args=[]
            if search: sql+=' WHERE reference LIKE ? OR customer_name LIKE ?'; q=f'%{search}%'; args=[q,q]
            out=[]
            for r in c.execute(sql+' ORDER BY created_at DESC LIMIT 500',args):
                d=dict(r); d['items']=[dict(x) for x in c.execute('SELECT * FROM sale_items WHERE sale_id=?',(d['id'],))]; d['payments']=[dict(x) for x in c.execute('SELECT * FROM sale_payments WHERE sale_id=? ORDER BY created_at',(d['id'],))]; out.append(d)
            return out

    def collect_sale_payment(self, sid, amount, method, note, user):
        amount=float(amount)
        if amount<=0: raise ValueError('Enter a payment amount greater than zero.')
        with self.connect() as c:
            s=c.execute('SELECT * FROM sales WHERE id=?',(sid,)).fetchone()
            if not s: raise ValueError('Sale not found.')
            balance=float(s['total'])-float(s['amount_paid'])
            if amount>balance+0.0001: raise ValueError(f'Payment exceeds remaining balance ({balance:,.2f}).')
            paid=float(s['amount_paid'])+amount
            status='Paid' if paid>=float(s['total']) else 'Partially paid'
            c.execute('UPDATE sales SET amount_paid=?,payment_status=? WHERE id=?',(paid,status,sid))
            c.execute('INSERT INTO sale_payments VALUES(?,?,?,?,?,?,?)',(new_id('PAY'),sid,amount,method,note,user['id'],now()))
            return {'amount_paid':paid,'balance':float(s['total'])-paid,'payment_status':status}

    def create_order(self, v, user):
        items=v.get('items') or []
        if not items: raise ValueError('Add at least one product to the order.')
        with self.connect() as c:
            prepared=[]; subtotal=0; requested={}
            for item in items:
                p=c.execute('SELECT * FROM products WHERE id=? AND active=1',(item.get('product_id'),)).fetchone()
                if not p: raise ValueError('Selected product not found.')
                qty=int(item.get('quantity',0)); price=float(item.get('unit_price') or 0)
                if qty<1 or price<=0: raise ValueError('Order quantities and unit prices must be valid.')
                requested[p['id']]=requested.get(p['id'],0)+qty
                subtotal+=qty*price; prepared.append((p,qty,price))
            for pid,qty in requested.items():
                product=c.execute('SELECT name,stock_qty FROM products WHERE id=?',(pid,)).fetchone()
                if int(product['stock_qty'])<qty: raise ValueError(f"Not enough stock for {product['name']}.")
            fee=float(v.get('delivery_fee') or 0); disc=float(v.get('discount') or 0); total=subtotal+fee-disc
            if disc<0 or disc>subtotal+fee: raise ValueError('Discount is invalid.')
            paid=float(v.get('amount_paid') or 0)
            if paid<0 or paid>total: raise ValueError('Payment amount is invalid.')
            status='Paid' if paid>=total else ('Partially paid' if paid>0 else 'Unpaid')
            oid=new_id('ORD'); ref='ORD-'+datetime.now().strftime('%y%m%d-%H%M%S')+'-'+secrets.token_hex(2).upper()
            c.execute('''INSERT INTO orders VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
              (oid,ref,v.get('customer_id'),v.get('customer_name','Customer'),v.get('customer_phone',''),v.get('channel','WhatsApp'),v.get('fulfilment','Delivery'),v.get('delivery_address',''),fee,float(v.get('delivery_cost') or 0),subtotal,disc,total,paid,v.get('payment_method','Cash'),status,'Pending',None,v.get('notes',''),user['id'],now(),now(),0))
            for p,q,price in prepared:
                c.execute('INSERT INTO order_items VALUES(?,?,?,?,?,?,?,?)',(new_id('OIT'),oid,p['id'],p['name'],p['sku'],q,price,q*price))
            if paid>0:
                c.execute('INSERT INTO order_payments VALUES(?,?,?,?,?,?,?)',(new_id('PAY'),oid,paid,v.get('payment_method','Cash'),'Initial order payment',user['id'],now()))
            return {'id':oid,'reference':ref,'total':total,'balance':total-paid}

    def list_orders(self, search=''):
        with self.connect() as c:
            sql='SELECT o.*,u.full_name rider_name FROM orders o LEFT JOIN users u ON o.rider_id=u.id'; args=[]
            if search: sql+=' WHERE o.reference LIKE ? OR o.customer_name LIKE ? OR o.customer_phone LIKE ?'; q=f'%{search}%'; args=[q,q,q]
            out=[]
            for r in c.execute(sql+' ORDER BY o.created_at DESC LIMIT 500',args):
                d=dict(r); d['items']=[dict(x) for x in c.execute('SELECT * FROM order_items WHERE order_id=?',(d['id'],))]; out.append(d)
            return out

    def update_order(self, oid, values, user):
        allowed={'status','rider_id','delivery_cost','notes','delivery_address'}
        with self.connect() as c:
            order=c.execute('SELECT * FROM orders WHERE id=?',(oid,)).fetchone()
            if not order: raise ValueError('Order not found.')
            new_status=values.get('status',order['status'])
            deducted=bool(order['stock_deducted'])
            if new_status in ('Confirmed','Processing','Ready for pickup','Picked up','Out for delivery','Delivered','Collected') and not deducted:
                items=[dict(x) for x in c.execute('SELECT * FROM order_items WHERE order_id=?',(oid,))]
                required={}
                for item in items: required[item['product_id']]=required.get(item['product_id'],0)+int(item['quantity'])
                for pid,qty in required.items():
                    p=c.execute('SELECT * FROM products WHERE id=?',(pid,)).fetchone()
                    if not p or int(p['stock_qty']) < qty:
                        raise ValueError(f"Insufficient stock to confirm {p['name'] if p else 'an order item'}.")
                for item in items:
                    p=c.execute('SELECT * FROM products WHERE id=?',(item['product_id'],)).fetchone()
                    bal=int(p['stock_qty'])-int(item['quantity'])
                    c.execute('UPDATE products SET stock_qty=?,updated_at=? WHERE id=?',(bal,now(),p['id']))
                    c.execute('INSERT INTO stock_movements VALUES(?,?,?,?,?,?,?,?,?)',(new_id('MOV'),p['id'],'Order confirmed',-int(item['quantity']),bal,order['reference'],'Stock issued for customer order',user['id'],now()))
                deducted=True
            if new_status=='Cancelled' and deducted:
                items=[dict(x) for x in c.execute('SELECT * FROM order_items WHERE order_id=?',(oid,))]
                for item in items:
                    p=c.execute('SELECT * FROM products WHERE id=?',(item['product_id'],)).fetchone()
                    bal=int(p['stock_qty'])+int(item['quantity'])
                    c.execute('UPDATE products SET stock_qty=?,updated_at=? WHERE id=?',(bal,now(),p['id']))
                    c.execute('INSERT INTO stock_movements VALUES(?,?,?,?,?,?,?,?,?)',(new_id('MOV'),p['id'],'Order cancelled return',int(item['quantity']),bal,order['reference'],'Stock returned from cancelled order',user['id'],now()))
                deducted=False
            sets=[]; args=[]
            for k,v in values.items():
                if k in allowed: sets.append(f'{k}=?'); args.append(v)
            if 'status' in values or deducted != bool(order['stock_deducted']):
                sets.append('stock_deducted=?'); args.append(1 if deducted else 0)
            if sets:
                args.extend([now(),oid])
                c.execute(f"UPDATE orders SET {','.join(sets)},updated_at=? WHERE id=?",args)
            c.execute('INSERT INTO audit_log VALUES(?,?,?,?,?)',(new_id('LOG'),user['id'],'Order updated',oid+' '+json.dumps(values),now()))

    def collect_order_payment(self, oid, amount, method, note, user):
        amount=float(amount)
        if amount<=0: raise ValueError('Enter a payment amount greater than zero.')
        with self.connect() as c:
            o=c.execute('SELECT * FROM orders WHERE id=?',(oid,)).fetchone()
            if not o: raise ValueError('Order not found.')
            balance=float(o['total'])-float(o['amount_paid'])
            if amount>balance+0.0001: raise ValueError('Payment exceeds the remaining balance.')
            paid=float(o['amount_paid'])+amount
            status='Paid' if paid>=float(o['total']) else 'Partially paid'
            c.execute('UPDATE orders SET amount_paid=?,payment_status=?,updated_at=? WHERE id=?',(paid,status,now(),oid))
            c.execute('INSERT INTO order_payments VALUES(?,?,?,?,?,?,?)',(new_id('PAY'),oid,amount,method,note,user['id'],now()))
            return {'amount_paid':paid,'balance':float(o['total'])-paid,'payment_status':status}

    def list_riders(self):
        with self.connect() as c: return [dict(r) for r in c.execute("SELECT id,full_name,username FROM users WHERE role='Delivery Rider' AND active=1 ORDER BY full_name")]

    def save_expense(self, v, user):
        title=(v.get('title') or '').strip(); amount=float(v.get('amount') or 0)
        if not title or amount<=0: raise ValueError('Expense description and a positive amount are required.')
        with self.connect() as c: c.execute('INSERT INTO expenses VALUES(?,?,?,?,?,?,?,?)',(new_id('EXP'),title,v.get('category','Other'),amount,v.get('payment_method','Cash'),v.get('note',''),user['id'],now()))

    def list_expenses(self):
        with self.connect() as c: return [dict(r) for r in c.execute('SELECT * FROM expenses ORDER BY created_at DESC LIMIT 500')]


    def list_suppliers(self):
        with self.connect() as c:
            return [dict(r) for r in c.execute("SELECT s.*, (SELECT COUNT(*) FROM purchase_orders p WHERE p.supplier_id=s.id) purchase_count, (SELECT COALESCE(SUM(subtotal-amount_paid),0) FROM purchase_orders p WHERE p.supplier_id=s.id AND p.status='Received') balance FROM suppliers s ORDER BY s.name COLLATE NOCASE")]

    def save_supplier(self, v):
        name=(v.get('name') or '').strip()
        if not name: raise ValueError('Supplier name is required.')
        sid=v.get('id') or new_id('SUP')
        with self.connect() as c:
            if v.get('id'):
                c.execute('UPDATE suppliers SET name=?,contact_person=?,phone=?,email=?,address=?,notes=? WHERE id=?',(name,v.get('contact_person',''),v.get('phone',''),v.get('email',''),v.get('address',''),v.get('notes',''),sid))
            else:
                c.execute('INSERT INTO suppliers VALUES(?,?,?,?,?,?,?,?)',(sid,name,v.get('contact_person',''),v.get('phone',''),v.get('email',''),v.get('address',''),v.get('notes',''),now()))
        return sid

    def list_purchases(self):
        with self.connect() as c:
            rows=c.execute('SELECT p.*,s.name supplier_name FROM purchase_orders p JOIN suppliers s ON s.id=p.supplier_id ORDER BY p.created_at DESC').fetchall()
            out=[]
            for row in rows:
                d=dict(row); d['items']=[dict(x) for x in c.execute('SELECT * FROM purchase_items WHERE purchase_id=?',(d['id'],))]; out.append(d)
            return out

    def create_purchase(self, v, user):
        supplier_id=v.get('supplier_id'); items=v.get('items') or []
        if not supplier_id or not items: raise ValueError('Choose a supplier and add at least one product.')
        pid=new_id('PUR'); ref='PO-'+datetime.now().strftime('%y%m%d')+'-'+pid[-5:]
        subtotal=0
        with self.connect() as c:
            if not c.execute('SELECT id FROM suppliers WHERE id=?',(supplier_id,)).fetchone(): raise ValueError('Supplier not found.')
            prepared=[]
            for item in items:
                prod=c.execute('SELECT id,name FROM products WHERE id=? AND active=1',(item.get('product_id'),)).fetchone()
                qty=int(item.get('quantity') or 0); cost=float(item.get('unit_cost') or 0)
                if not prod or qty<=0 or cost<0: raise ValueError('Each purchase line needs a valid product, positive quantity and non-negative cost.')
                line=qty*cost; subtotal+=line
                prepared.append((prod,qty,cost,line))
            paid=float(v.get('amount_paid') or 0)
            if paid<0 or paid>subtotal: raise ValueError('Supplier payment must be between zero and the purchase total.')
            c.execute("INSERT INTO purchase_orders(id,reference,supplier_id,status,subtotal,amount_paid,notes,created_by,created_at) VALUES(?,?,?,'Draft',?,?,?,?,?)",(pid,ref,supplier_id,subtotal,paid,v.get('notes',''),user['id'],now()))
            for prod,qty,cost,line in prepared:
                c.execute('INSERT INTO purchase_items VALUES(?,?,?,?,?,?,?)',(new_id('PIT'),pid,prod['id'],prod['name'],qty,cost,line))
            if paid > 0:
                c.execute('INSERT INTO supplier_payments VALUES(?,?,?,?,?,?,?,?)',(new_id('SPY'),pid,supplier_id,paid,v.get('payment_method','Cash'),'Initial purchase payment',user['id'],now()))
        return {'id':pid,'reference':ref,'total':subtotal}

    def receive_purchase(self, purchase_id, user):
        with self.connect() as c:
            po=c.execute("SELECT * FROM purchase_orders WHERE id=?",(purchase_id,)).fetchone()
            if not po: raise ValueError('Purchase order not found.')
            if po['status']=='Received': raise ValueError('This purchase order has already been received.')
            if po['status']=='Cancelled': raise ValueError('A cancelled purchase order cannot be received.')
            items=c.execute('SELECT * FROM purchase_items WHERE purchase_id=?',(purchase_id,)).fetchall()
            for item in items:
                prod=c.execute('SELECT stock_qty FROM products WHERE id=?',(item['product_id'],)).fetchone()
                bal=int(prod['stock_qty'])+int(item['quantity'])
                c.execute('UPDATE products SET stock_qty=?,stock_counted=1,updated_at=? WHERE id=?',(bal,now(),item['product_id']))
                c.execute('INSERT INTO stock_movements VALUES(?,?,?,?,?,?,?,?,?)',(new_id('MOV'),item['product_id'],'Purchase received',item['quantity'],bal,po['reference'],'Goods received',user['id'],now()))
            c.execute("UPDATE purchase_orders SET status='Received',received_at=? WHERE id=?",(now(),purchase_id))
        return True

    def dashboard(self):
        today=date.today().isoformat()
        with self.connect() as c:
            val=lambda sql,args=(): c.execute(sql,args).fetchone()[0]
            sales=val("SELECT COALESCE(SUM(total),0) FROM sales WHERE date(created_at)=?",(today,))
            collected=val("SELECT COALESCE(SUM(amount_paid),0) FROM sales WHERE date(created_at)=?",(today,))
            exp=val("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE date(created_at)=?",(today,))
            return {
              'today_sales':sales,'today_collected':collected,'today_expenses':exp,'today_net':collected-exp,
              'products':val('SELECT COUNT(*) FROM products WHERE active=1'),
              'low_stock':val('SELECT COUNT(*) FROM products WHERE active=1 AND stock_counted=1 AND stock_qty<=reorder_level'),
              'uncounted_stock':val('SELECT COUNT(*) FROM products WHERE active=1 AND stock_counted=0'),
              'pending_orders':val("SELECT COUNT(*) FROM orders WHERE status NOT IN ('Delivered','Collected','Cancelled')"),
              'customers':val('SELECT COUNT(*) FROM customers'),
              'sales_count':val("SELECT COUNT(*) FROM sales WHERE date(created_at)=?",(today,)),
              'recent_sales':[dict(r) for r in c.execute("SELECT reference,customer_name,total,amount_paid,payment_status,created_at FROM sales ORDER BY created_at DESC LIMIT 6")],
              'low_products':[dict(r) for r in c.execute('SELECT id,sku,name,stock_qty,reorder_level FROM products WHERE active=1 AND stock_counted=1 AND stock_qty<=reorder_level ORDER BY stock_qty,name LIMIT 8')],
              'order_queue':[dict(r) for r in c.execute("SELECT reference,customer_name,status,fulfilment,created_at FROM orders WHERE status NOT IN ('Delivered','Collected','Cancelled') ORDER BY created_at LIMIT 6")]
            }

    def reports(self, period='month'):
        today=date.today()
        if period=='today': start=today.isoformat()
        elif period=='week': start=(today-timedelta(days=today.weekday())).isoformat()
        elif period=='all': start='2000-01-01'
        else: start=today.replace(day=1).isoformat()
        with self.connect() as c:
            totals=c.execute('''SELECT COALESCE(SUM(total),0) total,COALESCE(SUM(amount_paid),0) collected,COUNT(*) count FROM sales WHERE date(created_at)>=date(?)''',(start,)).fetchone()
            expenses=c.execute('SELECT COALESCE(SUM(amount),0) FROM expenses WHERE date(created_at)>=date(?)',(start,)).fetchone()[0]
            best=[dict(r) for r in c.execute('''SELECT product_name,SUM(quantity) quantity,SUM(line_total) value FROM sale_items i JOIN sales s ON s.id=i.sale_id WHERE date(s.created_at)>=date(?) GROUP BY product_id,product_name ORDER BY quantity DESC LIMIT 8''',(start,))]
            daily=[dict(r) for r in c.execute('''SELECT date(created_at) day,SUM(total) sales,SUM(amount_paid) collected,COUNT(*) count FROM sales WHERE date(created_at)>=date(?) GROUP BY date(created_at) ORDER BY day''',(start,))]
            return {'period':period,'from':start,'sales_total':totals['total'],'collected':totals['collected'],'outstanding':totals['total']-totals['collected'],'expenses':expenses,'net_cash':totals['collected']-expenses,'transactions':totals['count'],'best_sellers':best,'daily':daily}

    def stock_history(self, limit=100):
        with self.connect() as c: return [dict(r) for r in c.execute('SELECT m.*,p.name product_name,p.sku FROM stock_movements m JOIN products p ON p.id=m.product_id ORDER BY m.created_at DESC LIMIT ?', (limit,))]

    def list_quotations(self, search=''):
        with self.connect() as c:
            sql='SELECT * FROM quotations'; args=[]
            if search:
                sql+=' WHERE reference LIKE ? OR customer_name LIKE ?'; q=f'%{search}%'; args=[q,q]
            rows=c.execute(sql+' ORDER BY created_at DESC LIMIT 500',args).fetchall()
            out=[]
            for row in rows:
                d=dict(row); d['items']=[dict(x) for x in c.execute('SELECT * FROM quotation_items WHERE quotation_id=?',(d['id'],))]; out.append(d)
            return out

    def create_quotation(self, v, user):
        items=v.get('items') or []
        if not items: raise ValueError('Add at least one product to the quotation.')
        qid=new_id('QUO'); ref='QUO-'+datetime.now().strftime('%y%m%d')+'-'+qid[-5:]
        with self.connect() as c:
            customer=c.execute('SELECT * FROM customers WHERE id=?',(v.get('customer_id'),)).fetchone() if v.get('customer_id') else None
            name=(customer['name'] if customer else (v.get('customer_name') or '').strip())
            if not name: raise ValueError('Select a customer or enter a customer name.')
            subtotal=0; prepared=[]
            for item in items:
                p=c.execute('SELECT id,name,sku,retail_price,wholesale_price FROM products WHERE id=? AND active=1',(item.get('product_id'),)).fetchone()
                qty=int(item.get('quantity') or 0); price=float(item.get('unit_price') or 0)
                if not p or qty<1 or price<=0: raise ValueError('Each quotation line needs a valid product, quantity and price.')
                line=qty*price; subtotal+=line; prepared.append((p,qty,price,line))
            discount=float(v.get('discount') or 0)
            if discount<0 or discount>subtotal: raise ValueError('Discount must be between zero and the subtotal.')
            total=subtotal-discount
            c.execute('INSERT INTO quotations(id,reference,customer_id,customer_name,customer_phone,segment,subtotal,discount,total,status,valid_until,notes,created_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
              (qid,ref,v.get('customer_id') or None,name,(customer['phone'] if customer else v.get('customer_phone','')),customer['segment'] if customer else v.get('segment','Retail'),subtotal,discount,total,'Draft',v.get('valid_until',''),v.get('notes',''),user['id'],now()))
            for p,qty,price,line in prepared:
                c.execute('INSERT INTO quotation_items VALUES(?,?,?,?,?,?,?,?)',(new_id('QIT'),qid,p['id'],p['name'],p['sku'],qty,price,line))
        return {'id':qid,'reference':ref,'total':total}

    def update_quotation_status(self, qid, status):
        allowed={'Draft','Sent','Accepted','Rejected','Expired','Cancelled'}
        if status not in allowed: raise ValueError('Invalid quotation status.')
        with self.connect() as c:
            row=c.execute('SELECT status,converted_sale_id FROM quotations WHERE id=?',(qid,)).fetchone()
            if not row: raise ValueError('Quotation not found.')
            if row['converted_sale_id']: raise ValueError('A converted quotation cannot be changed.')
            c.execute('UPDATE quotations SET status=? WHERE id=?',(status,qid))

    def convert_quotation(self, qid, user):
        with self.connect() as c:
            q=c.execute('SELECT * FROM quotations WHERE id=?',(qid,)).fetchone()
            if not q: raise ValueError('Quotation not found.')
            if q['converted_sale_id']: raise ValueError('This quotation has already been converted.')
            if q['status'] not in ('Draft','Sent','Accepted'): raise ValueError('Only active quotations can be converted.')
            items=[dict(x) for x in c.execute('SELECT * FROM quotation_items WHERE quotation_id=?',(qid,))]
        sale=self.create_sale({'items':[{'product_id':x['product_id'],'quantity':x['quantity'],'unit_price':x['unit_price']} for x in items],
            'price_type':q['segment'] if q['segment'] in ('Retail','Wholesale') else 'Retail','customer_id':q['customer_id'],
            'customer_segment':q['segment'],'discount':q['discount'],'amount_paid':0,'payment_method':'Cash'},user)
        with self.connect() as c:
            c.execute("UPDATE quotations SET status='Converted',converted_sale_id=? WHERE id=?",(sale['id'],qid))
        return sale

    def collect_supplier_payment(self, purchase_id, amount, method, note, user):
        amount=float(amount)
        if amount<=0: raise ValueError('Enter a payment greater than zero.')
        with self.connect() as c:
            po=c.execute('SELECT * FROM purchase_orders WHERE id=?',(purchase_id,)).fetchone()
            if not po: raise ValueError('Purchase order not found.')
            balance=float(po['subtotal'])-float(po['amount_paid'])
            if amount>balance+0.0001: raise ValueError(f'Payment exceeds supplier balance ({balance:,.2f}).')
            paid=float(po['amount_paid'])+amount
            c.execute('UPDATE purchase_orders SET amount_paid=? WHERE id=?',(paid,purchase_id))
            c.execute('INSERT INTO supplier_payments VALUES(?,?,?,?,?,?,?,?)',(new_id('SPY'),purchase_id,po['supplier_id'],amount,method,note,user['id'],now()))
            return {'paid':paid,'balance':float(po['subtotal'])-paid}

    def list_supplier_payments(self):
        with self.connect() as c:
            return [dict(r) for r in c.execute('SELECT sp.*,p.reference purchase_reference,s.name supplier_name FROM supplier_payments sp JOIN purchase_orders p ON p.id=sp.purchase_id JOIN suppliers s ON s.id=sp.supplier_id ORDER BY sp.created_at DESC LIMIT 500')]

    def customer_balances(self):
        with self.connect() as c:
            sales=c.execute("SELECT id doc_id,customer_id,customer_name customer_name,'Sales' source,reference,total,amount_paid,created_at FROM sales WHERE total>amount_paid+0.0001 AND customer_id IS NOT NULL").fetchall()
            orders=c.execute("SELECT id doc_id,customer_id,customer_name,'Order' source,reference,total,amount_paid,created_at FROM orders WHERE total>amount_paid+0.0001 AND customer_id IS NOT NULL AND status!='Cancelled'").fetchall()
            return [dict(r, balance=float(r['total'])-float(r['amount_paid'])) for r in sorted(list(sales)+list(orders),key=lambda x:x['created_at'],reverse=True)]

    def financial_summary(self, period='month'):
        where=''
        if period=='today': where=" AND date(created_at)=date('now','localtime')"
        elif period=='week': where=" AND date(created_at)>=date('now','-6 days','localtime')"
        elif period=='month': where=" AND strftime('%Y-%m',created_at)=strftime('%Y-%m','now','localtime')"
        with self.connect() as c:
            sales=float(c.execute('SELECT COALESCE(SUM(total),0) FROM sales WHERE 1=1'+where).fetchone()[0])
            refunds=float(c.execute('SELECT COALESCE(SUM(amount),0) FROM sale_returns WHERE 1=1'+where).fetchone()[0])
            gross_cogs=float(c.execute('SELECT COALESCE(SUM(si.quantity*si.unit_cost),0) FROM sale_items si JOIN sales s ON s.id=si.sale_id WHERE 1=1'+where).fetchone()[0])
            returned_cogs=float(c.execute('''SELECT COALESCE(SUM(ri.quantity*si.unit_cost),0)
                FROM sale_return_items ri JOIN sale_returns r ON r.id=ri.return_id
                JOIN sale_items si ON si.id=ri.sale_item_id
                WHERE r.restocked=1'''+where.replace('created_at','r.created_at')).fetchone()[0])
            cogs=max(0.0,gross_cogs-returned_cogs)
            expenses=float(c.execute('SELECT COALESCE(SUM(amount),0) FROM expenses WHERE 1=1'+where).fetchone()[0])
            sales_collected=float(c.execute('SELECT COALESCE(SUM(amount),0) FROM sale_payments WHERE 1=1'+where).fetchone()[0])
            order_collected=float(c.execute('SELECT COALESCE(SUM(amount),0) FROM order_payments WHERE 1=1'+where).fetchone()[0])
            supplier_paid=float(c.execute('SELECT COALESCE(SUM(amount),0) FROM supplier_payments WHERE 1=1'+where).fetchone()[0])
            receivables=float(c.execute("SELECT COALESCE(SUM(total-amount_paid),0) FROM sales WHERE total>amount_paid") .fetchone()[0])+float(c.execute("SELECT COALESCE(SUM(total-amount_paid),0) FROM orders WHERE total>amount_paid AND status!='Cancelled'").fetchone()[0])
            payables=float(c.execute("SELECT COALESCE(SUM(subtotal-amount_paid),0) FROM purchase_orders WHERE status='Received'").fetchone()[0])
            revenue=max(0,sales-refunds)
            gross=revenue-cogs
            net=gross-expenses
            cash_in=sales_collected+order_collected
            cash_out=expenses+supplier_paid+refunds
            return {'sales':sales,'refunds':refunds,'returned_cost_of_goods':returned_cogs,'net_revenue':revenue,'cost_of_goods_sold':cogs,'gross_profit':gross,
                    'expenses':expenses,'net_profit':net,'sales_collected':sales_collected,'order_collected':order_collected,
                    'supplier_payments':supplier_paid,'cash_refunds':refunds,'cash_in':cash_in,'cash_out':cash_out,'net_cash_flow':cash_in-cash_out,
                    'accounts_receivable':receivables,'accounts_payable':payables,'period':period,
                    'note':'Profit is an estimate based on recorded sale-time product costs. It excludes tax, depreciation and other adjustments.'}

    def create_sale_return(self, payload, user):
        sale_id=payload.get('sale_id'); items=payload.get('items') or []; restock=bool(payload.get('restock',True))
        if not items: raise ValueError('Select at least one item to return.')
        rid=new_id('RET'); ref='RET-'+datetime.now().strftime('%y%m%d')+'-'+rid[-5:]
        with self.connect() as c:
            sale=c.execute('SELECT * FROM sales WHERE id=?',(sale_id,)).fetchone()
            if not sale: raise ValueError('Sale not found.')
            factor=(float(sale['total'])/float(sale['subtotal'])) if float(sale['subtotal'])>0 else 1
            prepared=[]; amount=0
            for item in items:
                sid=item.get('sale_item_id'); qty=int(item.get('quantity') or 0)
                line=c.execute('SELECT * FROM sale_items WHERE id=? AND sale_id=?',(sid,sale_id)).fetchone()
                if not line or qty<1: raise ValueError('Select a valid sale item and return quantity.')
                returned=int(c.execute('SELECT COALESCE(SUM(quantity),0) FROM sale_return_items WHERE sale_item_id=?',(sid,)).fetchone()[0])
                if qty>int(line['quantity'])-returned: raise ValueError(f"Return quantity exceeds sold quantity for {line['product_name']}.")
                line_refund=qty*float(line['unit_price'])*factor; amount+=line_refund
                prepared.append((line,qty,line_refund))
            prior=float(c.execute('SELECT COALESCE(SUM(amount),0) FROM sale_returns WHERE sale_id=?',(sale_id,)).fetchone()[0])
            if amount>float(sale['amount_paid'])-prior+0.0001:
                raise ValueError('Refund cannot exceed the amount the customer has paid, less earlier refunds.')
            c.execute('INSERT INTO sale_returns VALUES(?,?,?,?,?,?,?,?)',(rid,ref,sale_id,amount,1 if restock else 0,payload.get('note',''),user['id'],now()))
            for line,qty,line_refund in prepared:
                c.execute('INSERT INTO sale_return_items VALUES(?,?,?,?,?,?,?,?)',(new_id('RIT'),rid,line['id'],line['product_id'],line['product_name'],qty,line['unit_price'],line_refund))
                if restock:
                    prod=c.execute('SELECT stock_qty FROM products WHERE id=?',(line['product_id'],)).fetchone()
                    bal=int(prod['stock_qty'])+qty
                    c.execute('UPDATE products SET stock_qty=?,updated_at=? WHERE id=?',(bal,now(),line['product_id']))
                    c.execute('INSERT INTO stock_movements VALUES(?,?,?,?,?,?,?,?,?)',(new_id('MOV'),line['product_id'],'Customer return',qty,bal,ref,'Returned sale item',user['id'],now()))
        return {'id':rid,'reference':ref,'amount':amount,'restocked':restock}

    def list_returns(self):
        with self.connect() as c:
            rows=c.execute('SELECT r.*,s.reference sale_reference,s.customer_name FROM sale_returns r JOIN sales s ON s.id=r.sale_id ORDER BY r.created_at DESC LIMIT 500').fetchall()
            out=[]
            for row in rows:
                d=dict(row);d['items']=[dict(x) for x in c.execute('SELECT * FROM sale_return_items WHERE return_id=?',(d['id'],))];out.append(d)
            return out

    def invoice_detail(self, sale_id):
        with self.connect() as c:
            sale=c.execute('SELECT * FROM sales WHERE id=?',(sale_id,)).fetchone()
            if not sale: raise ValueError('Invoice not found.')
            d=dict(sale)
            d['items']=[dict(x) for x in c.execute('SELECT si.*,COALESCE((SELECT SUM(ri.quantity) FROM sale_return_items ri WHERE ri.sale_item_id=si.id),0) returned_qty FROM sale_items si WHERE si.sale_id=?',(sale_id,))]
            d['payments']=[dict(x) for x in c.execute('SELECT * FROM sale_payments WHERE sale_id=? ORDER BY created_at',(sale_id,))]
            d['returns']=[dict(x) for x in c.execute('SELECT * FROM sale_returns WHERE sale_id=? ORDER BY created_at',(sale_id,))]
            return d

    def backup(self):
        dest=data_dir()/'backups'/f"borteh_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.sqlite3"
        with self.connect() as c: c.execute('PRAGMA wal_checkpoint(FULL)')
        shutil.copy2(self.path,dest)
        return str(dest)


    def export_sales(self):
        dest=data_dir()/'backups'/f"sales_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        rows=self.list_sales()
        with dest.open('w',newline='',encoding='utf-8-sig') as f:
            cols=['reference','customer_name','customer_segment','subtotal','discount','total','amount_paid','balance','payment_method','payment_status','created_at','items']
            w=csv.DictWriter(f,fieldnames=cols); w.writeheader()
            for row in rows:
                out={k:row.get(k) for k in cols if k!='items'}
                out['balance']=float(row.get('total') or 0)-float(row.get('amount_paid') or 0)
                out['items']='; '.join(f"{i['product_name']} x{i['quantity']}" for i in row.get('items',[]))
                w.writerow(out)
        return str(dest)

    def export_products(self):
        dest=data_dir()/'backups'/'products_export.csv'
        rows=self.list_products()
        with dest.open('w',newline='',encoding='utf-8-sig') as f:
            cols=['sku','name','category','brand','variant','size','wholesale_price','retail_price','cost_price','stock_qty','reorder_level','storage_location']
            w=csv.DictWriter(f,fieldnames=cols); w.writeheader()
            for row in rows: w.writerow({k:row.get(k) for k in cols})
        return str(dest)
