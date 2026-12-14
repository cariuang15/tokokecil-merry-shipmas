"""Offline demo — no Telegram token, no network.

Simulates a full buyer + seller conversation in the terminal:

    python3 -m app.demo
"""
from .bot import handle_callback, handle_text
from .seed import demo_shop

BUYER, SELLER = 111, 999


def say(who, text):
    print(f"\n{who}: {text}")


def main():
    shop = demo_shop()
    print(f"=== DEMO {shop.name} (tanpa token, tanpa internet) ===")

    say("Pembeli (Rina)", "/start")
    reply, kb = handle_text(shop, BUYER, "Rina", "/start")
    say("Bot", reply)
    for row in kb:
        print("   [", " ] [ ".join(b["text"] for b in row), "]")

    say("Pembeli (Rina)", "klik Keripik Singkong + Kopi Robusta")
    for pid in (1, 2, 2):
        reply, _ = handle_callback(shop, BUYER, "Rina", f"add:{pid}")
    say("Bot", reply)

    say("Pembeli (Rina)", "klik Checkout QRIS")
    reply, _ = handle_callback(shop, BUYER, "Rina", "checkout:qris")
    say("Bot", reply)

    order_id = shop.list_orders()[0].id
    say("Pembeli (Rina)", "klik «Saya sudah bayar»")
    reply, _ = handle_callback(shop, BUYER, "Rina", f"paid:{order_id}")
    say("Bot", reply)

    say("Penjual (Sari)", "/jual")
    reply, _ = handle_text(shop, SELLER, "Sari", "/jual")
    say("Bot", reply)

    say("Penjual (Sari)", f"/konfirmasi {order_id} lalu /kirim {order_id}")
    say("Bot", handle_text(shop, SELLER, "Sari", f"/konfirmasi {order_id}")[0])
    say("Bot", handle_text(shop, SELLER, "Sari", f"/kirim {order_id}")[0])

    say("Penjual (Sari)", "/tambah Keripik Tempe 200g|15000|50|Gurih dan renyah")
    say("Bot", handle_text(
        shop, SELLER, "Sari",
        "/tambah Keripik Tempe 200g|15000|50|Gurih dan renyah")[0])

    print("\n=== Demo selesai: katalog → keranjang → checkout QRIS manual "
          "→ konfirmasi penjual → kirim. ===")


if __name__ == "__main__":
    main()
