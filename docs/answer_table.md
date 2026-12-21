# Answer table: the 12 business questions

Definitions: night = 00:00-04:00 IST; since launch = on/after 28 Sep 2026 IST; cleaned, delivered, non-refund orders; refunds linked to the original order.

## Setup (views used by every query)
```sql
CREATE VIEW o AS SELECT * FROM read_csv_auto('data/clean/orders_clean.csv');
CREATE VIEW stores AS SELECT * FROM read_csv_auto('data/raw/stores.csv');
CREATE VIEW rider AS SELECT * FROM read_csv_auto('data/raw/cost_rider_by_hour.csv');
CREATE VIEW deliv AS SELECT * FROM o WHERE status='DELIVERED' AND NOT is_refund_row;          -- delivered, cleaned
CREATE VIEW deliv_sl AS SELECT * FROM deliv WHERE created_ist >= TIMESTAMP '2026-09-28';       -- since launch
CREATE VIEW refunds AS SELECT parent_order_id AS order_id, -gmv AS refunded_gmv FROM o WHERE is_refund_row;  -- linked to the ORIGINAL order
CREATE VIEW nights AS SELECT DATE_DIFF('day', DATE '2026-09-28', MAX("date"))+1 AS n FROM deliv;   -- nights since launch (56): last real ORDER is 22 Nov; refund rows are stamped +6h so they must not extend the window
```

## Q1. Delivered orders after cleaning (all 16 weeks)
```sql
SELECT COUNT(*) AS delivered_orders FROM deliv
```

|   delivered_orders |
|-------------------:|
|             316981 |

## Q2. Net GMV by city since launch (ranked)
```sql
SELECT RANK() OVER (ORDER BY SUM(d.gmv)-COALESCE(SUM(r.refunded_gmv),0) DESC) AS rank, d.city,
       ROUND(SUM(d.gmv)-COALESCE(SUM(r.refunded_gmv),0)) AS net_gmv, ROUND(SUM(d.gmv)) AS gross_gmv, ROUND(COALESCE(SUM(r.refunded_gmv),0)) AS refunds
FROM deliv_sl d LEFT JOIN refunds r USING(order_id) GROUP BY d.city ORDER BY 1
```

|   rank | city      |     net_gmv |   gross_gmv |   refunds |
|-------:|:----------|------------:|------------:|----------:|
|      1 | Bengaluru | 3.21238e+07 | 3.27689e+07 |    645157 |
|      2 | Mumbai    | 2.9164e+07  | 2.97502e+07 |    586163 |
|      3 | Gurugram  | 1.70174e+07 | 1.73517e+07 |    334294 |
|      4 | Hyderabad | 1.68159e+07 | 1.7133e+07  |    317167 |

## Q3. Night share of orders since launch
```sql
SELECT ROUND(100.0*AVG(is_night::INT),2) AS night_share_pct, SUM(is_night::INT) AS night_orders, COUNT(*) AS all_orders FROM deliv_sl
```

|   night_share_pct |   night_orders |   all_orders |
|------------------:|---------------:|-------------:|
|             16.89 |          29343 |       173726 |

## Q4. AOV (GMV) night vs day
```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, ROUND(AVG(gmv),2) AS aov_gmv FROM deliv_sl GROUP BY 1 ORDER BY 1 DESC
```

| period   |   aov_gmv |
|:---------|----------:|
| night    |    475.08 |
| day      |    575.3  |

## Q5. On-time % night vs day
```sql
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, ROUND(100.0*AVG((delivered_minutes<=promised_minutes)::INT),2) AS on_time_pct FROM deliv_sl GROUP BY 1 ORDER BY 1 DESC
```

| period   |   on_time_pct |
|:---------|--------------:|
| night    |         80.31 |
| day      |         66.58 |

## Q6. Contribution margin per order night vs day
```sql
WITH base AS (SELECT d.is_night, COUNT(*) AS n,
    SUM(0.22*(d.gmv-d.discount)+d.delivery_fee) AS net_rev, SUM(r.rider_cost_per_order) AS rider, 7.0*COUNT(*) AS pack,
    SUM(0.22*COALESCE(f.refunded_gmv,0)) AS refund_loss
  FROM deliv_sl d JOIN rider r ON r.hour=d.hour LEFT JOIN refunds f USING(order_id) GROUP BY 1),
 store AS (SELECT (SELECT COUNT(*) FROM stores WHERE night_enabled)*(SELECT n FROM nights)*2300.0 AS cost)   -- every store-night since launch (16 stores x 56 nights x 2300)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period, n AS orders,
  ROUND((net_rev-rider-pack-CASE WHEN is_night THEN cost ELSE 0 END)/n,2) AS margin_per_order,
  ROUND((net_rev-refund_loss-rider-pack-CASE WHEN is_night THEN cost ELSE 0 END)/n,2) AS margin_per_order_net_of_refunds
FROM base, store ORDER BY 1 DESC
```

| period   |   orders |   margin_per_order |   margin_per_order_net_of_refunds |
|:---------|---------:|-------------------:|----------------------------------:|
| night    |    29343 |             -21.52 |                            -24.36 |
| day      |   144383 |              97.17 |                             94.88 |

## Q7. City with most negative margin per night order
```sql
WITH c AS (SELECT d.city, COUNT(*) AS n, SUM(0.22*(d.gmv-d.discount)+d.delivery_fee-r.rider_cost_per_order-7.0) AS pre
  FROM deliv_sl d JOIN rider r ON r.hour=d.hour WHERE d.is_night GROUP BY 1),
 s AS (SELECT city, COUNT(*)*(SELECT n FROM nights)*2300.0 AS cost FROM stores WHERE night_enabled GROUP BY 1)
SELECT c.city, c.n AS night_orders, ROUND((pre-cost)/n,2) AS margin_per_night_order FROM c JOIN s USING(city) ORDER BY 3
```

| city      |   night_orders |   margin_per_night_order |
|:----------|---------------:|-------------------------:|
| Hyderabad |           5061 |                   -52.14 |
| Gurugram  |           5239 |                   -50.65 |
| Mumbai    |           8973 |                    -9.41 |
| Bengaluru |          10070 |                    -1.77 |

## Q8. Night repeat rate
```sql
WITH x AS (SELECT customer_id, COUNT(*) AS n FROM deliv_sl WHERE is_night GROUP BY 1)
SELECT ROUND(100.0*AVG((n>=2)::INT),2) AS night_repeat_rate_pct, COUNT(*) AS night_customers, SUM((n>=2)::INT) AS repeaters FROM x
```

|   night_repeat_rate_pct |   night_customers |   repeaters |
|------------------------:|------------------:|------------:|
|                   85.72 |              8968 |        7687 |

## Q9. Refund rate night vs day
```sql
SELECT CASE WHEN d.is_night THEN 'night' ELSE 'day' END AS period, ROUND(100.0*SUM(COALESCE(r.refunded_gmv,0))/SUM(d.gmv),2) AS refund_rate_pct
FROM deliv_sl d LEFT JOIN refunds r USING(order_id) GROUP BY 1 ORDER BY 1 DESC
```

| period   |   refund_rate_pct |
|:---------|------------------:|
| night    |              2.72 |
| day      |              1.81 |

## Q10. Duplicate order rows removed
```sql
SELECT COUNT(*)-COUNT(DISTINCT order_id) AS duplicate_rows_removed FROM read_csv_auto('data/raw/orders.csv')
```

|   duplicate_rows_removed |
|-------------------------:|
|                     3702 |

## Q11. Raw rows stamped in UTC
```sql
SELECT COUNT(*) AS utc_rows FROM read_csv_auto('data/raw/orders.csv', all_varchar=true) WHERE created_at LIKE '%Z'
```

|   utc_rows |
|-----------:|
|     102224 |

## Q12. Night orders per assigned user, free vs control
```sql
WITH u AS (SELECT customer_id, experiment_group FROM read_csv_auto('data/raw/experiment_assignment.csv')),
 n AS (SELECT customer_id, COUNT(*) AS k FROM deliv_sl WHERE is_night GROUP BY 1),
 g AS (SELECT experiment_group, COUNT(*) AS users, SUM(COALESCE(k,0)) AS night_orders, SUM(COALESCE(k,0))*1.0/COUNT(*) AS per_user FROM u LEFT JOIN n USING(customer_id) GROUP BY 1)
SELECT experiment_group, users, night_orders, ROUND(per_user,4) AS night_orders_per_user,
  ROUND(100.0*(per_user/(SELECT per_user FROM g WHERE experiment_group='control')-1),2) AS lift_pct_vs_control FROM g ORDER BY 1
```

| experiment_group   |   users |   night_orders |   night_orders_per_user |   lift_pct_vs_control |
|:-------------------|--------:|---------------:|------------------------:|----------------------:|
| control            |   20902 |          13589 |                  0.6501 |                  0    |
| free_delivery      |   21098 |          15754 |                  0.7467 |                 14.85 |
