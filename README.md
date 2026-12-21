# Superstore Sales & Profitability Analysis — Power BI Dashboard (Kaggle Dataset)

![Power BI](https://img.shields.io/badge/Power%20BI-PBIP%20%2B%20TMSL%20%2B%20DAX-F2C811?style=flat-square&logo=powerbi&logoColor=black)
![Data Source](https://img.shields.io/badge/Dataset-Kaggle%20Superstore%20(9%2C994%20Rows)-20BEFF?style=flat-square&logo=kaggle&logoColor=white)
![Python](https://img.shields.io/badge/ETL-Python%20%2B%20Pandas-3776AB?style=flat-square&logo=python&logoColor=white)
![Architecture](https://img.shields.io/badge/Model-Kimball%20Star%20Schema-267E3E?style=flat-square)
![Theme](https://img.shields.io/badge/Theme-Zomato%20Crimson%20%26%20White-E23744?style=flat-square)

An end-to-end **Power BI Sales Analysis Dashboard** built as a Git-native **Power BI Project (`.pbip`)** on top of the **Kaggle Superstore Retail Sales Dataset** (`vivek468/superstore-dataset-final`, `2014–2017`). Features automated Python ETL transforming the flat CSV into a 5-table **Kimball Star Schema**, **18 documented DAX measures**, a **Zomato-inspired custom Power BI theme (`#E23744`, `#1C1C1C`, `#267E3E`)**, a **3-page Power BI report**, plus an **interactive local web BI viewer (`src/bi_viewer.py`)** with live cross-filtering slicers.

---

## Executive KPI Summary (Verified Against Kaggle Source)

| Metric | Value | Business Insight |
|---|---|---|
| **Total Revenue** | **\$2,297,200.86** | Grew +51.4% from \$484.2K (2014) to \$733.2K (2017) |
| **Net Profit** | **\$286,397.02** | Overall operating margin of **12.47%** |
| **Distinct Orders** | **5,009** | Across **9,994** order lines & **37,873** units shipped |
| **Average Order Value** | **\$458.61** | Spanning **793** unique customers across **632** locations |
| **Avg Fulfillment Speed** | **3.96 Days** | Order-to-Ship cycle time across 4 shipping tiers |
| **Loss-Making Order Lines** | **1,871** | Driven heavily by `> 25%` discounting (**-37.32% margin**) |

---

## Visual Insights

### Monthly Revenue & Profit Trajectory (2014–2017)
![Monthly Revenue and Profit Trend](assets/monthly_sales_profit_trend.png)

### Profit Margin Erosion Across Discount Tiers
![Profit Margin Erosion Across Discount Tiers](assets/discount_margin_impact.png)

- **Key Finding #1 — Heavy Discounts Destroy Margin:** Orders with `0%` discount earn **29.51% profit margin** (\$320,987.60 profit), whereas orders discounted **above 25%** (`1,393` line items) produce **-\$135,376.06 in net losses (-37.32% margin)**.
- **Key Finding #2 — Sub-Category Profit Traps:** **Tables** (-\$17,725.48, -8.56%), **Bookcases** (-\$3,472.56, -3.02%), and **Supplies** (-\$1,189.10, -2.55%) lose money while **Copiers** (\$55,617.82, 37.20%) and **Phones** (\$44,515.73) lead profitability.

![Sub-Category Profitability](assets/subcategory_profitability.png)

---

## Star Schema Data Model

```mermaid
erDiagram
    Fact_Sales }o--|| Dim_Date : "Order_Date -> Date"
    Fact_Sales }o--|| Dim_Customer : "Customer_ID"
    Fact_Sales }o--|| Dim_Product : "Product_ID"
    Fact_Sales }o--|| Dim_Geography : "Geo_ID"

    Fact_Sales {
        int Row_ID PK
        string Order_ID
        date Order_Date FK
        date Ship_Date
        string Customer_ID FK
        string Product_ID FK
        string Geo_ID FK
        string Ship_Mode
        double Sales
        int Quantity
        double Discount
        double Profit
        int Shipping_Days
        string Discount_Bucket
    }
    Dim_Date {
        date Date PK
        int Year
        int Quarter_Num
        string Quarter_Label
        int Month_Num
        string Month_Name
        string Year_Month
        bool Is_Weekend
    }
    Dim_Customer {
        string Customer_ID PK
        string Customer_Name
        string Segment
    }
    Dim_Product {
        string Product_ID PK
        string Category
        string Sub_Category
        string Product_Name
    }
    Dim_Geography {
        string Geo_ID PK
        string Country
        string Region
        string State
        string City
        string Postal_Code
    }
```

---

## Report Pages (`SuperstoreSalesAnalysis.Report`)

1. **Executive Overview:** 5 KPI Cards (`Total Sales`, `Total Profit`, `Profit Margin %`, `Total Orders`, `Avg Shipping Days`), Year/Region/Segment slicers, Monthly Revenue & Profit Trend, Category Revenue Donut, Sub-Category Profit & Sales Bar Chart, and Regional Scorecard Table.
2. **Product & Discount Impact:** Average Discount Rate, Loss Line Items, Total Loss Impact, Profitable Share %, Discount Bucket Sales vs. Profit Clustered Column Chart, Product Sub-Category Treemap, and Product-Level Breakdown Table.
3. **Customer & Regional Intelligence:** Unique Customers, Revenue per Customer, Average Order Value, YoY Sales Growth %, Top States Bar Chart, Shipping Mode Volume Donut, and Top Customers Leaderboard Table.

---

## Key DAX Measures (`_Measures` Table)

```dax
Total Sales         = SUM(Fact_Sales[Sales])
Total Profit        = SUM(Fact_Sales[Profit])
Profit Margin %     = DIVIDE([Total Profit], [Total Sales], 0)
Sales YTD           = TOTALYTD([Total Sales], Dim_Date[Date])
Sales PY            = CALCULATE([Total Sales], SAMEPERIODLASTYEAR(Dim_Date[Date]))
YoY Sales Growth %  = DIVIDE([Total Sales] - [Sales PY], [Sales PY], BLANK())
Loss Line Items     = CALCULATE(COUNTROWS(Fact_Sales), Fact_Sales[Profit] < 0)
Loss Amount         = CALCULATE(SUM(Fact_Sales[Profit]), Fact_Sales[Profit] < 0)
Profitable Orders % = DIVIDE(COUNTROWS(Fact_Sales) - [Loss Line Items], COUNTROWS(Fact_Sales), 0)
Avg Shipping Days   = AVERAGE(Fact_Sales[Shipping_Days])
```

---

## Project Structure

```
PowerBI-Sales-Analysis-Dashboard/
├── SuperstoreSalesAnalysis.pbip                    # Power BI Project entry file
├── SuperstoreSalesAnalysis.SemanticModel/
│   ├── definition.pbism
│   └── model.bim                                   # TMSL Star Schema, M queries & 18 DAX measures
├── SuperstoreSalesAnalysis.Report/
│   ├── definition.pbir
│   ├── report.json                                 # 3-page visual layout & query bindings
│   └── StaticResources/RegisteredResources/
│       └── WarmCorporateTheme.json                 # Zomato-inspired Power BI theme (#E23744)
├── src/
│   └── bi_viewer.py                                # Interactive 3-page web BI viewer server
├── web/                                            # Zomato-themed HTML/CSS/Canvas dashboard UI
├── data/
│   ├── raw/Sample - Superstore.csv                 # Original Kaggle dataset (9,994 rows)
│   └── processed/                                  # Star-schema CSVs & eda_summary.json
├── scripts/
│   ├── build_star_schema.py                        # ETL, normalization & chart generator
│   └── generate_pbip_project.py                    # Programmatic PBIP / TMSL / PBIR builder
├── assets/                                         # Generated Zomato-themed analytical charts
└── tests/
    └── test_powerbi_project.py                     # Automated schema, FK & binding tests
```

---

## How to Run / Open

### Option A: Interactive Browser BI Preview (Zero Power BI License Needed)
```bash
git clone https://github.com/priyanshipanja/PowerBI-Sales-Analysis-Dashboard.git
cd PowerBI-Sales-Analysis-Dashboard
pip install -r requirements.txt
python src/bi_viewer.py
```
Open `http://127.0.0.1:8098` in your browser to explore all 4 report tabs and live slicers.

### Option B: Open in Power BI Desktop
1. **Open `SuperstoreSalesAnalysis.pbip`** in **Power BI Desktop** (November 2023 or newer).
2. If your local clone folder differs from `C:\Users\hp\Projects\PowerBI-Sales-Analysis-Dashboard\data\processed`, update the **`DataFolderPath`** Power Query parameter in **Transform data → Edit parameters** and click **Refresh**.
3. *(Optional)* Re-run ETL & automated validation tests:
   ```bash
   python scripts/build_star_schema.py
   python -m unittest discover -s tests -v
   ```

---

## License

MIT © [Priyanshi Panja](https://github.com/priyanshipanja)
