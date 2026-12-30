import pandas as pd
import streamlit as st
from pipeline import connect, load, reconcile, totals, money
from report import build
from audit import connect_audit, record, history

st.set_page_config(page_title="SwiftShip money leaks", layout="wide")

@st.cache_resource
def database():
    db = connect(":memory:"); load(db); return db

db = database()
ex = reconcile(db)
table = lambda sql, *a: [dict(r) for r in db.execute(sql, a)]

st.title("Where SwiftShip is losing money")
st.caption("Sample data, as of 30 Dec 2026 12:00 UTC. All amounts in US dollars.")

cols = st.columns(3)
picked = {k: c.multiselect(label, sorted({x[k] for x in ex})) for c, k, label in
          zip(cols, ("carrier", "tier", "type"), ("Carrier", "Customer tier", "Problem type"))}
rows = [x for x in ex if all(not v or x[k] in v for k, v in picked.items())]

active = [o for o in table("SELECT * FROM orders WHERE status!='Cancelled'")
          if (not picked["carrier"] or o["carrier"] in picked["carrier"])
          and (not picked["tier"] or o["tier"] in picked["tier"])]
late = {x["order_id"] for x in ex if x["type"] == "SLA breach"}
k = st.columns(4)
k[0].metric("Total at risk", money(sum(x["usd"] for x in rows)))
k[1].metric("Late delivery rate", f"{sum(o['order_id'] in late for o in active)/max(len(active),1):.1%}")
k[2].metric("Overcharges found", sum(x["type"] == "Billing overcharge" for x in rows))
k[3].metric("Quarantined records", len(table("SELECT * FROM quarantine")))

st.subheader("Top 3 fixes")
for n, (fix, usd) in enumerate(totals(rows, "fix")[:3], 1):
    st.write(f"{n}. {fix}: **{money(usd).replace('$', chr(92) + '$')}**")
for col, key in zip(st.columns(2), ("type", "carrier")):
    col.dataframe(pd.DataFrame([(a, money(b)) for a, b in totals(rows, key)],
                  columns=[key.title(), "At risk"]), hide_index=True)

st.subheader("Problems (select a row to see its records)")
view = pd.DataFrame([{"Order": x["order_id"], "Problem": x["type"], "Carrier": x["carrier"],
                      "Tier": x["tier"], "At risk": money(x["usd"]), "Why": x["why"]} for x in rows])
sel = st.dataframe(view, hide_index=True, on_select="rerun", selection_mode="single-row")
if sel.selection.rows:
    oid = rows[sel.selection.rows[0]]["order_id"]
    for col, name, t in zip(st.columns(3), ("ERP order", "Tracking", "Invoices"), ("orders", "events", "invoices")):
        col.markdown(f"**{name}**")
        data = table(f"SELECT * FROM {t} WHERE order_id=?" + (" ORDER BY ts" if t == "events" else ""), oid)
        for d in data:
            for key in ("value", "usd"):
                if key in d: d[key] = money(d[key])
        if data: col.json(data)
        else: col.write("No record found.")

    x = rows[sel.selection.rows[0]]
    st.markdown(f"**Action on {x['order_id']}: {x['type']}**")
    for col, action in zip(st.columns(3), ("Approve Dispute", "Mark Resolved", "Escalate")):
        blocked = action == "Approve Dispute" and not (x["ref"] and x["usd"])
        if col.button(action, disabled=blocked):
            record(connect_audit(), x, action)
            st.success(f"Saved: {action} for {x['order_id']}")

with st.expander("Audit log"):
    entries = history(connect_audit())
    if entries: st.dataframe(pd.DataFrame(entries), hide_index=True)
    else: st.write("No actions recorded yet.")

with st.expander("Quarantined records and reasons"):
    st.dataframe(pd.DataFrame(table("SELECT * FROM quarantine")), hide_index=True)
with st.expander("Root causes and ready-to-send emails"):
    for name, text in build(db).items():
        st.markdown(f"**{name}**"); st.code(text, language=None, wrap_lines=True)