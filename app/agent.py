"""Shop agent layer for the Fetch.ai "Agents That Ship" challenge.

TokoKecil's core (app/store.py) is transport-agnostic. This module wraps
it as an *agent*: it speaks a small structured chat protocol — one JSON
message in, one JSON message out — so the same shop can be driven by

  * the Telegram bot (app/bot.py),
  * an ASI:One personal AI acting for the buyer/seller, or
  * an Agentverse-hosted agent other agents can discover and message.

Honest scope: the agent logic below is complete and runs fully offline
(`python3 -m app.agent` demos it). The ASI:One / Agentverse *network*
adapters at the bottom are thin integration points: they read credentials
from environment variables and, when those are empty, report
"offline" instead of pretending to be connected. Fill in the two marked
TODOs with the current ASI:One / Agentverse API details at deploy time;
no endpoint or payload shape is invented here.
"""
from __future__ import annotations

import json
import os
import re

from .seed import demo_shop
from .store import Shop, ShopError, rupiah

# ---------------------------------------------------------------- protocol
# Request:  {"intent": "...", "user_id": 111, "user_name": "Rina",
#            "params": {...}}          ("text" may replace "intent")
# Response: {"ok": true/false, "intent": "...", "reply": "human text",
#            "data": {...structured payload...}}
#
# Intents: catalog, add_to_cart, cart, checkout, mark_paid,
#          order_status, seller_summary, help

INTENTS = ("catalog", "add_to_cart", "cart", "checkout", "mark_paid",
           "order_status", "seller_summary", "help")


def _product_data(p):
    return {"id": p.id, "name": p.name, "price": p.price,
            "stock": p.stock, "description": p.description}


def _order_data(o):
    return {"id": o.id, "buyer_name": o.buyer_name, "items": o.items,
            "total": o.total, "status": o.status,
            "payment_method": o.payment_method}


class ShopAgent:
    """A structured-message agent fronting one seller's Shop."""

    def __init__(self, shop: Shop):
        self.shop = shop

    # -- entry point ------------------------------------------------------
    def handle(self, message: dict) -> dict:
        """Handle one structured message; always returns a dict."""
        if not isinstance(message, dict):
            return self._err("help", "Pesan harus berupa objek JSON.")
        intent = (message.get("intent") or "").strip().lower()
        params = dict(message.get("params") or {})
        if not intent and message.get("text"):
            intent, parsed = self.parse_text(str(message["text"]))
            params = {**parsed, **params}
        user_id = message.get("user_id", 0)
        user_name = message.get("user_name", "Pembeli")
        try:
            handler = getattr(self, f"_do_{intent}", None)
            if handler is None:
                return self._do_help(user_id, user_name, params)
            return handler(user_id, user_name, params)
        except ShopError as e:
            return self._err(intent or "help", str(e))
        except (TypeError, ValueError):
            return self._err(intent or "help",
                             "Parameter pesan tidak lengkap/salah.")

    # -- tiny keyword intent parser (ID + EN), for chat front ends --------
    def parse_text(self, text: str):
        t = text.strip().lower()
        m = re.search(r"(?:order|pesanan)\s*#?(\d+)", t)
        if any(k in t for k in ("sudah bayar", "sudah transfer", "paid")):
            return "mark_paid", ({"order_id": int(m.group(1))} if m else {})
        if any(k in t for k in ("status", "cek order", "cek pesanan")):
            return "order_status", ({"order_id": int(m.group(1))} if m else {})
        if any(k in t for k in ("checkout", "bayar", "beli sekarang")):
            method = "transfer" if "transfer" in t else "qris"
            return "checkout", {"payment_method": method}
        if any(k in t for k in ("keranjang", "cart")):
            return "cart", {}
        if any(k in t for k in ("tambah", "masukkan", "add")):
            # match a catalog product mentioned by name
            for p in self.shop.catalog():
                first = p.name.lower().split()[0]
                if first in t or p.name.lower() in t:
                    qty = re.search(r"(\d+)\s*(?:x|pcs|buah)?\s*$", t)
                    return "add_to_cart", {
                        "product_id": p.id,
                        "qty": int(qty.group(1)) if qty else 1}
            return "catalog", {}
        if any(k in t for k in ("katalog", "catalog", "menu", "produk",
                                "jual apa", "list")):
            return "catalog", {}
        if any(k in t for k in ("omzet", "penjualan", "laporan", "summary")):
            return "seller_summary", {}
        return "help", {}

    # -- intents ----------------------------------------------------------
    def _ok(self, intent, reply, data=None):
        return {"ok": True, "intent": intent, "reply": reply,
                "data": data or {}}

    def _err(self, intent, reply):
        return {"ok": False, "intent": intent, "reply": reply, "data": {}}

    def _do_help(self, user_id, user_name, params):
        return self._ok(
            "help",
            f"Halo {user_name}! Saya agen toko {self.shop.name}. "
            "Minta katalog, tambah produk ke keranjang, checkout "
            "QRIS/transfer, atau cek status order.",
            {"intents": list(INTENTS), "shop": self.shop.name})

    def _do_catalog(self, user_id, user_name, params):
        products = self.shop.catalog()
        lines = [f"🛍️ Katalog {self.shop.name}:"]
        lines += [f"{p.id}. {p.label()}" for p in products]
        return self._ok("catalog", "\n".join(lines),
                        {"products": [_product_data(p) for p in products]})

    def _do_add_to_cart(self, user_id, user_name, params):
        item = self.shop.add_to_cart(user_id, params["product_id"],
                                     params.get("qty", 1))
        p = self.shop.get_product(item.product_id)
        return self._ok(
            "add_to_cart",
            f"✅ {p.name} x{item.qty} masuk keranjang. "
            f"Total sementara {rupiah(self.shop.cart_total(user_id))}.",
            {"product_id": p.id, "qty_in_cart": item.qty,
             "cart_total": self.shop.cart_total(user_id)})

    def _do_cart(self, user_id, user_name, params):
        items = [{"product_id": i.product_id,
                  "name": self.shop.get_product(i.product_id).name,
                  "qty": i.qty} for i in self.shop.cart(user_id)]
        return self._ok("cart", self.shop.cart_text(user_id),
                        {"items": items,
                         "cart_total": self.shop.cart_total(user_id)})

    def _do_checkout(self, user_id, user_name, params):
        order = self.shop.checkout(
            user_id, user_name,
            payment_method=params.get("payment_method", "qris"),
            note=params.get("note", ""))
        return self._ok("checkout",
                        self.shop.payment_instructions(order),
                        {"order": _order_data(order)})

    def _do_mark_paid(self, user_id, user_name, params):
        order = self.shop.mark_paid_by_buyer(params["order_id"], user_id)
        return self._ok(
            "mark_paid",
            f"🙏 Terima kasih! Order #{order.id} menunggu konfirmasi "
            "penjual.",
            {"order": _order_data(order)})

    def _do_order_status(self, user_id, user_name, params):
        order = self.shop.get_order(params["order_id"])
        if not self.shop.is_seller(user_id) and order.buyer_id != int(user_id):
            return self._err("order_status", "Order ini bukan milikmu.")
        return self._ok("order_status", order.summary(),
                        {"order": _order_data(order)})

    def _do_seller_summary(self, user_id, user_name, params):
        if not self.shop.is_seller(user_id):
            return self._err("seller_summary",
                             "Laporan penjualan hanya untuk pemilik toko.")
        s = self.shop.sales_summary()
        return self._ok(
            "seller_summary",
            f"📊 {self.shop.name}: {s['total_orders']} order, "
            f"{s['paid_orders']} terbayar, omzet {rupiah(s['revenue'])}, "
            f"{s['waiting_confirmation']} menunggu konfirmasi.",
            {"summary": s})


# ------------------------------------------------- ASI:One / Agentverse
# Thin integration points. Credentials come from the environment only;
# nothing secret is stored in code. With no credentials the adapters
# report offline mode and the agent keeps working locally (demo/tests).

class NotConfigured(Exception):
    pass


class AsiOneAdapter:
    """Bridge to ASI:One (the buyer's/seller's personal AI).

    TODO at deploy time: set ASI_ONE_API_KEY from the ASI:One account,
    then implement send() against the current ASI:One API docs so the
    personal AI can forward structured shop messages to ShopAgent and
    read the replies. Until then this only reports configuration state.
    """

    def __init__(self, agent: ShopAgent, api_key=None):
        self.agent = agent
        self.api_key = api_key if api_key is not None else os.environ.get(
            "ASI_ONE_API_KEY", "")

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def status(self) -> dict:
        return {"service": "ASI:One", "configured": self.configured,
                "mode": "live" if self.configured else "offline-demo"}

    def send(self, message: dict) -> dict:
        if not self.configured:
            raise NotConfigured(
                "ASI_ONE_API_KEY belum diisi — agen jalan mode offline.")
        # TODO: call ASI:One API here (see class docstring), then:
        return self.agent.handle(message)


class AgentverseAdapter:
    """Bridge to Agentverse (hosting/discovery for Fetch.ai agents).

    TODO at deploy time: create the agent on Agentverse, set
    AGENTVERSE_API_KEY and AGENTVERSE_AGENT_ADDRESS, and register
    ShopAgent.handle as the message handler using the current
    Agentverse/uAgents docs. Until then this only reports state.
    """

    def __init__(self, agent: ShopAgent, api_key=None, address=None):
        self.agent = agent
        self.api_key = api_key if api_key is not None else os.environ.get(
            "AGENTVERSE_API_KEY", "")
        self.address = address if address is not None else os.environ.get(
            "AGENTVERSE_AGENT_ADDRESS", "")

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.address)

    def status(self) -> dict:
        return {"service": "Agentverse", "configured": self.configured,
                "mode": "live" if self.configured else "offline-demo",
                "address": self.address or None}

    def register(self):
        if not self.configured:
            raise NotConfigured(
                "AGENTVERSE_API_KEY / AGENTVERSE_AGENT_ADDRESS belum "
                "diisi — agen jalan mode offline.")
        # TODO: register self.agent.handle with Agentverse here.
        return self.status()


def agent_status(shop: Shop) -> dict:
    agent = ShopAgent(shop)
    return {"shop": shop.name,
            "asi_one": AsiOneAdapter(agent).status(),
            "agentverse": AgentverseAdapter(agent).status()}


# ------------------------------------------------------------------- demo
def main():
    """Offline agent demo: structured messages in, structured replies out."""
    shop = demo_shop()
    agent = ShopAgent(shop)
    print(f"=== AGEN TOKO {shop.name} (offline, tanpa API key) ===")
    print("Status integrasi:", json.dumps(agent_status(shop),
                                           ensure_ascii=False))
    script = [
        {"text": "halo, jual apa saja?", "user_id": 111,
         "user_name": "Rina"},
        {"text": "tambah keripik", "user_id": 111, "user_name": "Rina"},
        {"intent": "add_to_cart", "user_id": 111, "user_name": "Rina",
         "params": {"product_id": 2, "qty": 2}},
        {"text": "lihat keranjang", "user_id": 111, "user_name": "Rina"},
        {"text": "checkout qris", "user_id": 111, "user_name": "Rina"},
    ]
    order_id = None
    for msg in script:
        print("\n→", json.dumps(msg, ensure_ascii=False))
        res = agent.handle(msg)
        print("←", res["reply"])
        if res["intent"] == "checkout" and res["ok"]:
            order_id = res["data"]["order"]["id"]
    for msg in [
        {"text": f"saya sudah bayar order {order_id}", "user_id": 111,
         "user_name": "Rina"},
        {"text": f"status order {order_id}", "user_id": 111,
         "user_name": "Rina"},
        {"intent": "seller_summary", "user_id": 999,
         "user_name": "Sari"},
    ]:
        print("\n→", json.dumps(msg, ensure_ascii=False))
        print("←", agent.handle(msg)["reply"])
    print("\n=== Demo agen selesai: katalog → keranjang → checkout → "
          "bayar → status → laporan penjual. ===")


if __name__ == "__main__":
    main()
