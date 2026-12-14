"""Seed data: a fictional small Indonesian snack & coffee seller.

Used by the offline demo and by the bot's first run (only when the
catalog is empty), so judges can see a working shop immediately.
All names/prices are examples — not a real business.
"""
from .store import Shop

SEED_PRODUCTS = [
    # name, price (Rp), stock, description, emoji
    ("Keripik Singkong Balado 250g", 18000, 40,
     "Pedas manis, renyah, dibuat dari singkong pilihan.", "🌶️"),
    ("Kopi Robusta Lampung 200g", 45000, 25,
     "Biji kopi sangrai medium, siap giling.", "☕"),
    ("Sambal Bawang Botol 150ml", 22000, 60,
     "Sambal rumahan tanpa pengawet.", "🧄"),
    ("Madu Hutan Sumbawa 350ml", 85000, 12,
     "Madu murni dari peternak lokal.", "🍯"),
    ("Batik Tulis Mini Pouch", 35000, 18,
     "Pouch batik tulis, cocok buat hadiah.", "👝"),
    ("Gula Aren Organik 500g", 28000, 30,
     "Gula aren asli, manisnya pas untuk kopi.", "🍬"),
]


def seed_shop(shop: Shop) -> Shop:
    if shop.catalog():
        return shop  # never overwrite a real catalog
    for name, price, stock, desc, emoji in SEED_PRODUCTS:
        shop.add_product(name, price, stock, desc, emoji)
    return shop


def demo_shop() -> Shop:
    """A ready-to-demo shop with example payment instructions."""
    shop = Shop(
        name="Dapur Sari — Camilan & Kopi",
        owner_id=999,  # demo seller id
        qris_info="QRIS Dapur Sari: pindai kode QR dari penjual "
                  "(contoh demo, bukan QR asli).",
        bank_info="Transfer BCA 1234567890 a.n. Sari (contoh demo).",
    )
    return seed_shop(shop)
