"""Generates the Power BI Project (.pbip), TMSL model.bim, Custom Theme, and 3-Page report.json."""

import json
import os
import uuid
from typing import Any, Dict, List

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT_DIR, "data", "processed")
MODEL_DIR = os.path.join(ROOT_DIR, "SuperstoreSalesAnalysis.SemanticModel")
REPORT_DIR = os.path.join(ROOT_DIR, "SuperstoreSalesAnalysis.Report")
REG_RES_DIR = os.path.join(REPORT_DIR, "StaticResources", "RegisteredResources")


def deterministic_uuid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"agentflow.powerbi.{seed}"))


def build_pbip_pointer() -> Dict[str, Any]:
    return {
        "version": "1.0",
        "artifacts": [{"report": {"path": "SuperstoreSalesAnalysis.Report"}}],
        "settings": {"enableAutoRecovery": True},
    }


def build_pbism() -> Dict[str, Any]:
    return {"version": "1.0", "settings": {}}


def build_pbir() -> Dict[str, Any]:
    return {
        "version": "1.0",
        "datasetReference": {
            "byPath": {"path": "../SuperstoreSalesAnalysis.SemanticModel"},
            "byConnection": None,
        },
    }


def build_custom_theme() -> Dict[str, Any]:
    return {
        "name": "ZomatoSalesAnalyticsTheme",
        "dataColors": [
            "#E23744",
            "#1C1C1C",
            "#267E3E",
            "#CB202D",
            "#FF7E8B",
            "#696969",
            "#E59819",
            "#9C9C9C",
        ],
        "background": "#FFFFFF",
        "foreground": "#1C1C1C",
        "tableAccent": "#E23744",
        "visualStyles": {
            "*": {
                "*": {
                    "background": [{"color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
                    "border": [
                        {
                            "show": True,
                            "color": {"solid": {"color": "#E8E8E8"}},
                            "radius": 10,
                        }
                    ],
                    "title": [
                        {
                            "fontColor": {"solid": {"color": "#E23744"}},
                            "fontFamily": "Segoe UI",
                            "fontSize": 12,
                            "bold": True,
                        }
                    ],
                }
            },
            "card": {
                "*": {
                    "labels": [{"color": {"solid": {"color": "#1C1C1C"}}, "fontSize": 24}],
                    "categoryLabels": [{"color": {"solid": {"color": "#696969"}}, "fontSize": 11}],
                }
            },
        },
    }


def _csv_m_partition(filename: str, type_pairs: List[tuple]) -> Dict[str, Any]:
    transforms = ", ".join([f'{{"{col}", {mtype}}}' for col, mtype in type_pairs])
    m_expr = [
        "let",
        f'    Source = Csv.Document(File.Contents(DataFolderPath & "\\\\{filename}"),[Delimiter=",", Columns={len(type_pairs)}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        "    #\"Promoted Headers\" = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),",
        f"    #\"Changed Type\" = Table.TransformColumnTypes(#\"Promoted Headers\",{{{transforms}}})",
        "in",
        "    #\"Changed Type\"",
    ]
    return {
        "name": filename.replace(".csv", ""),
        "mode": "import",
        "source": {"type": "m", "expression": m_expr},
    }


def _col(name: str, dtype: str, fmt: str = None, extra: Dict[str, Any] = None) -> Dict[str, Any]:
    c: Dict[str, Any] = {
        "name": name,
        "dataType": dtype,
        "sourceColumn": name,
        "summarizeBy": "none" if dtype in ("string", "dateTime", "boolean") else "sum",
    }
    if fmt:
        c["formatString"] = fmt
    if extra:
        c.update(extra)
    return c


def build_model_bim() -> Dict[str, Any]:
    measures = [
        # 01. Core KPIs
        ("Total Sales", "SUM(Fact_Sales[Sales])", "$#,0.00", "01. Core KPIs", "Total gross sales revenue across filtered selections."),
        ("Total Profit", "SUM(Fact_Sales[Profit])", "$#,0.00", "01. Core KPIs", "Net profit earned across all order lines."),
        ("Profit Margin %", "DIVIDE([Total Profit], [Total Sales], 0)", "0.00%", "01. Core KPIs", "Overall operating profit margin ratio."),
        ("Total Orders", "DISTINCTCOUNT(Fact_Sales[Order_ID])", "#,0", "01. Core KPIs", "Distinct count of customer orders."),
        ("Units Sold", "SUM(Fact_Sales[Quantity])", "#,0", "01. Core KPIs", "Total product units shipped."),
        ("Avg Order Value", "DIVIDE([Total Sales], [Total Orders], 0)", "$#,0.00", "01. Core KPIs", "Average revenue generated per distinct order."),
        # 02. Time Intelligence
        ("Sales YTD", "TOTALYTD([Total Sales], Dim_Date[Date])", "$#,0.00", "02. Time Intelligence", "Year-to-date cumulative revenue."),
        ("Sales PY", "CALCULATE([Total Sales], SAMEPERIODLASTYEAR(Dim_Date[Date]))", "$#,0.00", "02. Time Intelligence", "Prior year sales for the equivalent date period."),
        ("YoY Sales Growth %", "DIVIDE([Total Sales] - [Sales PY], [Sales PY], BLANK())", "+0.0%;-0.0%;0.0%", "02. Time Intelligence", "Year-over-year percentage revenue growth."),
        ("Profit PY", "CALCULATE([Total Profit], SAMEPERIODLASTYEAR(Dim_Date[Date]))", "$#,0.00", "02. Time Intelligence", "Prior year net profit."),
        ("YoY Profit Growth %", "DIVIDE([Total Profit] - [Profit PY], ABS([Profit PY]), BLANK())", "+0.0%;-0.0%;0.0%", "02. Time Intelligence", "Year-over-year percentage profit growth."),
        # 03. Profitability & Discount Risk
        ("Avg Discount %", "AVERAGE(Fact_Sales[Discount])", "0.0%", "03. Profitability & Risk", "Average discount percentage applied per line item."),
        ("Loss Line Items", "CALCULATE(COUNTROWS(Fact_Sales), Fact_Sales[Profit] < 0)", "#,0", "03. Profitability & Risk", "Number of order lines with negative profit."),
        ("Loss Amount", "CALCULATE(SUM(Fact_Sales[Profit]), Fact_Sales[Profit] < 0)", "$#,0.00", "03. Profitability & Risk", "Total net losses incurred on unprofitable orders."),
        ("Profitable Orders %", "DIVIDE(COUNTROWS(Fact_Sales) - [Loss Line Items], COUNTROWS(Fact_Sales), 0)", "0.0%", "03. Profitability & Risk", "Percentage of line items achieving positive profit."),
        # 04. Customer & Operations
        ("Active Customers", "DISTINCTCOUNT(Fact_Sales[Customer_ID])", "#,0", "04. Customer & Operations", "Unique purchasing customers."),
        ("Avg Shipping Days", "AVERAGE(Fact_Sales[Shipping_Days])", "0.00", "04. Customer & Operations", "Mean fulfillment cycle in days between Order Date and Ship Date."),
        ("Sales per Customer", "DIVIDE([Total Sales], [Active Customers], 0)", "$#,0.00", "04. Customer & Operations", "Average lifetime revenue per active customer."),
    ]

    model = {
        "name": "SemanticModel",
        "compatibilityLevel": 1567,
        "model": {
            "culture": "en-US",
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "expressions": [
                {
                    "name": "DataFolderPath",
                    "kind": "m",
                    "expression": [
                        f'"{DATA_DIR.replace(os.sep, "\\\\")}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]'
                    ],
                }
            ],
            "tables": [
                {
                    "name": "Fact_Sales",
                    "columns": [
                        _col("Row_ID", "int64", "0", {"summarizeBy": "none"}),
                        _col("Order_ID", "string"),
                        _col("Order_Date", "dateTime", "yyyy-mm-dd"),
                        _col("Ship_Date", "dateTime", "yyyy-mm-dd"),
                        _col("Customer_ID", "string"),
                        _col("Product_ID", "string"),
                        _col("Geo_ID", "string"),
                        _col("Ship_Mode", "string"),
                        _col("Sales", "double", "$#,0.00"),
                        _col("Quantity", "int64", "#,0"),
                        _col("Discount", "double", "0.00%"),
                        _col("Profit", "double", "$#,0.00"),
                        _col("Shipping_Days", "int64", "0", {"summarizeBy": "average"}),
                        _col("Discount_Bucket", "string"),
                    ],
                    "partitions": [
                        _csv_m_partition(
                            "Fact_Sales.csv",
                            [
                                ("Row_ID", "Int64.Type"),
                                ("Order_ID", "type text"),
                                ("Order_Date", "type date"),
                                ("Ship_Date", "type date"),
                                ("Customer_ID", "type text"),
                                ("Product_ID", "type text"),
                                ("Geo_ID", "type text"),
                                ("Ship_Mode", "type text"),
                                ("Sales", "type number"),
                                ("Quantity", "Int64.Type"),
                                ("Discount", "type number"),
                                ("Profit", "type number"),
                                ("Shipping_Days", "Int64.Type"),
                                ("Discount_Bucket", "type text"),
                            ],
                        )
                    ],
                },
                {
                    "name": "Dim_Date",
                    "dataCategory": "Time",
                    "columns": [
                        _col("Date", "dateTime", "yyyy-mm-dd", {"isKey": True}),
                        _col("Year", "int64", "0", {"summarizeBy": "none"}),
                        _col("Quarter_Num", "int64", "0", {"summarizeBy": "none"}),
                        _col("Quarter_Label", "string"),
                        _col("Month_Num", "int64", "0", {"summarizeBy": "none"}),
                        _col("Month_Name", "string", extra={"sortByColumn": "Month_Num"}),
                        _col("Year_Month", "string"),
                        _col("Day_of_Week", "string"),
                        _col("Is_Weekend", "boolean"),
                    ],
                    "partitions": [
                        _csv_m_partition(
                            "Dim_Date.csv",
                            [
                                ("Date", "type date"),
                                ("Year", "Int64.Type"),
                                ("Quarter_Num", "Int64.Type"),
                                ("Quarter_Label", "type text"),
                                ("Month_Num", "Int64.Type"),
                                ("Month_Name", "type text"),
                                ("Year_Month", "type text"),
                                ("Day_of_Week", "type text"),
                                ("Is_Weekend", "type logical"),
                            ],
                        )
                    ],
                },
                {
                    "name": "Dim_Customer",
                    "columns": [
                        _col("Customer_ID", "string", extra={"isKey": True}),
                        _col("Customer_Name", "string"),
                        _col("Segment", "string"),
                    ],
                    "partitions": [
                        _csv_m_partition(
                            "Dim_Customer.csv",
                            [
                                ("Customer_ID", "type text"),
                                ("Customer_Name", "type text"),
                                ("Segment", "type text"),
                            ],
                        )
                    ],
                },
                {
                    "name": "Dim_Product",
                    "columns": [
                        _col("Product_ID", "string", extra={"isKey": True}),
                        _col("Category", "string"),
                        _col("Sub_Category", "string"),
                        _col("Product_Name", "string"),
                    ],
                    "partitions": [
                        _csv_m_partition(
                            "Dim_Product.csv",
                            [
                                ("Product_ID", "type text"),
                                ("Category", "type text"),
                                ("Sub_Category", "type text"),
                                ("Product_Name", "type text"),
                            ],
                        )
                    ],
                },
                {
                    "name": "Dim_Geography",
                    "columns": [
                        _col("Geo_ID", "string", extra={"isKey": True}),
                        _col("Country", "string", extra={"dataCategory": "Country"}),
                        _col("Region", "string", extra={"dataCategory": "Continent"}),
                        _col("State", "string", extra={"dataCategory": "StateOrProvince"}),
                        _col("City", "string", extra={"dataCategory": "City"}),
                        _col("Postal_Code", "string", extra={"dataCategory": "PostalCode"}),
                    ],
                    "partitions": [
                        _csv_m_partition(
                            "Dim_Geography.csv",
                            [
                                ("Geo_ID", "type text"),
                                ("Country", "type text"),
                                ("Region", "type text"),
                                ("State", "type text"),
                                ("City", "type text"),
                                ("Postal_Code", "type text"),
                            ],
                        )
                    ],
                },
                {
                    "name": "_Measures",
                    "columns": [
                        {
                            "name": "MetricHolder",
                            "dataType": "int64",
                            "isHidden": True,
                            "sourceColumn": "MetricHolder",
                        }
                    ],
                    "partitions": [
                        {
                            "name": "_Measures",
                            "mode": "import",
                            "source": {
                                "type": "calculated",
                                "expression": "DATATABLE(\"MetricHolder\", INTEGER, {{1}})",
                            },
                        }
                    ],
                    "measures": [
                        {
                            "name": m_name,
                            "expression": m_expr,
                            "formatString": m_fmt,
                            "displayFolder": m_folder,
                            "description": m_desc,
                        }
                        for m_name, m_expr, m_fmt, m_folder, m_desc in measures
                    ],
                },
            ],
            "relationships": [
                {
                    "name": "Fact_Sales_to_Dim_Date",
                    "fromTable": "Fact_Sales",
                    "fromColumn": "Order_Date",
                    "toTable": "Dim_Date",
                    "toColumn": "Date",
                },
                {
                    "name": "Fact_Sales_to_Dim_Customer",
                    "fromTable": "Fact_Sales",
                    "fromColumn": "Customer_ID",
                    "toTable": "Dim_Customer",
                    "toColumn": "Customer_ID",
                },
                {
                    "name": "Fact_Sales_to_Dim_Product",
                    "fromTable": "Fact_Sales",
                    "fromColumn": "Product_ID",
                    "toTable": "Dim_Product",
                    "toColumn": "Product_ID",
                },
                {
                    "name": "Fact_Sales_to_Dim_Geography",
                    "fromTable": "Fact_Sales",
                    "fromColumn": "Geo_ID",
                    "toTable": "Dim_Geography",
                    "toColumn": "Geo_ID",
                },
            ],
        },
    }
    return model


# ------------------------------------------------------------------
# Power BI Report (PBIR-Legacy report.json) Visual Builders
# ------------------------------------------------------------------
def _measure_select(measure_name: str) -> Dict[str, Any]:
    return {
        "Measure": {
            "Expression": {"SourceRef": {"Source": "m"}},
            "Property": measure_name,
        },
        "Name": f"_Measures.{measure_name}",
        "NativeReferenceName": measure_name,
    }


def _col_select(alias: str, entity: str, prop: str) -> Dict[str, Any]:
    return {
        "Column": {
            "Expression": {"SourceRef": {"Source": alias}},
            "Property": prop,
        },
        "Name": f"{entity}.{prop}",
        "NativeReferenceName": prop,
    }


def _make_card(vid: str, x: float, y: float, w: float, h: float, z: int, measure_name: str, title: str) -> Dict[str, Any]:
    q_ref = f"_Measures.{measure_name}"
    proto = {
        "Version": 2,
        "From": [{"Name": "m", "Entity": "_Measures", "Type": 0}],
        "Select": [_measure_select(measure_name)],
    }
    config = {
        "name": vid,
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z}}],
        "singleVisual": {
            "visualType": "card",
            "projections": {"Values": [{"queryRef": q_ref}]},
            "prototypeQuery": proto,
            "drillFilterOtherVisuals": True,
            "vcObjects": {
                "title": [
                    {
                        "properties": {
                            "show": {"expr": {"Literal": {"Value": "true"}}},
                            "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
                        }
                    }
                ]
            },
        },
    }
    return {
        "x": x,
        "y": y,
        "z": z,
        "width": w,
        "height": h,
        "config": json.dumps(config),
        "filters": "[]",
    }


def _make_slicer(vid: str, x: float, y: float, w: float, h: float, z: int, entity: str, prop: str, title: str) -> Dict[str, Any]:
    q_ref = f"{entity}.{prop}"
    proto = {
        "Version": 2,
        "From": [{"Name": "s", "Entity": entity, "Type": 0}],
        "Select": [_col_select("s", entity, prop)],
    }
    config = {
        "name": vid,
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z}}],
        "singleVisual": {
            "visualType": "slicer",
            "projections": {"Values": [{"queryRef": q_ref, "active": True}]},
            "prototypeQuery": proto,
            "objects": {
                "data": [{"properties": {"mode": {"expr": {"Literal": {"Value": "'Dropdown'"}}}}}]
            },
            "vcObjects": {
                "title": [
                    {
                        "properties": {
                            "show": {"expr": {"Literal": {"Value": "true"}}},
                            "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
                        }
                    }
                ]
            },
        },
    }
    return {
        "x": x,
        "y": y,
        "z": z,
        "width": w,
        "height": h,
        "config": json.dumps(config),
        "filters": "[]",
    }


def _make_chart(
    vid: str,
    visual_type: str,
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    cat_entity: str,
    cat_prop: str,
    measures_list: List[str],
    title: str,
    sort_by_first_measure: bool = True,
    sort_ascending: bool = False,
) -> Dict[str, Any]:
    cat_ref = f"{cat_entity}.{cat_prop}"
    selects = [_col_select("c", cat_entity, cat_prop)] + [_measure_select(m) for m in measures_list]
    froms = [
        {"Name": "c", "Entity": cat_entity, "Type": 0},
        {"Name": "m", "Entity": "_Measures", "Type": 0},
    ]
    proto: Dict[str, Any] = {
        "Version": 2,
        "From": froms,
        "Select": selects,
    }
    if sort_by_first_measure and measures_list:
        proto["OrderBy"] = [
            {
                "Direction": 1 if sort_ascending else 2,
                "Expression": {
                    "Measure": {
                        "Expression": {"SourceRef": {"Source": "m"}},
                        "Property": measures_list[0],
                    }
                },
            }
        ]
    else:
        proto["OrderBy"] = [
            {
                "Direction": 1,
                "Expression": {
                    "Column": {
                        "Expression": {"SourceRef": {"Source": "c"}},
                        "Property": cat_prop,
                    }
                },
            }
        ]

    cat_role = "Group" if visual_type == "treemap" else "Category"
    y_role = "Values" if visual_type == "treemap" else "Y"
    config = {
        "name": vid,
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z}}],
        "singleVisual": {
            "visualType": visual_type,
            "projections": {
                cat_role: [{"queryRef": cat_ref, "active": True}],
                y_role: [{"queryRef": f"_Measures.{m}"} for m in measures_list],
            },
            "prototypeQuery": proto,
            "drillFilterOtherVisuals": True,
            "hasDefaultSort": True,
            "vcObjects": {
                "title": [
                    {
                        "properties": {
                            "show": {"expr": {"Literal": {"Value": "true"}}},
                            "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
                        }
                    }
                ]
            },
        },
    }
    return {
        "x": x,
        "y": y,
        "z": z,
        "width": w,
        "height": h,
        "config": json.dumps(config),
        "filters": "[]",
    }


def _make_table(
    vid: str,
    x: float,
    y: float,
    w: float,
    h: float,
    z: int,
    entity: str,
    cols: List[str],
    measures_list: List[str],
    title: str,
) -> Dict[str, Any]:
    selects = [_col_select("t", entity, c) for c in cols] + [_measure_select(m) for m in measures_list]
    proj_values = [{"queryRef": f"{entity}.{c}"} for c in cols] + [
        {"queryRef": f"_Measures.{m}"} for m in measures_list
    ]
    proto = {
        "Version": 2,
        "From": [
            {"Name": "t", "Entity": entity, "Type": 0},
            {"Name": "m", "Entity": "_Measures", "Type": 0},
        ],
        "Select": selects,
        "OrderBy": [
            {
                "Direction": 2,
                "Expression": {
                    "Measure": {
                        "Expression": {"SourceRef": {"Source": "m"}},
                        "Property": measures_list[0],
                    }
                },
            }
        ],
    }
    config = {
        "name": vid,
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z}}],
        "singleVisual": {
            "visualType": "tableEx",
            "projections": {"Values": proj_values},
            "prototypeQuery": proto,
            "drillFilterOtherVisuals": True,
            "vcObjects": {
                "title": [
                    {
                        "properties": {
                            "show": {"expr": {"Literal": {"Value": "true"}}},
                            "text": {"expr": {"Literal": {"Value": f"'{title}'"}}},
                        }
                    }
                ]
            },
        },
    }
    return {
        "x": x,
        "y": y,
        "z": z,
        "width": w,
        "height": h,
        "config": json.dumps(config),
        "filters": "[]",
    }


def _make_textbox(vid: str, x: float, y: float, w: float, h: float, z: int, heading: str, subtitle: str) -> Dict[str, Any]:
    config = {
        "name": vid,
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z}}],
        "singleVisual": {
            "visualType": "textbox",
            "drillFilterOtherVisuals": True,
            "objects": {
                "general": [
                    {
                        "properties": {
                            "paragraphs": [
                                {
                                    "textRuns": [
                                        {
                                            "value": heading,
                                            "textStyle": {
                                                "fontWeight": "bold",
                                                "fontFamily": "Segoe UI",
                                                "fontSize": "18pt",
                                                "color": "#E23744",
                                            },
                                        }
                                    ]
                                },
                                {
                                    "textRuns": [
                                        {
                                            "value": subtitle,
                                            "textStyle": {
                                                "fontSize": "10pt",
                                                "color": "#1C1C1C",
                                            },
                                        }
                                    ]
                                },
                            ]
                        }
                    }
                ]
            },
        },
    }
    return {
        "x": x,
        "y": y,
        "z": z,
        "width": w,
        "height": h,
        "config": json.dumps(config),
        "filters": "[]",
    }


def build_report_json() -> Dict[str, Any]:
    # Page 1: Executive Overview
    p1_visuals = [
        _make_textbox(
            "p1_hdr", 20, 12, 650, 68, 0,
            "Superstore Sales & Profitability Analysis",
            "Kaggle Retail Dataset (2014-2017) | Star Schema & DAX Intelligence",
        ),
        _make_slicer("p1_sl_yr", 690, 12, 180, 68, 1, "Dim_Date", "Year", "Order Year"),
        _make_slicer("p1_sl_rg", 884, 12, 180, 68, 2, "Dim_Geography", "Region", "Region"),
        _make_slicer("p1_sl_sg", 1078, 12, 182, 68, 3, "Dim_Customer", "Segment", "Customer Segment"),
        _make_card("p1_kpi1", 20, 92, 240, 100, 4, "Total Sales", "Total Revenue"),
        _make_card("p1_kpi2", 270, 92, 240, 100, 5, "Total Profit", "Net Profit"),
        _make_card("p1_kpi3", 520, 92, 240, 100, 6, "Profit Margin %", "Profit Margin %"),
        _make_card("p1_kpi4", 770, 92, 240, 100, 7, "Total Orders", "Total Orders"),
        _make_card("p1_kpi5", 1020, 92, 240, 100, 8, "Avg Shipping Days", "Avg Fulfillment (Days)"),
        _make_chart(
            "p1_trend", "lineChart", 20, 206, 760, 250, 9,
            "Dim_Date", "Year_Month", ["Total Sales", "Total Profit"],
            "Monthly Revenue & Profit Trajectory", sort_by_first_measure=False,
        ),
        _make_chart(
            "p1_cat", "donutChart", 794, 206, 466, 250, 10,
            "Dim_Product", "Category", ["Total Sales"],
            "Revenue Mix by Product Category",
        ),
        _make_chart(
            "p1_sub", "barChart", 20, 468, 630, 238, 11,
            "Dim_Product", "Sub_Category", ["Total Profit", "Total Sales"],
            "Profit & Sales by Sub-Category",
        ),
        _make_table(
            "p1_reg_tbl", 664, 468, 596, 238, 12,
            "Dim_Geography", ["Region"], ["Total Sales", "Total Profit", "Profit Margin %", "Total Orders"],
            "Regional Financial Scorecard",
        ),
    ]

    # Page 2: Product & Discount Impact
    p2_visuals = [
        _make_textbox(
            "p2_hdr", 20, 12, 740, 68, 0,
            "Product Portfolio & Discount Margin Erosion",
            "Identifying unprofitable sub-categories (Tables, Bookcases) and heavy-discount losses",
        ),
        _make_slicer("p2_sl_cat", 780, 12, 230, 68, 1, "Dim_Product", "Category", "Category"),
        _make_slicer("p2_sl_yr", 1024, 12, 236, 68, 2, "Dim_Date", "Year", "Year"),
        _make_card("p2_kpi1", 20, 92, 300, 100, 3, "Avg Discount %", "Average Discount Rate"),
        _make_card("p2_kpi2", 333, 92, 300, 100, 4, "Loss Line Items", "Loss-Making Line Items"),
        _make_card("p2_kpi3", 646, 92, 300, 100, 5, "Loss Amount", "Total Loss Impact"),
        _make_card("p2_kpi4", 960, 92, 300, 100, 6, "Profitable Orders %", "Profitable Share %"),
        _make_chart(
            "p2_disc", "clusteredColumnChart", 20, 206, 610, 248, 7,
            "Fact_Sales", "Discount_Bucket", ["Total Sales", "Total Profit"],
            "Sales vs. Net Profit Across Discount Tiers",
        ),
        _make_chart(
            "p2_tree", "treemap", 644, 206, 616, 248, 8,
            "Dim_Product", "Sub_Category", ["Total Sales"],
            "Revenue Share by Product Sub-Category",
        ),
        _make_table(
            "p2_prod_tbl", 20, 468, 1240, 238, 9,
            "Dim_Product", ["Category", "Sub_Category", "Product_Name"],
            ["Total Sales", "Total Profit", "Profit Margin %", "Units Sold"],
            "Product-Level Revenue & Profitability Breakdown",
        ),
    ]

    # Page 3: Customer & Regional Intelligence
    p3_visuals = [
        _make_textbox(
            "p3_hdr", 20, 12, 740, 68, 0,
            "Customer Segments & Geographic Intelligence",
            "Customer lifetime revenue, shipping mode speed, and state-level profitability",
        ),
        _make_slicer("p3_sl_seg", 780, 12, 230, 68, 1, "Dim_Customer", "Segment", "Segment"),
        _make_slicer("p3_sl_ship", 1024, 12, 236, 68, 2, "Fact_Sales", "Ship_Mode", "Ship Mode"),
        _make_card("p3_kpi1", 20, 92, 300, 100, 3, "Active Customers", "Unique Customers"),
        _make_card("p3_kpi2", 333, 92, 300, 100, 4, "Sales per Customer", "Revenue / Customer"),
        _make_card("p3_kpi3", 646, 92, 300, 100, 5, "Avg Order Value", "Average Order Value"),
        _make_card("p3_kpi4", 960, 92, 300, 100, 6, "YoY Sales Growth %", "YoY Sales Growth"),
        _make_chart(
            "p3_state", "barChart", 20, 206, 630, 250, 7,
            "Dim_Geography", "State", ["Total Sales", "Total Profit"],
            "Top States by Sales & Net Profit",
        ),
        _make_chart(
            "p3_ship", "donutChart", 664, 206, 596, 250, 8,
            "Fact_Sales", "Ship_Mode", ["Total Orders"],
            "Order Volume by Shipping Mode",
        ),
        _make_table(
            "p3_cust_tbl", 20, 468, 1240, 238, 9,
            "Dim_Customer", ["Customer_ID", "Customer_Name", "Segment"],
            ["Total Sales", "Total Profit", "Profit Margin %", "Total Orders", "Units Sold"],
            "Top Customers Leaderboard",
        ),
    ]

    report_config = {
        "version": "5.68",
        "themeCollection": {
            "baseTheme": {"name": "CY25SU11", "version": {"visual": "2.4.0", "report": "3.0.0", "page": "2.3.0"}, "type": 2},
            "customTheme": {"name": "WarmCorporateTheme", "version": {"visual": "2.4.0", "report": "3.0.0", "page": "2.3.0"}, "type": 1},
        },
        "activeSectionIndex": 0,
        "defaultDrillFilterOtherVisuals": True,
        "settings": {
            "useNewFilterPaneExperience": True,
            "allowChangeFilterTypes": True,
            "useStylableVisualContainerHeader": True,
            "queryLimitOption": 6,
            "exportDataMode": 1,
            "useDefaultAggregateDisplayName": True,
        },
    }

    return {
        "id": 0,
        "resourcePackages": [
            {
                "resourcePackage": {
                    "name": "SharedResources",
                    "type": 2,
                    "items": [{"type": 202, "path": "BaseThemes/CY25SU11.json", "name": "CY25SU11"}],
                    "disabled": False,
                }
            },
            {
                "resourcePackage": {
                    "name": "RegisteredResources",
                    "type": 1,
                    "items": [{"type": 201, "path": "WarmCorporateTheme.json", "name": "WarmCorporateTheme"}],
                    "disabled": False,
                }
            },
        ],
        "sections": [
            {
                "id": 0,
                "name": "ReportSectionExecOverview",
                "displayName": "Executive Overview",
                "filters": "[]",
                "ordinal": 0,
                "visualContainers": p1_visuals,
                "config": "{}",
                "displayOption": 1,
                "width": 1280,
                "height": 720,
            },
            {
                "id": 1,
                "name": "ReportSectionProductDiscount",
                "displayName": "Product & Discount Impact",
                "filters": "[]",
                "ordinal": 1,
                "visualContainers": p2_visuals,
                "config": "{}",
                "displayOption": 1,
                "width": 1280,
                "height": 720,
            },
            {
                "id": 2,
                "name": "ReportSectionCustomerGeo",
                "displayName": "Customer & Regional Intel",
                "filters": "[]",
                "ordinal": 2,
                "visualContainers": p3_visuals,
                "config": "{}",
                "displayOption": 1,
                "width": 1280,
                "height": 720,
            },
        ],
        "config": json.dumps(report_config),
        "layoutOptimization": 0,
    }


def write_all() -> None:
    os.makedirs(MODEL_DIR, exist_ok=True)
    os.makedirs(REPORT_DIR, exist_ok=True)
    os.makedirs(REG_RES_DIR, exist_ok=True)

    with open(os.path.join(ROOT_DIR, "SuperstoreSalesAnalysis.pbip"), "w", encoding="utf-8") as fh:
        json.dump(build_pbip_pointer(), fh, indent=2)

    with open(os.path.join(MODEL_DIR, "definition.pbism"), "w", encoding="utf-8") as fh:
        json.dump(build_pbism(), fh, indent=2)

    with open(os.path.join(MODEL_DIR, "model.bim"), "w", encoding="utf-8") as fh:
        json.dump(build_model_bim(), fh, indent=2)

    with open(os.path.join(REPORT_DIR, "definition.pbir"), "w", encoding="utf-8") as fh:
        json.dump(build_pbir(), fh, indent=2)

    with open(os.path.join(REG_RES_DIR, "WarmCorporateTheme.json"), "w", encoding="utf-8") as fh:
        json.dump(build_custom_theme(), fh, indent=2)

    with open(os.path.join(REPORT_DIR, "report.json"), "w", encoding="utf-8") as fh:
        json.dump(build_report_json(), fh, indent=2)

    print("Generated PBIP project files cleanly!")


if __name__ == "__main__":
    write_all()
