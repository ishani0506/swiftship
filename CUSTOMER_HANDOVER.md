# SwiftShip: where the money is going
Prepared for the VP of Operations. The numbers below rely on fictional sample data (December 2026, as of 30 Dec 12:00 UTC).

## Diagnosis: \$5,318.50 at risk

| Source | At risk | What it means |
|---|---|---|
| Late deliveries (15 orders, 5 Enterprise) | \$2,935.00 | Penalty estimate |
| Carrier overcharges (16 bills) | \$1,631.00 | Bills to challenge: BLUE \$1,066.00, DHL \$345.00, FEDX \$220.00 |
| Bills without orders | \$650.00 | Do not pay until order is found |
| Shipments not yet considered late | \$102.50 | Penalty estimate if not updated |

BLUE accounts for \$2,908.50, more than half of the total.

From this month's sample data, we can challenge or hold up to \$2,281.00 in bills (\$1,631.00 + \$650.00), and avoid up to \$3,037.50 in late delivery penalties (\$2,935.00 + \$102.50) in subsequent months. It is important to note that these values represent the maximum amounts, we can avoid, not actual savings. Also, penalties already incurred may still be charged. In total, the monthly opportunity is up to \$5,318.50, based on one month of sample data.

## Three fixes worth the most
1. Cut late BLUE deliveries: \$1,740.00.
2. Cut late FEDX deliveries: \$795.00.
3. Do not pay bills without an order: \$650.00.

Blocking duplicate bills is also worth \$650.00 which has already been counted in carrier overcharges.

Assumed rate, penalty and exchange rate values: shipment cost BLUE \$120, DHL \$150, FEDX \$140, late delivery penalty 10% (Enterprise), 5% (Standard), 1 USD = 83 INR.

## Day 1: works today
- A single screen displaying the issues filtered by carrier, customer tier and problem type.
- Select any problem to display corresponding order, tracking and invoice.
- Draft of a dispute letter to BLUE, and a draft update letter to customer. Review both before sending.
- We keep records we can’t read and store them with explanation. We don’t delete them.

## Next 30 days: needs your IT or ERP access
- During week 2 we need true ERP export and billing ledger; confirm contract rates and penalties.
- Week 3 live carrier tracking feeds and auto update on daily basis.
- Week 4 alerts on silent shipments and on tracking feed loss, also each problem type should have a designated owner.

Today, the system works by manually importing updated files. It doesn’t provide updates or alerts automatically.

## Runbook

**A carrier feed goes down** (no new scans from one carrier)
1. Operations: Select that carrier and ‘Stalled Shipment’ on the screen. See affected orders.
2. Email carrier about these orders starting with Enterprise.
3. Get IT to find out what happened to the connection and to have the carrier resend missing data.
4. IT: Import the data and reprocess. Repeating events are ignored.
5. Do not tell a customer a shipment is late based only on a missing scan.

**Set-aside (quarantined) records pile up**
1. Operations: open "Quarantined records and reasons" each morning.
2. Group them by the reason shown (date, amount, currency or repeated ID).
3. Ask sending system to correct them. Do not guess values.
4. IT: Replace records in the source file, start the app and make sure number decreases.
5. If more than 5% of records are set aside stop using data from that batch and let IT know.

## 30-day targets (proposed)

| Measure | Today | Target |
|---|---|---|
| Late delivery rate | 26.3% | under 15% |
| Disputable or unmatched bills paid | not tracked | 0 |
| Money credited back or withheld | \$0 | 60% or more of disputed amounts |
| Silent shipments followed up on within 1 day | Not tracked | 100% |
| Share of records set aside of records received | 1.1% | < 1% |
