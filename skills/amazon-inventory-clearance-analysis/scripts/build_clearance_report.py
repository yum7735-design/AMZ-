#!/usr/bin/env python3
"""Build a four-sheet Amazon inventory clearance decision workbook from normalized JSON."""

import argparse
import json
import math
import os
from collections import Counter, defaultdict
from datetime import date

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


DARK = "1F4E78"
RED = "F4CCCC"
ORANGE = "FCE5CD"
YELLOW = "FFF2CC"
GREEN = "D9EAD3"
BLUE = "D9EAF7"
THIN = Side(style="thin", color="D9E1F2")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def number(value, default=0.0):
    try:
        if value in (None, ""):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def boolean(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "是", "卖完不卖", "停售"}


def inclusive_days(start, end):
    return (date.fromisoformat(end) - date.fromisoformat(start)).days + 1


def total_or_unit(record, base, qty):
    total_key = f"{base}_total"
    unit_key = f"{base}_unit"
    if record.get(total_key) not in (None, ""):
        return number(record.get(total_key))
    return number(record.get(unit_key)) * qty


def unit_or_total(record, base, qty):
    unit_key = f"{base}_unit"
    total_key = f"{base}_total"
    if record.get(unit_key) not in (None, ""):
        return number(record.get(unit_key))
    return number(record.get(total_key)) / qty if qty else 0.0


def money_rate_label(rate):
    return f"{rate * 100:g}%"


def normalize(payload):
    config = payload.get("config") or {}
    required_dates = ["start_date", "check_date", "end_date"]
    missing_dates = [key for key in required_dates if not config.get(key)]
    if missing_dates:
        raise ValueError(f"config缺少日期字段: {', '.join(missing_dates)}")

    full_days = inclusive_days(config["start_date"], config["end_date"])
    stage_days = inclusive_days(config["start_date"], config["check_date"])
    if full_days <= 0 or stage_days <= 0 or stage_days > full_days:
        raise ValueError("促销日期顺序无效，应满足 start_date <= check_date <= end_date")

    recovery_rates = [number(x) for x in config.get("bulk_recovery_rates", [0.05, 0.10])]
    discounts = [number(x) for x in config.get("promo_discounts", [0.40, 0.50])]
    primary_recovery = number(config.get("primary_bulk_recovery_rate"), recovery_rates[0])
    primary_discount = number(config.get("primary_promo_discount"), discounts[0])
    if primary_recovery not in recovery_rates:
        recovery_rates.insert(0, primary_recovery)
    if primary_discount not in discounts:
        discounts.insert(0, primary_discount)

    cfg = {
        **config,
        "full_days": full_days,
        "stage_days": stage_days,
        "recovery_rates": recovery_rates,
        "discounts": discounts,
        "primary_recovery": primary_recovery,
        "primary_discount": primary_discount,
        "average_inventory_factor": number(config.get("average_inventory_factor"), 0.5),
        "commission_rate_default": number(config.get("commission_rate_default"), 0.15),
        "ad_daily_budget_by_product_line": config.get("ad_daily_budget_by_product_line") or {},
        "currency": config.get("currency") or "USD",
    }

    records = []
    seen = set()
    for raw in payload.get("records") or []:
        sku = str(raw.get("sku") or "").strip()
        if not sku:
            continue
        key = (sku, str(raw.get("store") or ""))
        if key in seen:
            raise ValueError(f"存在重复SKU/店铺记录: {key}")
        seen.add(key)

        fba = max(number(raw.get("fba_available")), 0.0)
        long_inventory = min(max(number(raw.get("long_term_inventory")), 0.0), fba)
        sell_out_stop = boolean(raw.get("sell_out_stop"))
        long_months = number(raw.get("long_term_sellable_months"))
        priority = str(raw.get("priority") or "").upper().strip()
        if priority not in {"P0", "P1", "P2"}:
            if sell_out_stop and long_months > 2:
                priority = "P0"
            elif sell_out_stop:
                priority = "P1"
            elif long_months > 2:
                priority = "P2"
            else:
                continue

        default_qty = fba if priority in {"P0", "P1"} else long_inventory
        qty = number(raw.get("suggested_qty"), default_qty)
        qty = min(max(qty, 0.0), fba)
        if qty <= 0:
            continue

        missing_costs = []
        for base in ("product_cost", "first_mile", "fba_fee"):
            if raw.get(f"{base}_unit") in (None, "") and raw.get(f"{base}_total") in (None, ""):
                missing_costs.append(f"{base}_unit或{base}_total")
        for field in (
            "price", "liquidation_processing_fee_unit", "disposal_fee_unit",
            "monthly_storage_fee_unit", "current_7d_sales",
        ):
            if raw.get(field) in (None, ""):
                missing_costs.append(field)
        if long_inventory > 0 and raw.get("long_term_storage_fee_unit") in (None, ""):
            missing_costs.append("long_term_storage_fee_unit")
        if missing_costs:
            raise ValueError(f"SKU {sku} 缺少关键测算字段: {', '.join(missing_costs)}")

        rec = dict(raw)
        rec.update({
            "priority": priority,
            "sku": sku,
            "fba_available": fba,
            "long_term_inventory": long_inventory,
            "suggested_qty": qty,
            "product_line": str(raw.get("product_line") or "未分类产品线"),
            "parent_asin": str(raw.get("parent_asin") or "未匹配父ASIN"),
            "parent_name": str(raw.get("parent_name") or raw.get("name") or ""),
            "commission_rate": number(raw.get("commission_rate"), cfg["commission_rate_default"]),
        })
        records.append(rec)

    if not records:
        raise ValueError("没有符合P0/P1/P2口径且建议处理数量大于0的SKU")
    return cfg, records


def calculate(cfg, records):
    line_qty = defaultdict(float)
    for rec in records:
        line_qty[rec["product_line"]] += rec["suggested_qty"]

    for rec in records:
        qty = rec["suggested_qty"]
        long_qty = min(rec["long_term_inventory"], qty)
        price = number(rec.get("price"))
        commission_rate = rec["commission_rate"]
        current_7d = max(number(rec.get("current_7d_sales")), 0.0)

        product_unit = unit_or_total(rec, "product_cost", qty)
        first_unit = unit_or_total(rec, "first_mile", qty)
        fba_unit = unit_or_total(rec, "fba_fee", qty)
        liquidation_unit = number(rec.get("liquidation_processing_fee_unit"))
        disposal_unit = number(rec.get("disposal_fee_unit"))
        monthly_storage_unit = number(rec.get("monthly_storage_fee_unit"))
        long_storage_unit = number(rec.get("long_term_storage_fee_unit"))

        product_total = total_or_unit(rec, "product_cost", qty)
        first_total = total_or_unit(rec, "first_mile", qty)
        fba_total = total_or_unit(rec, "fba_fee", qty)
        liquidation_total = liquidation_unit * qty
        disposal_total = disposal_unit * qty

        rec.update({
            "product_cost_unit": product_unit,
            "first_mile_unit": first_unit,
            "fba_fee_unit": fba_unit,
            "product_cost_total": product_total,
            "first_mile_total": first_total,
            "fba_fee_total": fba_total,
            "liquidation_processing_fee_total": liquidation_total,
            "disposal_fee_total": disposal_total,
            "required_daily_sales": qty / cfg["full_days"],
            "required_7d_sales": qty / cfg["full_days"] * 7,
        })
        rec["required_sales_multiple"] = rec["required_7d_sales"] / current_7d if current_7d else None
        rec["pace_judgement"] = (
            "当前销量可清完" if current_7d >= rec["required_7d_sales"]
            else (f"需提升至当前{rec['required_sales_multiple']:.1f}倍" if current_7d else "当前无销量，需促销验证")
        )

        line = rec["product_line"]
        daily_budget = number(cfg["ad_daily_budget_by_product_line"].get(line))
        share = qty / line_qty[line] if line_qty[line] else 0.0
        full_ad = daily_budget * cfg["full_days"] * share
        stage_ad = daily_budget * cfg["stage_days"] * share
        rec["full_ad_fee"] = full_ad
        rec["stage_ad_fee"] = stage_ad

        rec["full_monthly_storage"] = (
            monthly_storage_unit * qty * cfg["average_inventory_factor"] * cfg["full_days"] / 30
        )
        rec["full_long_storage"] = (
            long_storage_unit * long_qty * cfg["average_inventory_factor"] * cfg["full_days"] / 30
        )

        for recovery in cfg["recovery_rates"]:
            label = money_rate_label(recovery)
            gross = price * qty * recovery
            liquidation_commission = gross * commission_rate
            net_recovery = gross - liquidation_commission - liquidation_total
            result = gross - product_total - first_total - liquidation_commission - liquidation_total
            rec[f"bulk_{label}_gross"] = gross
            rec[f"bulk_{label}_commission"] = liquidation_commission
            rec[f"bulk_{label}_net_recovery"] = net_recovery
            rec[f"bulk_{label}_result"] = result

        rec["disposal_result"] = -(product_total + first_total + disposal_total)

        checkpoint_target = math.ceil(qty * cfg["stage_days"] / cfg["full_days"])
        forecast_stage_sold = min(qty, math.floor(current_7d / 7 * cfg["stage_days"]))
        on_track = forecast_stage_sold + 1e-9 >= checkpoint_target
        remaining = 0.0 if on_track else max(qty - forecast_stage_sold, 0.0)
        rec.update({
            "checkpoint_target": checkpoint_target,
            "forecast_stage_sold": forecast_stage_sold,
            "check_result": "达标：继续促销至截止日" if on_track else "未达标：检查日次日提交批量清货",
            "fallback_qty": remaining,
        })

        for discount in cfg["discounts"]:
            dlabel = money_rate_label(discount)
            promo_price = price * (1 - discount)
            full_revenue = promo_price * qty
            full_commission = full_revenue * commission_rate
            full_cost = (
                product_total + first_total + fba_total + full_commission + full_ad
                + rec["full_monthly_storage"] + rec["full_long_storage"]
            )
            full_result = full_revenue - full_cost
            rec[f"promo_{dlabel}_price"] = promo_price
            rec[f"promo_{dlabel}_revenue"] = full_revenue
            rec[f"promo_{dlabel}_full_result"] = full_result

            if on_track:
                promo_sold = qty
                stage_result = full_result
                stage_monthly_storage = rec["full_monthly_storage"]
                stage_long_storage = rec["full_long_storage"]
                used_ad = full_ad
            else:
                promo_sold = forecast_stage_sold
                stage_revenue = promo_price * promo_sold
                stage_commission = stage_revenue * commission_rate
                avg_inventory = (qty + remaining) / 2
                stage_monthly_storage = monthly_storage_unit * avg_inventory * cfg["stage_days"] / 30
                long_sold = min(long_qty, promo_sold)
                long_remaining = max(long_qty - long_sold, 0.0)
                avg_long = (long_qty + long_remaining) / 2
                stage_long_storage = long_storage_unit * avg_long * cfg["stage_days"] / 30
                used_ad = stage_ad
                stage_cost = (
                    product_unit * promo_sold + first_unit * promo_sold + fba_unit * promo_sold
                    + stage_commission + stage_monthly_storage + stage_long_storage + used_ad
                )
                stage_result = stage_revenue - stage_cost

            rec[f"hybrid_{dlabel}_promo_sold"] = promo_sold
            rec[f"hybrid_{dlabel}_stage_ad"] = used_ad
            rec[f"hybrid_{dlabel}_stage_monthly_storage"] = stage_monthly_storage
            rec[f"hybrid_{dlabel}_stage_long_storage"] = stage_long_storage
            rec[f"hybrid_{dlabel}_stage_result"] = stage_result

            for recovery in cfg["recovery_rates"]:
                rlabel = money_rate_label(recovery)
                remaining_gross = price * remaining * recovery
                remaining_result = (
                    remaining_gross - product_unit * remaining - first_unit * remaining
                    - remaining_gross * commission_rate - liquidation_unit * remaining
                )
                rec[f"hybrid_{dlabel}_{rlabel}_bulk_result"] = remaining_result
                rec[f"hybrid_{dlabel}_{rlabel}_total_result"] = stage_result + remaining_result

        primary_r = money_rate_label(cfg["primary_recovery"])
        primary_d = money_rate_label(cfg["primary_discount"])
        immediate = rec[f"bulk_{primary_r}_result"]
        hybrid = rec[f"hybrid_{primary_d}_{primary_r}_total_result"]
        rec["primary_improvement"] = hybrid - immediate
        rec["recommendation"] = (
            f"{primary_d}促销+检查日止损" if hybrid > immediate else f"立即批量清货{primary_r}"
        )

    records.sort(key=lambda x: (x["priority"], x["check_result"], x["sku"]))
    return records


def style_range(ws):
    for row in ws.iter_rows():
        for cell in row:
            cell.border = BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=True)
    for c in range(1, ws.max_column + 1):
        max_len = max(len(str(ws.cell(r, c).value or "")) for r in range(1, ws.max_row + 1))
        ws.column_dimensions[get_column_letter(c)].width = min(max(max_len + 2, 10), 36)


def write_workbook(cfg, records, sources, output):
    wb = openpyxl.Workbook()
    report = wb.active
    report.title = "汇报统计"
    parent_ws = wb.create_sheet("产品线父ASIN汇总")
    detail = wb.create_sheet("SKU清理明细")
    rules = wb.create_sheet("计算口径")

    primary_r = money_rate_label(cfg["primary_recovery"])
    primary_d = money_rate_label(cfg["primary_discount"])

    def sum_field(field, rows=records):
        return sum(number(x.get(field)) for x in rows)

    total_bulk = sum_field(f"bulk_{primary_r}_result")
    total_disposal = sum_field("disposal_result")
    total_full_promo = sum_field(f"promo_{primary_d}_full_result")
    total_hybrid = sum_field(f"hybrid_{primary_d}_{primary_r}_total_result")

    report["A1"] = "库存清理方案汇报统计"
    report["A1"].font = Font(size=18, bold=True, color="FFFFFF")
    report["A1"].fill = PatternFill("solid", fgColor=DARK)
    report.merge_cells("A1:H1")
    report["A2"] = "汇报结论"
    report["B2"] = (
        f"主方案：{primary_d}促销，{cfg['check_date']}检查进度；未达标库存次日按"
        f"{primary_r}回收率批量清货。"
    )
    report.merge_cells("B2:H2")

    report["A4"] = "一、库存范围与数量口径"
    report.merge_cells("A4:H4")
    scope_headers = ["分类", "SKU数", "FBA可售库存", "长期库存", "建议处理数量", "处理口径"]
    for c, h in enumerate(scope_headers, 1):
        report.cell(5, c, h)
    priority_info = [
        ("P0", "卖完不卖且长期>2月", "处理全部FBA可售库存"),
        ("P1", "仅卖完不卖", "处理全部FBA可售库存"),
        ("P2", "仅长期>2月", "只处理长期库存"),
    ]
    for r, (priority, name, basis) in enumerate(priority_info, 6):
        rows = [x for x in records if x["priority"] == priority]
        values = [name, len(rows), sum_field("fba_available", rows), sum_field("long_term_inventory", rows), sum_field("suggested_qty", rows), basis]
        for c, value in enumerate(values, 1):
            report.cell(r, c, value)
    totals = ["合计", len(records), sum_field("fba_available"), sum_field("long_term_inventory"), sum_field("suggested_qty"), "—"]
    for c, value in enumerate(totals, 1):
        report.cell(9, c, value)

    report["A11"] = f"二、方案损益对比（{cfg['currency']}，负数表示损失）"
    report.merge_cells("A11:H11")
    decision_headers = ["方案", "预计净损益", f"相对立即批量清货{primary_r}改善", "预计批量清货数量", "定位"]
    for c, h in enumerate(decision_headers, 1):
        report.cell(12, c, h)
    decision_rows = [
        ["弃置", total_disposal, total_disposal - total_bulk, 0, "通常为损失上限"],
        [f"立即批量清货{primary_r}", total_bulk, 0, sum_field("suggested_qty"), "主基准"],
        [f"{primary_d}促销全部按期清完", total_full_promo, total_full_promo - total_bulk, 0, "上行情景，依赖销量达成"],
        [f"{primary_d}促销+检查日止损+批量清货{primary_r}", total_hybrid, total_hybrid - total_bulk, sum_field("fallback_qty"), "推荐执行预案"],
    ]
    extra_rates = [x for x in cfg["recovery_rates"] if x != cfg["primary_recovery"]]
    for rate in extra_rates:
        label = money_rate_label(rate)
        result = sum_field(f"bulk_{label}_result")
        decision_rows.insert(2, [f"立即批量清货{label}", result, result - total_bulk, sum_field("suggested_qty"), "敏感性参考"])
    for r, values in enumerate(decision_rows, 13):
        for c, value in enumerate(values, 1):
            report.cell(r, c, value)
        if values[4] == "推荐执行预案":
            for cell in report[r]:
                cell.fill = PatternFill("solid", fgColor=GREEN)

    timeline_start = 14 + len(decision_rows)
    report.cell(timeline_start, 1, "三、执行时间线与检查指标")
    report.merge_cells(start_row=timeline_start, start_column=1, end_row=timeline_start, end_column=8)
    for c, h in enumerate(["时间", "动作", "检查指标", "预计结果"], 1):
        report.cell(timeline_start + 1, c, h)
    timeline = [
        [cfg["start_date"], f"启动{primary_d}促销", "按产品线广告预算执行", f"目标处理{sum_field('suggested_qty'):,.0f}件"],
        [cfg["check_date"], "中期检查", f"SKU累计清理量达到{cfg['stage_days']/cfg['full_days']:.1%}", f"预测{sum(1 for x in records if x['check_result'].startswith('达标'))}个SKU达标"],
        ["检查日次日", "止损处理", "未达标SKU停止继续等待", f"预计{sum_field('fallback_qty'):,.0f}件转批量清货"],
        [cfg["end_date"], "完成收尾", "达标SKU继续促销清完", "关闭本轮清理"],
    ]
    for r, values in enumerate(timeline, timeline_start + 2):
        for c, value in enumerate(values, 1):
            report.cell(r, c, value)

    line_start = timeline_start + 7
    report.cell(line_start, 1, f"四、产品线统计（{primary_d}促销+批量清货{primary_r}止损）")
    report.merge_cells(start_row=line_start, start_column=1, end_row=line_start, end_column=8)
    line_headers = ["产品线", "SKU数", "建议处理数量", "预案促销售出", "预计批量清货", "推荐预案净损益", "相对立即批量清货改善"]
    for c, h in enumerate(line_headers, 1):
        report.cell(line_start + 1, c, h)
    line_groups = defaultdict(list)
    for rec in records:
        line_groups[rec["product_line"]].append(rec)
    for r, (line, rows) in enumerate(sorted(line_groups.items()), line_start + 2):
        hybrid = sum_field(f"hybrid_{primary_d}_{primary_r}_total_result", rows)
        bulk = sum_field(f"bulk_{primary_r}_result", rows)
        values = [line, len(rows), sum_field("suggested_qty", rows), sum_field(f"hybrid_{primary_d}_promo_sold", rows), sum_field("fallback_qty", rows), hybrid, hybrid - bulk]
        for c, value in enumerate(values, 1):
            report.cell(r, c, value)

    parent_ws["A1"] = f"产品线 × 父ASIN库存清理汇总（{cfg['currency']}，负数表示损失）"
    parent_ws["A1"].font = Font(size=16, bold=True, color="FFFFFF")
    parent_ws["A1"].fill = PatternFill("solid", fgColor=DARK)
    parent_headers = [
        "产品线", "父ASIN", "父ASIN品名", "SKU数", "P0 SKU数", "P1 SKU数", "P2 SKU数",
        "FBA可售库存", "长期库存", "建议处理数量", "预计检查日前促销售出量", "预计转批量清货量",
        f"立即批量清货{primary_r}净损益", f"{primary_d}促销+止损净损益", "相对立即批量清货改善",
        f"{primary_d}全部促销净损益", "汇总建议",
    ]
    parent_ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(parent_headers))
    parent_ws["A2"] = "父体层级用于汇报归类，实际执行仍按SKU检查进度和处理库存。"
    parent_ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(parent_headers))
    for c, h in enumerate(parent_headers, 1):
        parent_ws.cell(4, c, h)
    parent_groups = defaultdict(list)
    for rec in records:
        parent_groups[(rec["product_line"], rec["parent_asin"], rec["parent_name"])].append(rec)
    for r, (key, rows) in enumerate(sorted(parent_groups.items()), 5):
        line, parent_asin, parent_name = key
        bulk = sum_field(f"bulk_{primary_r}_result", rows)
        hybrid = sum_field(f"hybrid_{primary_d}_{primary_r}_total_result", rows)
        values = [
            line, parent_asin, parent_name, len(rows),
            sum(1 for x in rows if x["priority"] == "P0"), sum(1 for x in rows if x["priority"] == "P1"), sum(1 for x in rows if x["priority"] == "P2"),
            sum_field("fba_available", rows), sum_field("long_term_inventory", rows), sum_field("suggested_qty", rows),
            sum_field("forecast_stage_sold", rows), sum_field("fallback_qty", rows), bulk, hybrid, hybrid - bulk,
            sum_field(f"promo_{primary_d}_full_result", rows),
            f"{primary_d}促销+检查日止损" if hybrid > bulk else f"立即批量清货{primary_r}",
        ]
        for c, value in enumerate(values, 1):
            parent_ws.cell(r, c, value)
        parent_ws.cell(r, 17).fill = PatternFill("solid", fgColor=GREEN if hybrid > bulk else YELLOW)
    parent_total_row = 5 + len(parent_groups)
    total_values = [
        "合计", "—", f"共{len(parent_groups)}个产品线父ASIN组", len(records),
        sum(1 for x in records if x["priority"] == "P0"), sum(1 for x in records if x["priority"] == "P1"), sum(1 for x in records if x["priority"] == "P2"),
        sum_field("fba_available"), sum_field("long_term_inventory"), sum_field("suggested_qty"),
        sum_field("forecast_stage_sold"), sum_field("fallback_qty"), total_bulk, total_hybrid, total_hybrid - total_bulk,
        total_full_promo, "—",
    ]
    for c, value in enumerate(total_values, 1):
        parent_ws.cell(parent_total_row, c, value)
        parent_ws.cell(parent_total_row, c).font = Font(bold=True)
        parent_ws.cell(parent_total_row, c).fill = PatternFill("solid", fgColor=BLUE)

    detail_headers = [
        "优先级", "分类", "SKU", "品名", "ASIN", "产品线", "父ASIN", "父ASIN品名", "FBA可售库存", "长期库存", "建议处理数量",
        "售出率", "当前7日销量", "产品成本合计", "头程合计", "清货处理费/件", "清货处理费合计",
        f"{primary_r}毛回收金额", f"{primary_r}清货佣金", f"{primary_r}扣佣金及处理费后回收", f"立即批量清货{primary_r}净损益",
        "弃置费合计", "弃置净损益", "月仓储费/件", "长期仓储费/长期库存件", "预计完整周期月仓储费", "预计完整周期长期仓储费",
        "检查日达标累计清理量", "预计检查日清理量", "预计检查结果", "预计转批量清货数量",
        f"{primary_d}全部促销净损益", f"{primary_d}促销+止损净损益", "相对立即批量清货改善", "综合建议",
    ]
    detail["A1"] = f"SKU库存清理合并明细（{cfg['currency']}，负数表示损失）"
    detail["A1"].font = Font(size=16, bold=True, color="FFFFFF")
    detail["A1"].fill = PatternFill("solid", fgColor=DARK)
    detail.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(detail_headers))
    detail["A2"] = "售出率为普通数字，保留1位小数；主回收率及主促销折扣由计算口径确定。"
    detail.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(detail_headers))
    for c, h in enumerate(detail_headers, 1):
        detail.cell(4, c, h)
    for r, rec in enumerate(records, 5):
        values = [
            rec["priority"], rec.get("category"), rec["sku"], rec.get("name"), rec.get("asin"), rec["product_line"], rec["parent_asin"], rec["parent_name"],
            rec["fba_available"], rec["long_term_inventory"], rec["suggested_qty"], rec.get("sell_through"), number(rec.get("current_7d_sales")),
            rec["product_cost_total"], rec["first_mile_total"], number(rec.get("liquidation_processing_fee_unit")), rec["liquidation_processing_fee_total"],
            rec[f"bulk_{primary_r}_gross"], rec[f"bulk_{primary_r}_commission"], rec[f"bulk_{primary_r}_net_recovery"], rec[f"bulk_{primary_r}_result"],
            rec["disposal_fee_total"], rec["disposal_result"], number(rec.get("monthly_storage_fee_unit")), number(rec.get("long_term_storage_fee_unit")),
            rec["full_monthly_storage"], rec["full_long_storage"], rec["checkpoint_target"], rec["forecast_stage_sold"], rec["check_result"], rec["fallback_qty"],
            rec[f"promo_{primary_d}_full_result"], rec[f"hybrid_{primary_d}_{primary_r}_total_result"], rec["primary_improvement"], rec["recommendation"],
        ]
        for c, value in enumerate(values, 1):
            detail.cell(r, c, value)
        priority_fill = RED if rec["priority"] == "P0" else ORANGE if rec["priority"] == "P1" else YELLOW
        detail.cell(r, 1).fill = PatternFill("solid", fgColor=priority_fill)
        detail.cell(r, 2).fill = PatternFill("solid", fgColor=priority_fill)
        detail.cell(r, 30).fill = PatternFill("solid", fgColor=GREEN if rec["check_result"].startswith("达标") else RED)

    rules.append(["项目", "口径/来源"])
    rule_rows = [
        ["筛选范围", "P0=卖完不卖且长期>2月；P1=仅卖完不卖；P2=仅长期>2月。"],
        ["数量口径", "P0/P1处理全部FBA可售库存；P2只处理长期库存。"],
        ["促销周期", f"{cfg['start_date']}至{cfg['end_date']}，含首尾日共{cfg['full_days']}天。"],
        ["中期检查", f"{cfg['check_date']}检查；达标比例={cfg['stage_days']}/{cfg['full_days']}={cfg['stage_days']/cfg['full_days']:.1%}。"],
        ["批量清货回收率", f"{primary_r}为主口径；其他回收率仅作敏感性参考。"],
        ["促销折扣", f"{primary_d}为主预案；配置折扣为{', '.join(money_rate_label(x) for x in cfg['discounts'])}。"],
        ["仓储费", "完整周期使用平均库存系数；未达标预案使用期初与检查日剩余库存的平均值。"],
        ["广告费", "产品线每日总预算按SKU建议处理数量分摊。"],
        ["售出率", "普通数字，不按百分比格式展示，保留1位小数。"],
        ["数据来源", json.dumps(sources or {}, ensure_ascii=False)],
    ]
    for row in rule_rows:
        rules.append(row)

    for ws in [report, parent_ws, detail, rules]:
        style_range(ws)
    for ws, rows_to_header in [(report, [4, 11, timeline_start, line_start]), (parent_ws, []), (detail, []), (rules, [])]:
        for r in rows_to_header:
            for cell in ws[r]:
                cell.fill = PatternFill("solid", fgColor=DARK)
                cell.font = Font(bold=True, color="FFFFFF")
    for r in [5, 12, timeline_start + 1, line_start + 1]:
        for cell in report[r]:
            cell.fill = PatternFill("solid", fgColor=DARK)
            cell.font = Font(bold=True, color="FFFFFF")
    for cell in parent_ws[4]:
        cell.fill = PatternFill("solid", fgColor=DARK)
        cell.font = Font(bold=True, color="FFFFFF")
    for cell in detail[4]:
        cell.fill = PatternFill("solid", fgColor=DARK)
        cell.font = Font(bold=True, color="FFFFFF")
    for cell in rules[1]:
        cell.fill = PatternFill("solid", fgColor=DARK)
        cell.font = Font(bold=True, color="FFFFFF")

    for r in range(6, 10):
        for c in range(2, 6):
            report.cell(r, c).number_format = '#,##0'
    for r in range(13, 13 + len(decision_rows)):
        for c in (2, 3):
            report.cell(r, c).number_format = '$#,##0.00;[Red]-$#,##0.00'
        report.cell(r, 4).number_format = '#,##0'
    for r in range(line_start + 2, report.max_row + 1):
        for c in (2, 3, 4, 5):
            report.cell(r, c).number_format = '#,##0'
        for c in (6, 7):
            report.cell(r, c).number_format = '$#,##0.00;[Red]-$#,##0.00'

    for r in range(5, parent_ws.max_row + 1):
        for c in range(4, 13):
            parent_ws.cell(r, c).number_format = '#,##0'
        for c in range(13, 17):
            parent_ws.cell(r, c).number_format = '$#,##0.00;[Red]-$#,##0.00'

    currency_detail = set(range(14, 28)) | {32, 33, 34}
    integer_detail = {9, 10, 11, 28, 29, 31}
    for r in range(5, detail.max_row + 1):
        detail.cell(r, 12).number_format = '0.0'
        detail.cell(r, 13).number_format = '0.0'
        for c in currency_detail:
            detail.cell(r, c).number_format = '$#,##0.00;[Red]-$#,##0.00'
        for c in integer_detail:
            detail.cell(r, c).number_format = '#,##0'

    report.freeze_panes = "A5"
    parent_ws.freeze_panes = "A5"
    parent_ws.auto_filter.ref = f"A4:Q{parent_total_row - 1}"
    detail.freeze_panes = "I5"
    detail.auto_filter.ref = f"A4:{get_column_letter(detail.max_column)}{detail.max_row}"
    rules.freeze_panes = "A2"

    os.makedirs(os.path.dirname(os.path.abspath(output)), exist_ok=True)
    wb.save(output)

    # Cross-level validation.
    assert abs(sum_field("suggested_qty") - sum(number(parent_ws.cell(r, 10).value) for r in range(5, parent_total_row))) < 0.01
    assert abs(total_hybrid - sum(number(parent_ws.cell(r, 14).value) for r in range(5, parent_total_row))) < 0.01
    return {
        "sku_count": len(records),
        "parent_group_count": len(parent_groups),
        "suggested_qty": sum_field("suggested_qty"),
        "fallback_qty": sum_field("fallback_qty"),
        "bulk_result": total_bulk,
        "hybrid_result": total_hybrid,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-json", required=True, help="Normalized UTF-8 JSON input")
    parser.add_argument("--output", required=True, help="Output .xlsx path")
    args = parser.parse_args()
    with open(args.input_json, "r", encoding="utf-8-sig") as handle:
        payload = json.load(handle)
    cfg, records = normalize(payload)
    calculated = calculate(cfg, records)
    result = write_workbook(cfg, calculated, payload.get("sources"), args.output)
    print(json.dumps({"output": os.path.abspath(args.output), **result}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
