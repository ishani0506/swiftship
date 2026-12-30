from pipeline import connect, load, reconcile
db = connect(":memory:")
count = lambda: [db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("orders","events","invoices","quarantine")]
load(db); first, ex = count(), reconcile(db); load(db)
assert count() == first and reconcile(db) == ex, "second load changed something"
assert first[0] >= 50 and first[1] >= 150 and first[2] >= 50, first
assert {x["type"] for x in ex} == {"SLA breach","Billing overcharge","Stalled shipment","Orphan or conflict"}
print("OK", first)
