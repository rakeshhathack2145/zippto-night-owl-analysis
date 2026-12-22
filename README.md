# Zippto Night Owl: are late-night orders making or losing money?

Solo analysis built for the Round 2 Data Analyst (Gen AI) brief. Zippto launched midnight-to-4 AM delivery in 4 cities and waived the delivery fee for a random half of users. This repo answers: **does it make money, and does free delivery build a habit or just burn cash?**

**Verdict:** a night order loses Rs 21.52 (day orders earn Rs 97.17) because each night store needs ~47 orders a night and averages 33. Free delivery lifts night orders 14.9% but needed +66% to break even, and the lift fades to zero by week 8. Recommendation: stop free night delivery, restore the Rs 25 fee, keep night only in Bengaluru and Mumbai.

## Deliverables
| | Link |
|---|---|
| Report (CFO memo on page 1) | https://github.com/rakeshhathack2145/zippto-night-owl-analysis/blob/main/report/zippto_night_owl_report.pdf |
| Live dashboard | https://zippto-night-owl-analysis-kpwhj26ndicno232hvze9a.streamlit.app/ |

## Repo map
- `src/01_clean.py` M1 data quality: every issue, rows affected, fix, before/after counts
- `sql/` DuckDB queries for M2 unit economics and M3 the 12 questions
- `src/` experiment analysis (M4) and dashboard data prep
- `dashboard/` Streamlit app (M5)
- `report/` report and CFO memo (M6, M7)
- `outputs/` logs and result tables
- `docs/ai-log.md` where AI helped, how I checked it, where it was wrong

## Reproduce
```bash
pip install -r requirements.txt
# download zippto_night_owl_v1.zip from the brief, unzip the CSVs into data/raw/
python src/01_clean.py             # M1 cleaning
python src/02_unit_economics.py    # M2 margin
python src/03_answers.py           # the 12 questions
python src/04_experiment.py        # M4 experiment
python src/05_dashboard_data.py    # data for the dashboard
python src/06_evidence.py          # memo numbers, forecast
python report/build_report.py      # the PDF report
streamlit run dashboard/app.py     # the dashboard
```
Raw data is not committed (37 MB); the clean script rebuilds everything.

## Key assumptions
- Night = 00:00-04:00 **IST**. `legacy_pos` timestamps are UTC and converted (+5:30); `app` timestamps are already IST.
- Net revenue = 22% x (GMV - discount) + delivery fee. Costs = rider cost by hour + Rs 7 packaging + night store cost (Rs 2,300 per night-enabled store per night, spread over that store-night's orders).
- Refunds are negative rows linked to their original order; cancelled and test orders are excluded.

Built with AI assistance; see `docs/ai-log.md`.
