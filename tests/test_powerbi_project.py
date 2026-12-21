"""Automated validation tests for Kaggle Star Schema ETL, DAX model.bim, and report.json visuals."""

import json
import os
import unittest

import pandas as pd

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_CSV = os.path.join(ROOT_DIR, "data", "raw", "Sample - Superstore.csv")
PROC_DIR = os.path.join(ROOT_DIR, "data", "processed")
MODEL_DIR = os.path.join(ROOT_DIR, "SuperstoreSalesAnalysis.SemanticModel")
REPORT_DIR = os.path.join(ROOT_DIR, "SuperstoreSalesAnalysis.Report")
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")


class TestPowerBISalesProject(unittest.TestCase):
    def test_star_schema_referential_integrity_and_reconciliation(self) -> None:
        raw = pd.read_csv(RAW_CSV, encoding="latin1")
        fact = pd.read_csv(os.path.join(PROC_DIR, "Fact_Sales.csv"))
        dim_date = pd.read_csv(os.path.join(PROC_DIR, "Dim_Date.csv"))
        dim_cust = pd.read_csv(os.path.join(PROC_DIR, "Dim_Customer.csv"))
        dim_prod = pd.read_csv(os.path.join(PROC_DIR, "Dim_Product.csv"))
        dim_geo = pd.read_csv(os.path.join(PROC_DIR, "Dim_Geography.csv"))

        self.assertEqual(len(raw), 9994)
        self.assertEqual(len(fact), 9994)
        self.assertAlmostEqual(fact["Sales"].sum(), raw["Sales"].sum(), places=2)
        self.assertAlmostEqual(fact["Profit"].sum(), raw["Profit"].sum(), places=2)

        # Foreign-key integrity checks (0 orphan rows)
        self.assertTrue(set(fact["Order_Date"]).issubset(set(dim_date["Date"])))
        self.assertTrue(set(fact["Customer_ID"]).issubset(set(dim_cust["Customer_ID"])))
        self.assertTrue(set(fact["Product_ID"]).issubset(set(dim_prod["Product_ID"])))
        self.assertTrue(set(fact["Geo_ID"]).issubset(set(dim_geo["Geo_ID"])))

        # Uniqueness of dimension primary keys
        self.assertTrue(dim_date["Date"].is_unique)
        self.assertTrue(dim_cust["Customer_ID"].is_unique)
        self.assertTrue(dim_prod["Product_ID"].is_unique)
        self.assertTrue(dim_geo["Geo_ID"].is_unique)

    def test_pbip_model_bim_and_report_json_bindings(self) -> None:
        pbip_path = os.path.join(ROOT_DIR, "SuperstoreSalesAnalysis.pbip")
        with open(pbip_path, encoding="utf-8") as fh:
            pbip = json.load(fh)
        self.assertEqual(pbip["version"], "1.0")

        with open(os.path.join(MODEL_DIR, "definition.pbism"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["version"], "1.0")

        with open(os.path.join(REPORT_DIR, "definition.pbir"), encoding="utf-8") as fh:
            pbir = json.load(fh)
        self.assertEqual(pbir["datasetReference"]["byPath"]["path"], "../SuperstoreSalesAnalysis.SemanticModel")

        with open(os.path.join(MODEL_DIR, "model.bim"), encoding="utf-8") as fh:
            bim = json.load(fh)

        tables = {t["name"]: t for t in bim["model"]["tables"]}
        self.assertEqual(
            set(tables.keys()),
            {"Fact_Sales", "Dim_Date", "Dim_Customer", "Dim_Product", "Dim_Geography", "_Measures"},
        )
        self.assertGreaterEqual(len(tables["_Measures"]["measures"]), 18)

        # Verify relationships reference valid tables/columns
        for rel in bim["model"]["relationships"]:
            ft, fc = rel["fromTable"], rel["fromColumn"]
            tt, tc = rel["toTable"], rel["toColumn"]
            self.assertIn(fc, {c["name"] for c in tables[ft]["columns"]})
            self.assertIn(tc, {c["name"] for c in tables[tt]["columns"]})

        # Verify every visual binding in report.json resolves to a real table column or DAX measure
        with open(os.path.join(REPORT_DIR, "report.json"), encoding="utf-8") as fh:
            report = json.load(fh)

        self.assertEqual(len(report["sections"]), 3)
        measure_names = {m["name"] for m in tables["_Measures"]["measures"]}

        for sec in report["sections"]:
            self.assertEqual(sec["width"], 1280)
            self.assertEqual(sec["height"], 720)
            for vc in sec["visualContainers"]:
                self.assertGreaterEqual(vc["x"], 0)
                self.assertGreaterEqual(vc["y"], 0)
                self.assertLessEqual(vc["x"] + vc["width"], 1280)
                self.assertLessEqual(vc["y"] + vc["height"], 720)
                cfg = json.loads(vc["config"])
                sv = cfg["singleVisual"]
                if "prototypeQuery" in sv:
                    pq = sv["prototypeQuery"]
                    alias_map = {f["Name"]: f["Entity"] for f in pq["From"]}
                    for sel in pq["Select"]:
                        if "Measure" in sel:
                            prop = sel["Measure"]["Property"]
                            self.assertIn(prop, measure_names)
                        elif "Column" in sel:
                            src_alias = sel["Column"]["Expression"]["SourceRef"]["Source"]
                            ent = alias_map[src_alias]
                            prop = sel["Column"]["Property"]
                            self.assertIn(prop, {c["name"] for c in tables[ent]["columns"]})

    def test_generated_chart_assets_exist(self) -> None:
        expected = [
            "monthly_sales_profit_trend.png",
            "subcategory_profitability.png",
            "discount_margin_impact.png",
        ]
        for fname in expected:
            fpath = os.path.join(ASSETS_DIR, fname)
            self.assertTrue(os.path.isfile(fpath), f"Missing chart: {fname}")
            self.assertGreater(os.path.getsize(fpath), 10_000)


if __name__ == "__main__":
    unittest.main()
