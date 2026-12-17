# TokoKecil 🎄 — a Telegram shop for small Indonesian sellers

Built for **Merry Shipmas Online** by Dani Lingga Nugraha
(Builder Nº2032, @sahadut, solo, online).
Pledge: *a Telegram shop app for small Indonesian sellers.*
Main challenge: **Fetch.ai — Agents That Ship** (ASI:One + Agentverse).

## ▶️ Live demo — try the shop agent now

**[Chat with TokoKecil Shop Assistant on ASI:One](https://asi1.ai/ai/agent1qf893mwkqtfg5s0lt2085dzlc6d9gcsdxlg5wucxcfyvs3de7jvkx6jzycy)**
— this is the primary demo. Agent profile:
[Agentverse](https://agentverse.ai/agents/details/agent1qf893mwkqtfg5s0lt2085dzlc6d9gcsdxlg5wucxcfyvs3de7jvkx6jzycy/profile).
This GitHub repo is only the source code.

### Try it in 30 seconds (example order)

Open the ASI:One chat above and send these three messages:

1. `menu` — see the Dapur Sari catalog with prices and stock.
2. `tambah keripik 2` — adds 2× Keripik Singkong Balado to your cart.
3. `checkout` — get the order total and manual QRIS payment instructions.

Then send `saya sudah bayar` to mark the order paid, and `status order`
to check it. That is the whole buyer flow — no hunting needed.

## The problem

Millions of small Indonesian sellers — snack makers, coffee roasters,
home kitchens — sell through chat. Orders arrive as scattered messages,
stock is tracked in notebooks, and payment confirmation is a screenshot
hunt. Marketplace apps charge fees and demand onboarding that a
one-person stall cannot absorb. But these sellers and their buyers
already live in Telegram.

## The solution

TokoKecil turns one Telegram bot into a complete little shop, in
Bahasa Indonesia, with **manual payment** the way Indonesia actually
pays: QRIS or bank transfer, confirmed by the seller. No payment
gateway, no fees, no new app to install.

**Buyer flow:** `/start` → tap products into a cart → checkout with
QRIS or transfer → tap «Saya sudah bayar» (I have paid).

**Seller flow:** `/jual` panel with order counts and confirmed revenue,
`/tambah Nama|Harga|Stok` to add products, `/order` to see orders,
`/konfirmasi <id>` when payment lands, `/kirim <id>` when shipped.
Seller commands are locked to the owner's Telegram ID.

**Order lifecycle:** waiting payment → waiting seller confirmation →
paid → shipped → done (cancel returns stock automatically). Stock is
checked both when adding to cart and again at checkout.

## The agent (Fetch.ai: ASI:One + Agentverse)

The shop core is transport-agnostic, so `app/agent.py` wraps it as a
**shop agent** speaking a small structured chat protocol — one JSON
message in, one JSON message out:

```json
→ {"text": "tambah keripik", "user_id": 111, "user_name": "Rina"}
← {"ok": true, "intent": "add_to_cart",
   "reply": "✅ Keripik Singkong Balado 250g x1 masuk keranjang…",
   "data": {"product_id": 1, "qty_in_cart": 1, "cart_total": 18000}}
```

Intents: `catalog`, `add_to_cart`, `cart`, `checkout`, `mark_paid`,
`order_status`, `seller_summary`, `help`. A message may carry an
explicit `intent` + `params` (agent-to-agent) or free `text` in
Indonesian/English (chat front ends), which a small keyword parser
maps to an intent. Errors come back structured (`ok: false`), never
as exceptions, and order/sales data is privacy-checked per user.

Where Fetch.ai fits:

- **ASI:One** is the buyer's (or seller's) personal AI. Instead of
  tapping through a bot menu, the user just tells their ASI:One
  "order two coffees from Dapur Sari" — the personal AI sends the
  structured messages above to the shop agent and relays the replies,
  including the QRIS payment instructions. `AsiOneAdapter` in
  `app/agent.py` is that bridge.
- **Agentverse** is where the shop agent lives so other agents can
  discover and message it: one registered shop agent per seller,
  addressable by any ASI:One user. `AgentverseAdapter` is that
  registration point.

Both adapters read credentials from the environment only
(`ASI_ONE_API_KEY`, `AGENTVERSE_API_KEY`, `AGENTVERSE_AGENT_ADDRESS`;
see `.env.example`). With no keys set they report `offline-demo` mode
and the agent runs fully locally — that is how the demo and tests
work. The two marked TODOs in `app/agent.py` are the exact spots to
wire the current ASI:One / Agentverse API calls at deploy time; no
endpoint or payload shape is invented in this repo.

## Run it

No dependencies — Python 3.10+ standard library only.

```bash
# Offline demo (no token, no network) — full buyer+seller simulation:
python3 -m app.demo

# Offline agent demo — structured messages in/out, ASI:One/Agentverse
# adapters in offline-demo mode:
python3 -m app.agent

# Tests:
python3 -m unittest discover -s tests -v

# Real bot (token from @BotFather):
TELEGRAM_BOT_TOKEN=... SELLER_ID=<your telegram user id> \
SHOP_NAME="Dapur Sari" QRIS_INFO="QRIS: scan my QR" \
BANK_INFO="Transfer BCA 1234567890 a.n. Sari" \
python3 -m app.bot
```

On first run the shop is seeded with an example catalog (snacks &
coffee) so it works immediately; replace it with real products via
`/tambah`. State persists to `shop.json`.

## Architecture

```
app/store.py   Core shop logic (catalog, carts, orders, stock,
               manual-payment lifecycle, JSON persistence).
               Pure Python, no network — fully unit-tested.
app/seed.py    Example catalog + demo shop.
app/bot.py     Thin Telegram adapter (Bot API long polling via
               stdlib urllib, inline keyboards). Message/callback
               handlers are pure functions over the core.
app/agent.py   Shop agent: structured chat protocol (intents, JSON
               in/out, ID/EN text parser) + ASI:One / Agentverse
               adapters (env credentials, offline fallback).
app/demo.py    Offline terminal demo of the whole flow.
tests/         19 unit tests (cart, checkout, stock guards,
               lifecycle, permissions, persistence, bot handlers,
               agent protocol, adapter offline/configured modes).
```

Because the core is transport-agnostic, Telegram, the shop agent, and
later a Mini App or WhatsApp adapter all share the same business logic.

## Honest scope

Payment is manual by design (QRIS/transfer + seller confirmation) —
that is the point for this seller segment, not a missing integration.
One shop per bot process; multi-seller hosting is future work.
The agent logic is complete and tested offline; the ASI:One /
Agentverse network calls are documented integration points awaiting
live credentials (see the TODOs in `app/agent.py`), not a finished
deployment — the demo shows exactly the messages those calls will
carry.
