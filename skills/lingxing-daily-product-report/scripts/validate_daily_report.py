import argparse
import json
import os
import sqlite3
import sys

from openpyxl import load_workbook


def rounded(value):
    return round(float(value or 0), 2)


def fetch_one(conn, sql):
    return conn.execute(sql).fetchone()[0]


def excel_sum(ws, header):
    headers = {cell.value: cell.column for cell in ws[1]}
    if header not in headers:
        raise ValueError(f"missing Excel header: {header}")
    total = 0.0
    for row in range(2, ws.max_row + 1):
        value = ws.cell(row, headers[header]).value
        if value not in (None, ""):
            total += float(value)
    return rounded(total)


def close_enough(left, right, tolerance=0.02):
    return abs(float(left) - float(right)) <= tolerance


def main():
    parser = argparse.ArgumentParser(
        description="Validate a Lingxing product report SQLite database and Excel workbook."
    )
    parser.add_argument("db_path")
    parser.add_argument("xlsx_path")
    args = parser.parse_args()

    failures = []
    result = {
        "database": os.path.abspath(args.db_path),
        "workbook": os.path.abspath(args.xlsx_path),
        "checks": {},
        "totals": {},
    }

    for label, path in (("database", args.db_path), ("workbook", args.xlsx_path)):
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            failures.append(f"{label} is missing or empty: {path}")

    if failures:
        result["ok"] = False
        result["failures"] = failures
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1

    conn = sqlite3.connect(args.db_path)
    try:
        required_views = [
            "v_product_scope",
            "v_ad_product_weekly",
            "v_profit_msku_weekly",
            "v_return_msku_weekly",
            "v_product_weekly_core",
        ]
        existing = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view')"
            )
        }
        missing = [name for name in required_views if name not in existing]
        if missing:
            failures.append("missing database views: " + ", ".join(missing))

        if not missing:
            scope_rows = fetch_one(conn, "SELECT COUNT(*) FROM v_product_scope")
            unique_scope_skus = fetch_one(
                conn,
                "SELECT COUNT(DISTINCT sku) FROM v_product_scope "
                "WHERE sku IS NOT NULL AND TRIM(sku) <> ''",
            )
            core_rows = fetch_one(conn, "SELECT COUNT(*) FROM v_product_weekly_core")
            unique_core_skus = fetch_one(
                conn,
                "SELECT COUNT(DISTINCT sku) FROM v_product_weekly_core",
            )
            result["checks"].update(
                {
                    "scope_rows": scope_rows,
                    "unique_scope_skus": unique_scope_skus,
                    "core_rows": core_rows,
                    "unique_core_skus": unique_core_skus,
                }
            )
            if scope_rows != unique_scope_skus:
                failures.append(
                    f"scope requires exact unique non-empty SKUs: rows={scope_rows}, unique={unique_scope_skus}"
                )
            if core_rows != unique_scope_skus or unique_core_skus != unique_scope_skus:
                failures.append(
                    "product summary must contain exactly one row per scope SKU: "
                    f"scope={unique_scope_skus}, core_rows={core_rows}, core_unique={unique_core_skus}"
                )

            out_of_scope = {
                "ad_product": fetch_one(
                    conn,
                    "SELECT COUNT(*) FROM v_ad_product_weekly a "
                    "LEFT JOIN v_product_scope p ON p.sku=a.sku OR "
                    "(a.asin IS NOT NULL AND a.asin=p.asin) "
                    "WHERE p.sku IS NULL",
                ),
                "profit": fetch_one(
                    conn,
                    "SELECT COUNT(*) FROM v_profit_msku_weekly a "
                    "LEFT JOIN v_product_scope p ON p.sku=a.sku "
                    "WHERE p.sku IS NULL",
                ),
                "returns": fetch_one(
                    conn,
                    "SELECT COUNT(*) FROM v_return_msku_weekly a "
                    "LEFT JOIN v_product_scope p ON p.sku=a.sku "
                    "WHERE p.sku IS NULL",
                ),
            }
            result["checks"]["out_of_scope_rows"] = out_of_scope
            for dataset, count in out_of_scope.items():
                if count:
                    failures.append(f"{dataset} contains {count} out-of-scope rows")

            db_totals_row = conn.execute(
                "SELECT SUM(ad_spend), SUM(ad_sales), SUM(gross_profit), "
                "SUM(returned_units) FROM v_product_weekly_core"
            ).fetchone()
            db_totals = dict(
                zip(
                    ("ad_spend", "ad_sales", "gross_profit", "returned_units"),
                    map(rounded, db_totals_row),
                )
            )
            result["totals"]["sqlite"] = db_totals

            wb = load_workbook(args.xlsx_path, read_only=False, data_only=True)
            try:
                summary_name = next(
                    (
                        name
                        for name in ("产品日汇总", "产品周汇总", "产品汇总")
                        if name in wb.sheetnames
                    ),
                    None,
                )
                if summary_name is None:
                    failures.append("missing product summary worksheet")
                else:
                    ws = wb[summary_name]
                    excel_rows = ws.max_row - 1
                    result["checks"]["excel_summary_sheet"] = summary_name
                    result["checks"]["excel_product_rows"] = excel_rows
                    if excel_rows != unique_scope_skus:
                        failures.append(
                            f"Excel product rows differ from scope: excel={excel_rows}, scope={unique_scope_skus}"
                        )
                    excel_totals = {
                        "ad_spend": excel_sum(ws, "广告花费"),
                        "ad_sales": excel_sum(ws, "广告销售额"),
                        "gross_profit": excel_sum(ws, "毛利润"),
                        "returned_units": excel_sum(ws, "退货量"),
                    }
                    result["totals"]["excel"] = excel_totals
                    for key, db_value in db_totals.items():
                        excel_value = excel_totals[key]
                        if not close_enough(db_value, excel_value):
                            failures.append(
                                f"Excel/SQLite total mismatch for {key}: "
                                f"sqlite={db_value}, excel={excel_value}"
                            )
            finally:
                wb.close()
    except Exception as exc:
        failures.append(f"validation exception: {type(exc).__name__}: {exc}")
    finally:
        conn.close()

    result["ok"] = not failures
    result["failures"] = failures
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
