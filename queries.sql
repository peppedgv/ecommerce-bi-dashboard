-- ============================================================================
-- Late deliveries cost stars — SQL layer (SQLite dialect, DuckDB-compatible
-- for the most part). Every number shown in the dashboard is produced by one
-- of the queries below. build.py loads the raw Olist CSVs into SQLite, runs
-- these statements and exports the results to data/*.csv + dashboard JSON.
--
-- Business question: how do late deliveries affect customer reviews and
-- revenue, and where (which categories, states, sellers) is the damage
-- concentrated?
--
-- Definitions used consistently across all queries:
--   * Delivered orders only (order_status = 'delivered').
--   * Revenue = sum of item prices (GMV, freight excluded; freight is
--     tracked separately in the fact query).
--   * Late = delivered to the customer after the estimated delivery date.
--   * delay_days = delivered date - estimated date, in whole days
--     (negative = early).
--   * One review per order: when an order has several reviews, the most
--     recent one wins (ROW_NUMBER window in q00).
--   * Main category of an order = category of its most expensive item.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- q00_fact_orders: order-level fact table (one row per delivered order).
-- Demonstrates: CTEs, ROW_NUMBER window for review de-duplication and for
-- picking the main item, date arithmetic, CASE bucketing.
-- ----------------------------------------------------------------------------
CREATE TABLE fact_orders AS
WITH latest_review AS (
    SELECT
        order_id,
        CAST(NULLIF(review_score, '') AS REAL) AS review_score,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY review_creation_date DESC, review_id DESC
        ) AS rn
    FROM order_reviews
),
main_item AS (
    SELECT
        order_id,
        product_id,
        seller_id,
        price,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY price DESC, order_item_id ASC
        ) AS rn
    FROM order_items
),
order_totals AS (
    SELECT
        order_id,
        SUM(price)         AS revenue,
        SUM(freight_value) AS freight,
        COUNT(*)           AS items
    FROM order_items
    GROUP BY order_id
),
base AS (
    SELECT
        o.order_id,
        o.customer_id,
        c.customer_unique_id,
        c.customer_state,
        substr(o.order_purchase_timestamp, 1, 7) AS purchase_month,
        CAST(julianday(date(o.order_delivered_customer_date))
             - julianday(date(o.order_estimated_delivery_date)) AS INTEGER)
                                                  AS delay_days,
        t.revenue,
        t.freight,
        t.items,
        r.review_score,
        COALESCE(tr.product_category_name_english,
                 p.product_category_name,
                 'unknown')                       AS category,
        mi.seller_id
    FROM orders o
    JOIN customers c      ON c.customer_id = o.customer_id
    JOIN order_totals t   ON t.order_id = o.order_id
    JOIN main_item mi     ON mi.order_id = o.order_id AND mi.rn = 1
    LEFT JOIN products p  ON p.product_id = mi.product_id
    LEFT JOIN category_translation tr
                          ON tr.product_category_name = p.product_category_name
    LEFT JOIN latest_review r
                          ON r.order_id = o.order_id AND r.rn = 1
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
      AND o.order_delivered_customer_date <> ''
)
SELECT
    order_id,
    customer_id,
    customer_unique_id,
    customer_state,
    purchase_month,
    delay_days,
    CASE WHEN delay_days > 0 THEN 1 ELSE 0 END AS is_late,
    CASE
        WHEN delay_days <= 0 THEN 'On time / early'
        WHEN delay_days BETWEEN 1 AND 3 THEN '1-3 days late'
        WHEN delay_days BETWEEN 4 AND 7 THEN '4-7 days late'
        WHEN delay_days BETWEEN 8 AND 14 THEN '8-14 days late'
        ELSE '15+ days late'
    END AS delay_bucket,
    revenue,
    freight,
    items,
    review_score,
    category,
    seller_id
FROM base;

-- ----------------------------------------------------------------------------
-- q01_kpis: headline KPIs.
-- ----------------------------------------------------------------------------
-- @export kpis
SELECT
    COUNT(*)                                   AS orders,
    ROUND(SUM(revenue), 2)                     AS revenue,
    ROUND(SUM(revenue) / COUNT(*), 2)          AS avg_ticket,
    ROUND(100.0 * AVG(is_late), 2)             AS pct_late,
    ROUND(AVG(review_score), 3)                AS avg_review_score,
    SUM(CASE WHEN review_score IS NOT NULL THEN 1 ELSE 0 END)
                                               AS orders_with_review,
    ROUND(AVG(CASE WHEN is_late = 0 THEN review_score END), 3)
                                               AS avg_score_on_time,
    ROUND(AVG(CASE WHEN is_late = 1 THEN review_score END), 3)
                                               AS avg_score_late,
    ROUND(SUM(CASE WHEN is_late = 1 THEN revenue ELSE 0 END), 2)
                                               AS revenue_late_orders,
    ROUND(100.0 * SUM(CASE WHEN is_late = 1 THEN revenue ELSE 0 END)
          / SUM(revenue), 2)                   AS pct_revenue_late
FROM fact_orders;

-- ----------------------------------------------------------------------------
-- q02_monthly_trend: monthly orders/revenue with 3-month rolling averages
-- (window functions over the monthly aggregate) and month-over-month growth
-- (LAG window).
-- ----------------------------------------------------------------------------
-- @export monthly_trend
WITH monthly AS (
    SELECT
        purchase_month,
        COUNT(*)                        AS orders,
        ROUND(SUM(revenue), 2)          AS revenue,
        ROUND(100.0 * AVG(is_late), 2)  AS pct_late,
        ROUND(AVG(review_score), 3)     AS avg_review_score
    FROM fact_orders
    GROUP BY purchase_month
)
SELECT
    purchase_month,
    orders,
    revenue,
    pct_late,
    avg_review_score,
    ROUND(AVG(revenue) OVER (
        ORDER BY purchase_month
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS revenue_3m_rolling,
    ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY purchase_month))
          / LAG(revenue) OVER (ORDER BY purchase_month), 2) AS revenue_mom_pct
FROM monthly
ORDER BY purchase_month;

-- ----------------------------------------------------------------------------
-- q03_delay_vs_review: the core "late deliveries cost stars" evidence.
-- Average review score and 1-star share by delay bucket, plus the revenue
-- exposed in each bucket.
-- ----------------------------------------------------------------------------
-- @export delay_vs_review
SELECT
    delay_bucket,
    COUNT(*)                                        AS orders,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_orders,
    ROUND(SUM(revenue), 2)                          AS revenue,
    ROUND(AVG(review_score), 3)                     AS avg_review_score,
    ROUND(100.0 * AVG(CASE WHEN review_score = 1 THEN 1.0 ELSE 0 END), 2)
                                                    AS pct_1_star,
    ROUND(100.0 * AVG(CASE WHEN review_score = 5 THEN 1.0 ELSE 0 END), 2)
                                                    AS pct_5_star,
    ROUND(AVG(delay_days), 2)                       AS avg_delay_days
FROM fact_orders
WHERE review_score IS NOT NULL
GROUP BY delay_bucket
ORDER BY MIN(delay_days);

-- ----------------------------------------------------------------------------
-- q04_category_performance: per-category KPIs with revenue rank (RANK window)
-- and share of revenue.
-- ----------------------------------------------------------------------------
-- @export category_performance
WITH cat AS (
    SELECT
        category,
        COUNT(*)                       AS orders,
        ROUND(SUM(revenue), 2)         AS revenue,
        ROUND(SUM(revenue) / COUNT(*), 2) AS avg_ticket,
        ROUND(100.0 * AVG(is_late), 2) AS pct_late,
        ROUND(AVG(review_score), 3)    AS avg_review_score
    FROM fact_orders
    GROUP BY category
)
SELECT
    category,
    orders,
    revenue,
    ROUND(100.0 * revenue / SUM(revenue) OVER (), 2) AS pct_revenue,
    avg_ticket,
    pct_late,
    avg_review_score,
    RANK() OVER (ORDER BY revenue DESC)              AS revenue_rank
FROM cat
ORDER BY revenue DESC;

-- ----------------------------------------------------------------------------
-- q05_state_performance: per-state KPIs with a "damage index": late orders
-- weighted by the review-score drop vs on-time orders in the same state.
-- ----------------------------------------------------------------------------
-- @export state_performance
WITH st AS (
    SELECT
        customer_state,
        COUNT(*)                        AS orders,
        ROUND(SUM(revenue), 2)          AS revenue,
        ROUND(100.0 * AVG(is_late), 2)  AS pct_late,
        ROUND(AVG(review_score), 3)     AS avg_review_score,
        ROUND(AVG(CASE WHEN is_late = 0 THEN review_score END), 3)
                                        AS avg_score_on_time,
        ROUND(AVG(CASE WHEN is_late = 1 THEN review_score END), 3)
                                        AS avg_score_late,
        ROUND(AVG(delay_days), 2)       AS avg_delay_days
    FROM fact_orders
    GROUP BY customer_state
)
SELECT
    customer_state,
    orders,
    revenue,
    pct_late,
    avg_review_score,
    avg_score_on_time,
    avg_score_late,
    ROUND(avg_score_on_time - avg_score_late, 3) AS score_drop_when_late,
    avg_delay_days
FROM st
ORDER BY orders DESC;

-- ----------------------------------------------------------------------------
-- q06_top_sellers: top sellers by revenue with late rate and review score;
-- RANK window + revenue share. Minimum 50 orders to avoid noise.
-- ----------------------------------------------------------------------------
-- @export top_sellers
WITH s AS (
    SELECT
        f.seller_id,
        se.seller_state,
        COUNT(*)                        AS orders,
        ROUND(SUM(f.revenue), 2)        AS revenue,
        ROUND(100.0 * AVG(f.is_late), 2) AS pct_late,
        ROUND(AVG(f.review_score), 3)   AS avg_review_score
    FROM fact_orders f
    JOIN sellers se ON se.seller_id = f.seller_id
    GROUP BY f.seller_id, se.seller_state
    HAVING COUNT(*) >= 50
)
SELECT
    seller_id,
    seller_state,
    orders,
    revenue,
    ROUND(100.0 * revenue / SUM(revenue) OVER (), 2) AS pct_revenue,
    pct_late,
    avg_review_score,
    RANK() OVER (ORDER BY revenue DESC) AS revenue_rank
FROM s
ORDER BY revenue DESC
LIMIT 20;

-- ----------------------------------------------------------------------------
-- q07_rfm_segments: RFM segmentation of repeat customers (NTILE windows).
-- Shows classic marketing analytics on top of the same fact table.
-- Reference date = max purchase date in the dataset.
-- ----------------------------------------------------------------------------
-- @export rfm_segments
WITH ref AS (
    SELECT MAX(order_purchase_timestamp) AS ref_date FROM orders
),
cust AS (
    SELECT
        f.customer_unique_id,
        CAST(julianday((SELECT ref_date FROM ref))
             - julianday(MAX(f.purchase_month || '-01')) AS INTEGER) AS recency_days_approx,
        COUNT(*)              AS frequency,
        ROUND(SUM(f.revenue), 2) AS monetary
    FROM fact_orders f
    GROUP BY f.customer_unique_id
    HAVING COUNT(*) >= 2
),
scored AS (
    SELECT
        customer_unique_id,
        recency_days_approx,
        frequency,
        monetary,
        NTILE(4) OVER (ORDER BY recency_days_approx DESC) AS r_score,
        NTILE(4) OVER (ORDER BY frequency ASC)            AS f_score,
        NTILE(4) OVER (ORDER BY monetary ASC)             AS m_score
    FROM cust
)
SELECT
    CASE
        WHEN r_score >= 3 AND f_score >= 3 AND m_score >= 3 THEN 'Champions'
        WHEN f_score >= 3 THEN 'Loyal'
        WHEN r_score >= 3 THEN 'Recent'
        WHEN r_score = 1 THEN 'At risk'
        ELSE 'Regular'
    END AS segment,
    COUNT(*)                        AS customers,
    ROUND(SUM(monetary), 2)         AS revenue,
    ROUND(AVG(frequency), 2)        AS avg_orders,
    ROUND(AVG(monetary), 2)         AS avg_spend
FROM scored
GROUP BY segment
ORDER BY revenue DESC;

-- ----------------------------------------------------------------------------
-- q08_dashboard_facts: slim order-level export that feeds the interactive
-- dashboard (filters recompute KPIs client-side from these rows). This is
-- the same fact table, nothing is re-derived in JavaScript that SQL has
-- not already defined.
-- ----------------------------------------------------------------------------
-- @export dashboard_facts
SELECT
    purchase_month,
    category,
    customer_state,
    delay_bucket,
    is_late,
    delay_days,
    ROUND(revenue, 2) AS revenue,
    review_score,
    seller_id
FROM fact_orders
ORDER BY purchase_month;
