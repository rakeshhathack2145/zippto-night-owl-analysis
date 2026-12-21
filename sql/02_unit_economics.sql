-- M2 UNIT ECONOMICS  (DuckDB). Run from repo root via: python src/02_unit_economics.py
-- Ladder: GMV -> net revenue after discounts -> minus rider, packaging, night-store cost = contribution margin per order
-- Constants come from cost_sheet.json: 22% margin on goods, Rs 7 packaging, Rs 2300 per night-enabled store per night

CREATE OR REPLACE TABLE orders AS
SELECT o.*, s.night_enabled
FROM read_csv_auto('data/clean/orders_clean.csv') o
JOIN read_csv_auto('data/raw/stores.csv') s USING (store_id);

-- Refunds are PARTIAL (20-100% of GMV) and stamped 6h after the order. Charge them back to the ORIGINAL order,
-- otherwise a 22:00-02:00 order's refund lands in the wrong hour band.
CREATE OR REPLACE TABLE refund_adj AS
SELECT parent_order_id AS order_id, SUM(gmv) AS refund_gmv   -- negative
FROM orders WHERE is_refund_row GROUP BY 1;

-- Night store cost: 2300 per night-enabled store per night (00:00-04:00 IST) since launch, spread over that store-night's delivered orders
CREATE OR REPLACE TABLE store_night AS
SELECT store_id, "date" AS night_date, COUNT(*) AS n_orders
FROM orders WHERE NOT is_refund_row AND status='DELIVERED' AND is_night AND night_enabled
GROUP BY 1,2;

CREATE OR REPLACE TABLE order_margin AS
SELECT
  o.order_id, o.customer_id, o.store_id, o.city, o.experiment_group, o."date", o.hour, o.hour_band, o.is_night, o.promo_code,
  o.gmv, o.discount, o.delivery_fee,
  0.22*(o.gmv-o.discount) + o.delivery_fee                        AS net_revenue_before_refund,
  0.22*COALESCE(r.refund_gmv,0)                                    AS refund_revenue_loss,       -- goods margin given back; fee not refunded
  c.rider_cost_per_order                                           AS rider_cost,
  7.0                                                              AS packaging_cost,
  CASE WHEN o.is_night AND o.night_enabled THEN 2300.0/sn.n_orders ELSE 0 END AS night_store_cost,
  COALESCE(r.refund_gmv,0) AS refund_gmv
FROM orders o
JOIN read_csv_auto('data/raw/cost_rider_by_hour.csv') c ON c.hour=o.hour
LEFT JOIN refund_adj r ON r.order_id=o.order_id
LEFT JOIN store_night sn ON sn.store_id=o.store_id AND sn.night_date=o."date"
WHERE NOT o.is_refund_row AND o.status='DELIVERED';

ALTER TABLE order_margin ADD COLUMN contribution_margin DOUBLE;
UPDATE order_margin SET contribution_margin =
  net_revenue_before_refund + refund_revenue_loss - rider_cost - packaging_cost - night_store_cost;

-- Reconciliation: store-nights with zero delivered orders have cost nobody absorbs
CREATE OR REPLACE TABLE night_cost_reconciliation AS
WITH nights AS (SELECT (SELECT COUNT(DISTINCT night_date) FROM store_night) AS n_nights_with_orders,
                       (SELECT DATE_DIFF('day', DATE '2026-09-28', MAX("date"))+1 FROM order_margin) AS n_nights_since_launch,
                       (SELECT COUNT(*) FROM read_csv_auto('data/raw/stores.csv') WHERE night_enabled) AS n_stores)
SELECT n_stores, n_nights_since_launch, n_stores*n_nights_since_launch*2300.0 AS total_night_store_cost,
       (SELECT SUM(night_store_cost) FROM order_margin) AS allocated_to_orders,
       n_stores*n_nights_since_launch*2300.0 - (SELECT SUM(night_store_cost) FROM order_margin) AS unallocated
FROM nights;

-- Reporting tables
CREATE OR REPLACE TABLE m2_by_hour AS
SELECT hour, COUNT(*) orders, AVG(gmv) gmv_per_order, AVG(net_revenue_before_refund+refund_revenue_loss) net_rev_per_order,
       AVG(rider_cost) rider, AVG(night_store_cost) night_store, AVG(contribution_margin) margin_per_order,
       SUM(contribution_margin) total_margin, AVG((contribution_margin>0)::INT) pct_margin_positive
FROM order_margin GROUP BY 1 ORDER BY 1;

CREATE OR REPLACE TABLE m2_by_band_city AS
SELECT hour_band, city, COUNT(*) orders, AVG(contribution_margin) margin_per_order, SUM(contribution_margin) total_margin,
       AVG((contribution_margin>0)::INT) pct_margin_positive
FROM order_margin GROUP BY 1,2 ORDER BY 1,2;

CREATE OR REPLACE TABLE m2_night_vs_day AS
SELECT CASE WHEN is_night THEN 'night 00-04' ELSE 'day' END AS period, COUNT(*) orders,
       AVG(gmv) gmv, AVG(discount) discount, AVG(delivery_fee) fee, AVG(net_revenue_before_refund+refund_revenue_loss) net_rev,
       AVG(rider_cost) rider, AVG(packaging_cost) packaging, AVG(night_store_cost) night_store, AVG(contribution_margin) margin_per_order,
       SUM(contribution_margin) total_margin
FROM order_margin WHERE "date" >= DATE '2026-09-28' GROUP BY 1 ORDER BY 1;

CREATE OR REPLACE TABLE m2_night_by_city_group AS
SELECT city, experiment_group, COUNT(*) orders, AVG(delivery_fee) fee, AVG(contribution_margin) margin_per_order, SUM(contribution_margin) total_margin
FROM order_margin WHERE is_night GROUP BY 1,2 ORDER BY 1,2;
