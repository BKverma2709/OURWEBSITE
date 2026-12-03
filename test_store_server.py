import json
import sqlite3
import threading
import tempfile
import unittest
from contextlib import closing
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from store_server import (
    OrderValidationError,
    PRODUCTS,
    StoreRequestHandler,
    create_order,
    initialize_database,
)


class StoreOrderTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "test.sqlite3"
        initialize_database(self.database_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_order_uses_catalog_prices_and_persists_items(self):
        result = create_order(
            [{"productId": 1, "quantity": 2}],
            self.database_path,
        )

        self.assertEqual(result["total"], PRODUCTS[0]["price"] * 2)
        with closing(sqlite3.connect(self.database_path)) as connection:
            (
                order_ref,
                items_json,
                subtotal,
                discount,
                coupon_code,
                total,
            ) = connection.execute(
                """
                SELECT order_ref, items_json, subtotal, discount, coupon_code, total
                FROM orders
                """
            ).fetchone()

        self.assertEqual(order_ref, result["orderRef"])
        self.assertEqual(subtotal, result["subtotal"])
        self.assertEqual(discount, 0)
        self.assertIsNone(coupon_code)
        self.assertEqual(total, result["total"])
        self.assertEqual(json.loads(items_json)[0]["unitPrice"], PRODUCTS[0]["price"])

    def test_coupon_discount_is_calculated_and_persisted(self):
        result = create_order(
            [{"productId": 1, "quantity": 2}],
            self.database_path,
            " rb10 ",
        )
        subtotal = PRODUCTS[0]["price"] * 2
        expected_discount = subtotal * 10 // 100

        self.assertEqual(result["subtotal"], subtotal)
        self.assertEqual(result["discount"], expected_discount)
        self.assertEqual(result["couponCode"], "RB10")
        self.assertEqual(result["total"], subtotal - expected_discount)
        with closing(sqlite3.connect(self.database_path)) as connection:
            stored_discount, stored_coupon, stored_total = connection.execute(
                "SELECT discount, coupon_code, total FROM orders"
            ).fetchone()
        self.assertEqual(stored_discount, expected_discount)
        self.assertEqual(stored_coupon, "RB10")
        self.assertEqual(stored_total, result["total"])

    def test_invalid_coupon_is_rejected_without_saving_order(self):
        with self.assertRaises(OrderValidationError):
            create_order([{"productId": 1, "quantity": 1}], self.database_path, "UNKNOWN")

        with closing(sqlite3.connect(self.database_path)) as connection:
            count = connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        self.assertEqual(count, 0)

    def test_invalid_quantity_is_rejected_without_saving_order(self):
        with self.assertRaises(OrderValidationError):
            create_order([{"productId": 1, "quantity": 0}], self.database_path)

        with closing(sqlite3.connect(self.database_path)) as connection:
            count = connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        self.assertEqual(count, 0)

    def test_unknown_product_is_rejected(self):
        with self.assertRaises(OrderValidationError):
            create_order([{"productId": 999, "quantity": 1}], self.database_path)

    def test_duplicate_products_are_rejected(self):
        with self.assertRaises(OrderValidationError):
            create_order(
                [
                    {"productId": 1, "quantity": 1},
                    {"productId": 1, "quantity": 2},
                ],
                self.database_path,
            )

    def test_existing_order_table_is_upgraded(self):
        legacy_path = Path(self.temp_dir.name) / "legacy.sqlite3"
        with closing(sqlite3.connect(legacy_path)) as connection:
            connection.execute(
                """
                CREATE TABLE orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_ref TEXT NOT NULL UNIQUE,
                    items_json TEXT NOT NULL,
                    total INTEGER NOT NULL CHECK (total > 0),
                    created_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                INSERT INTO orders (order_ref, items_json, total, created_at)
                VALUES ('LEGACY1', '[]', 1000, '2026-01-01T00:00:00+00:00')
                """
            )
            connection.commit()

        initialize_database(legacy_path)

        with closing(sqlite3.connect(legacy_path)) as connection:
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(orders)")
            }
            subtotal = connection.execute(
                "SELECT subtotal FROM orders WHERE order_ref = 'LEGACY1'"
            ).fetchone()[0]
        self.assertTrue({"subtotal", "discount", "coupon_code"}.issubset(columns))
        self.assertEqual(subtotal, 1000)


class StoreApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "api.sqlite3"
        initialize_database(self.database_path)
        self.database_patch = patch("store_server.DATABASE_PATH", self.database_path)
        self.database_patch.start()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), StoreRequestHandler)
        self.server_thread = threading.Thread(target=self.server.serve_forever)
        self.server_thread.start()
        self.url = "http://127.0.0.1:{}/api/orders".format(self.server.server_port)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join()
        self.database_patch.stop()
        self.temp_dir.cleanup()

    def post_order(self, payload):
        request = Request(
            self.url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request) as response:
            return response.status, json.loads(response.read())

    def test_orders_endpoint_returns_authoritative_coupon_total(self):
        status, result = self.post_order(
            {"items": [{"productId": 1, "quantity": 1}], "couponCode": "rb10"}
        )

        self.assertEqual(status, 201)
        self.assertEqual(result["subtotal"], PRODUCTS[0]["price"])
        self.assertEqual(result["discount"], PRODUCTS[0]["price"] // 10)
        self.assertEqual(result["total"], result["subtotal"] - result["discount"])

    def test_orders_endpoint_rejects_unknown_coupon(self):
        request = Request(
            self.url,
            data=json.dumps(
                {"items": [{"productId": 1, "quantity": 1}], "couponCode": "NOPE"}
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as error:
            urlopen(request)
        self.assertEqual(error.exception.code, 400)
        try:
            self.assertIn("not valid", json.loads(error.exception.read())["error"])
        finally:
            error.exception.close()


if __name__ == "__main__":
    unittest.main()
