# SwiftShip reconciliation

Live dashboard: https://swiftship-ps2zv73bcly7yk5uqp3i2m.streamlit.app/ 

Walkthrough video: (https://drive.google.com/file/d/1Vs5Tviw6RGWvxbl0eCzZx3nDFk1Pr2tj/view?usp=drive_link)

    pip install -r requirements.txt
    python seed.py && python test_pipeline.py && python report.py
    streamlit run app.py

## Flow
data/ files -> `load()` (parse, or quarantine with reason) -> SQLite -> `reconcile()` -> dashboard and emails.

## Assumptions (not given in the brief)
- Contract rate per shipment: BLUE $120, DHL $150, FEDX $140. Tolerance 2%.
- SLA penalty: 10% of order value (Enterprise), 5% (Standard).
- 1 USD = 83 INR. Dates are UTC; slash dates are day/month.
- "Now" is fixed at 30 Dec 2026 12:00 UTC.
- A missing carrier code loads as UNKNOWN; its rate cannot be checked.
- A late and stalled order counts its penalty once. Conflicts with no direct cost show $0.
- Exact repeat records are ignored; same ID with different content is quarantined.
- "At risk" includes estimated penalties and unmatched bills; it is not all confirmed loss.
- Data is made up, so totals are not SwiftShip's real monthly loss.

## Debugging a record
Search its ID in data/, then in the `quarantine` table (reason column), then its table, then `reconcile()`.
