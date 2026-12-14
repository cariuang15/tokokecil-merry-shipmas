"""Smoke + unit tests. Run: python3 -m unittest discover -s tests -v"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.bot import handle_callback, handle_text
from app.seed import demo_shop
from app.store import (STATUS_DIBAYAR, STATUS_DIKIRIM,
                       STATUS_MENUNGGU_KONFIRMASI, Shop, ShopError, rupiah)

BUYER, SELLER = 111, 999


class TestShop(unittest.TestCase):
    def setUp(self):
        self.shop = demo_shop()

    def test_rupiah_format(self):
        self.assertEqual(rupiah(25000), "Rp25.000")
        self.assertEqual(rupiah(1000000), "Rp1.000.000")

    def test_seed_catalog(self):
        self.assertEqual(len(self.shop.catalog()), 6)

    def test_cart_and_checkout_qris(self):
        self.shop.add_to_cart(BUYER, 1)          # keripik 18.000
        self.shop.add_to_cart(BUYER, 2, qty=2)   # kopi 45.000 x2
        self.assertEqual(self.shop.cart_total(BUYER), 108000)
        stock_before = self.shop.get_product(2).stock
        order = self.shop.checkout(BUYER, "Rina", "qris")
        self.assertEqual(order.total, 108000)
        self.assertEqual(self.shop.get_product(2).stock, stock_before - 2)
        self.assertEqual(self.shop.cart(BUYER), [])  # cart cleared
        self.assertIn("QRIS", self.shop.payment_instructions(order))

    def test_stock_guard(self):
        with self.assertRaises(ShopError):
            self.shop.add_to_cart(BUYER, 4, qty=999)  # madu stok 12

    def test_empty_checkout_rejected(self):
        with self.assertRaises(ShopError):
            self.shop.checkout(BUYER, "Rina", "qris")

    def test_full_order_lifecycle(self):
        self.shop.add_to_cart(BUYER, 3)
        order = self.shop.checkout(BUYER, "Rina", "transfer")
        self.shop.mark_paid_by_buyer(order.id, BUYER)
        self.assertEqual(order.status, STATUS_MENUNGGU_KONFIRMASI)
        self.shop.confirm_payment(order.id)
        self.assertEqual(order.status, STATUS_DIBAYAR)
        self.shop.ship_order(order.id)
        self.assertEqual(order.status, STATUS_DIKIRIM)
        self.shop.complete_order(order.id)
        self.assertEqual(self.shop.sales_summary()["revenue"], 22000)

    def test_cancel_restores_stock(self):
        before = self.shop.get_product(1).stock
        self.shop.add_to_cart(BUYER, 1, qty=3)
        order = self.shop.checkout(BUYER, "Rina", "qris")
        self.shop.cancel_order(order.id)
        self.assertEqual(self.shop.get_product(1).stock, before)

    def test_buyer_cannot_mark_others_order(self):
        self.shop.add_to_cart(BUYER, 1)
        order = self.shop.checkout(BUYER, "Rina", "qris")
        with self.assertRaises(ShopError):
            self.shop.mark_paid_by_buyer(order.id, 222)

    def test_seller_add_product_and_permissions(self):
        reply, _ = handle_text(self.shop, BUYER, "Rina", "/jual")
        self.assertIn("khusus penjual", reply)
        reply, _ = handle_text(
            self.shop, SELLER, "Sari", "/tambah Tempe|15000|10|Enak")
        self.assertIn("ditambah", reply)
        self.assertEqual(len(self.shop.catalog()), 7)

    def test_bot_callback_flow(self):
        reply, kb = handle_text(self.shop, BUYER, "Rina", "/start")
        self.assertTrue(kb)
        reply, _ = handle_callback(self.shop, BUYER, "Rina", "add:1")
        self.assertIn("masuk keranjang", reply)
        reply, _ = handle_callback(self.shop, BUYER, "Rina", "checkout:qris")
        self.assertIn("Order #", reply)

    def test_persistence_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "shop.json")
            shop = Shop(name="Uji", owner_id=1, db_path=path)
            shop.add_product("Produk A", 10000, 5)
            shop.add_to_cart(BUYER, 1)
            order = shop.checkout(BUYER, "Rina", "qris")
            reloaded = Shop(name="Uji", owner_id=1, db_path=path)
            self.assertEqual(len(reloaded.catalog()), 1)
            self.assertEqual(reloaded.get_order(order.id).total, 10000)
            self.assertEqual(reloaded.get_product(1).stock, 4)


if __name__ == "__main__":
    unittest.main()
