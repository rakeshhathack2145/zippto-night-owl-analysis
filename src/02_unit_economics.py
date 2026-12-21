"""M2: run sql/02_unit_economics.sql in DuckDB and export result tables to outputs/."""
import duckdb, pathlib
con=duckdb.connect()
con.execute(pathlib.Path('sql/02_unit_economics.sql').read_text())
con.execute("COPY order_margin TO 'data/clean/order_margin.csv' (HEADER)")
for t in ['m2_by_hour','m2_by_band_city','m2_night_vs_day','m2_night_by_city_group','night_cost_reconciliation']:
    con.execute(f"COPY {t} TO 'outputs/{t}.csv' (HEADER)")
    print('\n==',t); print(con.execute(f'select * from {t}').df().round(2).to_string(index=False))
