"""Writes the messy seed files into data/. Fixed random seed, so output never changes."""
import csv, json, random, os
from datetime import datetime, timedelta
random.seed(7); os.makedirs("data", exist_ok=True)
RATE = {"BLUE": 120, "DHL": 150, "FEDX": 140}
FMTS = ["%Y-%m-%dT%H:%M:%SZ", "%d/%m/%Y %H:%M", "%d %b %Y %H:%M"]
fmt = lambda d: d.strftime(random.choice(FMTS))
orders, events, invoices = [], [], []

def ev(oid, status, when, carrier):
    events.append(dict(event_id=f"EV{len(events)+1:04}", order_id=oid, status=status,
                       timestamp=fmt(when), carrier=carrier))
def inv(oid, amount, when, kind="carrier_charge", cur=None):
    cur = cur or random.choice(["USD", "USD", "INR"])
    shown = f"{amount*83:.2f}" if cur == "INR" else f"${amount:,.2f}"
    invoices.append(dict(invoice_id=f"INV{len(invoices)+1:04}", order_id=oid, type=kind,
                         amount=shown, currency=cur, date=fmt(when)))

for i in range(1, 61):
    oid, carrier = f"SS{1000+i}", random.choice(list(RATE))
    start = datetime(2026, 12, 2) + timedelta(days=random.randint(0, 24), hours=random.randint(6, 18))
    if i == 26: start = datetime(2026, 12, 27, 14)   # stalled, not yet late
    promised = start + timedelta(days=3)
    cancelled, stalled, late = i % 17 == 0, i % 13 == 0, i % 5 == 0
    orders.append(dict(order_id=oid, customer=f"Customer {i:02}", tier="Enterprise" if i % 3 == 0 else "Standard",
        carrier="" if i % 19 == 0 else carrier, order_value=random.randrange(800, 6000, 50),
        promised_date=fmt(promised), status="Cancelled" if cancelled else "Active"))
    if not cancelled:
        ev(oid, "PickedUp", start, carrier)
        ev(oid, "InTransit", start + timedelta(hours=10), carrier)
        if not stalled:
            end = promised + timedelta(hours=30 if late else -8)
            if late: ev(oid, "Delayed", promised - timedelta(hours=2), carrier)
            ev(oid, "OutForDelivery", end - timedelta(hours=4), carrier)
            ev(oid, "Delivered", end, carrier)
    extra = random.choice([45, 80, 135]) if i % 7 == 0 else random.choice([0, 0, 1])
    inv(oid, RATE[carrier] + extra, start + timedelta(days=1))
    if i % 11 == 0: inv(oid, RATE[carrier], start + timedelta(days=2))   # billed twice

ev("SS1001", "InTransit", datetime(2026, 12, 29, 9), "DHL")              # contradicts delivery
for n in range(1, 5):
    ev(f"SS9{n:03}", "InTransit", datetime(2026, 12, 20 + n), "DHL")     # orphan events
    inv(f"SS9{n:03}", 100 + 25 * n, datetime(2026, 12, 21 + n))          # orphan invoices
for i in (5, 10, 15): inv(f"SS{1000+i}", 200, datetime(2026, 12, 28), "refund_claim", "USD")

orders += [dict(orders[2]), dict(orders[8]), dict(orders[3], order_id="SS1099", promised_date="next Friday")]
events += [dict(events[4]), dict(events[20]), dict(events[0], event_id="EVBAD1", timestamp="??")]
invoices += [dict(invoices[0]), dict(invoices[1], invoice_id="INVBAD1", amount="N/A"),
             dict(invoices[2], invoice_id="INVBAD2", currency="XYZ")]
random.shuffle(events)                                                   # out of order

for name, rows in (("orders", orders), ("invoices", invoices)):
    with open(f"data/{name}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
json.dump(events, open("data/events.json", "w"), indent=1)
