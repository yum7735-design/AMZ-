#!/usr/bin/env python3
"""Build a monthly Lingxing advertising order-structure Excel report."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side


PRODUCT_ALIASES = {
    "sku": ("SKU", "MSKU"),
    "asin": ("子ASIN", "ASIN"),
    "parent_asin": ("父ASIN",),
    "parent_name": ("父体品名", "父体名称"),
    "shop": ("店铺", "店铺名称"),
}

OTHER_REQUIRED = (
    "店铺名称",
    "投广告的ASIN",
    "广告父ASIN",
    "成交的ASIN",
    "成交父ASIN",
    "销量",
    "订单",
)


def number(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def safe_div(numerator: float, denominator: float) -> float | None:
    return numerator / denominator if denominator else None


def first_value(row: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        if key in row and row[key] not in (None, ""):
            return row[key]
    return default


def find_header_row(sheet, required_groups: dict[str, tuple[str, ...]], limit: int = 15):
    for row_number in range(1, min(limit, sheet.max_row) + 1):
        values = [cell.value for cell in sheet[row_number]]
        mapping: dict[str, int] = {}
        for canonical, aliases in required_groups.items():
            match = next((values.index(alias) for alias in aliases if alias in values), None)
            if match is None:
                break
            mapping[canonical] = match
        if len(mapping) == len(required_groups):
            return row_number, mapping
    return None, None


def load_products(path: Path) -> list[dict[str, Any]]:
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for sheet in workbook.worksheets:
        header_row, mapping = find_header_row(sheet, PRODUCT_ALIASES)
        if not mapping:
            continue
        products: list[dict[str, Any]] = []
        seen: set[tuple[str, str]] = set()
        for values in sheet.iter_rows(min_row=header_row + 1, values_only=True):
            item = {key: values[index] for key, index in mapping.items()}
            if not item["asin"]:
                continue
            item = {key: (str(value).strip() if value is not None else "") for key, value in item.items()}
            key = (item["shop"], item["asin"])
            if key in seen:
                raise ValueError(f"产品清单存在重复键: {key[0]} + {key[1]}")
            seen.add(key)
            products.append(item)
        if products:
            return products
    raise ValueError("未找到包含 SKU、子ASIN、父ASIN、父体品名、店铺的工作表")


def load_metrics(path: Path) -> dict[tuple[str, str], dict[str, Any]]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise ValueError("指标 JSON 顶层必须是数组")
    result: dict[tuple[str, str], dict[str, Any]] = {}
    for raw in rows:
        shop = str(first_value(raw, "shop", "店铺", "store_name", default="")).strip()
        asin = str(first_value(raw, "asin", "子ASIN", default="")).strip()
        if not shop or not asin:
            raise ValueError("指标 JSON 每行必须包含 shop 和 asin")
        key = (shop, asin)
        if key in result:
            raise ValueError(f"指标 JSON 存在重复键: {shop} + {asin}")
        orders = number(first_value(raw, "orders"))
        direct = number(first_value(raw, "direct_orders"))
        indirect = number(first_value(raw, "indirect_orders"))
        if abs(orders - direct - indirect) > 1e-6:
            raise ValueError(f"广告订单恒等式不成立: {shop} {asin}: {orders} != {direct} + {indirect}")
        result[key] = {
            "orders": orders,
            "direct_orders": direct,
            "indirect_orders": indirect,
            "spend_usd": number(first_value(raw, "spend_usd", "spends")),
            "clicks": number(first_value(raw, "clicks")),
            "sales_usd": first_value(raw, "sales_usd"),
            "ad_sales_usd": number(first_value(raw, "ad_sales_usd", "sales")),
            "direct_sales_usd": number(first_value(raw, "direct_sales_usd", "direct_sales")),
            "indirect_sales_usd": number(first_value(raw, "indirect_sales_usd", "indirect_sales")),
            "ad_units": number(first_value(raw, "ad_units")),
            "direct_units": number(first_value(raw, "direct_units")),
            "indirect_units": number(first_value(raw, "indirect_units")),
        }
        if result[key]["sales_usd"] not in (None, ""):
            result[key]["sales_usd"] = number(result[key]["sales_usd"])
        else:
            result[key]["sales_usd"] = None
    return result


def load_other_asin(path: Path, products: dict[tuple[str, str], dict[str, Any]]):
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    required = {name: (name,) for name in OTHER_REQUIRED}
    for sheet in workbook.worksheets:
        header_row, mapping = find_header_row(sheet, required)
        if not mapping:
            continue
        header_values = [cell.value for cell in sheet[header_row]]
        sales_index = next(
            (header_values.index(name) for name in ("广告销售额-本币", "销售金额($)", "销售额(含vCPM)") if name in header_values),
            None,
        )
        child = defaultdict(Counter)
        parent = defaultdict(Counter)
        purchased = defaultdict(Counter)
        transitions = defaultdict(Counter)
        all_orders = 0.0
        matched_orders = 0.0
        for values in sheet.iter_rows(min_row=header_row + 1, values_only=True):
            orders = number(values[mapping["订单"]])
            all_orders += orders
            key = (str(values[mapping["店铺名称"]] or "").strip(), str(values[mapping["投广告的ASIN"]] or "").strip())
            if key not in products:
                continue
            product = products[key]
            ad_parent = str(values[mapping["广告父ASIN"]] or "").strip()
            bought_asin = str(values[mapping["成交的ASIN"]] or "").strip()
            bought_parent = str(values[mapping["成交父ASIN"]] or "").strip()
            units = number(values[mapping["销量"]])
            sales = number(values[sales_index]) if sales_index is not None else 0.0
            if product["asin"] == bought_asin:
                continue
            classification = "same_parent" if ad_parent and bought_parent and ad_parent == bought_parent else "cross_parent"
            matched_orders += orders
            child[key][classification] += orders
            child[key]["orders"] += orders
            parent_key = (product["shop"], product["parent_asin"])
            parent[parent_key][classification] += orders
            parent[parent_key]["orders"] += orders
            purchase_key = (bought_asin, bought_parent)
            purchased[purchase_key][classification] += orders
            purchased[purchase_key]["orders"] += orders
            purchased[purchase_key]["units"] += units
            purchased[purchase_key]["sales"] += sales
            transition_key = (
                product["shop"], product["parent_asin"], product["parent_name"], product["sku"], product["asin"],
                bought_parent, bought_asin, classification,
            )
            transitions[transition_key]["orders"] += orders
            transitions[transition_key]["units"] += units
            transitions[transition_key]["sales"] += sales
        return {
            "child": child,
            "parent": parent,
            "purchased": purchased,
            "transitions": transitions,
            "all_orders": all_orders,
            "matched_orders": matched_orders,
        }
    raise ValueError("Other ASIN 工作簿缺少所需字段")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--products", required=True, type=Path)
    parser.add_argument("--metrics", required=True, type=Path)
    parser.add_argument("--other-asin", type=Path)
    parser.add_argument("--month", required=True, help="YYYY-MM")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    products = load_products(args.products)
    metrics = load_metrics(args.metrics)
    product_map = {(row["shop"], row["asin"]): row for row in products}
    missing = sorted(set(product_map) - set(metrics))
    if missing:
        preview = ", ".join(f"{shop}/{asin}" for shop, asin in missing[:10])
        raise ValueError(f"有 {len(missing)} 个清单子体缺少月度指标: {preview}")

    other = load_other_asin(args.other_asin, product_map) if args.other_asin else None
    rows: list[dict[str, Any]] = []
    for product in products:
        key = (product["shop"], product["asin"])
        metric = metrics[key]
        classified = other["child"][key]["orders"] if other else 0.0
        same = other["child"][key]["same_parent"] if other else 0.0
        cross = other["child"][key]["cross_parent"] if other else 0.0
        sales_usd = metric["sales_usd"]
        rows.append(
            {
                **product,
                **metric,
                "cpc_usd": safe_div(metric["spend_usd"], metric["clicks"]),
                "ad_spend_ratio": safe_div(metric["spend_usd"], sales_usd) if sales_usd is not None else None,
                "direct_share": safe_div(metric["direct_orders"], metric["orders"]),
                "indirect_share": safe_div(metric["indirect_orders"], metric["orders"]),
                "same_parent_indirect": same if other else None,
                "cross_parent_indirect": cross if other else None,
                "indirect_gap": metric["indirect_orders"] - classified if other else None,
                "other_coverage": safe_div(classified, metric["indirect_orders"]) if other else None,
                "same_share_classified": safe_div(same, classified) if other else None,
                "same_share_all_indirect": safe_div(same, metric["indirect_orders"]) if other else None,
            }
        )

    parent_groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        parent_groups[(row["shop"], row["parent_asin"])].append(row)
    parent_rows: list[dict[str, Any]] = []
    for (shop, parent_asin), children in parent_groups.items():
        parent_names = sorted({row["parent_name"] for row in children if row["parent_name"]})
        parent_name = " / ".join(parent_names)
        totals = {key: sum(number(row.get(key)) for row in children) for key in (
            "orders", "direct_orders", "indirect_orders", "spend_usd", "clicks", "ad_sales_usd",
            "direct_sales_usd", "indirect_sales_usd", "ad_units", "direct_units", "indirect_units",
        )}
        sales_values = [row["sales_usd"] for row in children if row["sales_usd"] is not None]
        sales_usd = sum(sales_values) if len(sales_values) == len(children) else None
        if other:
            stats = other["parent"][(shop, parent_asin)]
            classified, same, cross = stats["orders"], stats["same_parent"], stats["cross_parent"]
        else:
            classified = same = cross = None
        parent_rows.append(
            {
                "shop": shop, "parent_asin": parent_asin, "parent_name": parent_name, "child_count": len(children),
                **totals, "sales_usd": sales_usd,
                "cpc_usd": safe_div(totals["spend_usd"], totals["clicks"]),
                "ad_spend_ratio": safe_div(totals["spend_usd"], sales_usd) if sales_usd is not None else None,
                "direct_share": safe_div(totals["direct_orders"], totals["orders"]),
                "indirect_share": safe_div(totals["indirect_orders"], totals["orders"]),
                "same_parent_indirect": same,
                "cross_parent_indirect": cross,
                "indirect_gap": totals["indirect_orders"] - classified if other else None,
                "other_coverage": safe_div(classified, totals["indirect_orders"]) if other else None,
                "same_share_classified": safe_div(same, classified) if other else None,
                "same_share_all_indirect": safe_div(same, totals["indirect_orders"]) if other else None,
            }
        )
    parent_rows.sort(key=lambda row: row["spend_usd"], reverse=True)
    rows.sort(key=lambda row: row["spend_usd"], reverse=True)

    workbook = Workbook()
    workbook.remove(workbook.active)
    navy, blue, pale, white = "17365D", "2F75B5", "D9EAF7", "FFFFFF"
    thin = Side(style="thin", color="D9E1F2")

    def table(sheet, headers, data, widths=None):
        sheet.append(headers)
        for item in data:
            sheet.append([item.get(header) for header in headers])
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        sheet.sheet_view.showGridLines = False
        for cell in sheet[1]:
            cell.fill = PatternFill("solid", fgColor=navy)
            cell.font = Font(color=white, bold=True)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for row_cells in sheet.iter_rows():
            for cell in row_cells:
                cell.border = Border(bottom=thin)
                cell.alignment = Alignment(vertical="center")
        if widths:
            for column, width in widths.items():
                sheet.column_dimensions[column].width = width

    summary = workbook.create_sheet("月度汇总")
    summary.merge_cells("A1:H1")
    summary["A1"] = f"领星月度广告订单结构｜{args.month}"
    summary["A1"].fill = PatternFill("solid", fgColor=navy)
    summary["A1"].font = Font(color=white, bold=True, size=16)
    summary["A1"].alignment = Alignment(horizontal="center")
    total = {key: sum(number(row.get(key)) for row in rows) for key in (
        "orders", "direct_orders", "indirect_orders", "spend_usd", "clicks", "same_parent_indirect", "cross_parent_indirect", "indirect_gap",
    )}
    total_sales_values = [row["sales_usd"] for row in rows if row["sales_usd"] is not None]
    total_sales = sum(total_sales_values) if len(total_sales_values) == len(rows) else None
    classified = total["same_parent_indirect"] + total["cross_parent_indirect"] if other else None
    items = [
        ("清单子体", len(rows), "0"), ("父体数量", len(parent_rows), "0"),
        ("广告费(USD)", total["spend_usd"], "$#,##0.00"), ("CPC(USD)", safe_div(total["spend_usd"], total["clicks"]), "$0.00"),
        ("总销售额(USD)", total_sales, "$#,##0.00"), ("广告费比", safe_div(total["spend_usd"], total_sales) if total_sales is not None else None, "0.00%"),
        ("广告订单", total["orders"], "0"), ("直接订单", total["direct_orders"], "0"),
        ("间接订单", total["indirect_orders"], "0"), ("直接订单占比", safe_div(total["direct_orders"], total["orders"]), "0.00%"),
        ("间接订单占比", safe_div(total["indirect_orders"], total["orders"]), "0.00%"),
        ("已分类间接订单", classified, "0"), ("同父体间接订单", total["same_parent_indirect"] if other else None, "0"),
        ("跨父体间接订单", total["cross_parent_indirect"] if other else None, "0"),
        ("间接订单净差额", total["indirect_gap"] if other else None, "0"),
        ("已购商品覆盖率", safe_div(classified, total["indirect_orders"]) if other else None, "0.00%"),
        ("同父体占已分类间接单", safe_div(total["same_parent_indirect"], classified) if other else None, "0.00%"),
        ("同父体占全部间接单", safe_div(total["same_parent_indirect"], total["indirect_orders"]) if other else None, "0.00%"),
    ]
    for index, (label, value, fmt) in enumerate(items):
        row_number = 3 + (index // 4) * 2
        column = 1 + (index % 4) * 2
        label_cell, value_cell = summary.cell(row_number, column, label), summary.cell(row_number, column + 1, value)
        label_cell.fill = PatternFill("solid", fgColor=pale)
        label_cell.font = Font(bold=True)
        value_cell.font = Font(bold=True, color=blue)
        value_cell.number_format = fmt
        for cell in (label_cell, value_cell):
            cell.border = Border(left=thin, right=thin, top=thin, bottom=thin)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    summary.sheet_view.showGridLines = False
    for column in "ABCDEFGH":
        summary.column_dimensions[column].width = 21 if column in "ACEG" else 16

    parent_headers = [
        "店铺", "父ASIN", "父体品名", "清单子体数", "总销售额(USD)", "广告费(USD)", "广告费比", "点击量", "CPC(USD)",
        "广告订单", "直接订单", "间接订单", "直接订单占比", "间接订单占比", "同父体间接订单", "跨父体间接订单",
        "间接订单差额", "已购商品覆盖率", "同父体占已分类间接单", "同父体占全部间接单",
    ]
    parent_keys = [
        "shop", "parent_asin", "parent_name", "child_count", "sales_usd", "spend_usd", "ad_spend_ratio", "clicks", "cpc_usd",
        "orders", "direct_orders", "indirect_orders", "direct_share", "indirect_share", "same_parent_indirect", "cross_parent_indirect",
        "indirect_gap", "other_coverage", "same_share_classified", "same_share_all_indirect",
    ]
    parent_data = [dict(zip(parent_headers, (row[key] for key in parent_keys))) for row in parent_rows]
    table(workbook.create_sheet("父体分析"), parent_headers, parent_data)

    child_headers = [
        "店铺", "SKU", "子ASIN", "父ASIN", "父体品名", "总销售额(USD)", "广告费(USD)", "广告费比", "点击量", "CPC(USD)",
        "广告订单", "直接订单", "间接订单", "直接订单占比", "间接订单占比", "同父体间接订单", "跨父体间接订单",
        "间接订单差额", "已购商品覆盖率", "同父体占已分类间接单", "同父体占全部间接单",
    ]
    child_keys = [
        "shop", "sku", "asin", "parent_asin", "parent_name", "sales_usd", "spend_usd", "ad_spend_ratio", "clicks", "cpc_usd",
        "orders", "direct_orders", "indirect_orders", "direct_share", "indirect_share", "same_parent_indirect", "cross_parent_indirect",
        "indirect_gap", "other_coverage", "same_share_classified", "same_share_all_indirect",
    ]
    child_data = [dict(zip(child_headers, (row[key] for key in child_keys))) for row in rows]
    table(workbook.create_sheet("子体分析"), child_headers, child_data)

    ranking = workbook.create_sheet("间接成交商品排行")
    ranking_headers = ["排名", "成交ASIN", "成交父ASIN", "是否清单内", "清单SKU", "父体品名", "间接订单", "同父体间接订单", "跨父体间接订单", "间接销量", "间接销售额(USD)"]
    ranking_data = []
    if other:
        target_by_asin = {row["asin"]: row for row in products}
        for rank, (key, stats) in enumerate(sorted(other["purchased"].items(), key=lambda item: item[1]["orders"], reverse=True), 1):
            bought_asin, bought_parent = key
            target = target_by_asin.get(bought_asin)
            ranking_data.append({
                "排名": rank, "成交ASIN": bought_asin, "成交父ASIN": bought_parent, "是否清单内": "是" if target else "否",
                "清单SKU": target["sku"] if target else "", "父体品名": target["parent_name"] if target else "", "间接订单": stats["orders"],
                "同父体间接订单": stats["same_parent"], "跨父体间接订单": stats["cross_parent"], "间接销量": stats["units"], "间接销售额(USD)": stats["sales"],
            })
    table(ranking, ranking_headers, ranking_data)

    detail = workbook.create_sheet("广告商品到成交商品明细")
    detail_headers = ["店铺", "广告父ASIN", "广告父体品名", "广告SKU", "广告ASIN", "成交父ASIN", "成交ASIN", "间接类型", "间接订单", "间接销量", "间接销售额(USD)"]
    detail_data = []
    if other:
        for key, stats in sorted(other["transitions"].items(), key=lambda item: item[1]["orders"], reverse=True):
            shop, parent_asin, parent_name, sku, asin, bought_parent, bought_asin, classification = key
            detail_data.append(dict(zip(detail_headers, (
                shop, parent_asin, parent_name, sku, asin, bought_parent, bought_asin,
                "同父体间接" if classification == "same_parent" else "跨父体间接", stats["orders"], stats["units"], stats["sales"],
            ))))
    table(detail, detail_headers, detail_data)

    notes = workbook.create_sheet("口径说明")
    note_data = [
        {"项目": "月份", "说明": args.month},
        {"项目": "产品范围", "说明": f"仅统计清单内 {len(rows)} 个子ASIN、{len(parent_rows)} 个父体。"},
        {"项目": "广告订单", "说明": "广告订单 = 直接订单 + 间接订单。"},
        {"项目": "直接订单", "说明": "购买的是广告推广商品。"},
        {"项目": "间接订单", "说明": "购买的是其他商品。"},
        {"项目": "费用币种", "说明": "广告费和 CPC 直接使用领星广告商品报告 USD，不做汇率估算。"},
        {"项目": "广告费比", "说明": "广告费 ÷ 同月总销售额；无可靠 USD 总销售额时留空。"},
        {"项目": "同父体间接", "说明": "广告商品与成交商品 ASIN 不同，且广告父ASIN = 成交父ASIN。"},
        {"项目": "间接订单差额", "说明": "广告商品报告间接订单 - Other ASIN 匹配订单；允许为负，不逐行强制归零。"},
        {"项目": "标题", "说明": "不输出 Listing 标题。"},
    ]
    if not other:
        note_data.append({"项目": "Other ASIN", "说明": "本次未提供，未计算同父体/跨父体间接订单。"})
    table(notes, ["项目", "说明"], note_data)
    notes.column_dimensions["A"].width = 24
    notes.column_dimensions["B"].width = 105
    for cell in notes["B"][1:]:
        cell.alignment = Alignment(wrap_text=True, vertical="center")

    for sheet in workbook.worksheets:
        headers = [cell.value for cell in sheet[1]] if sheet.max_row else []
        for column_index, header in enumerate(headers, 1):
            column = openpyxl.utils.get_column_letter(column_index)
            if header and ("(USD)" in str(header) or header == "广告费(USD)" or header == "CPC(USD)"):
                for cell in sheet[column][1:]:
                    cell.number_format = "$#,##0.00" if header != "CPC(USD)" else "$0.00"
            if header and ("占比" in str(header) or "覆盖率" in str(header) or header == "广告费比"):
                for cell in sheet[column][1:]:
                    cell.number_format = "0.00%"

    args.output.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(args.output)
    print(json.dumps({
        "output": str(args.output), "month": args.month, "children": len(rows), "parents": len(parent_rows),
        "ad_orders": total["orders"], "direct_orders": total["direct_orders"], "indirect_orders": total["indirect_orders"],
        "spend_usd": total["spend_usd"], "cpc_usd": safe_div(total["spend_usd"], total["clicks"]),
        "same_parent": total["same_parent_indirect"] if other else None,
        "cross_parent": total["cross_parent_indirect"] if other else None,
        "coverage": safe_div(classified, total["indirect_orders"]) if other else None,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
