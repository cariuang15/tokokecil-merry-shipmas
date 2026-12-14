"""Core shop logic for TokoKecil — a Telegram shop for small Indonesian sellers.

Pure standard library. No network, no token needed: the same core powers
the Telegram bot (app/bot.py) and the offline demo (app/demo.py).
All user-facing strings are in Bahasa Indonesia.
"""
from __future__ import annotations

import itertools
import json
import os
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

# Order lifecycle (manual payment: buyer transfers / scans QRIS, seller confirms)
STATUS_MENUNGGU_BAYAR = "menunggu_pembayaran"
STATUS_MENUNGGU_KONFIRMASI = "menunggu_konfirmasi_penjual"
STATUS_DIBAYAR = "dibayar"
STATUS_DIKIRIM = "dikirim"
STATUS_SELESAI = "selesai"
STATUS_DIBATALKAN = "dibatalkan"


def rupiah(amount: int) -> str:
    """Format an integer amount as Indonesian Rupiah, e.g. Rp25.000."""
    return "Rp" + f"{int(amount):,}".replace(",", ".")


@dataclass
class Product:
    id: int
    name: str
    price: int  # rupiah, integer
    stock: int
    description: str = ""
    emoji: str = "🛍️"

    def label(self) -> str:
        return f"{self.emoji} {self.name} — {rupiah(self.price)} (stok {self.stock})"


@dataclass
class CartItem:
    product_id: int
    qty: int


@dataclass
class Order:
    id: int
    buyer_id: int
    buyer_name: str
    items: list  # list of dicts: product_id, name, price, qty
    total: int
    status: str = STATUS_MENUNGGU_BAYAR
    payment_method: str = ""  # "qris" | "transfer"
    note: str = ""
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )

    def summary(self) -> str:
        lines = [f"🧾 Order #{self.id} — {self.buyer_name}"]
        for it in self.items:
            lines.append(
                f"• {it['name']} x{it['qty']} = {rupiah(it['price'] * it['qty'])}"
            )
        lines.append(f"Total: {rupiah(self.total)}")
        lines.append(f"Status: {self.status.replace('_', ' ')}")
        if self.payment_method:
            lines.append(f"Bayar via: {self.payment_method.upper()}")
        return "\n".join(lines)


class ShopError(Exception):
    """User-facing error with an Indonesian message."""


class Shop:
    """One seller's shop: catalog, per-buyer carts, orders.

    Thread-safe enough for a single-process bot. Optionally persists to a
    JSON file (products + orders; carts stay in memory).
    """

    def __init__(self, name="TokoKecil", owner_id=None, qris_info="", bank_info="",
                 db_path=None):
        self.name = name
        self.owner_id = owner_id  # Telegram user id of the seller
        self.qris_info = qris_info or "QRIS: minta kode QR ke penjual"
        self.bank_info = bank_info or "Transfer: minta nomor rekening ke penjual"
        self.db_path = db_path
        self.products: dict[int, Product] = {}
        self.carts: dict[int, list[CartItem]] = {}
        self.orders: dict[int, Order] = {}
        self._product_ids = itertools.count(1)
        self._order_ids = itertools.count(1001)
        self._lock = threading.Lock()
        if db_path and os.path.exists(db_path):
            self._load()

    # ---------- persistence ----------
    def _save(self):
        if not self.db_path:
            return
        data = {
            "products": [asdict(p) for p in self.products.values()],
            "orders": [asdict(o) for o in self.orders.values()],
        }
        tmp = self.db_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.db_path)

    def _load(self):
        with open(self.db_path, encoding="utf-8") as f:
            data = json.load(f)
        for p in data.get("products", []):
            prod = Product(**p)
            self.products[prod.id] = prod
        for o in data.get("orders", []):
            order = Order(**o)
            self.orders[order.id] = order
        if self.products:
            self._product_ids = itertools.count(max(self.products) + 1)
        if self.orders:
            self._order_ids = itertools.count(max(self.orders) + 1)

    # ---------- seller: catalog ----------
    def add_product(self, name, price, stock, description="", emoji="🛍️"):
        name = (name or "").strip()
        if not name:
            raise ShopError("Nama produk tidak boleh kosong.")
        if int(price) <= 0:
            raise ShopError("Harga harus lebih dari Rp0.")
        if int(stock) < 0:
            raise ShopError("Stok tidak boleh negatif.")
        with self._lock:
            prod = Product(id=next(self._product_ids), name=name,
                           price=int(price), stock=int(stock),
                           description=description, emoji=emoji)
            self.products[prod.id] = prod
            self._save()
            return prod

    def catalog(self):
        return sorted(self.products.values(), key=lambda p: p.id)

    def get_product(self, product_id):
        prod = self.products.get(int(product_id))
        if prod is None:
            raise ShopError("Produk tidak ditemukan.")
        return prod

    # ---------- buyer: cart ----------
    def cart(self, buyer_id):
        return self.carts.setdefault(int(buyer_id), [])

    def add_to_cart(self, buyer_id, product_id, qty=1):
        prod = self.get_product(product_id)
        qty = int(qty)
        if qty <= 0:
            raise ShopError("Jumlah harus minimal 1.")
        with self._lock:
            items = self.cart(buyer_id)
            current = sum(i.qty for i in items if i.product_id == prod.id)
            if current + qty > prod.stock:
                raise ShopError(
                    f"Stok {prod.name} tinggal {prod.stock}, "
                    f"keranjangmu sudah berisi {current}.")
            for item in items:
                if item.product_id == prod.id:
                    item.qty += qty
                    return item
            item = CartItem(product_id=prod.id, qty=qty)
            items.append(item)
            return item

    def remove_from_cart(self, buyer_id, product_id):
        items = self.cart(buyer_id)
        self.carts[int(buyer_id)] = [
            i for i in items if i.product_id != int(product_id)]

    def clear_cart(self, buyer_id):
        self.carts[int(buyer_id)] = []

    def cart_total(self, buyer_id):
        return sum(self.get_product(i.product_id).price * i.qty
                   for i in self.cart(buyer_id))

    def cart_text(self, buyer_id):
        items = self.cart(buyer_id)
        if not items:
            return "🧺 Keranjangmu masih kosong. Lihat katalog dulu ya!"
        lines = ["🧺 Keranjangmu:"]
        for i in items:
            p = self.get_product(i.product_id)
            lines.append(f"• {p.emoji} {p.name} x{i.qty} = {rupiah(p.price * i.qty)}")
        lines.append(f"Total: {rupiah(self.cart_total(buyer_id))}")
        return "\n".join(lines)

    # ---------- checkout (manual payment) ----------
    def checkout(self, buyer_id, buyer_name, payment_method="qris", note=""):
        payment_method = (payment_method or "qris").lower()
        if payment_method not in ("qris", "transfer"):
            raise ShopError("Metode bayar hanya QRIS atau transfer.")
        with self._lock:
            items = self.cart(buyer_id)
            if not items:
                raise ShopError("Keranjang kosong, belum bisa checkout.")
            # Re-check stock at checkout time (another buyer may have bought).
            for i in items:
                p = self.get_product(i.product_id)
                if i.qty > p.stock:
                    raise ShopError(
                        f"Maaf, stok {p.name} tinggal {p.stock}. "
                        "Kurangi jumlahnya dulu ya.")
            order_items, total = [], 0
            for i in items:
                p = self.get_product(i.product_id)
                p.stock -= i.qty
                order_items.append({"product_id": p.id, "name": p.name,
                                    "price": p.price, "qty": i.qty})
                total += p.price * i.qty
            order = Order(id=next(self._order_ids), buyer_id=int(buyer_id),
                          buyer_name=buyer_name or "Pembeli",
                          items=order_items, total=total,
                          payment_method=payment_method, note=note)
            self.orders[order.id] = order
            self.clear_cart(buyer_id)
            self._save()
            return order

    def payment_instructions(self, order):
        if order.payment_method == "qris":
            cara = self.qris_info
        else:
            cara = self.bank_info
        return (
            f"{order.summary()}\n\n"
            f"Silakan bayar {rupiah(order.total)}:\n{cara}\n\n"
            "Setelah bayar, tekan tombol «Saya sudah bayar» "
            "atau kirim /bayar "
            f"{order.id} supaya penjual bisa konfirmasi. 🙏")

    def mark_paid_by_buyer(self, order_id, buyer_id):
        order = self.get_order(order_id)
        if order.buyer_id != int(buyer_id):
            raise ShopError("Order ini bukan milikmu.")
        if order.status != STATUS_MENUNGGU_BAYAR:
            raise ShopError(f"Order #{order.id} statusnya sudah "
                            f"{order.status.replace('_', ' ')}.")
        order.status = STATUS_MENUNGGU_KONFIRMASI
        self._save()
        return order

    # ---------- seller: orders ----------
    def get_order(self, order_id):
        order = self.orders.get(int(order_id))
        if order is None:
            raise ShopError("Order tidak ditemukan.")
        return order

    def list_orders(self, status=None):
        orders = sorted(self.orders.values(), key=lambda o: o.id, reverse=True)
        if status:
            orders = [o for o in orders if o.status == status]
        return orders

    def confirm_payment(self, order_id):
        order = self.get_order(order_id)
        if order.status not in (STATUS_MENUNGGU_KONFIRMASI, STATUS_MENUNGGU_BAYAR):
            raise ShopError(f"Order #{order.id} tidak bisa dikonfirmasi "
                            f"(status {order.status.replace('_', ' ')}).")
        order.status = STATUS_DIBAYAR
        self._save()
        return order

    def ship_order(self, order_id):
        order = self.get_order(order_id)
        if order.status != STATUS_DIBAYAR:
            raise ShopError("Order hanya bisa dikirim setelah pembayaran "
                            "dikonfirmasi.")
        order.status = STATUS_DIKIRIM
        self._save()
        return order

    def complete_order(self, order_id):
        order = self.get_order(order_id)
        if order.status != STATUS_DIKIRIM:
            raise ShopError("Order hanya bisa diselesaikan setelah dikirim.")
        order.status = STATUS_SELESAI
        self._save()
        return order

    def cancel_order(self, order_id):
        """Cancel and return stock to the catalog."""
        with self._lock:
            order = self.get_order(order_id)
            if order.status in (STATUS_DIKIRIM, STATUS_SELESAI, STATUS_DIBATALKAN):
                raise ShopError(f"Order #{order.id} sudah "
                                f"{order.status.replace('_', ' ')}, "
                                "tidak bisa dibatalkan.")
            for it in order.items:
                prod = self.products.get(it["product_id"])
                if prod:
                    prod.stock += it["qty"]
            order.status = STATUS_DIBATALKAN
            self._save()
            return order

    def is_seller(self, user_id):
        return self.owner_id is not None and int(user_id) == int(self.owner_id)

    def sales_summary(self):
        paid = [o for o in self.orders.values()
                if o.status in (STATUS_DIBAYAR, STATUS_DIKIRIM, STATUS_SELESAI)]
        return {
            "total_orders": len(self.orders),
            "paid_orders": len(paid),
            "revenue": sum(o.total for o in paid),
            "waiting_confirmation": len(
                self.list_orders(STATUS_MENUNGGU_KONFIRMASI)),
        }
