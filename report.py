"""Writes root causes and the two emails straight from the database (no LLM)."""
import os
import re
from datetime import datetime
from pipeline import AS_OF, CONTRACT, connect, load, reconcile, totals, money

def build(db):
    ex = reconcile(db)
    one = lambda oid: dict(db.execute("SELECT * FROM orders WHERE order_id=?", (oid,)).fetchone() or {})
    causes, seen = "# Top 3 exceptions\n", set()
    for x in ex:
        if x["order_id"] in seen: continue
        seen.add(x["order_id"]); o = one(x["order_id"])
        track = "; ".join(f"{r['status']} {r['ts']}" for r in db.execute(
            "SELECT * FROM events WHERE order_id=? ORDER BY ts", (x["order_id"],)))
        bill = "; ".join(f"{r['invoice_id']} {money(r['usd'])}" for r in db.execute(
            "SELECT * FROM invoices WHERE order_id=? AND type='carrier_charge'", (x["order_id"],)))
        rate = CONTRACT.get(o.get("carrier"))
        ev = db.execute("SELECT status, ts FROM events WHERE order_id=? ORDER BY ts",
                        (x["order_id"],)).fetchall()
        delayed = next((e["ts"] for e in ev if e["status"] == "Delayed"), None)
        if delayed:
            cause = f"The carrier reported a delay at {delayed}."
        elif ev and ev[-1]["status"] != "Delivered":
            cause = f"No tracking update since {ev[-1]['ts']}."
        else:
            cause = "Tracking does not show when the delay started."
        if x["type"] == "SLA breach":
            done = next((e["ts"] for e in ev if e["status"] == "Delivered"), None)
            end = datetime.fromisoformat(done) if done else AS_OF
            hours = (end - datetime.fromisoformat(o["promised"])).total_seconds() / 3600
            cause += f" It was {hours:.0f} hours " + ("late." if done else "overdue at the time of this report.")
        cause += " The reason is not in the data."
        causes += (f"\n## {x['order_id']}: {x['type']}, {money(x['usd'])}\n{x['why']}.\n{cause}\n\n"
                   f"- Tracking: {track or 'none'}\n- Invoiced: {bill or 'none'}\n"
                   f"- Contracted: {money(rate) if rate else 'unknown'}\n")
        if len(seen) == 3: break
    over = [x for x in ex if x["type"] == "Billing overcharge"]
    carrier = totals(over, "carrier")[0][0]
    lines = [x for x in over if x["carrier"] == carrier]
    def reason(x):
        if not x["why"].startswith("Second bill"):
            return x["why"]
        first = db.execute("SELECT invoice_id FROM invoices WHERE order_id=? AND type='carrier_charge' "
                           "ORDER BY date, invoice_id", (x["order_id"],)).fetchone()["invoice_id"]
        return f"{x['why']}, repeats {first}"
    dispute = (f"Subject: Billing dispute, {money(sum(x['usd'] for x in lines))} ({carrier})\n\n"
        f"Hello {carrier} billing team,\n\nWe dispute these charges:\n\n"
        + "".join(f"- {x['ref']}, order {x['order_id']}: {reason(x)}. Disputed {money(x['usd'])}\n" for x in lines)
        + "\nPlease issue a credit note or send proof of the charge within 7 days.\n\nSwiftShip Accounts\n")
    late = next(x for x in ex if x["type"] == "SLA breach" and x["tier"] == "Enterprise")
    update = (f"Subject: Update on order {late['order_id']}\n\nHello {one(late['order_id'])['customer']},\n\n"
        f"Your order {late['order_id']} missed its promised time. {late['why']}.\n"
        f"We are reviewing the cause with the carrier and will write to you again within 2 business days.\n"
        f"We are sorry for the disruption.\n\nSwiftShip Operations\n")
    pretty = lambda t: re.sub(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00",
        lambda m: datetime.fromisoformat(m[0]).strftime("%d %b %Y, %H:%M UTC"), t)
    return {"root_causes.md": pretty(causes), "carrier_dispute.txt": dispute, "customer_update.txt": pretty(update)}

if __name__ == "__main__":
    db = connect(); load(db); os.makedirs("output", exist_ok=True)
    for name, text in build(db).items(): open(f"output/{name}", "w").write(text)
    ex = reconcile(db)
    print("TOTAL", money(sum(x["usd"] for x in ex)))
    for key in ("type", "carrier", "fix"):
        print(key, [(k, money(v)) for k, v in totals(ex, key)][:6])
    print("quarantined", db.execute("SELECT count(*) FROM quarantine").fetchone()[0])
    bills = sum(x["usd"] for x in ex if x["type"] in ("Billing overcharge", "Orphan or conflict"))
    penalties = sum(x["usd"] for x in ex if x["type"] in ("SLA breach", "Stalled shipment"))
    print("BILLS", money(bills), "PENALTIES", money(penalties))