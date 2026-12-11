# Late deliveries cost stars — E-commerce BI Dashboard

Business-intelligence project on ~100k real e-commerce orders: how delivery
delays affect customer reviews and revenue, and where the damage is
concentrated. Built as a portfolio project by Giuseppe Di Giovanni
(Junior Data & AI Analyst, 8+ years in pharmaceutical e-commerce operations).

**Open `dashboard.html` in a browser** — it is a self-contained interactive
dashboard (KPI cards, working filters by period / category / state /
delivery status, linked charts and detail tables). No server needed.

## Business question

Late deliveries are an operational problem; are they also a measurable
commercial problem? Specifically: how much review score is lost when an
order arrives late, at what delay threshold does the damage explode, and
which categories, states and sellers carry the exposure?

## Key findings (verified from the SQL layer)

- On-time orders average **4.29/5**; late orders average **2.27/5** — a
  **2.02-point drop**. Late orders are 6.77% of delivered orders but carry
  R$ 985,924 of revenue (7.46%).
- The damage concentrates **after day 4**: 1–3 days late → 3.29/5 (25.1%
  one-star); 4–7 days → 2.11/5 (58.6% one-star); 15+ days → 1.72/5
  (69.1% one-star, vs 6.6% for on-time orders).
- Geography matters: RJ has a 12.11% late rate and a 2.33-point score drop
  when late, vs SP at 4.49% late (1.78-point drop).
- Top revenue categories: health & beauty (R$ 1.23M), watches & gifts
  (R$ 1.17M), bed/bath/table (R$ 1.02M) — all with ~7.5% late rates, so
  the problem is systemic, not category-specific.

**Recommendation:** treat the 4-day delay threshold as an operational
alarm: proactive customer contact and expedited handling for orders
predicted to slip beyond it, prioritising high-drop states (RJ first) and
the sellers with the worst late rates among top-revenue sellers.

![Review score by delivery delay](charts/chart_delay_vs_review.svg)

## Data

Brazilian E-Commerce Public Dataset by Olist: real, anonymised marketplace
orders (99,441 orders; 96,470 delivered orders analysed), Sep 2016 –
Aug 2018. Downloaded 2026-12-11 from the official Olist GitHub copy
(`olist/work-at-olist-data`); also published on Kaggle (CC BY-NC-SA 4.0).
Raw CSVs are not committed (size); `build.py` documents the source and
expects them in `data_raw/`. Aggregated outputs are in `data/`, including
a 500-row sample of the dashboard fact export.

## Method (SQL first, dashboard second)

`queries.sql` is the analytical core — every dashboard number is produced
by one of its queries:

- `q00` order-level fact table: CTEs, `ROW_NUMBER` windows to de-duplicate
  reviews (most recent wins) and pick each order's main item, date
  arithmetic for delay days and buckets.
- `q01` headline KPIs; `q02` monthly trend with 3-month rolling averages
  and month-over-month growth (window functions); `q03` delay-vs-review
  evidence; `q04` category performance with `RANK`; `q05` state score-drop
  index; `q06` top sellers; `q07` RFM segmentation with `NTILE`; `q08`
  slim fact export feeding the dashboard filters.

`build.py` loads the CSVs into SQLite, runs the queries, exports
`data/*.csv` + `dashboard_data.json`, and **verifies** that KPIs
recomputed from the dashboard payload match the SQL KPI query exactly.
`make_dashboard.py` embeds the JSON into the self-contained
`dashboard.html` (vanilla JS + inline SVG, no external dependencies).

Definitions: delivered orders only; revenue = item prices (GMV, freight
excluded); late = delivered after the estimated date; order category =
category of its most expensive item.

## How to run

```bash
# 1. download the 8 Olist CSVs into data_raw/ (see build.py header)
python3 build.py           # SQL -> data/*.csv + dashboard_data.json (+ verification)
python3 make_dashboard.py  # -> dashboard.html
```

## Limitations

- Observational data: the delay–score relationship is strong and monotone
  but not a randomised experiment; unobserved factors (e.g. product
  quality) may contribute.
- Review scores exist for 95,824 of 96,470 delivered orders (99.3%);
  reviewers are self-selected.
- 2016 months are sparse (dataset ramp-up); the dashboard defaults to
  Jan 2017 – Aug 2018.
- Revenue is GMV at item prices; marketplace fees, returns and freight
  economics are out of scope.
