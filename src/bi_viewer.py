"""Interactive 3-Page Power BI Mirror Server backed by Star Schema CSVs & Pandas."""

import json
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict

import pandas as pd

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(ROOT_DIR, "data", "processed")
MODEL_BIM = os.path.join(ROOT_DIR, "SuperstoreSalesAnalysis.SemanticModel", "model.bim")
WEB_DIR = os.path.join(ROOT_DIR, "web")


def load_star_schema() -> pd.DataFrame:
    fact = pd.read_csv(os.path.join(PROC_DIR, "Fact_Sales.csv"))
    dim_date = pd.read_csv(os.path.join(PROC_DIR, "Dim_Date.csv"))
    dim_cust = pd.read_csv(os.path.join(PROC_DIR, "Dim_Customer.csv"))
    dim_prod = pd.read_csv(os.path.join(PROC_DIR, "Dim_Product.csv"))
    dim_geo = pd.read_csv(os.path.join(PROC_DIR, "Dim_Geography.csv"))

    df = (
        fact.merge(dim_date, left_on="Order_Date", right_on="Date", how="left")
        .merge(dim_cust, on="Customer_ID", how="left")
        .merge(dim_prod, on="Product_ID", how="left")
        .merge(dim_geo, on="Geo_ID", how="left")
    )
    return df


DF_STAR = load_star_schema()

with open(MODEL_BIM, encoding="utf-8") as fh:
    _BIM = json.load(fh)
DAX_MEASURES = next(t["measures"] for t in _BIM["model"]["tables"] if t["name"] == "_Measures")


def compute_dashboard_payload(params: Dict[str, Any]) -> Dict[str, Any]:
    df = DF_STAR
    year = params.get("year", ["All"])[0]
    region = params.get("region", ["All"])[0]
    segment = params.get("segment", ["All"])[0]
    category = params.get("category", ["All"])[0]
    ship_mode = params.get("ship_mode", ["All"])[0]

    if year != "All":
        df = df[df["Year"] == int(year)]
    if region != "All":
        df = df[df["Region"] == region]
    if segment != "All":
        df = df[df["Segment"] == segment]
    if category != "All":
        df = df[df["Category"] == category]
    if ship_mode != "All":
        df = df[df["Ship_Mode"] == ship_mode]

    total_sales = float(df["Sales"].sum()) if len(df) else 0.0
    total_profit = float(df["Profit"].sum()) if len(df) else 0.0
    margin_pct = (total_profit / total_sales * 100.0) if total_sales else 0.0
    total_orders = int(df["Order_ID"].nunique()) if len(df) else 0
    total_units = int(df["Quantity"].sum()) if len(df) else 0
    aov = (total_sales / total_orders) if total_orders else 0.0
    avg_ship = float(df["Shipping_Days"].mean()) if len(df) else 0.0
    avg_disc = float(df["Discount"].mean() * 100.0) if len(df) else 0.0
    loss_items = int((df["Profit"] < 0).sum()) if len(df) else 0
    loss_amt = float(df.loc[df["Profit"] < 0, "Profit"].sum()) if len(df) else 0.0
    prof_pct = ((len(df) - loss_items) / len(df) * 100.0) if len(df) else 0.0
    customers = int(df["Customer_ID"].nunique()) if len(df) else 0
    sales_per_cust = (total_sales / customers) if customers else 0.0

    # Monthly trend
    monthly = (
        df.groupby("Year_Month")[["Sales", "Profit"]]
        .sum()
        .reset_index()
        .sort_values("Year_Month")
        .round(2)
        .to_dict(orient="records")
    )

    # Category mix
    by_category = (
        df.groupby("Category")[["Sales", "Profit"]]
        .sum()
        .reset_index()
        .sort_values("Sales", ascending=False)
        .round(2)
        .to_dict(orient="records")
    )

    # Sub-Category profitability
    by_subcat = (
        df.groupby("Sub_Category")[["Sales", "Profit", "Quantity"]]
        .sum()
        .reset_index()
        .sort_values("Profit", ascending=False)
        .round(2)
        .to_dict(orient="records")
    )

    # Regional scorecard
    by_region = (
        df.groupby("Region")
        .agg(
            Sales=("Sales", "sum"),
            Profit=("Profit", "sum"),
            Orders=("Order_ID", "nunique"),
        )
        .reset_index()
    )
    by_region["Margin_Pct"] = (by_region["Profit"] / by_region["Sales"] * 100).fillna(0)
    by_region = by_region.sort_values("Sales", ascending=False).round(2).to_dict(orient="records")

    # Discount tiers
    disc_order = ["0% (No Discount)", "1% - 15% (Low)", "16% - 25% (Medium)", "> 25% (Heavy)"]
    by_disc = (
        df.groupby("Discount_Bucket")
        .agg(Sales=("Sales", "sum"), Profit=("Profit", "sum"), Line_Items=("Row_ID", "count"))
        .reindex(disc_order)
        .fillna(0)
        .reset_index()
    )
    by_disc["Margin_Pct"] = by_disc.apply(
        lambda r: round(r["Profit"] / r["Sales"] * 100, 2) if r["Sales"] else 0.0, axis=1
    )
    by_disc = by_disc.round(2).to_dict(orient="records")

    # Top states
    by_state = (
        df.groupby("State")[["Sales", "Profit"]]
        .sum()
        .reset_index()
        .sort_values("Sales", ascending=False)
        .head(10)
        .round(2)
        .to_dict(orient="records")
    )

    # Ship modes
    by_ship = (
        df.groupby("Ship_Mode")
        .agg(Orders=("Order_ID", "nunique"), Avg_Days=("Shipping_Days", "mean"), Sales=("Sales", "sum"))
        .reset_index()
        .sort_values("Orders", ascending=False)
        .round(2)
        .to_dict(orient="records")
    )

    # Top products
    top_products = (
        df.groupby(["Category", "Sub_Category", "Product_Name"])[["Sales", "Profit", "Quantity"]]
        .sum()
        .reset_index()
        .sort_values("Sales", ascending=False)
        .head(12)
        .round(2)
        .to_dict(orient="records")
    )

    # Top customers
    top_customers = (
        df.groupby(["Customer_ID", "Customer_Name", "Segment"])
        .agg(Sales=("Sales", "sum"), Profit=("Profit", "sum"), Orders=("Order_ID", "nunique"), Units=("Quantity", "sum"))
        .reset_index()
        .sort_values("Sales", ascending=False)
        .head(12)
        .round(2)
        .to_dict(orient="records")
    )

    return {
        "kpis": {
            "total_sales": round(total_sales, 2),
            "total_profit": round(total_profit, 2),
            "margin_pct": round(margin_pct, 2),
            "total_orders": total_orders,
            "total_units": total_units,
            "aov": round(aov, 2),
            "avg_ship_days": round(avg_ship, 2),
            "avg_discount_pct": round(avg_disc, 2),
            "loss_items": loss_items,
            "loss_amount": round(loss_amt, 2),
            "profitable_pct": round(prof_pct, 1),
            "active_customers": customers,
            "sales_per_customer": round(sales_per_cust, 2),
            "filtered_rows": int(len(df)),
        },
        "monthly": monthly,
        "by_category": by_category,
        "by_subcategory": by_subcat,
        "by_region": by_region,
        "by_discount": by_disc,
        "by_state": by_state,
        "by_ship_mode": by_ship,
        "top_products": top_products,
        "top_customers": top_customers,
        "slicers": {
            "years": sorted([int(y) for y in DF_STAR["Year"].dropna().unique()]),
            "regions": sorted(DF_STAR["Region"].dropna().unique().tolist()),
            "segments": sorted(DF_STAR["Segment"].dropna().unique().tolist()),
            "categories": sorted(DF_STAR["Category"].dropna().unique().tolist()),
            "ship_modes": sorted(DF_STAR["Ship_Mode"].dropna().unique().tolist()),
        },
    }


class BIHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send_json(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _serve_file(self, rel_path: str) -> None:
        safe = os.path.normpath(rel_path.lstrip("/"))
        if safe.startswith(".."):
            self.send_error(403)
            return
        fp = os.path.join(WEB_DIR, safe)
        if not os.path.isfile(fp):
            self.send_error(404)
            return
        ctype = "text/plain; charset=utf-8"
        if fp.endswith(".html"):
            ctype = "text/html; charset=utf-8"
        elif fp.endswith(".css"):
            ctype = "text/css; charset=utf-8"
        elif fp.endswith(".js"):
            ctype = "application/javascript; charset=utf-8"
        with open(fp, "rb") as f:
            raw = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/dashboard":
            params = urllib.parse.parse_qs(parsed.query)
            self._send_json(compute_dashboard_payload(params))
            return
        if parsed.path == "/api/measures":
            self._send_json({"measures": DAX_MEASURES})
            return
        if parsed.path in ("/", ""):
            self._serve_file("index.html")
            return
        self._serve_file(parsed.path)


def main() -> None:
    host = os.environ.get("BI_HOST", "127.0.0.1")
    port = int(os.environ.get("BI_PORT", "8098"))
    srv = ThreadingHTTPServer((host, port), BIHandler)
    print(f"Power BI Sales Analysis Viewer running at http://{host}:{port}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.server_close()
        sys.exit(0)


if __name__ == "__main__":
    main()
