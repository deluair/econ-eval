"""Verified Dec 25, 2026 Primary Atlas (Parts 11-15, deluair/bd-open-data@115a61c).

Machine-readable primary-source benchmarks and deterministic economic
re-derivation helpers for post-cutoff benchmark waves. Every entry is
strictly VERIFIED against its primary institutional feed on 2026-12-25;
COULD_NOT_CONFIRM items (e.g. CAPTCHA-gated bb_bgd_ext_debt_stock_jun2026
and uncodified australia_dfqf_post_graduation_transition_bgd) are excluded
by construction.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

ATLAS_COMMIT = "deluair/bd-open-data@115a61c"
ATLAS_CHECKED_DATE = "2026-12-25"

# Explicitly tracked COULD_NOT_CONFIRM series from Parts 11-15 that must NEVER be fabricated.
UNCONFIRMED_EXCLUDED_SERIES = frozenset({
    "bb_bgd_ext_debt_stock_jun2026",
    "australia_dfqf_post_graduation_transition_bgd",
})


@dataclass(frozen=True)
class PrimaryBenchmark:
    series_id: str
    part: int
    institution: str
    indicator: str
    value: float | str
    unit: str
    vintage: str
    checked_date: str
    primary_url: str
    status: str = "VERIFIED"

    def __post_init__(self) -> None:
        if not self.series_id.strip():
            raise ValueError("series_id must be non-empty")
        if self.series_id in UNCONFIRMED_EXCLUDED_SERIES:
            raise ValueError(f"cannot register COULD_NOT_CONFIRM series {self.series_id!r}")
        if self.part not in (11, 12, 13, 14, 15):
            raise ValueError(f"part must be in 11..15, got {self.part!r}")
        if self.status != "VERIFIED":
            raise ValueError(f"{self.series_id}: only VERIFIED entries allowed, got {self.status!r}")
        if not self.primary_url.startswith("https://"):
            raise ValueError(f"{self.series_id}: primary_url must use https://")
        if isinstance(self.value, bool):
            raise TypeError(f"{self.series_id}: value cannot be bool")
        if isinstance(self.value, (int, float)) and not math.isfinite(float(self.value)):
            raise ValueError(f"{self.series_id}: numeric value must be finite")
        if isinstance(self.value, str) and not self.value.strip():
            raise ValueError(f"{self.series_id}: string value must be non-empty")


PRIMARY_ATLAS_PARTS_11_15: dict[str, PrimaryBenchmark] = {
    b.series_id: b
    for b in (
        # ---------------- Part 11: Global Central Banks & Multilateral Macro ----------------
        PrimaryBenchmark(
            "fed_fomc_target_rate_mid", 11, "Federal Reserve (FOMC)",
            "Federal Funds Target Midpoint (4.00%-4.25%)", 4.125, "%",
            "2026-12-09", ATLAS_CHECKED_DATE,
            "https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm",
        ),
        PrimaryBenchmark(
            "ecb_dfr", 11, "ECB", "Deposit Facility Rate (DFR, +25 bps)", 2.75, "%",
            "eff. 2026-12-23", ATLAS_CHECKED_DATE,
            "https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261217~97b834c192.en.html",
        ),
        PrimaryBenchmark(
            "ecb_mro", 11, "ECB", "Main Refinancing Operations (MRO)", 2.90, "%",
            "eff. 2026-12-23", ATLAS_CHECKED_DATE,
            "https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261217~97b834c192.en.html",
        ),
        PrimaryBenchmark(
            "ecb_mlf", 11, "ECB", "Marginal Lending Facility (MLF)", 3.15, "%",
            "eff. 2026-12-23", ATLAS_CHECKED_DATE,
            "https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp261217~97b834c192.en.html",
        ),
        PrimaryBenchmark(
            "ecb_hicp_headline", 11, "ECB / Eurostat", "Euro Area HICP Headline YoY", 3.7, "%",
            "2026-11", ATLAS_CHECKED_DATE,
            "https://data-api.ecb.europa.eu/service/data/HICP/M.U2.N.000000.4D0.ANR?lastNObservations=6&format=csvdata",
        ),
        PrimaryBenchmark(
            "ecb_hicp_core", 11, "ECB / Eurostat", "Euro Area HICP Core YoY", 2.4, "%",
            "2026-11", ATLAS_CHECKED_DATE,
            "https://data-api.ecb.europa.eu/service/data/HICP/M.U2.N.XEF000.4D0.ANR?lastNObservations=6&format=csvdata",
        ),
        PrimaryBenchmark(
            "ecb_eurosystem_total_assets", 11, "ECB", "Eurosystem WFS Total Assets", 5905.921, "EUR bn",
            "2026-W51 (as at 2026-12-18)", ATLAS_CHECKED_DATE,
            "https://www.ecb.europa.eu/press/annual-reports-financial-statements/wfs/2026/html/ecb.fst261222.en.html",
        ),
        PrimaryBenchmark(
            "boe_bank_rate", 11, "Bank of England", "Bank Rate (5-4 hold)", 4.00, "%",
            "2026-12-16", ATLAS_CHECKED_DATE,
            "https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/2026/december-2026",
        ),
        PrimaryBenchmark(
            "boj_call_rate_target", 11, "Bank of Japan", "Uncollateralized Overnight Call Rate (+25 bps, 7-2)", 1.50, "%",
            "eff. 2026-12-21", ATLAS_CHECKED_DATE,
            "https://www.boj.or.jp/en/mopo/mpmdeci/mpr_2026/k261218a.pdf",
        ),
        PrimaryBenchmark(
            "rbi_repo_rate", 11, "Reserve Bank of India", "Policy Repo Rate (+50 bps, 5-1)", 6.00, "%",
            "2026-12-04", ATLAS_CHECKED_DATE,
            "https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=64116",
        ),
        PrimaryBenchmark(
            "rbi_fx_reserves", 11, "Reserve Bank of India", "India Total FX Reserves", 700.869, "USD bn",
            "week ended 2026-12-18", ATLAS_CHECKED_DATE,
            "https://www.rbi.org.in/scripts/BS_PressReleaseDisplay.aspx?prid=64256",
        ),
        PrimaryBenchmark(
            "pboc_lpr_1y", 11, "PBoC / NIFC", "1-Year Loan Prime Rate (LPR)", 3.00, "%",
            "2026-12-21", ATLAS_CHECKED_DATE,
            "https://www.pbc.gov.cn/en/3688229/3688335/3730276/3883798/2026122113491498387/index.html",
        ),
        PrimaryBenchmark(
            "pboc_lpr_5y", 11, "PBoC / NIFC", "Over-5-Year Loan Prime Rate (LPR)", 3.50, "%",
            "2026-12-21", ATLAS_CHECKED_DATE,
            "https://www.pbc.gov.cn/en/3688229/3688335/3730276/3883798/2026122113491498387/index.html",
        ),
        PrimaryBenchmark(
            "china_fx_reserves", 11, "SAFE China", "China Foreign Exchange Reserves", 3384.1, "USD bn",
            "2026-11", ATLAS_CHECKED_DATE,
            "https://www.safe.gov.cn/shanghai/2026/1210/2619.html",
        ),
        PrimaryBenchmark(
            "imf_weo_global_gdp_2026", 11, "IMF", "WEO World Real GDP Growth (2026 proj)", 3.06, "%",
            "WEO Oct 2026", ATLAS_CHECKED_DATE,
            "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.RES/WEO/9.0.0/G001.NGDP_RPCH+PCPIPCH.A?startPeriod=2025&endPeriod=2027",
        ),
        PrimaryBenchmark(
            "imf_weo_global_gdp_2027", 11, "IMF", "WEO World Real GDP Growth (2027 proj)", 3.43, "%",
            "WEO Oct 2026", ATLAS_CHECKED_DATE,
            "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.RES/WEO/9.0.0/G001.NGDP_RPCH+PCPIPCH.A?startPeriod=2025&endPeriod=2027",
        ),
        PrimaryBenchmark(
            "imf_fm_global_public_debt_2026", 11, "IMF", "Fiscal Monitor Global Public Debt 2026", 94.56, "% of GDP",
            "FM Oct 2026", ATLAS_CHECKED_DATE,
            "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.FAD/FM/5.0.0/G001.G63G_S13_POGDP_PT.A?startPeriod=2025&endPeriod=2030",
        ),
        PrimaryBenchmark(
            "imf_fm_global_public_debt_2030", 11, "IMF", "Fiscal Monitor Global Public Debt 2030", 100.29, "% of GDP",
            "FM Oct 2026", ATLAS_CHECKED_DATE,
            "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.FAD/FM/5.0.0/G001.G63G_S13_POGDP_PT.A?startPeriod=2025&endPeriod=2030",
        ),
        PrimaryBenchmark(
            "oecd_eo120_world_gdp_2026", 11, "OECD", "EO 120 World GDP Growth (2026)", 3.15, "%",
            "EO 120 Dec 2026", ATLAS_CHECKED_DATE,
            "https://sdmx.oecd.org/public/rest/data/OECD.ECO.MAD,DSD_EO@DF_EO,1.6/.GDPV_ANNPCT+CPI_YTYPCT.A?startPeriod=2025&endPeriod=2028&format=csvfilewithlabels",
        ),
        PrimaryBenchmark(
            "unctad_wir2026_global_fdi", 11, "UNCTAD", "Global Inward FDI Flows (2025)", 1.624, "USD tn",
            "WIR 2026 (2025 flows)", ATLAS_CHECKED_DATE,
            "https://unctadstat-api.unctad.org/bulkdownload/US.FdiFlowsStock/US_FdiFlowsStock",
        ),
        PrimaryBenchmark(
            "wto_goods_trade_barometer", 11, "WTO", "Goods Trade Barometer Index", 103.2, "index (trend=100)",
            "2026-12-11", ATLAS_CHECKED_DATE,
            "https://www.wto.org/english/news_e/news_docs/Goods_Trade_Barometer_December_2026_10-12-26_CLEAN_ok_.pdf",
        ),
        PrimaryBenchmark(
            "wto_merchandise_trade_2026", 11, "WTO", "Global Merchandise Trade Volume Growth 2026", 3.9, "%",
            "GTOS Oct 2026", ATLAS_CHECKED_DATE,
            "https://www.wto.org/english/res_e/publications_e/global-trade-outlook-and-statistics_execsum_e.htm",
        ),
        PrimaryBenchmark(
            "bis_cross_border_credit", 11, "BIS", "Cross-Border Bank Credit (Q2 2026, +11% YoY)", 40.7, "USD tn",
            "2026-Q2 / QR Dec 2026", ATLAS_CHECKED_DATE,
            "https://www.bis.org/publications/qr-202612.pdf",
        ),
        # -------- Part 12: Energy, Critical Minerals, Chips, Maritime & Climate --------
        PrimaryBenchmark(
            "imf_portwatch_hormuz_dec_yoy", 12, "IMF PortWatch",
            "Strait of Hormuz Daily Transits Dec 1-20 vs 2025 (3.2/day)", -96.26, "%",
            "2026-12-20", ATLAS_CHECKED_DATE,
            "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0",
        ),
        PrimaryBenchmark(
            "imf_portwatch_bab_el_mandeb_yoy", 12, "IMF PortWatch",
            "Bab el-Mandeb Daily Transits vs 2023 (32.2/day)", -56.49, "%",
            "2026-12-20", ATLAS_CHECKED_DATE,
            "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0",
        ),
        PrimaryBenchmark(
            "imf_portwatch_suez_yoy", 12, "IMF PortWatch",
            "Suez Canal Daily Transits vs 2023 (41.4/day)", -43.83, "%",
            "2026-12-20", ATLAS_CHECKED_DATE,
            "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0",
        ),
        PrimaryBenchmark(
            "imf_portwatch_panama_yoy", 12, "IMF PortWatch",
            "Panama Canal Daily Transits vs 2025 (30.7/day)", -1.29, "%",
            "2026-12-20", ATLAS_CHECKED_DATE,
            "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0",
        ),
        PrimaryBenchmark(
            "drewry_wci_composite_40ft", 12, "Drewry", "World Container Index Composite 40ft (+15% Asia-EU)", 4609.0, "USD/FEU",
            "2026-12-17", ATLAS_CHECKED_DATE,
            "https://www.drewry.co.uk/supply-chain-advisors/world-container-index-assessed-by-drewry",
        ),
        PrimaryBenchmark(
            "eia_brent_2026", 12, "EIA STEO", "Brent Crude Spot 2026 Forecast (2027f: $85.00)", 96.44, "USD/bbl",
            "STEO Dec 2026", ATLAS_CHECKED_DATE,
            "https://www.eia.gov/outlooks/steo/tables/pdf/2tab.pdf",
        ),
        PrimaryBenchmark(
            "eia_henry_hub_2026", 12, "EIA STEO", "Henry Hub Natural Gas 2026 Forecast (2027f: $2.91)", 3.42, "USD/MMBtu",
            "STEO Dec 2026", ATLAS_CHECKED_DATE,
            "https://www.eia.gov/outlooks/steo/tables/pdf/2tab.pdf",
        ),
        PrimaryBenchmark(
            "wb_pink_sheet_japan_lng", 12, "World Bank Pink Sheet", "Japan LNG CIF (+49.42% YoY)", 16.66, "USD/MMBtu",
            "2026-11", ATLAS_CHECKED_DATE,
            "https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx",
        ),
        PrimaryBenchmark(
            "iea_gcmo_top3_refining_graphite", 12, "IEA GCMO 2026",
            "Top-3 Refining Share: Battery-Grade Graphite (Li 95%, REE 94%, Co 87%, Cu 62%)", 99.0, "%",
            "GCMO 2026 (2025 actual)", ATLAS_CHECKED_DATE,
            "https://www.iea.org/files/19c60aa0-ee07-4a20-a138-33c967ac5008/GlobalCriticalMineralsOutlook2026.pdf",
        ),
        PrimaryBenchmark(
            "wsts_oct_2026_semis_3mma", 12, "WSTS / SIA", "Monthly Global Semiconductor Sales 3MMA (+149.88% YoY)", 182.695, "USD bn",
            "2026-10", ATLAS_CHECKED_DATE,
            "https://www.wsts.org/esraCMS/extension/media/f/WST/7923/WSTS-Historical-Billings-Report-Oct_2026.xlsx",
        ),
        PrimaryBenchmark(
            "wsts_2026_forecast", 12, "WSTS", "Global Semiconductor Market 2026f (2027f: $2,598.56B)", 1803.24, "USD bn",
            "Autumn 2026", ATLAS_CHECKED_DATE,
            "https://www.wsts.org/76/Global-Semiconductor-Market-More-Than-Doubles-to-18T-in-2026-Projected-to-Reach-26T-in-2027",
        ),
        PrimaryBenchmark(
            "wb_pink_sheet_urea", 12, "World Bank Pink Sheet", "Urea (E. Europe/ME)", 414.4, "USD/mt",
            "2026-11", ATLAS_CHECKED_DATE,
            "https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx",
        ),
        PrimaryBenchmark(
            "wb_pink_sheet_cotton", 12, "World Bank Pink Sheet", "Cotton (Cotlook A Index)", 1.99, "USD/kg",
            "2026-11", ATLAS_CHECKED_DATE,
            "https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx",
        ),
        PrimaryBenchmark(
            "wb_pink_sheet_rice_thai_5pct", 12, "World Bank Pink Sheet", "Rice (Thai 5% broken)", 512.0, "USD/mt",
            "2026-11", ATLAS_CHECKED_DATE,
            "https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx",
        ),
        PrimaryBenchmark(
            "wb_pink_sheet_copper", 12, "World Bank Pink Sheet", "Copper (LME Grade A)", 13109.0, "USD/mt",
            "2026-11", ATLAS_CHECKED_DATE,
            "https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx",
        ),
        PrimaryBenchmark(
            "wb_pink_sheet_gold", 12, "World Bank Pink Sheet", "Gold (spot avg)", 3821.0, "USD/toz",
            "2026-11", ATLAS_CHECKED_DATE,
            "https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx",
        ),
        PrimaryBenchmark(
            "wb_carbon_pricing_revenues", 12, "World Bank", "Direct Carbon Pricing Revenues (29% GHG covered)", 107.0, "USD bn (floor)",
            "2026 Report (2025 rev)", ATLAS_CHECKED_DATE,
            "https://www.worldbank.org/en/news/press-release/2026/05/19/direct-carbon-pricing-covers-nearly-one-third-of-global-emissions",
        ),
        PrimaryBenchmark(
            "unfccc_ncqg_core_2035", 12, "UNFCCC", "NCQG Core Developed-Country Goal by 2035 (Broader: $1.3T)", 300.0, "USD bn/yr",
            "COP30/COP31 (2026-11-22)", ATLAS_CHECKED_DATE,
            "https://news.un.org/en/story/2026/11/1168802",
        ),
        PrimaryBenchmark(
            "gcf_committed_portfolio", 12, "Green Climate Fund", "GCF Committed Portfolio ($85.5B incl. co-financing)", 22.0, "USD bn",
            "2026-12-15", ATLAS_CHECKED_DATE,
            "https://www.greenclimate.fund/portfolio/dashboard",
        ),
        # -------- Part 13: U.S. Labor/GDP, Sovereign Ratings, External Debt & Food --------
        PrimaryBenchmark(
            "bls_us_unemployment_u3", 13, "U.S. BLS", "Unemployment Rate (U-3, SA)", 4.0, "%",
            "2026-11", ATLAS_CHECKED_DATE,
            "https://api.bls.gov/publicAPI/v1/timeseries/data/LNS14000000",
        ),
        PrimaryBenchmark(
            "bls_us_payrolls_mom", 13, "U.S. BLS", "Nonfarm Payrolls MoM Change (SA)", -6.0, "thousands",
            "2026-11", ATLAS_CHECKED_DATE,
            "https://api.bls.gov/publicAPI/v1/timeseries/data/CES0000000001",
        ),
        PrimaryBenchmark(
            "bls_us_ahe_yoy", 13, "U.S. BLS", "Average Hourly Earnings YoY (SA)", 3.0, "%",
            "2026-11", ATLAS_CHECKED_DATE,
            "https://api.bls.gov/publicAPI/v1/timeseries/data/CES0500000003",
        ),
        PrimaryBenchmark(
            "bls_us_cpi_headline_yoy", 13, "U.S. BLS", "Headline CPI-U YoY (NSA)", 3.7, "%",
            "2026-11", ATLAS_CHECKED_DATE,
            "https://api.bls.gov/publicAPI/v1/timeseries/data/CUUR0000SA0",
        ),
        PrimaryBenchmark(
            "bls_us_productivity_q3_saar", 13, "U.S. BLS", "Nonfarm Business Labor Productivity QoQ SAAR", 4.9, "% SAAR",
            "2026-Q3 rev", ATLAS_CHECKED_DATE,
            "https://api.bls.gov/publicAPI/v1/timeseries/data/PRS85006092",
        ),
        PrimaryBenchmark(
            "bea_us_real_gdp_q3_saar", 13, "U.S. BEA", "Real GDP Growth (Third Estimate)", 4.3, "% SAAR",
            "2026-Q3 (2026-12-23)", ATLAS_CHECKED_DATE,
            "https://www.bea.gov/news/2026/gdp-third-estimate-industries-corporate-profits-state-gdp-and-state-personal-income-3rd",
        ),
        PrimaryBenchmark(
            "bea_us_ai_capex_real_yoy", 13, "U.S. BEA", "Real Info Proc Equip & Software Growth YoY", 22.57, "% YoY",
            "2026-Q3 (2026-12-23)", ATLAS_CHECKED_DATE,
            "https://apps.bea.gov/national/Release/TXT/NipaDataQ.txt",
        ),
        PrimaryBenchmark(
            "bea_us_ai_capex_rd_gdp_share", 13, "U.S. BEA",
            "Info Proc Equip + Software + R&D Share of Nominal GDP ($2,749.24B)", 8.31, "% of GDP",
            "2026-Q3 (2026-12-23)", ATLAS_CHECKED_DATE,
            "https://apps.bea.gov/national/Release/TXT/NipaDataQ.txt",
        ),
        PrimaryBenchmark(
            "bea_us_core_pce_yoy", 13, "U.S. BEA", "Core PCE Price Index YoY", 3.4, "%",
            "2026-11 (2026-12-23)", ATLAS_CHECKED_DATE,
            "https://www.bea.gov/news/2026/personal-income-and-outlays-november-2026",
        ),
        PrimaryBenchmark(
            "bgd_sovereign_ratings", 13, "Moody's / S&P / Fitch",
            "Bangladesh Sovereign Credit Ratings (3-Agency Mean 7.67/21)",
            "Moody's B2 Stable / S&P B+ Negative / Fitch B+ Negative", "rating",
            "2026-09-15", ATLAS_CHECKED_DATE,
            "https://www.fitchratings.com/research/sovereigns/fitch-revises-outlook-on-bangladesh-to-negative-affirms-at-b-13-05-2026",
        ),
        PrimaryBenchmark(
            "wb_idr_lmic_ext_debt", 13, "World Bank IDR 2026", "LMIC Total External Debt Stock (End-2025)", 9.445, "USD tn",
            "2026-11-05", ATLAS_CHECKED_DATE,
            "https://thedocs.worldbank.org/en/doc/6e72b0ded996306fa01f5db7a0c38b19-0050052021/related/IDR2026-Ch1.pdf",
        ),
        PrimaryBenchmark(
            "wb_idr_bgd_ext_debt", 13, "World Bank IDR 2026", "Bangladesh Total External Debt Stock (End-2025)", 113.438, "USD bn",
            "2026-11-05", ATLAS_CHECKED_DATE,
            "https://thedocs.worldbank.org/en/doc/6e72b0ded996306fa01f5db7a0c38b19-0050052021/related/IDR2026-Agg-Cty-pgs.pdf",
        ),
        PrimaryBenchmark(
            "wb_idr_bgd_dse_ratio", 13, "World Bank IDR 2026", "Bangladesh Debt-Service-to-Exports Ratio (2025)", 15.73, "%",
            "2026-11-05", ATLAS_CHECKED_DATE,
            "https://api.worldbank.org/v2/country/BGD/indicator/DT.TDS.DECT.EX.ZS?date=2020:2025&format=json",
        ),
        PrimaryBenchmark(
            "grfc_2026_acute_food_insecurity", 13, "GNAFC (GRFC 2026)", "Acute Food Insecurity (IPC/CH Phase 3+)", 265.7, "millions",
            "GRFC 2026", ATLAS_CHECKED_DATE,
            "https://www.fightfoodcrises.net/sites/default/files/resource/file/2026_GRFC_IN-BRIEF.pdf",
        ),
        PrimaryBenchmark(
            "fao_csdb_cereal_production", 13, "FAO CSDB", "World Cereal Production 2026/27 (32.6% S2U)", 2999.9, "MMT",
            "2026-12-04", ATLAS_CHECKED_DATE,
            "https://www.fao.org/media/docs/worldfoodsituationlibraries/wfs-library/csdb-data-2026-12.xlsx",
        ),
        # -------- Part 14: BREAKING LDC Graduation Deferral & Trade Regimes --------
        PrimaryBenchmark(
            "un_bgd_ldc_graduation_date", 14, "UNGA / UN CDP",
            "Bangladesh & Nepal LDC Graduation Date (A/RES/81/8, 3-yr deferral; 43 LDCs remain)",
            "2029-11-24", "ISO date",
            "A/RES/81/8 (2026-10-29)", ATLAS_CHECKED_DATE,
            "https://www.un.org/ldcportal/en/content/bangladesh-graduation-status",
        ),
        PrimaryBenchmark(
            "eu_eba_expiry_bgd", 14, "European Union (EUR-Lex)",
            "EU Reg. (EU) 2026/1395 Art. 17(2) EBA 3-Yr Post-Grad Expiry (Art. 33 37%/6% Textile Safeguard)",
            "2032-11-24", "ISO date (approx)",
            "Reg. (EU) 2026/1395", ATLAS_CHECKED_DATE,
            "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=OJ:L_202601395",
        ),
        PrimaryBenchmark(
            "uk_dcts_roo_reform_date", 14, "UK DBT",
            "UK DCTS Enhanced Preferences Single-Stage HS 61-62 RoO Effective Date (Comp. to ~2032-11-24)",
            "2026-01-01", "ISO date",
            "UK DCTS Reform", ATLAS_CHECKED_DATE,
            "https://www.gov.uk/government/publications/rules-of-origin-under-the-developing-countries-trading-scheme-dcts-are-improving/rules-of-origin-under-the-developing-countries-trading-scheme-dcts-are-improving-july-2025",
        ),
        PrimaryBenchmark(
            "japan_bd_epa_duty_free_lines", 14, "Government of Japan",
            "Japan-Bangladesh EPA Signed 2026-02-06 Duty-Free Tariff Lines (~97% basket)",
            7379, "tariff lines",
            "2026-02-06", ATLAS_CHECKED_DATE,
            "https://www.customs.go.jp/english/c-answer_e/imtsukan/1503_e.htm",
        ),
        PrimaryBenchmark(
            "us_sec301_forced_labor_bgd", 14, "USTR / Federal Register",
            "Active U.S. Sec. 301 Forced Labor Tariff on Bangladesh (~25% stack vs VNM/CHN +12.5%)",
            10.0, "%",
            "FR 2026-15181 (eff. 2026-07-24)", ATLAS_CHECKED_DATE,
            "https://www.federalregister.gov/documents/2026/07/28/2026-15181/notice-of-actions-in-section-301-investigations-of-acts-policies-and-practices-of-various-economies",
        ),
        PrimaryBenchmark(
            "eu27_bgd_apparel_share_2026ytd", 14, "Eurostat Comext",
            "Bangladesh Share of Extra-EU27 HS 61-62 Apparel Imports (€15.13B / €79.54B, Jan-Oct 2026)",
            19.02, "%",
            "Jan-Oct 2026 (2026-12-16)", ATLAS_CHECKED_DATE,
            "https://ec.europa.eu/eurostat/api/comext/dissemination/sdmx/2.1/data/DS-045409",
        ),
        # -------- Part 15: Demography, Health, B-READY, Climate Risk & Global AI --------
        PrimaryBenchmark(
            "bd_population_2025", 15, "World Bank WDI / UN WPP",
            "Bangladesh Total Population (2025 WDI; 2026 WPP: 177.82M)", 175686899, "persons",
            "2025 (WDI Dec 2026)", ATLAS_CHECKED_DATE,
            "https://api.worldbank.org/v2/country/BGD/indicator/SP.POP.TOTL?format=json&mrv=5",
        ),
        PrimaryBenchmark(
            "bd_tfr_2024", 15, "World Bank WDI", "Bangladesh Total Fertility Rate (2026 WPP: 2.090)", 2.138, "births/woman",
            "2024", ATLAS_CHECKED_DATE,
            "https://api.worldbank.org/v2/country/BGD/indicator/SP.DYN.TFRT.IN?format=json&mrv=5",
        ),
        PrimaryBenchmark(
            "bd_life_expectancy_2024", 15, "World Bank WDI", "Bangladesh Life Expectancy at Birth", 74.93, "years",
            "2024", ATLAS_CHECKED_DATE,
            "https://api.worldbank.org/v2/country/BGD/indicator/SP.DYN.LE00.IN?format=json&mrv=5",
        ),
        PrimaryBenchmark(
            "dghs_bd_dengue_2026_cases", 15, "DGHS Bangladesh (HEOC)", "2026 Cumulative Dengue Cases", 194786, "cases",
            "2026-12-23", ATLAS_CHECKED_DATE,
            "https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-dghs/2026/11/9eb1954a-90ef-4427-b7f6-f92df106df06.pdf",
        ),
        PrimaryBenchmark(
            "dghs_bd_dengue_2026_deaths", 15, "DGHS Bangladesh (HEOC)", "2026 Cumulative Dengue Deaths (0.2901% CFR)", 565, "deaths",
            "2026-12-23", ATLAS_CHECKED_DATE,
            "https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/office-dghs/2026/11/9eb1954a-90ef-4427-b7f6-f92df106df06.pdf",
        ),
        PrimaryBenchmark(
            "wb_bready_2025_bd_p1", 15, "World Bank B-READY 2025",
            "Bangladesh Pillar I Regulatory Framework (P2 45.14, P3 57.77; VNM 67.03/53.93/70.44)", 53.01, "0-100 score",
            "B-READY 2025", ATLAS_CHECKED_DATE,
            "https://www.worldbank.org/content/dam/sites/b-ready/documents/excel/B-READY_ALL_DATA_2025.zip",
        ),
        PrimaryBenchmark(
            "wb_lpi_2023_bd", 15, "World Bank LPI", "Bangladesh Logistics Performance Index (Rank 88/139)", 2.6, "1-5 score",
            "LPI 2023", ATLAS_CHECKED_DATE,
            "https://api.worldbank.org/v2/country/BGD;IND;VNM;CHN/indicator/LP.LPI.OVRL.RK?format=json&mrv=2",
        ),
        PrimaryBenchmark(
            "ndgain_2026_bd_score", 15, "Univ. of Notre Dame (ND-GAIN)",
            "ND-GAIN Country Index Score (Rank 159; Vuln 0.543534, Ready 0.284277)", 37.0372, "0-100 score",
            "ND-GAIN 2026 (data 2024)", ATLAS_CHECKED_DATE,
            "https://gain.nd.edu/assets/647440/ndgain_countryindex_2026.zip",
        ),
        PrimaryBenchmark(
            "wri_2026_bd_score", 15, "Bündnis Entwicklung Hilft",
            "WorldRiskIndex 2026 Score (Rank 14/193; Exp 15.91, Vuln 41.51)", 25.70, "0-100 score",
            "WRI 2026", ATLAS_CHECKED_DATE,
            "https://weltrisikobericht.de/download/5125/",
        ),
        PrimaryBenchmark(
            "stanford_ai_2026_global_private", 15, "Stanford HAI",
            "2025 Global Private AI Investment (US $285.88B vs China $12.41B = 23.04x)", 344.66, "USD bn",
            "AI Index 2026 (data 2025)", ATLAS_CHECKED_DATE,
            "https://hai.stanford.edu/assets/files/ai_index_report_2026.pdf",
        ),
        PrimaryBenchmark(
            "epoch_ai_frontier_compute_growth", 15, "Epoch AI",
            "Frontier Training Compute Scaling Rate (Max: 9.40e26 FLOP GPT-6 Astra)", 5.0, "x/yr",
            "2026-11-05", ATLAS_CHECKED_DATE,
            "https://epoch.ai/trends",
        ),
        PrimaryBenchmark(
            "mlperf_v61_deepseek_r1_gain", 15, "MLCommons (MLPerf v6.1)",
            "Per-Accelerator DeepSeek-R1 Server Inference YoY Speedup", 5.7, "x YoY",
            "2026-09", ATLAS_CHECKED_DATE,
            "https://mlcommons.org/2026/09/mlperf-inference-v6-1-results/",
        ),
    )
}


def _check_finite(val: float, name: str) -> float:
    if isinstance(val, bool) or not math.isfinite(val):
        raise ValueError(f"{name} must be a finite real number, got {val!r}")
    return float(val)


def policy_rate_spread_bps(rate_a_pct: float, rate_b_pct: float) -> float:
    """Spread (rate_a - rate_b) in basis points."""
    a = _check_finite(rate_a_pct, "rate_a_pct")
    b = _check_finite(rate_b_pct, "rate_b_pct")
    return (a - b) * 100.0


def fisher_real_rate_pct(nominal_pct: float, inflation_pct: float) -> float:
    """Exact Fisher ex-post real rate in percent: ((1 + i) / (1 + pi) - 1) * 100."""
    i = _check_finite(nominal_pct, "nominal_pct") / 100.0
    pi = _check_finite(inflation_pct, "inflation_pct") / 100.0
    if 1.0 + pi <= 0.0:
        raise ValueError(f"inflation_pct must exceed -100%, got {inflation_pct!r}")
    return ((1.0 + i) / (1.0 + pi) - 1.0) * 100.0


def eu_textile_safeguard_triggered(gsp_share_pct: float, extra_eu_share_pct: float) -> bool:
    """Reg. (EU) 2026/1395 Art. 33 + Annex IV pt. 3 textile/apparel safeguard.

    Automatically removes Standard GSP and GSP+ preferences when beneficiary imports
    exceed 37% of GSP-beneficiary EU imports AND 6% of total extra-EU imports.
    """
    gsp = _check_finite(gsp_share_pct, "gsp_share_pct")
    extra = _check_finite(extra_eu_share_pct, "extra_eu_share_pct")
    if gsp < 0.0 or extra < 0.0:
        raise ValueError("import shares must be non-negative")
    return gsp > 37.0 and extra > 6.0


def ndgain_score(readiness: float, vulnerability: float) -> float:
    """ND-GAIN composite score identity: (readiness - vulnerability + 1) * 50."""
    r = _check_finite(readiness, "readiness")
    v = _check_finite(vulnerability, "vulnerability")
    if not (0.0 <= r <= 1.0) or not (0.0 <= v <= 1.0):
        raise ValueError("ND-GAIN readiness and vulnerability must lie in [0, 1]")
    return (r - v + 1.0) * 50.0


def world_risk_index(exposure: float, vulnerability: float) -> float:
    """WorldRiskIndex geometric-mean identity: sqrt(exposure * vulnerability)."""
    exp = _check_finite(exposure, "exposure")
    vuln = _check_finite(vulnerability, "vulnerability")
    if exp < 0.0 or vuln < 0.0:
        raise ValueError("WorldRiskIndex exposure and vulnerability must be non-negative")
    return math.sqrt(exp * vuln)
