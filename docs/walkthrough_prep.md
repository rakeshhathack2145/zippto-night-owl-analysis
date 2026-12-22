# Walkthrough prep (15-20 min live AI interview). Read this, then re-read the code once.

They ask three things: **a cleaning decision, how you computed margin, whether the experiment result could be wrong.** They also ask how the code is structured, what broke and how you fixed it, and where AI helped. Camera and mic on.

## 60-second story
Zippto launched midnight-4 AM delivery on 28 Sep and waived the delivery fee for a random half of users. Night orders lose Rs 21.52 each (day orders earn Rs 97.17) because each night store costs Rs 2,300 a night and needs ~47 orders to break even, but averages 33. Free delivery lifts night orders 14.9% but needed +66% to break even, and the lift fades to 0 by week 8. Decision: stop free delivery, bring back the Rs 25 fee, keep night only in Bengaluru and Mumbai, pause Gurugram and Hyderabad.

## 1. A cleaning decision (pick the timezone one)
- Problem: `legacy_pos` rows are UTC (timestamp ends in Z), `app` rows are IST. 102,224 raw rows.
- Why it matters: night is 00:00-04:00 IST. A UTC row is 5h30 behind, so orders land in the wrong hour and the wrong day.
- Fix: add 5h30 to legacy_pos (`src/01_clean.py`, step 1).
- Proof it was right: after the fix, all 3,702 duplicate order IDs (same order logged by both systems) have identical timestamps.
- Other decisions to know: duplicates removed first (3,702) then tests (900); refunds are partial and stamped +6h, so charge them to the original order; cancelled orders excluded from revenue.

## 2. How margin is computed
Per delivered order: net revenue = 22% x (GMV - discount) + delivery fee. Subtract rider cost for that order's hour (cost_rider_by_hour.csv), Rs 7 packaging, and for night orders the night store cost.
- Night store cost: Rs 2,300 x 16 night-enabled stores x 56 nights = Rs 2,060,800, spread over the delivered night orders in each city. Every store-night had orders, so nothing is left unallocated.
- Example (night average): net revenue Rs 113.71 - rider Rs 58 - packaging Rs 7 - store Rs 70.23 = -Rs 21.52.
- Refunds: cost-sheet margin does not net them (-Rs 21.52); netting 22% of refunded GMV gives -Rs 24.36. Say both.

## 3. Could the experiment result be wrong?
Honest list: (a) 8 weeks only, a slow habit effect could appear later; (b) groups share the same stores, so interference is possible but store cost is fixed so it does not change the cost; (c) one randomisation flag: signup date differs by ~3 days (p=0.009), unrelated to outcomes, and adjusting leaves the effect unchanged; (d) results depend on the cost sheet (22%, Rs 7, Rs 2,300); (e) intention-to-treat answers "what happens if we offer it", not "what happens to those who use it".
Why the lift fade is a novelty effect: weekly lift 37%, 27%, 12%, 14%, 10%, 13%, 7%, 0%; trend -4.3 points a week, p=0.002.

## Code map
01_clean.py (M1) -> 02_unit_economics.py + sql/02 (M2, DuckDB) -> 03_answers.py (12 questions) -> 04_experiment.py (M4) -> 05_dashboard_data.py + dashboard/app.py (M5) -> 06_evidence.py (memo numbers) -> report/build_report.py (PDF).

## What broke and how it was fixed (your M7 story)
1. 57 vs 56 nights: a refund row (stamped +6h) extended the window; Rs 36,800 unallocated = 16 x 2,300 exposed it.
2. Night orders overcounted (33,542 vs 30,596) because refund rows were included.
3. Duplicates 3,685 vs 3,702 depending on whether tests were dropped first.

## Likely follow-ups
- Why intention-to-treat? Users were randomised, so compare by assignment, not by who used it.
- Why 95% CI with a normal approximation? 21k users per arm, so the central limit theorem applies.
- Why was a store paused and not the whole night? Break-even is ~37 orders a night at the Rs 25 fee; only Bengaluru clears it.
- Where did AI help and where did you not trust it? Be specific and honest: use the three bugs above.
