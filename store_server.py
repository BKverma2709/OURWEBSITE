import json
import logging
import os
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = Path(os.environ.get("RBVERMAS_DB_PATH", BASE_DIR / "store.sqlite3"))
MAX_REQUEST_BYTES = 16_384

PRODUCTS = (
    {
        "id": 1,
        "name": "RB Royal Chronograph Gold Watch",
        "category": "Watches",
        "price": 4999,
        "oldPrice": 6999,
        "badge": "Best Seller",
        "rating": "★★★★★ (4.9)",
        "image": "https://images.unsplash.com/photo-1524592094714-0f0654e20314?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 2,
        "name": "Velvet & Gold Tailored Blazer",
        "category": "Fashion",
        "price": 3899,
        "oldPrice": 5499,
        "badge": "New Arrival",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1594938298603-c8148c4dae35?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 3,
        "name": "Signature Leather Executive Bag",
        "category": "Accessories",
        "price": 2799,
        "oldPrice": 3999,
        "badge": "Trending",
        "rating": "★★★★☆ (4.7)",
        "image": "https://images.unsplash.com/photo-1548036328-c9fa89d128fa?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 4,
        "name": "Noir & Gold Marble Scented Candle Set",
        "category": "Home Decor",
        "price": 1299,
        "oldPrice": 1899,
        "badge": "Gift Pick",
        "rating": "★★★★★ (4.9)",
        "image": "https://images.unsplash.com/photo-1602874801007-bd458bb1b8b6?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 5,
        "name": "Classic Aviator Gold-Frame Sunglasses",
        "category": "Accessories",
        "price": 1599,
        "oldPrice": 2499,
        "badge": "20% Off",
        "rating": "★★★★★ (4.8)",
        "image": "https://images.unsplash.com/photo-1511499767150-a48a237f0083?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 6,
        "name": "Midnight Silk Evening Gown",
        "category": "Fashion",
        "price": 4499,
        "oldPrice": 6200,
        "badge": "Luxury Edit",
        "rating": "★★★★★ (5.0)",
        "image": "https://images.unsplash.com/photo-1566174053879-31528523f8ae?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 7,
        "name": "Minimalist Sapphirine Dress Watch",
        "category": "Watches",
        "price": 3499,
        "oldPrice": 4999,
        "badge": "Limited",
        "rating": "★★★★☆ (4.7)",
        "image": "https://images.unsplash.com/photo-1522312346375-d1a52e2b99b3?auto=format&fit=crop&w=600&q=80",
    },
    {
        "id": 8,
        "name": "Handcrafted Brass & Marble Vase",
        "category": "Home Decor",
        "price": 1999,
        "oldPrice": 2799,
        "badge": "Artisan",
        "rating": "★★★★★ (4.9)",
        "image": "https://images.unsplash.com/photo-1581783898377-1c85bf937427?auto=format&fit=crop&w=600&q=80",
    },
)
PRODUCTS_BY_ID = {product["id"]: product for product in PRODUCTS}
COUPON_DISCOUNTS = {"RB10": 10}


class OrderValidationError(ValueError):
    pass


def initialize_database(database_path=DATABASE_PATH):
    with closing(sqlite3.connect(database_path)) as connection:
        with connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_ref TEXT NOT NULL UNIQUE,
                    items_json TEXT NOT NULL,
                    subtotal INTEGER NOT NULL DEFAULT 0 CHECK (subtotal >= 0),
                    discount INTEGER NOT NULL DEFAULT 0 CHECK (discount >= 0),
                    coupon_code TEXT,
                    total INTEGER NOT NULL CHECK (total > 0),
                    created_at TEXT NOT NULL
                )
                """
            )
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(orders)")
            }
            if "subtotal" not in columns:
                connection.execute(
                    "ALTER TABLE orders ADD COLUMN subtotal INTEGER NOT NULL DEFAULT 0"
                )
            if "discount" not in columns:
                connection.execute(
                    "ALTER TABLE orders ADD COLUMN discount INTEGER NOT NULL DEFAULT 0"
                )
            if "coupon_code" not in columns:
                connection.execute("ALTER TABLE orders ADD COLUMN coupon_code TEXT")
            connection.execute("UPDATE orders SET subtotal = total WHERE subtotal = 0")


def create_order(items, database_path=DATABASE_PATH, coupon_code=None):
    if not isinstance(items, list) or not items or len(items) > 50:
        raise OrderValidationError("Add between 1 and 50 different products to your order.")

    if coupon_code is None or coupon_code == "":
        normalized_coupon = None
    elif isinstance(coupon_code, str):
        normalized_coupon = coupon_code.strip().upper()
        if normalized_coupon not in COUPON_DISCOUNTS:
            raise OrderValidationError("This coupon code is not valid.")
    else:
        raise OrderValidationError("Coupon code must be text.")

    order_lines = []
    seen_product_ids = set()
    subtotal = 0

    for item in items:
        if not isinstance(item, dict):
            raise OrderValidationError("Each order item must include a product and quantity.")

        product_id = item.get("productId")
        quantity = item.get("quantity")
        if (
            isinstance(product_id, bool)
            or not isinstance(product_id, int)
            or product_id not in PRODUCTS_BY_ID
        ):
            raise OrderValidationError("An order contains an unknown product.")
        if product_id in seen_product_ids:
            raise OrderValidationError("Each product can only appear once in an order.")
        if isinstance(quantity, bool) or not isinstance(quantity, int) or not 1 <= quantity <= 99:
            raise OrderValidationError("Product quantities must be whole numbers from 1 to 99.")

        seen_product_ids.add(product_id)
        product = PRODUCTS_BY_ID[product_id]
        line_total = product["price"] * quantity
        subtotal += line_total
        order_lines.append(
            {
                "productId": product_id,
                "name": product["name"],
                "quantity": quantity,
                "unitPrice": product["price"],
                "lineTotal": line_total,
            }
        )

    discount = 0
    if normalized_coupon:
        discount = subtotal * COUPON_DISCOUNTS[normalized_coupon] // 100
    total = subtotal - discount

    order_ref = secrets.token_hex(6).upper()
    created_at = datetime.now(timezone.utc).isoformat()
    with closing(sqlite3.connect(database_path)) as connection:
        with connection:
            connection.execute(
                """
                INSERT INTO orders (
                    order_ref, items_json, subtotal, discount, coupon_code, total, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_ref,
                    json.dumps(order_lines),
                    subtotal,
                    discount,
                    normalized_coupon,
                    total,
                    created_at,
                ),
            )

    return {
        "orderRef": order_ref,
        "subtotal": subtotal,
        "discount": discount,
        "couponCode": normalized_coupon,
        "total": total,
        "createdAt": created_at,
    }


class StoreRequestHandler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/products":
            self.send_json(200, {"products": PRODUCTS})
            return
        if path in ("/", "/index.html"):
            page = (BASE_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)
            return
        self.send_json(404, {"error": "Not found."})

    def do_POST(self):
        if urlparse(self.path).path != "/api/orders":
            self.send_json(404, {"error": "Not found."})
            return

        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"error": "Send the order as JSON."})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "Invalid request length."})
            return
        if not 0 < content_length <= MAX_REQUEST_BYTES:
            self.send_json(413, {"error": "Order request is empty or too large."})
            return

        try:
            payload = json.loads(self.rfile.read(content_length))
            if not isinstance(payload, dict):
                raise OrderValidationError("Order details must be a JSON object.")
            result = create_order(
                payload.get("items"),
                DATABASE_PATH,
                payload.get("couponCode"),
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.send_json(400, {"error": "Order details must contain valid JSON."})
            return
        except OrderValidationError as error:
            self.send_json(400, {"error": str(error)})
            return
        except sqlite3.Error:
            logging.exception("Could not save an order")
            self.send_json(500, {"error": "The order could not be saved. Please try again."})
            return

        self.send_json(201, result)


def main():
    initialize_database()
    host = os.environ.get("RBVERMAS_HOST", "127.0.0.1")
    port = int(os.environ.get("RBVERMAS_PORT", "8000"))
    server = ThreadingHTTPServer((host, port), StoreRequestHandler)
    print(f"RB Verma's store is running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping RB Verma's store.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
