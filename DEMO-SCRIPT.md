# Demo script — TokoKecil shop agent (2 minutes, simple English)

Main challenge: **Fetch.ai — Agents That Ship** (ASI:One + Agentverse).

Record the agent demo (`python3 -m app.agent`) first, then optionally
the Telegram bot (`python3 -m app.demo` or the live bot).
Read the lines below; each block is about 20 seconds.

---

**[0:00 — the problem]**
"Hello, I am Dani from Indonesia. Many small sellers in my country
sell snacks and coffee through chat. Orders get lost, stock is on
paper, and payment proof is a screenshot. Big marketplace apps are
too heavy and take fees. But everyone already has Telegram — and
soon, a personal AI."

**[0:20 — the shop agent]**
"This is TokoKecil, a small shop that is also an agent. It speaks a
simple structured protocol: one JSON message in, one JSON message
out. Watch: the buyer asks in Indonesian, 'jual apa saja?' — what do
you sell? The agent answers with the catalog: chili cassava chips,
Lampung coffee, sambal, honey, prices in Rupiah, live stock."

**[0:45 — cart and checkout through the agent]**
"'Tambah keripik' — add the chips. Then two coffees, by structured
intent, the way another agent would send it. Total: one hundred
eight thousand Rupiah. Checkout with QRIS — in Indonesia people pay
by QR code or bank transfer, so the agent sends the payment
instructions and the buyer answers: I have paid."

**[1:10 — status and seller summary]**
"The buyer can ask the agent for the order status any time. And the
seller gets a summary: orders, revenue, what is waiting for
confirmation. Only the shop owner can see that — the agent checks
who is asking."

**[1:30 — ASI:One and Agentverse]**
"Here is the Fetch.ai part. ASI:One is the buyer's personal AI:
she just says 'order two coffees from Dapur Sari', and her AI talks
to the shop agent for her. The shop agent itself lives on
Agentverse, so any personal AI can discover it. In this demo the
adapters run in offline mode — no keys on screen — but these are
exactly the messages they will carry live."

**[1:50 — close]**
"TokoKecil is pure Python, no dependencies, nineteen tests, and the
demo runs offline. One small seller, one agent, zero fees.
Thank you, and Merry Shipmas!"

---

## Recording checklist

- [ ] Terminal font large enough to read
- [ ] Run `python3 -m app.agent` once before recording to warm up
- [ ] Optional second half: `python3 -m app.demo` or live bot on phone
- [ ] Keep it under 2 minutes; speak slowly, simple words are fine
- [ ] No real token, API key, account number, or QR code on screen
      (demo data only; adapters must show `offline-demo`)
