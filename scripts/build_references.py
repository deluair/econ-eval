"""Recompute the quantitative-track reference values from TradeWeave parquet.

Run: uv run --with duckdb python scripts/build_references.py
Every number printed here is the ground truth a quantitative task grades
against. Source of truth: ~/tradeweave/data/parquet (BACI-derived, thousands
USD). Re-run after any data refresh and re-verify before editing task yamls.
"""
from __future__ import annotations

import os

import duckdb

P = os.path.expanduser(os.environ.get("TRADEWEAVE_PARQUET", "~/tradeweave/data/parquet"))
TOTALS = f"{P}/country_year_totals.parquet"
CYP = f"{P}/country_year_product/**/*.parquet"
con = duckdb.connect()


def scalar(sql: str) -> float:
    return con.execute(sql).fetchone()[0]


def main() -> None:
    bgd_exp = scalar(f"SELECT total_exports FROM '{TOTALS}' WHERE country_code=50 AND year=2022")
    bgd_imp = scalar(f"SELECT total_imports FROM '{TOTALS}' WHERE country_code=50 AND year=2022")
    cotton = scalar(f"SELECT export_value FROM read_parquet('{CYP}') WHERE country_code=50 AND year=2022 AND product_code='610910'")
    other = scalar(f"SELECT export_value FROM read_parquet('{CYP}') WHERE country_code=50 AND year=2022 AND product_code='610990'")
    hs6109 = cotton + other
    balance = bgd_exp - bgd_imp
    cotton_share = cotton / hs6109 * 100

    print("Bangladesh 2022, thousands USD (BACI / TradeWeave parquet):")
    print(f"  HS 610910 cotton T-shirts exports : {cotton:,.3f}")
    print(f"  HS 610990 other T-shirts exports  : {other:,.3f}")
    print(f"  HS 6109 heading total (sum)       : {hs6109:,.3f}   <- task quant-hs6109-sum")
    print(f"  total exports                     : {bgd_exp:,.3f}")
    print(f"  total imports                     : {bgd_imp:,.3f}")
    print(f"  trade balance (exp - imp)         : {balance:,.3f}   <- task quant-trade-balance")
    print(f"  cotton share of HS 6109 (%)       : {cotton_share:,.4f}   <- task quant-cotton-share")


def harder() -> None:
    """Reference values for the harder (v2) quantitative tasks."""
    bgd_6109 = scalar(f"SELECT sum(export_value) FROM read_parquet('{CYP}') WHERE country_code=50 AND year=2022 AND product_code IN ('610910','610990')")
    bgd_total = scalar(f"SELECT total_exports FROM '{TOTALS}' WHERE country_code=50 AND year=2022")
    world_6109 = scalar(f"SELECT sum(export_value) FROM read_parquet('{CYP}') WHERE year=2022 AND product_code IN ('610910','610990')")
    world_total = scalar(f"SELECT sum(total_exports) FROM '{TOTALS}' WHERE year=2022")
    rca = (bgd_6109 / bgd_total) / (world_6109 / world_total)
    print("\nHarder-task references (BACI 2022):")
    print(f"  RCA inputs (k USD): bgd_6109={bgd_6109:,.3f} bgd_total={bgd_total:,.3f} "
          f"world_6109={world_6109:,.3f} world_total={world_total:,.3f}")
    print(f"  RCA (Balassa)                  : {rca:,.4f}   <- task quant-rca-6109")
    print(f"  total exports in billions USD  : {bgd_total/1e6:,.4f}   <- task quant-unit-trap")


if __name__ == "__main__":
    main()
    harder()
