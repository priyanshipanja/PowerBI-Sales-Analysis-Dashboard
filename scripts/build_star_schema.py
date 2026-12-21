"""ETL, Star-Schema Normalization, EDA Analytics & Chart Generator for Kaggle Superstore Sales."""

import json
import os
import sys
from typing import Any, Dict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_CSV = os.path.join(ROOT_DIR, "data", "raw", "Sample - Superstore.csv")
PROCESSED_DIR = os.path.join(ROOT_DIR, "data", "processed")
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")

# Editorial Warm Palette
UMBER = "#675647"
SAND = "#E3BD90"
CREAM = "#DFD3B5"
STONE = "#C0BDBC"
OLIVE = "#6C6E36"
CHARCOAL = "#3B3B3B"
RUST = "#9E3B24"
PAGE_BG = "#FAF7F1"


def classify_discount(d: float) -> str:
    if d == 0:
        return "0% (No Discount)"
    if d <= 0.15:
        return "1% - 15% (Low)"
    if d <= 0.25:
        return "16% - 25% (Medium)"
    return "> 25% (Heavy)"


def build_star_schema(raw_csv: str = RAW_CSV, out_dir: str = PROCESSED_DIR) -> Dict[str, Any]:
    os.makedirs(out_dir, exist_ok=True)
    os.makedirs(ASSETS_DIR, exist_ok=True)

    df = pd.read_csv(raw_csv, encoding="latin1")
    df["Order Date"] = pd.to_datetime(df["Order Date"], format="%m/%d/%Y")
    df["Ship Date"] = pd.to_datetime(df["Ship Date"], format="%m/%d/%Y")
    df["Shipping_Days"] = (df["Ship Date"] - df["Order Date"]).dt.days
    df["Discount_Bucket"] = df["Discount"].apply(classify_discount)

    # Postal code as clean zero-padded 5-digit string
    df["Postal Code"] = df["Postal Code"].fillna(0).astype(int).astype(str).str.zfill(5)

    # 1. Dim_Customer (deduplicated by Customer ID)
    dim_customer = (
        df[["Customer ID", "Customer Name", "Segment"]]
        .drop_duplicates(subset=["Customer ID"])
        .sort_values("Customer ID")
        .rename(
            columns={
                "Customer ID": "Customer_ID",
                "Customer Name": "Customer_Name",
            }
        )
        .reset_index(drop=True)
    )

    # 2. Dim_Product (deduplicated by Product ID)
    dim_product = (
        df[["Product ID", "Category", "Sub-Category", "Product Name"]]
        .drop_duplicates(subset=["Product ID"])
        .sort_values("Product ID")
        .rename(
            columns={
                "Product ID": "Product_ID",
                "Sub-Category": "Sub_Category",
                "Product Name": "Product_Name",
            }
        )
        .reset_index(drop=True)
    )

    # 3. Dim_Geography (surrogate Geo_ID over unique Country/Region/State/City/Postal Code)
    geo_cols = ["Country", "Region", "State", "City", "Postal Code"]
    dim_geo = (
        df[geo_cols]
        .drop_duplicates()
        .sort_values(geo_cols)
        .reset_index(drop=True)
    )
    dim_geo.insert(0, "Geo_ID", [f"GEO-{i + 1:04d}" for i in range(len(dim_geo))])
    dim_geo = dim_geo.rename(columns={"Postal Code": "Postal_Code"})

    # Map Geo_ID back into fact rows
    df_merged = df.merge(
        dim_geo.rename(columns={"Postal_Code": "Postal Code"}),
        on=geo_cols,
        how="left",
    )

    # 4. Dim_Date (continuous daily calendar covering min Order Date .. max Ship Date)
    min_dt = df["Order Date"].min()
    max_dt = df["Ship Date"].max()
    date_range = pd.date_range(min_dt, max_dt, freq="D")
    dim_date = pd.DataFrame(
        {
            "Date": date_range.strftime("%Y-%m-%d"),
            "Year": date_range.year,
            "Quarter_Num": date_range.quarter,
            "Quarter_Label": [f"Q{q} {y}" for y, q in zip(date_range.year, date_range.quarter)],
            "Month_Num": date_range.month,
            "Month_Name": date_range.strftime("%b"),
            "Year_Month": date_range.strftime("%Y-%m"),
            "Day_of_Week": date_range.strftime("%a"),
            "Is_Weekend": date_range.dayofweek >= 5,
        }
    )

    # 5. Fact_Sales
    fact_sales = pd.DataFrame(
        {
            "Row_ID": df_merged["Row ID"].astype(int),
            "Order_ID": df_merged["Order ID"],
            "Order_Date": df_merged["Order Date"].dt.strftime("%Y-%m-%d"),
            "Ship_Date": df_merged["Ship Date"].dt.strftime("%Y-%m-%d"),
            "Customer_ID": df_merged["Customer ID"],
            "Product_ID": df_merged["Product ID"],
            "Geo_ID": df_merged["Geo_ID"],
            "Ship_Mode": df_merged["Ship Mode"],
            "Sales": df_merged["Sales"].round(4),
            "Quantity": df_merged["Quantity"].astype(int),
            "Discount": df_merged["Discount"].round(4),
            "Profit": df_merged["Profit"].round(4),
            "Shipping_Days": df_merged["Shipping_Days"].astype(int),
            "Discount_Bucket": df_merged["Discount_Bucket"],
        }
    )

    # Export Star Schema CSVs
    fact_sales.to_csv(os.path.join(out_dir, "Fact_Sales.csv"), index=False)
    dim_date.to_csv(os.path.join(out_dir, "Dim_Date.csv"), index=False)
    dim_customer.to_csv(os.path.join(out_dir, "Dim_Customer.csv"), index=False)
    dim_product.to_csv(os.path.join(out_dir, "Dim_Product.csv"), index=False)
    dim_geo.to_csv(os.path.join(out_dir, "Dim_Geography.csv"), index=False)

    # Compute verified EDA Summary
    total_sales = float(fact_sales["Sales"].sum())
    total_profit = float(fact_sales["Profit"].sum())
    profit_margin_pct = (total_profit / total_sales) * 100.0
    total_orders = int(fact_sales["Order_ID"].nunique())
    total_qty = int(fact_sales["Quantity"].sum())
    avg_order_value = total_sales / total_orders
    avg_ship_days = float(fact_sales["Shipping_Days"].mean())
    loss_orders = int((fact_sales["Profit"] < 0).sum())

    enriched = fact_sales.merge(dim_product, on="Product_ID", how="left").merge(
        dim_geo, on="Geo_ID", how="left"
    )
    enriched["Year"] = pd.to_datetime(enriched["Order_Date"]).dt.year
    enriched["Year_Month"] = pd.to_datetime(enriched["Order_Date"]).dt.strftime("%Y-%m")

    yearly = (
        enriched.groupby("Year")[["Sales", "Profit"]]
        .sum()
        .reset_index()
        .to_dict(orient="records")
    )
    by_category = (
        enriched.groupby("Category")[["Sales", "Profit"]]
        .sum()
        .assign(Margin_Pct=lambda x: (x["Profit"] / x["Sales"] * 100).round(2))
        .reset_index()
        .sort_values("Sales", ascending=False)
        .to_dict(orient="records")
    )
    by_subcat = (
        enriched.groupby("Sub_Category")[["Sales", "Profit"]]
        .sum()
        .assign(Margin_Pct=lambda x: (x["Profit"] / x["Sales"] * 100).round(2))
        .reset_index()
        .sort_values("Profit", ascending=False)
        .to_dict(orient="records")
    )
    by_region = (
        enriched.groupby("Region")[["Sales", "Profit"]]
        .sum()
        .assign(Margin_Pct=lambda x: (x["Profit"] / x["Sales"] * 100).round(2))
        .reset_index()
        .sort_values("Sales", ascending=False)
        .to_dict(orient="records")
    )
    by_discount = (
        enriched.groupby("Discount_Bucket")[["Sales", "Profit"]]
        .sum()
        .assign(
            Orders=enriched.groupby("Discount_Bucket")["Order_ID"].count().values,
            Margin_Pct=lambda x: (x["Profit"] / x["Sales"] * 100).round(2),
        )
        .reset_index()
        .to_dict(orient="records")
    )

    summary = {
        "row_counts": {
            "Fact_Sales": len(fact_sales),
            "Dim_Date": len(dim_date),
            "Dim_Customer": len(dim_customer),
            "Dim_Product": len(dim_product),
            "Dim_Geography": len(dim_geo),
        },
        "kpis": {
            "total_sales": round(total_sales, 2),
            "total_profit": round(total_profit, 2),
            "profit_margin_pct": round(profit_margin_pct, 2),
            "total_orders": total_orders,
            "total_quantity": total_qty,
            "avg_order_value": round(avg_order_value, 2),
            "avg_shipping_days": round(avg_ship_days, 2),
            "loss_line_items": loss_orders,
        },
        "yearly": yearly,
        "by_category": by_category,
        "by_subcategory": by_subcat,
        "by_region": by_region,
        "by_discount_bucket": by_discount,
    }
    with open(os.path.join(out_dir, "eda_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2)

    _generate_executive_charts(enriched, ASSETS_DIR)
    return summary


def _generate_executive_charts(enriched: pd.DataFrame, assets_dir: str) -> None:
    plt.rcParams.update(
        {
            "axes.facecolor": PAGE_BG,
            "figure.facecolor": PAGE_BG,
            "axes.edgecolor": STONE,
            "axes.labelcolor": CHARCOAL,
            "xtick.color": CHARCOAL,
            "ytick.color": CHARCOAL,
            "text.color": CHARCOAL,
            "font.family": "DejaVu Sans",
        }
    )

    # 1. Monthly Sales & Profit Trend
    monthly = enriched.groupby("Year_Month")[["Sales", "Profit"]].sum().reset_index()
    fig, ax = plt.subplots(figsize=(11, 4.2), dpi=160)
    x = np.arange(len(monthly))
    ax.fill_between(x, monthly["Sales"], color=SAND, alpha=0.35)
    ax.plot(x, monthly["Sales"], color=UMBER, linewidth=2.2, label="Sales ($)")
    ax.plot(x, monthly["Profit"], color=OLIVE, linewidth=2.0, linestyle="--", label="Profit ($)")
    tick_idx = np.arange(0, len(monthly), 6)
    ax.set_xticks(tick_idx)
    ax.set_xticklabels(monthly["Year_Month"].iloc[tick_idx], rotation=25)
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax.grid(axis="y", color=STONE, alpha=0.35, linestyle=":")
    ax.set_title("Monthly Revenue & Profit Trajectory (2014–2017)", fontsize=13, fontweight="bold", color=UMBER)
    ax.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(assets_dir, "monthly_sales_profit_trend.png"))
    plt.close(fig)

    # 2. Sub-Category Profit Ranking (highlighting negative-margin traps)
    sub = enriched.groupby("Sub_Category")[["Sales", "Profit"]].sum().sort_values("Profit")
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=160)
    colors = [RUST if p < 0 else OLIVE for p in sub["Profit"]]
    ax.barh(sub.index, sub["Profit"], color=colors, height=0.68)
    ax.axvline(0, color=CHARCOAL, linewidth=1.0)
    ax.xaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}"))
    ax.grid(axis="x", color=STONE, alpha=0.35, linestyle=":")
    ax.set_title("Profitability by Sub-Category (Identifying Loss Drivers)", fontsize=13, fontweight="bold", color=UMBER)
    plt.tight_layout()
    plt.savefig(os.path.join(assets_dir, "subcategory_profitability.png"))
    plt.close(fig)

    # 3. Discount Erosion Chart
    order = ["0% (No Discount)", "1% - 15% (Low)", "16% - 25% (Medium)", "> 25% (Heavy)"]
    disc = enriched.groupby("Discount_Bucket")[["Sales", "Profit"]].sum().reindex(order)
    disc["Margin_Pct"] = disc["Profit"] / disc["Sales"] * 100
    fig, ax = plt.subplots(figsize=(8.5, 4.2), dpi=160)
    bar_colors = [OLIVE if m >= 0 else RUST for m in disc["Margin_Pct"]]
    bars = ax.bar(disc.index, disc["Margin_Pct"], color=bar_colors, width=0.55)
    ax.axhline(0, color=CHARCOAL, linewidth=1.0)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.set_title("Profit Margin Erosion Across Discount Tiers", fontsize=13, fontweight="bold", color=UMBER)
    for bar, val in zip(bars, disc["Margin_Pct"]):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + (1.5 if val >= 0 else -3.5),
            f"{val:.1f}%",
            ha="center",
            fontweight="bold",
            fontsize=10,
        )
    ax.set_ylim(min(-42, disc["Margin_Pct"].min() - 8), disc["Margin_Pct"].max() + 8)
    plt.tight_layout()
    plt.savefig(os.path.join(assets_dir, "discount_margin_impact.png"))
    plt.close(fig)


if __name__ == "__main__":
    result = build_star_schema()
    print(json.dumps(result["kpis"], indent=2))
    print("Row counts:", result["row_counts"])
