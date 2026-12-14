"""Telegram bot adapter for TokoKecil (standard library only).

Run with a real bot token from @BotFather:

    TELEGRAM_BOT_TOKEN=... SELLER_ID=<your telegram user id> \
        python3 -m app.bot

No token? Use the offline demo instead:  python3 -m app.demo

Buyer flow : /start → catalog buttons → cart → checkout (QRIS/transfer
             manual) → «Saya sudah bayar»
Seller flow: /jual (panel) → /tambah Nama|Harga|Stok → /order →
             confirm payment → ship. Only SELLER_ID can use seller commands.
"""
from __future__ import annotations

import json
import os
import urllib.request

from .seed import seed_shop
from .store import Shop, ShopError, rupiah

API = "https://api.telegram.org/bot{token}/{method}"


class Telegram:
    def __init__(self, token):
        self.token = token

    def call(self, method, **params):
        req = urllib.request.Request(
            API.format(token=self.token, method=method),
            data=json.dumps(params).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=35) as resp:
            return json.loads(resp.read()).get("result")

    def send(self, chat_id, text, keyboard=None):
        params = {"chat_id": chat_id, "text": text}
        if keyboard:
            params["reply_markup"] = {"inline_keyboard": keyboard}
        return self.call("sendMessage", **params)


def btn(text, data):
    return {"text": text, "callback_data": data}


def catalog_keyboard(shop):
    rows = [[btn(p.label(), f"add:{p.id}")] for p in shop.catalog() if p.stock > 0]
    rows.append([btn("🧺 Lihat keranjang", "cart")])
    return rows


def handle_text(shop, user_id, name, text):
    """Return (reply_text, keyboard) for a plain message. Pure = testable."""
    text = (text or "").strip()
    cmd = text.split()[0].lower() if text else ""
    try:
        if cmd in ("/start", "/katalog", "/menu"):
            return (f"Selamat datang di {shop.name}! 🎄\n"
                    "Pilih produk untuk masuk keranjang:",
                    catalog_keyboard(shop))
        if cmd == "/keranjang":
            return shop.cart_text(user_id), [
                [btn("✅ Checkout QRIS", "checkout:qris"),
                 btn("🏦 Checkout transfer", "checkout:transfer")],
                [btn("🛍️ Lanjut belanja", "catalog")]]
        if cmd == "/bayar":
            parts = text.split()
            if len(parts) < 2 or not parts[1].isdigit():
                return "Format: /bayar <nomor order>", None
            order = shop.mark_paid_by_buyer(int(parts[1]), user_id)
            return (f"Terima kasih! Order #{order.id} menunggu konfirmasi "
                    "penjual. 🙏", None)
        # ----- seller only -----
        if cmd in ("/jual", "/tambah", "/order", "/konfirmasi", "/kirim",
                   "/laporan"):
            if not shop.is_seller(user_id):
                return "Menu ini khusus penjual toko ini.", None
            if cmd == "/jual":
                s = shop.sales_summary()
                return (f"🏪 Panel penjual {shop.name}\n"
                        f"Order masuk: {s['total_orders']} • "
                        f"sudah dibayar: {s['paid_orders']}\n"
                        f"Omzet terkonfirmasi: {rupiah(s['revenue'])}\n"
                        f"Menunggu konfirmasi: {s['waiting_confirmation']}\n\n"
                        "Perintah:\n"
                        "/tambah Nama|Harga|Stok|Deskripsi\n"
                        "/order — lihat order terbaru\n"
                        "/konfirmasi <id> — pembayaran diterima\n"
                        "/kirim <id> — order dikirim", None)
            if cmd == "/tambah":
                payload = text[len("/tambah"):].strip()
                parts = [p.strip() for p in payload.split("|")]
                if len(parts) < 3:
                    return "Format: /tambah Nama|Harga|Stok|Deskripsi", None
                prod = shop.add_product(parts[0], int(parts[1]),
                                        int(parts[2]),
                                        parts[3] if len(parts) > 3 else "")
                return f"✅ Produk ditambah: {prod.label()}", None
            if cmd == "/order":
                orders = shop.list_orders()[:10]
                if not orders:
                    return "Belum ada order.", None
                return "\n\n".join(o.summary() for o in orders), None
            if cmd == "/konfirmasi":
                order = shop.confirm_payment(int(text.split()[1]))
                return f"✅ Order #{order.id} dikonfirmasi dibayar.", None
            if cmd == "/kirim":
                order = shop.ship_order(int(text.split()[1]))
                return f"📦 Order #{order.id} ditandai dikirim.", None
            if cmd == "/laporan":
                s = shop.sales_summary()
                return (f"Omzet terkonfirmasi: {rupiah(s['revenue'])} "
                        f"dari {s['paid_orders']} order.", None)
        return ("Perintah tidak dikenal. Ketik /start untuk lihat katalog.",
                None)
    except (ShopError, ValueError, IndexError) as e:
        return f"⚠️ {e}", None


def handle_callback(shop, user_id, name, data):
    """Return (reply_text, keyboard) for an inline-button tap. Pure."""
    try:
        if data == "catalog":
            return f"Katalog {shop.name}:", catalog_keyboard(shop)
        if data.startswith("add:"):
            prod = shop.add_to_cart(user_id, int(data[4:]))
            p = shop.get_product(prod.product_id)
            return (f"✅ {p.name} masuk keranjang.\n"
                    + shop.cart_text(user_id),
                    [[btn("🧺 Keranjang & checkout", "cart")],
                     [btn("🛍️ Lanjut belanja", "catalog")]])
        if data == "cart":
            return handle_text(shop, user_id, name, "/keranjang")
        if data.startswith("checkout:"):
            method = data.split(":", 1)[1]
            order = shop.checkout(user_id, name, method)
            return shop.payment_instructions(order), [
                [btn("✅ Saya sudah bayar", f"paid:{order.id}")]]
        if data.startswith("paid:"):
            order = shop.mark_paid_by_buyer(int(data[5:]), user_id)
            return (f"Terima kasih! Order #{order.id} menunggu konfirmasi "
                    "penjual. 🙏", None)
        return "Tombol tidak dikenal.", None
    except (ShopError, ValueError) as e:
        return f"⚠️ {e}", None


def main():
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN belum diisi. Untuk demo tanpa token: "
            "python3 -m app.demo")
    shop = Shop(
        name=os.environ.get("SHOP_NAME", "TokoKecil"),
        owner_id=int(os.environ["SELLER_ID"]) if os.environ.get("SELLER_ID") else None,
        qris_info=os.environ.get("QRIS_INFO", ""),
        bank_info=os.environ.get("BANK_INFO", ""),
        db_path=os.environ.get("SHOP_DB", "shop.json"),
    )
    seed_shop(shop)  # example catalog only when empty
    tg = Telegram(token)
    print(f"{shop.name} jalan. Ctrl+C untuk berhenti.")
    offset = None
    while True:
        params = {"timeout": 30}
        if offset is not None:
            params["offset"] = offset
        for update in tg.call("getUpdates", **params) or []:
            offset = update["update_id"] + 1
            if "message" in update:
                m = update["message"]
                user = m.get("from", {})
                reply, kb = handle_text(
                    shop, user.get("id"), user.get("first_name", "Pembeli"),
                    m.get("text", ""))
                tg.send(m["chat"]["id"], reply, kb)
            elif "callback_query" in update:
                cq = update["callback_query"]
                user = cq.get("from", {})
                reply, kb = handle_callback(
                    shop, user.get("id"), user.get("first_name", "Pembeli"),
                    cq.get("data", ""))
                tg.call("answerCallbackQuery", callback_query_id=cq["id"])
                tg.send(cq["message"]["chat"]["id"], reply, kb)


if __name__ == "__main__":
    main()
