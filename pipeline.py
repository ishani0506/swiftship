"""Load -> quarantine -> reconcile. All money is integer US cents."""
import csv, json, sqlite3
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

AS_OF = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)   # fixed "now" so totals don't drift
CONTRACT = {"BLUE": 12000, "DHL": 15000, "FEDX": 14000}   # cents per shipment (assumed)
TOLERANCE = Decimal("0.02")
PENALTY = {"Enterprise": Decimal("0.10"), "Standard": Decimal("0.05")}
FX = {"USD": Decimal(1), "INR": Decimal(1) / 83}
STATUSES = {"PickedUp", "InTransit", "Delayed", "OutForDelivery", "Delivered"}

def when(text, end_of_day=False):
    text = (text or "").strip()
    for f in ("%Y-%m-%dT%H:%M:%SZ", "%d/%m/%Y %H:%M", "%d %b %Y %H:%M", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            d = datetime.strptime(text, f)
            if end_of_day and "H" not in f: d = d.replace(hour=23, minute=59)
            return d.replace(tzinfo=timezone.utc).isoformat()
        except ValueError: pass
    raise ValueError(f"unreadable date '{text}'")

def cents(amount, currency="USD"):
    if currency not in FX: raise ValueError(f"unknown currency '{currency}'")
    try: value = Decimal(str(amount).replace("$", "").replace(",", ""))
    except ArithmeticError: raise ValueError(f"unreadable amount '{amount}'")
    if not value.is_finite() or value < 0: raise ValueError(f"invalid amount '{amount}'")
    return int((value * FX[currency] * 100).quantize(Decimal(1), ROUND_HALF_UP))

def required(r, key):
    if not (r.get(key) or "").strip(): raise ValueError(f"missing {key}")
    return r[key].strip()

def order_row(r):
    if r["tier"] not in PENALTY: raise ValueError(f"unknown tier '{r['tier']}'")
    return (required(r, "order_id"), r["customer"], r["tier"], r["carrier"].strip() or "UNKNOWN",
            cents(r["order_value"]), when(r["promised_date"], True), r["status"])
def event_row(r):
    if r["status"] not in STATUSES: raise ValueError(f"unknown status '{r['status']}'")
    return (required(r, "event_id"), required(r, "order_id"), r["status"], when(r["timestamp"]), r["carrier"])
def invoice_row(r):
    return (required(r, "invoice_id"), required(r, "order_id"), r["type"],
            cents(r["amount"], r["currency"]), f"{r['amount']} {r['currency']}", when(r["date"]))

def connect(path="swiftship.db"):
    db = sqlite3.connect(path, check_same_thread=False); db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS orders(order_id TEXT PRIMARY KEY, customer, tier, carrier, value INT, promised, status);
    CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY, order_id, status, ts, carrier);
    CREATE TABLE IF NOT EXISTS invoices(invoice_id TEXT PRIMARY KEY, order_id, type, usd INT, original, date);
    CREATE TABLE IF NOT EXISTS quarantine(source, raw, reason, UNIQUE(source, raw));""")
    return db

def load(db, folder="data"):
    """Safe to run twice: primary keys stop repeats."""
    files = [("orders", "orders.csv", order_row), ("events", "events.json", event_row),
             ("invoices", "invoices.csv", invoice_row)]
    for table, name, parse in files:
        try:
            with open(f"{folder}/{name}", newline="") as f:
                rows = json.load(f) if name.endswith("json") else list(csv.DictReader(f))
        except (ValueError, csv.Error) as e:
            db.execute("INSERT OR IGNORE INTO quarantine VALUES (?,?,?)", (table, name, str(e)))
            continue
        for r in rows:
            try:
                new = parse(r)
                old = db.execute(f"SELECT * FROM {table} WHERE {table[:-1]}_id=?", (new[0],)).fetchone()
                if old and tuple(old) != new: raise ValueError(f"same ID {new[0]}, different content")
                if not old: db.execute(f"INSERT INTO {table} VALUES ({','.join('?'*len(new))})", new)
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                db.execute("INSERT OR IGNORE INTO quarantine VALUES (?,?,?)",
                           (table, json.dumps(r, sort_keys=True), str(e)))
    db.commit()

def money(c): return f"${c/100:,.2f}"

def reconcile(db):
    q = lambda s: [dict(r) for r in db.execute(s)]
    orders = {o["order_id"]: o for o in q("SELECT * FROM orders")}
    events, bills, out = {}, {}, []
    for e in q("SELECT * FROM events ORDER BY ts, event_id"): events.setdefault(e["order_id"], []).append(e)
    for i in q("SELECT * FROM invoices ORDER BY date, invoice_id"): bills.setdefault(i["order_id"], []).append(i)

    def add(kind, oid, usd, fix, why, ref=""):
        o = orders.get(oid, {})
        carrier = o.get("carrier") or (events.get(oid) or [{}])[0].get("carrier", "UNKNOWN")
        out.append(dict(type=kind, order_id=oid, carrier=carrier, tier=o.get("tier", "UNKNOWN"),
                        usd=usd, fix=fix, why=why, ref=ref))

    for oid, o in orders.items():
        ev, cancelled = events.get(oid, []), o["status"] == "Cancelled"
        done = next((e for e in ev if e["status"] == "Delivered"), None)
        penalty = int((o["value"] * PENALTY[o["tier"]]).quantize(Decimal(1), ROUND_HALF_UP))
        breached = not cancelled and (done["ts"] if done else AS_OF.isoformat()) > o["promised"]
        if breached:
            add("SLA breach", oid, penalty, f"Cut late deliveries: {o['carrier']}",
                f"Promised {o['promised']}; " + (f"delivered {done['ts']}" if done else "still not delivered"))
        if ev and not done and not cancelled and AS_OF - datetime.fromisoformat(ev[-1]["ts"]) > timedelta(hours=48):
            # already counted as a breach? then $0 here, so money is never counted twice
            add("Stalled shipment", oid, 0 if breached else penalty, f"Chase silent shipments: {o['carrier']}",
                f"Last update {ev[-1]['status']} at {ev[-1]['ts']}")
        if cancelled and done:
            add("Orphan or conflict", oid, 0, "Fix conflicting statuses", "Cancelled order shows Delivered")
        elif done and any(e["ts"] > done["ts"] and e["status"] != "Delivered" for e in ev):
            add("Orphan or conflict", oid, 0, "Fix conflicting statuses",
                f"Delivered {done['ts']}, then a later non-delivered update")

    for oid, items in bills.items():
        charges = 0
        for i in items:
            if oid not in orders:
                add("Orphan or conflict", oid, i["usd"], "Hold bills with no matching order",
                    f"{i['type']} {money(i['usd'])} has no ERP order", i["invoice_id"])
                continue
            if i["type"] != "carrier_charge": continue
            charges += 1
            o = orders[oid]; rate = CONTRACT.get(o["carrier"])
            if o["status"] == "Cancelled":
                add("Billing overcharge", oid, i["usd"], "Reject bills for cancelled shipments",
                    f"Billed {money(i['usd'])} for a cancelled order", i["invoice_id"])
            elif charges > 1:
                add("Billing overcharge", oid, i["usd"], "Block duplicate invoices",
                    f"Second bill of {money(i['usd'])} (contract {money(rate or 0)})", i["invoice_id"])
            elif rate and i["usd"] > rate * (1 + TOLERANCE):
                add("Billing overcharge", oid, i["usd"] - rate, "Reject bills above contract rate",
                    f"Invoiced {money(i['usd'])} against contract {money(rate)}", i["invoice_id"])
    for oid, ev in events.items():
        if oid not in orders:
            add("Orphan or conflict", oid, 0, "Trace unknown tracking IDs",
                f"{len(ev)} tracking update(s), first at {ev[0]['ts']}, no ERP order")
    return sorted(out, key=lambda x: (-x["usd"], x["order_id"], x["ref"]))

def totals(rows, key):
    t = {}
    for r in rows: t[r[key]] = t.get(r[key], 0) + r["usd"]
    return sorted(t.items(), key=lambda kv: -kv[1])
