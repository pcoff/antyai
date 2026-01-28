import aiosqlite
import os
import asyncio

DB_NAME = os.getenv("DB_PATH", "shop.db")

async def create_tables():
    async with aiosqlite.connect(DB_NAME) as db:
        try:
            await db.execute("PRAGMA journal_mode=WAL")
            await db.execute("PRAGMA synchronous=NORMAL")
            await db.execute("PRAGMA busy_timeout=5000")
        except Exception:
            pass
        await db.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category_id INTEGER,
                name TEXT NOT NULL,
                description TEXT,
                price REAL,
                image TEXT,
                warranty TEXT,
                purchase_terms_url TEXT,
                FOREIGN KEY(category_id) REFERENCES categories(id) ON DELETE CASCADE
            )
        """)
        
        cursor = await db.execute("PRAGMA table_info(products)")
        columns = [row[1] for row in await cursor.fetchall()]
        if "price_crypto" not in columns:
            try:
                await db.execute("ALTER TABLE products ADD COLUMN price_crypto TEXT")
            except Exception as e:
                print(f"Migration error: {e}")
        if "purchase_terms_url" not in columns:
            try:
                await db.execute("ALTER TABLE products ADD COLUMN purchase_terms_url TEXT")
            except Exception as e:
                print(f"Migration error (purchase_terms_url): {e}")
        
        await db.execute("""
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER,
                data TEXT NOT NULL,
                is_sold BOOLEAN DEFAULT 0,
                FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER UNIQUE,
                username TEXT,
                is_blocked BOOLEAN DEFAULT 0,
                block_reason TEXT,
                joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Migration for users table
        cursor = await db.execute("PRAGMA table_info(users)")
        columns = [row[1] for row in await cursor.fetchall()]
        if "is_blocked" not in columns:
            try:
                await db.execute("ALTER TABLE users ADD COLUMN is_blocked BOOLEAN DEFAULT 0")
            except Exception as e:
                print(f"Migration error (users): {e}")
        if "block_reason" not in columns:
            try:
                await db.execute("ALTER TABLE users ADD COLUMN block_reason TEXT")
            except Exception as e:
                print(f"Migration error (users block_reason): {e}")
        if "joined_at" not in columns:
            try:
                # Use current python time as default for existing records to avoid SQLite limitation
                import datetime
                now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                await db.execute(f"ALTER TABLE users ADD COLUMN joined_at TIMESTAMP DEFAULT '{now_str}'")
            except Exception as e:
                print(f"Migration error (users joined_at): {e}")

        await db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                product_id INTEGER,
                item_id INTEGER,
                price REAL,
                purchase_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id),
                FOREIGN KEY(product_id) REFERENCES products(id),
                FOREIGN KEY(item_id) REFERENCES items(id)
            )
        """)

        # Migration for orders table
        cursor = await db.execute("PRAGMA table_info(orders)")
        columns = [row[1] for row in await cursor.fetchall()]
        if "promo_code" not in columns:
            try:
                await db.execute("ALTER TABLE orders ADD COLUMN promo_code TEXT")
            except Exception as e:
                print(f"Migration error (orders): {e}")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS subscription_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                request_text TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS promocodes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                discount_type TEXT NOT NULL,
                value_rub REAL DEFAULT 0,
                value_crypto REAL DEFAULT 0,
                value_percent REAL DEFAULT 0,
                scope_type TEXT NOT NULL,
                scope_ids TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Migration for promocodes table
        cursor = await db.execute("PRAGMA table_info(promocodes)")
        columns = [row[1] for row in await cursor.fetchall()]
        if "max_uses" not in columns:
            try:
                await db.execute("ALTER TABLE promocodes ADD COLUMN max_uses INTEGER DEFAULT 0")
            except Exception as e:
                print(f"Migration error (promocodes max_uses): {e}")
        if "current_uses" not in columns:
            try:
                await db.execute("ALTER TABLE promocodes ADD COLUMN current_uses INTEGER DEFAULT 0")
            except Exception as e:
                print(f"Migration error (promocodes current_uses): {e}")

        # Migration for orders table (discount_amount)
        cursor = await db.execute("PRAGMA table_info(orders)")
        columns = [row[1] for row in await cursor.fetchall()]
        if "discount_amount" not in columns:
            try:
                await db.execute("ALTER TABLE orders ADD COLUMN discount_amount REAL DEFAULT 0")
            except Exception as e:
                print(f"Migration error (orders discount_amount): {e}")

        await db.execute("""
            CREATE TABLE IF NOT EXISTS admin_notifications (
                admin_id INTEGER PRIMARY KEY,
                mode TEXT NOT NULL
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS disputes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                order_id INTEGER,
                reason TEXT,
                admin_reply TEXT,
                status TEXT DEFAULT 'open',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id),
                FOREIGN KEY(order_id) REFERENCES orders(id)
            )
        """)
        
        await db.execute("""
            CREATE TABLE IF NOT EXISTS stock_notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id INTEGER,
                product_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(telegram_id, product_id),
                FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                message TEXT,
                admin_reply TEXT,
                status TEXT DEFAULT 'open',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            )
        """)

        await db.commit()
    try:
        os.chmod(DB_NAME, 0o600)
    except Exception:
        pass

async def add_dispute(user_id, order_id, reason):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT INTO disputes (user_id, order_id, reason, status) VALUES (?, ?, ?, 'open')",
            (user_id, order_id, reason)
        )
        await db.commit()
        return True

async def get_user_disputes(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT d.*, p.name as product_name 
            FROM disputes d
            JOIN orders o ON d.order_id = o.id
            JOIN products p ON o.product_id = p.id
            WHERE d.user_id = ?
            ORDER BY d.created_at DESC
        """, (user_id,)) as cursor:
            return await cursor.fetchall()

async def add_stock_notification(telegram_id, product_id):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "INSERT OR IGNORE INTO stock_notifications (telegram_id, product_id) VALUES (?, ?)",
            (telegram_id, product_id)
        )
        await db.commit()
        return cursor.rowcount > 0

async def get_stock_notifications(product_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT telegram_id FROM stock_notifications WHERE product_id = ?",
            (product_id,)
        ) as cursor:
            return await cursor.fetchall()

async def clear_stock_notifications(product_id):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM stock_notifications WHERE product_id = ?", (product_id,))
        await db.commit()

async def get_last_dispute_time(telegram_id):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("""
            SELECT d.created_at FROM disputes d
            JOIN users u ON d.user_id = u.id
            WHERE u.telegram_id = ?
            ORDER BY d.created_at DESC LIMIT 1
        """, (telegram_id,)) as cursor:
            res = await cursor.fetchone()
            return res[0] if res else None

async def get_all_disputes(status='open'):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        sql = """
            SELECT d.*, u.username, u.telegram_id, p.name as product_name, o.purchase_date
            FROM disputes d
            JOIN users u ON d.user_id = u.id
            JOIN orders o ON d.order_id = o.id
            JOIN products p ON o.product_id = p.id
        """
        if status:
            sql += " WHERE d.status = ?"
            args = (status,)
        else:
            args = ()
            
        sql += " ORDER BY d.created_at DESC"
        
        async with db.execute(sql, args) as cursor:
            return await cursor.fetchall()

async def get_dispute(dispute_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT d.*, u.username, u.telegram_id, p.name as product_name, o.price, o.purchase_date
            FROM disputes d
            JOIN users u ON d.user_id = u.id
            JOIN orders o ON d.order_id = o.id
            JOIN products p ON o.product_id = p.id
            WHERE d.id = ?
        """, (dispute_id,)) as cursor:
            return await cursor.fetchone()

async def close_dispute(dispute_id, reply_text):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "UPDATE disputes SET status = 'closed', admin_reply = ? WHERE id = ?",
            (reply_text, dispute_id)
        )
        await db.commit()

async def add_subscription_request(user_id, text):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT id FROM users WHERE telegram_id = ?", (user_id,)) as cursor:
            res = await cursor.fetchone()
            if not res:
                return False
            internal_user_id = res[0]
            
        await db.execute(
            "INSERT INTO subscription_requests (user_id, request_text) VALUES (?, ?)",
            (internal_user_id, text)
        )
        await db.commit()
        return True

async def get_subscription_requests():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT r.id, u.username, u.telegram_id, r.request_text, r.created_at
            FROM subscription_requests r
            JOIN users u ON r.user_id = u.id
            ORDER BY r.created_at DESC
        """) as cursor:
            return await cursor.fetchall()

async def add_promocode(code, discount_type, value_rub, value_crypto, value_percent, scope_type, scope_ids, max_uses=0):
    async with aiosqlite.connect(DB_NAME) as db:
        try:
            await db.execute(
                """INSERT INTO promocodes 
                   (code, discount_type, value_rub, value_crypto, value_percent, scope_type, scope_ids, max_uses, current_uses)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                (code, discount_type, value_rub, value_crypto, value_percent, scope_type, scope_ids, max_uses)
            )
            await db.commit()
            return True
        except aiosqlite.IntegrityError:
            return False

async def get_promocodes():
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT id, code, discount_type FROM promocodes") as cursor:
            return await cursor.fetchall()

async def get_promocode(code):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM promocodes WHERE code = ?", (code,)) as cursor:
            return await cursor.fetchone()

async def get_promocode_by_id(promo_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM promocodes WHERE id = ?", (promo_id,)) as cursor:
            return await cursor.fetchone()

async def update_promocode_value(promo_id, value_rub=0, value_crypto=0, value_percent=0):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "UPDATE promocodes SET value_rub = ?, value_crypto = ?, value_percent = ? WHERE id = ?",
            (value_rub, value_crypto, value_percent, promo_id)
        )
        await db.commit()

async def update_promocode_scope(promo_id, scope_type, scope_ids):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "UPDATE promocodes SET scope_type = ?, scope_ids = ? WHERE id = ?",
            (scope_type, scope_ids, promo_id)
        )
        await db.commit()

async def update_promocode_type(promo_id, discount_type):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "UPDATE promocodes SET discount_type = ? WHERE id = ?",
            (discount_type, promo_id)
        )
        await db.commit()

async def update_promocode_limit(promo_id, max_uses):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "UPDATE promocodes SET max_uses = ? WHERE id = ?",
            (max_uses, promo_id)
        )
        await db.commit()

async def delete_promocode(promo_id):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM promocodes WHERE id = ?", (promo_id,))
        await db.commit()

async def get_promocode_usage_users(code):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT u.username, u.telegram_id, o.purchase_date 
            FROM orders o 
            JOIN users u ON o.user_id = u.id 
            WHERE o.promo_code = ?
            ORDER BY o.purchase_date DESC
        """, (code,)) as cursor:
            return await cursor.fetchall()

async def get_promocode_usage_orders(code):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT p.name, o.price, o.discount_amount, o.purchase_date
            FROM orders o
            JOIN products p ON o.product_id = p.id
            WHERE o.promo_code = ?
            ORDER BY o.purchase_date DESC
        """, (code,)) as cursor:
            return await cursor.fetchall()

async def get_promocode_stats(code):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT 
                COUNT(*) as uses_count,
                SUM(discount_amount) as total_lost,
                SUM(price) as total_revenue
            FROM orders 
            WHERE promo_code = ?
        """, (code,)) as cursor:
            return await cursor.fetchone()

async def add_category(name):
    async with aiosqlite.connect(DB_NAME) as db:
        try:
            await db.execute("INSERT INTO categories (name) VALUES (?)", (name,))
            await db.commit()
            return True
        except aiosqlite.IntegrityError:
            return False

async def get_categories():
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT id, name FROM categories") as cursor:
            return await cursor.fetchall()

async def get_category(category_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM categories WHERE id = ?", (category_id,)) as cursor:
            return await cursor.fetchone()

async def delete_category(category_id):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        await db.commit()

async def add_product(category_id, name, description, price, price_crypto, image, warranty, purchase_terms_url=None):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT INTO products (category_id, name, description, price, price_crypto, image, warranty, purchase_terms_url) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (category_id, name, description, price, price_crypto, image, warranty, purchase_terms_url)
        )
        await db.commit()

async def get_products(category_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT id, name, price FROM products WHERE category_id = ?", (category_id,)) as cursor:
            return await cursor.fetchall()

async def get_all_products():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM products") as cursor:
            return await cursor.fetchall()

async def get_product(product_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM products WHERE id = ?", (product_id,)) as cursor:
            return await cursor.fetchone()

async def update_product_field(product_id, field, value):
    # Whitelist allowed fields to prevent SQL injection or invalid column errors
    allowed_fields = ['name', 'description', 'price', 'price_crypto', 'image', 'warranty', 'purchase_terms_url']
    if field not in allowed_fields:
        return False
        
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(f"UPDATE products SET {field} = ? WHERE id = ?", (value, product_id))
        await db.commit()
        return True

async def delete_product(product_id):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("DELETE FROM products WHERE id = ?", (product_id,))
        await db.commit()

async def add_items(product_id, items_data):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.executemany(
            "INSERT INTO items (product_id, data) VALUES (?, ?)",
            [(product_id, item) for item in items_data]
        )
        await db.commit()

async def get_available_items_count(product_id):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT COUNT(*) FROM items WHERE product_id = ? AND is_sold = 0", (product_id,)) as cursor:
            return (await cursor.fetchone())[0]

async def register_user(telegram_id, username):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (telegram_id, username) VALUES (?, ?)",
            (telegram_id, username)
        )
        await db.commit()

async def get_user(telegram_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)) as cursor:
            return await cursor.fetchone()

async def create_order(user_id, product_id, price, promo_code=None, discount_amount=0):
    async with aiosqlite.connect(DB_NAME) as db:
        # Use BEGIN IMMEDIATE to lock the database for writing.
        # This prevents race conditions where two users could buy the same item
        # or use the last promo code simultaneously.
        await db.execute("BEGIN IMMEDIATE")
        try:
            if promo_code:
                # Update promo usage
                # Check limits again within the transaction
                async with db.execute("SELECT id, max_uses, current_uses FROM promocodes WHERE code = ?", (promo_code,)) as cursor:
                    promo = await cursor.fetchone()
                    if promo:
                        pid, max_uses, current_uses = promo
                        if max_uses > 0 and current_uses >= max_uses:
                             await db.rollback()
                             raise ValueError("Promocode limit reached")
                        
                        # Optimistic update: ensure we don't exceed limit even if race condition happened (double safety)
                        await db.execute(
                            "UPDATE promocodes SET current_uses = current_uses + 1 WHERE id = ?", 
                            (pid,)
                        )

            # Select available item
            async with db.execute("SELECT id, data FROM items WHERE product_id = ? AND is_sold = 0 LIMIT 1", (product_id,)) as cursor:
                item = await cursor.fetchone()
            
            if not item:
                await db.rollback()
                return None
            
            item_id, item_data = item
            
            # Mark item as sold
            await db.execute("UPDATE items SET is_sold = 1 WHERE id = ?", (item_id,))
            
            cursor = await db.execute(
                "INSERT INTO orders (user_id, product_id, item_id, price, promo_code, discount_amount) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, product_id, item_id, price, promo_code, discount_amount)
            )
            
            await db.commit()
            order_id = cursor.lastrowid
            return order_id, item_data
        except Exception as e:
            await db.rollback()
            raise e

async def get_financial_stats():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT 
                SUM(price) as total_revenue,
                SUM(discount_amount) as total_discounts,
                COUNT(*) as total_orders
            FROM orders
        """) as cursor:
            return await cursor.fetchone()

async def get_top_promocodes(limit=5):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT promo_code, COUNT(*) as uses, SUM(discount_amount) as total_discount
            FROM orders
            WHERE promo_code IS NOT NULL AND promo_code != ''
            GROUP BY promo_code
            ORDER BY uses DESC
            LIMIT ?
        """, (limit,)) as cursor:
            return await cursor.fetchall()

async def get_all_users_list():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT telegram_id, username, joined_at, is_blocked FROM users ORDER BY joined_at DESC") as cursor:
            return await cursor.fetchall()

async def get_buyers_list():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT DISTINCT u.telegram_id, u.username
            FROM orders o
            JOIN users u ON o.user_id = u.id
        """) as cursor:
            return await cursor.fetchall()

async def get_promo_buyers_list():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT DISTINCT u.telegram_id, u.username, o.promo_code
            FROM orders o
            JOIN users u ON o.user_id = u.id
            WHERE o.promo_code IS NOT NULL AND o.promo_code != ''
        """) as cursor:
            return await cursor.fetchall()

async def get_blocked_users():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT telegram_id, username, block_reason FROM users WHERE is_blocked = 1") as cursor:
            return await cursor.fetchall()

async def set_admin_notification_mode(admin_id, mode):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "INSERT INTO admin_notifications (admin_id, mode) VALUES (?, ?) "
            "ON CONFLICT(admin_id) DO UPDATE SET mode = excluded.mode",
            (admin_id, mode)
        )
        await db.commit()

async def get_admin_notification_mode(admin_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT mode FROM admin_notifications WHERE admin_id = ?",
            (admin_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return row["mode"] if row else "off"

async def get_admins_with_notifications():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT admin_id, mode FROM admin_notifications WHERE mode IN ('full', 'brief')"
        ) as cursor:
            return await cursor.fetchall()

async def get_order_with_details(order_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """
            SELECT
                o.id,
                o.price,
                o.purchase_date,
                o.promo_code,
                o.discount_amount,
                u.telegram_id,
                u.username,
                p.name AS product_name,
                p.price_crypto AS product_crypto
            FROM orders o
            JOIN users u ON o.user_id = u.id
            JOIN products p ON o.product_id = p.id
            WHERE o.id = ?
            """,
            (order_id,),
        ) as cursor:
            return await cursor.fetchone()

async def get_top_buyers(limit=10):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(f"""
            SELECT u.telegram_id, u.username, COUNT(o.id) as order_count, SUM(o.price) as total_spent
            FROM orders o
            JOIN users u ON o.user_id = u.id
            GROUP BY u.id
            ORDER BY total_spent DESC
            LIMIT {limit}
        """) as cursor:
            return await cursor.fetchall()

async def get_products_with_counts():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        sql = """
            SELECT p.id, p.name, COUNT(i.id) as count
            FROM products p
            JOIN categories c ON p.category_id = c.id
            LEFT JOIN items i ON p.id = i.product_id AND i.is_sold = 0
            GROUP BY p.id, p.name
        """
        async with db.execute(sql) as cursor:
            return await cursor.fetchall()

async def get_products_waiting_counts():
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        sql = """
            SELECT p.id, p.name, COUNT(sn.id) as waiting_count
            FROM products p
            LEFT JOIN stock_notifications sn ON sn.product_id = p.id
            GROUP BY p.id, p.name
        """
        async with db.execute(sql) as cursor:
            return await cursor.fetchall()

async def set_user_block_status(telegram_id, is_blocked, reason=None):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("UPDATE users SET is_blocked = ?, block_reason = ? WHERE telegram_id = ?", (is_blocked, reason, telegram_id))
        await db.commit()
        
async def get_user_block_status(telegram_id):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("SELECT is_blocked, block_reason FROM users WHERE telegram_id = ?", (telegram_id,)) as cursor:
            res = await cursor.fetchone()
            if res:
                return res[0], res[1]
            return False, None

async def get_last_subscription_request_time(telegram_id):
    async with aiosqlite.connect(DB_NAME) as db:
        # Need join because subscription_requests uses user_id (internal)
        async with db.execute("""
            SELECT r.created_at FROM subscription_requests r
            JOIN users u ON r.user_id = u.id
            WHERE u.telegram_id = ?
            ORDER BY r.created_at DESC LIMIT 1
        """, (telegram_id,)) as cursor:
            res = await cursor.fetchone()
            return res[0] if res else None

async def get_user_orders(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT o.id, p.name, o.price, o.purchase_date, i.data, p.warranty, o.promo_code, o.discount_amount
            FROM orders o
            LEFT JOIN products p ON o.product_id = p.id
            LEFT JOIN items i ON o.item_id = i.id
            WHERE o.user_id = ?
            ORDER BY o.purchase_date DESC
        """, (user_id,)) as cursor:
            return await cursor.fetchall()

async def get_users_count_in_range(start_date, end_date):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute(
            "SELECT COUNT(*) FROM users WHERE joined_at >= ? AND joined_at <= ?",
            (start_date, end_date)
        ) as cursor:
            res = await cursor.fetchone()
            return res[0] if res else 0

async def create_ticket(user_id, message):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute(
            "INSERT INTO tickets (user_id, message, status) VALUES (?, ?, 'open')",
            (user_id, message)
        )
        await db.commit()
        return cursor.lastrowid

async def get_user_tickets(user_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT * FROM tickets
            WHERE user_id = ?
            ORDER BY created_at DESC
        """, (user_id,)) as cursor:
            return await cursor.fetchall()

async def get_last_ticket_time(telegram_id):
    async with aiosqlite.connect(DB_NAME) as db:
        async with db.execute("""
            SELECT t.created_at FROM tickets t
            JOIN users u ON t.user_id = u.id
            WHERE u.telegram_id = ?
            ORDER BY t.created_at DESC LIMIT 1
        """, (telegram_id,)) as cursor:
            res = await cursor.fetchone()
            return res[0] if res else None

async def get_all_tickets(status='open'):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        sql = """
            SELECT t.*, u.username, u.telegram_id
            FROM tickets t
            JOIN users u ON t.user_id = u.id
        """
        if status:
            sql += " WHERE t.status = ?"
            args = (status,)
        else:
            args = ()
            
        sql += " ORDER BY t.created_at DESC"
        
        async with db.execute(sql, args) as cursor:
            return await cursor.fetchall()

async def get_ticket(ticket_id):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT t.*, u.username, u.telegram_id
            FROM tickets t
            JOIN users u ON t.user_id = u.id
            WHERE t.id = ?
        """, (ticket_id,)) as cursor:
            return await cursor.fetchone()

async def close_ticket(ticket_id, reply_text):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute(
            "UPDATE tickets SET status = 'closed', admin_reply = ? WHERE id = ?",
            (reply_text, ticket_id)
        )
        await db.commit()
