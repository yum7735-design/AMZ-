#!/usr/bin/env python3
"""Validate the main identities and aggregation invariants of a generated report."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import openpyxl


def number(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def rows_as_dict(sheet):
    iterator = sheet.iter_rows(values_only=True)
    headers = next(iterator)
    return [dict(zip(headers, values)) for values in iterator]


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: validate_report.py <report.xlsx>")
    path = Path(sys.argv[1])
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    required = {"月度汇总", "父体分析", "子体分析", "间接成交商品排行", "广告商品到成交商品明细", "口径说明"}
    missing_sheets = sorted(required - set(workbook.sheetnames))
    child_rows = rows_as_dict(workbook["子体分析"])
    parent_rows = rows_as_dict(workbook["父体分析"])
    identity_errors = [
        row for row in child_rows
        if abs(number(row["广告订单"]) - number(row["直接订单"]) - number(row["间接订单"])) > 1e-6
    ]
    child_totals = {
        key: sum(number(row.get(key)) for row in child_rows)
        for key in ("广告订单", "直接订单", "间接订单", "广告费(USD)", "点击量", "同父体间接订单", "跨父体间接订单", "间接订单差额")
    }
    parent_totals = {
        key: sum(number(row.get(key)) for row in parent_rows)
        for key in child_totals
    }
    aggregation_errors = {
        key: [child_totals[key], parent_totals[key]]
        for key in child_totals
        if abs(child_totals[key] - parent_totals[key]) > 1e-6
    }
    result = {
        "path": str(path),
        "missing_sheets": missing_sheets,
        "child_rows": len(child_rows),
        "parent_rows": len(parent_rows),
        "order_identity_errors": len(identity_errors),
        "aggregation_errors": aggregation_errors,
        "totals": child_totals,
        "valid": not missing_sheets and not identity_errors and not aggregation_errors,
    }
    print(json.dumps(result, ensure_ascii=False))
    if not result["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
