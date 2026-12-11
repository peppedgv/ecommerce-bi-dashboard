#!/usr/bin/env python3
"""Build the "Late deliveries cost stars" BI dashboard data layer.

Pipeline:
  1. Load the raw Olist CSVs (data_raw/) into SQLite.
  2. Run every query in queries.sql (the @export blocks) and write the
     results to data/*.csv.
  3. Export data/dashboard_data.json (KPIs + slim order-level facts) which
     dashboard.html embeds for its interactive filters.
  4. Print a verification summary: dashboard KPIs recomputed from the JSON
     must match the SQL KPI query exactly.

Source: Brazilian E-Commerce Public Dataset by Olist, downloaded 2026-12-11
from the official Olist GitHub copy (olist/work-at-olist-data). The same
dataset is published on Kaggle (CC BY-NC-SA 4.0).
Run: python3 build.py
"""
import csv
import json
import os
import re
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "data_raw")
OUT = os.path.join(BASE, "data")
DB = os.path.join(BASE, "olist.db")

TABLES = {
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}


def load_csv(con, table, path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.reader(fh)
        header = [h.strip() for h in next(reader)]
        cols = ", ".join(f'"{c}" TEXT' for c in header)
        con.execute(f'DROP TABLE IF EXISTS "{table}"')
        con.execute(f'CREATE TABLE "{table}" ({cols})')
        ph = ", ".join("?" * len(header))
        rows = [r for r in reader if len(r) == len(header)]
        con.executemany(f'INSERT INTO "{table}" VALUES ({ph})', rows)
    return len(rows)


def parse_queries(sql_text):
    """Split queries.sql into (setup_sql, [(export_name, select_sql)])."""
    setup, exports = [], []
    current_name, buf = None, []
    for line in sql_text.splitlines():
        m = re.match(r"\s*--\s*@export\s+(\S+)", line)
        if m:
            if buf:
                (exports.append((current_name, "\n".join(buf))) if current_name
                 else setup.append("\n".join(buf)))
            current_name, buf = m.group(1), []
        else:
            buf.append(line)
    if buf:
        (exports.append((current_name, "\n".join(buf))) if current_name
         else setup.append("\n".join(buf)))
    clean = []
    for name, sql in exports:
        sql = "\n".join(l for l in sql.splitlines()
                        if not l.strip().startswith("--")).strip().rstrip(";")
        if sql:
            clean.append((name, sql))
    setup_sql = "\n".join(l for l in "\n".join(setup).splitlines()
                          if not l.strip().startswith("--"))
    return setup_sql, clean


def main():
    os.makedirs(OUT, exist_ok=True)
    if os.path.exists(DB):
        os.remove(DB)
    con = sqlite3.connect(DB)
    for table, fname in TABLES.items():
        n = load_csv(con, table, os.path.join(RAW, fname))
        print(f"loaded {table}: {n} rows")
    # numeric columns used in arithmetic
    con.execute("UPDATE order_items SET price = CAST(price AS REAL), "
                "freight_value = CAST(freight_value AS REAL)")
    con.execute("UPDATE order_reviews SET review_score = CAST(review_score AS REAL)")
    con.executescript("""
        CREATE INDEX idx_orders_id ON orders(order_id);
        CREATE INDEX idx_items_order ON order_items(order_id);
        CREATE INDEX idx_reviews_order ON order_reviews(order_id);
        CREATE INDEX idx_customers_id ON customers(customer_id);
        CREATE INDEX idx_products_id ON products(product_id);
        CREATE INDEX idx_sellers_id ON sellers(seller_id);
    """)
    con.commit()

    sql_text = open(os.path.join(BASE, "queries.sql"), encoding="utf-8").read()
    setup_sql, exports = parse_queries(sql_text)
    con.executescript(setup_sql)

    results = {}
    for name, sql in exports:
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        results[name] = (cols, rows)
        with open(os.path.join(OUT, f"{name}.csv"), "w", newline="",
                  encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            w.writerows(rows)
        print(f"export {name}: {len(rows)} rows")

    # ---- dashboard JSON -------------------------------------------------
    kpi_cols, kpi_rows = results["kpis"]
    kpis = dict(zip(kpi_cols, kpi_rows[0]))
    fact_cols, fact_rows = results["dashboard_facts"]
    idx = {c: i for i, c in enumerate(fact_cols)}
    # compact encoding for the embedded dashboard: dictionary indices for
    # month/category/state/bucket/seller keep the HTML file lean.
    months = sorted({r[idx["purchase_month"]] for r in fact_rows})
    cats = sorted({r[idx["category"]] for r in fact_rows})
    states = sorted({r[idx["customer_state"]] for r in fact_rows})
    buckets = ["On time / early", "1-3 days late", "4-7 days late",
               "8-14 days late", "15+ days late"]
    sellers = sorted({r[idx["seller_id"]] for r in fact_rows})
    mi = {v: i for i, v in enumerate(months)}
    ci = {v: i for i, v in enumerate(cats)}
    si = {v: i for i, v in enumerate(states)}
    bi = {v: i for i, v in enumerate(buckets)}
    sei = {v: i for i, v in enumerate(sellers)}
    facts = [[mi[r[idx["purchase_month"]]], ci[r[idx["category"]]],
              si[r[idx["customer_state"]]], bi[r[idx["delay_bucket"]]],
              r[idx["is_late"]], r[idx["delay_days"]], r[idx["revenue"]],
              r[idx["review_score"]], sei[r[idx["seller_id"]]]]
             for r in fact_rows]
    payload = {
        "kpis_sql": kpis,
        "dicts": {"months": months, "categories": cats, "states": states,
                  "buckets": buckets, "sellers": sellers},
        "fact_columns": ["month", "category", "state", "delay_bucket",
                         "is_late", "delay_days", "revenue",
                         "review_score", "seller_id"],
        "facts": facts,
        "monthly_trend": [dict(zip(results["monthly_trend"][0], r))
                          for r in results["monthly_trend"][1]],
        "delay_vs_review": [dict(zip(results["delay_vs_review"][0], r))
                            for r in results["delay_vs_review"][1]],
        "category_performance": [dict(zip(results["category_performance"][0], r))
                                 for r in results["category_performance"][1]],
        "state_performance": [dict(zip(results["state_performance"][0], r))
                              for r in results["state_performance"][1]],
        "top_sellers": [dict(zip(results["top_sellers"][0], r))
                        for r in results["top_sellers"][1]],
        "rfm_segments": [dict(zip(results["rfm_segments"][0], r))
                         for r in results["rfm_segments"][1]],
    }
    with open(os.path.join(OUT, "dashboard_data.json"), "w",
              encoding="utf-8") as fh:
        json.dump(payload, fh, separators=(",", ":"))
    print(f"dashboard_data.json: {len(facts)} fact rows")

    # ---- verification: KPIs recomputed from JSON facts vs SQL -----------
    n = len(facts)
    rev = sum(f[6] for f in facts)
    late = sum(f[4] for f in facts)
    scored = [f[7] for f in facts if f[7] is not None]
    checks = {
        "orders": (n, kpis["orders"]),
        "revenue": (round(rev, 2), kpis["revenue"]),
        "pct_late": (round(100.0 * late / n, 2), kpis["pct_late"]),
        "avg_review_score": (round(sum(scored) / len(scored), 3),
                             kpis["avg_review_score"]),
    }
    ok = True
    for name, (js, sql) in checks.items():
        match = abs(js - sql) < 0.01
        ok &= match
        print(f"verify {name}: json={js} sql={sql} -> {'OK' if match else 'MISMATCH'}")
    if not ok:
        sys.exit("VERIFICATION FAILED")
    print("All dashboard numbers verified against SQL output.")


if __name__ == "__main__":
    main()
