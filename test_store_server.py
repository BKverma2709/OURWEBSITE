import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from store_server import (
    OrderValidationError,
    PRODUCTS,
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
            order_ref, items_json, total = connection.execute(
                "SELECT order_ref, items_json, total FROM orders"
            ).fetchone()

        self.assertEqual(order_ref, result["orderRef"])
        self.assertEqual(total, result["total"])
        self.assertEqual(json.loads(items_json)[0]["unitPrice"], PRODUCTS[0]["price"])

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


if __name__ == "__main__":
    unittest.main()
