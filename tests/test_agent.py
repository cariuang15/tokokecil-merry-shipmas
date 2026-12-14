"""Tests for the Fetch.ai shop-agent layer (app/agent.py)."""
import os
import unittest
from unittest import mock

from app.agent import (AgentverseAdapter, AsiOneAdapter, NotConfigured,
                       ShopAgent, agent_status)
from app.seed import demo_shop

BUYER, SELLER, STRANGER = 111, 999, 555


class ShopAgentTest(unittest.TestCase):
    def setUp(self):
        self.shop = demo_shop()
        self.agent = ShopAgent(self.shop)

    def msg(self, **kw):
        base = {"user_id": BUYER, "user_name": "Rina"}
        base.update(kw)
        return self.agent.handle(base)

    def test_catalog_intent(self):
        res = self.msg(intent="catalog")
        self.assertTrue(res["ok"])
        self.assertEqual(len(res["data"]["products"]), 6)
        self.assertIn("Keripik", res["reply"])

    def test_full_buyer_flow_structured(self):
        res = self.msg(intent="add_to_cart",
                       params={"product_id": 1, "qty": 1})
        self.assertTrue(res["ok"])
        self.assertEqual(res["data"]["cart_total"], 18000)
        res = self.msg(intent="add_to_cart",
                       params={"product_id": 2, "qty": 2})
        self.assertEqual(res["data"]["cart_total"], 108000)
        res = self.msg(intent="cart")
        self.assertEqual(len(res["data"]["items"]), 2)
        res = self.msg(intent="checkout",
                       params={"payment_method": "qris"})
        self.assertTrue(res["ok"])
        order = res["data"]["order"]
        self.assertEqual(order["total"], 108000)
        self.assertEqual(order["status"], "menunggu_pembayaran")
        res = self.msg(intent="mark_paid", params={"order_id": order["id"]})
        self.assertTrue(res["ok"])
        self.assertEqual(res["data"]["order"]["status"],
                         "menunggu_konfirmasi_penjual")
        res = self.msg(intent="order_status",
                       params={"order_id": order["id"]})
        self.assertTrue(res["ok"])

    def test_text_intent_parsing(self):
        res = self.msg(text="halo, jual apa saja?")
        self.assertEqual(res["intent"], "catalog")
        res = self.msg(text="tambah keripik")
        self.assertEqual(res["intent"], "add_to_cart")
        self.assertTrue(res["ok"])
        res = self.msg(text="checkout transfer")
        self.assertEqual(res["intent"], "checkout")
        self.assertTrue(res["ok"])
        self.assertEqual(res["data"]["order"]["payment_method"], "transfer")
        oid = res["data"]["order"]["id"]
        res = self.msg(text=f"saya sudah bayar order {oid}")
        self.assertEqual(res["intent"], "mark_paid")
        self.assertTrue(res["ok"])

    def test_errors_are_structured_not_raised(self):
        res = self.msg(intent="checkout")  # empty cart
        self.assertFalse(res["ok"])
        res = self.msg(intent="add_to_cart", params={"product_id": 999})
        self.assertFalse(res["ok"])
        res = self.agent.handle("bukan dict")
        self.assertFalse(res["ok"])
        res = self.msg(intent="ngawur")
        self.assertTrue(res["ok"])  # falls back to help
        self.assertEqual(res["intent"], "help")

    def test_order_status_privacy(self):
        self.msg(intent="add_to_cart", params={"product_id": 1})
        oid = self.msg(intent="checkout")["data"]["order"]["id"]
        res = self.agent.handle({"intent": "order_status",
                                 "user_id": STRANGER, "user_name": "X",
                                 "params": {"order_id": oid}})
        self.assertFalse(res["ok"])
        # seller may see it
        res = self.agent.handle({"intent": "order_status",
                                 "user_id": SELLER, "user_name": "Sari",
                                 "params": {"order_id": oid}})
        self.assertTrue(res["ok"])

    def test_seller_summary_locked_to_owner(self):
        res = self.msg(intent="seller_summary")
        self.assertFalse(res["ok"])
        res = self.agent.handle({"intent": "seller_summary",
                                 "user_id": SELLER, "user_name": "Sari"})
        self.assertTrue(res["ok"])
        self.assertIn("summary", res["data"])


class AdapterTest(unittest.TestCase):
    def setUp(self):
        self.agent = ShopAgent(demo_shop())

    def test_offline_fallback_without_keys(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            asi = AsiOneAdapter(self.agent)
            av = AgentverseAdapter(self.agent)
            self.assertFalse(asi.configured)
            self.assertEqual(asi.status()["mode"], "offline-demo")
            self.assertFalse(av.configured)
            with self.assertRaises(NotConfigured):
                asi.send({"intent": "catalog"})
            with self.assertRaises(NotConfigured):
                av.register()
            status = agent_status(self.agent.shop)
            self.assertEqual(status["asi_one"]["mode"], "offline-demo")
            self.assertEqual(status["agentverse"]["mode"], "offline-demo")

    def test_configured_when_env_present(self):
        asi = AsiOneAdapter(self.agent, api_key="test-placeholder")
        self.assertTrue(asi.configured)
        res = asi.send({"intent": "catalog", "user_id": BUYER,
                        "user_name": "Rina"})
        self.assertTrue(res["ok"])
        av = AgentverseAdapter(self.agent, api_key="k", address="agent1q...")
        self.assertTrue(av.configured)
        self.assertEqual(av.register()["mode"], "live")


if __name__ == "__main__":
    unittest.main()
