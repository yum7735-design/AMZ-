import argparse
import json
import os
import sqlite3
from collections import OrderedDict

from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo


HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(color="FFFFFF", bold=True)
SUB_FILL = PatternFill("solid", fgColor="D9EAF7")
NEG_FILL = PatternFill("solid", fgColor="F4CCCC")
WARN_FILL = PatternFill("solid", fgColor="FCE5CD")
THIN_GRAY = Side(style="thin", color="D9E1F2")


def num(value, default=0.0):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def scalar(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return value


def first(record, *keys):
    for key in keys:
        value = record.get(key)
        if value is not None and value != "":
            return scalar(value)
    return None


def read_raw(conn, table):
    return [json.loads(row[0]) for row in conn.execute(f'SELECT raw_json FROM "{table}"')]


def add_table(ws, table_index):
    if ws.max_row < 2:
        return
    ref = f"A1:{get_column_letter(ws.max_column)}{ws.max_row}"
    tab = Table(displayName=f"Table_{table_index}", ref=ref)
    tab.tableStyleInfo = TableStyleInfo(
        name="TableStyleMedium2",
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    ws.add_table(tab)


def style_sheet(ws, widths=None, freeze="A2", auto_filter=True):
    ws.freeze_panes = freeze
    ws.sheet_view.showGridLines = False
    if auto_filter and ws.max_row >= 2:
        ws.auto_filter.ref = ws.dimensions
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = Border(bottom=THIN_GRAY)
    ws.row_dimensions[1].height = 30
    if widths:
        for idx, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(idx)].width = width
    else:
        for col in range(1, ws.max_column + 1):
            max_len = 0
            for row in range(1, min(ws.max_row, 250) + 1):
                value = ws.cell(row, col).value
                if value is not None:
                    max_len = max(max_len, len(str(value)))
            ws.column_dimensions[get_column_letter(col)].width = min(max(max_len + 2, 10), 38)


def write_rows(ws, headers, rows):
    ws.append(headers)
    for row in rows:
        ws.append([scalar(v) for v in row])


def apply_formats(ws, money_headers=(), ratio_headers=(), integer_headers=(), decimal_headers=()):
    header_map = {cell.value: cell.column for cell in ws[1]}
    formats = [
        (money_headers, '$#,##0.00;[Red]-$#,##0.00'),
        (ratio_headers, '0.00%'),
        (integer_headers, '#,##0'),
        (decimal_headers, '#,##0.00'),
    ]
    for headers, fmt in formats:
        for header in headers:
            col = header_map.get(header)
            if col:
                for cells in ws.iter_cols(min_col=col, max_col=col, min_row=2, max_row=ws.max_row):
                    for cell in cells:
                        cell.number_format = fmt


def fetch_view(conn, view):
    cur = conn.execute(f'SELECT * FROM "{view}"')
    headers = [d[0] for d in cur.description]
    return headers, cur.fetchall()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("db_path")
    parser.add_argument("xlsx_path")
    args = parser.parse_args()
    conn = sqlite3.connect(args.db_path)

    wb = Workbook()
    wb.remove(wb.active)
    table_index = 1

    ws = wb.create_sheet("使用说明")
    run = conn.execute(
        "SELECT period_start, period_end FROM sync_runs ORDER BY pulled_at DESC LIMIT 1"
    ).fetchone()
    period_start, period_end = run if run else ("", "")
    scope_total = conn.execute("SELECT COUNT(*) FROM v_product_scope").fetchone()[0]
    status_counts = dict(
        conn.execute("SELECT status, COUNT(*) FROM v_product_scope GROUP BY status").fetchall()
    )
    stores = [r[0] for r in conn.execute(
        "SELECT DISTINCT store_name FROM v_product_scope WHERE store_name IS NOT NULL ORDER BY store_name"
    )]
    strict = conn.execute(
        "SELECT SUM(impressions),SUM(clicks),SUM(spend),SUM(ad_orders),SUM(ad_sales),SUM(ad_units) "
        "FROM v_ad_product_weekly"
    ).fetchone()
    core = conn.execute(
        "SELECT SUM(units),SUM(sales_amount),SUM(net_amount),SUM(gross_profit),"
        "SUM(refund_amount),SUM(returned_units) FROM v_product_weekly_core"
    ).fetchone()
    metrics = [
        ("数据周期", f"{period_start} 至 {period_end}" if period_start != period_end else period_start),
        ("产品范围", f"产品范围文件中的 {scope_total} 个子体 SKU / ASIN（在售 {status_counts.get('在售', 0)}，停售 {status_counts.get('停售', 0)}）"),
        ("店铺", "、".join(stores)),
        ("广告曝光", strict[0]), ("广告点击", strict[1]), ("广告花费", strict[2]),
        ("广告订单", strict[3]), ("广告销售额", strict[4]), ("广告销量", strict[5]),
        ("经营销量", core[0]), ("经营销售额", core[1]), ("净销售额", core[2]),
        ("毛利润", core[3]), ("退款金额", core[4]), ("退货量（退货日期）", core[5]),
        ("说明", "产品级广告以“广告商品”表为严格口径；关键词/搜索词为相关广告结构，混投广告组可能包含组内其他商品。"),
    ]
    write_rows(ws, ["项目", "值"], metrics)
    style_sheet(ws, widths=[24, 90], auto_filter=False)
    for row in range(2, ws.max_row + 1):
        ws.cell(row, 1).fill = SUB_FILL
        ws.cell(row, 1).font = Font(bold=True)
    for row in [7, 9, 12, 13, 14, 15]:
        ws.cell(row, 2).number_format = '$#,##0.00;[Red]-$#,##0.00'

    headers, source_rows = fetch_view(conn, "v_product_weekly_core")
    source = [dict(zip(headers, row)) for row in source_rows]
    core_headers = [
        "SKU", "父体品名", "父ASIN", "ASIN", "品名", "小类", "产品线", "定位", "状态", "店铺", "负责人",
        "广告曝光", "广告点击", "CTR", "广告花费", "广告订单", "广告CVR", "广告销售额", "广告销量", "ACOS", "ROAS",
        "销量", "销售额", "净销售额", "毛利润", "毛利率", "TACOS", "退款金额", "退货量", "退货率",
    ]
    core_rows = []
    for r in source:
        impressions, clicks = num(r["ad_impressions"]), num(r["ad_clicks"])
        spend, ad_orders, ad_sales = num(r["ad_spend"]), num(r["ad_orders"]), num(r["ad_sales"])
        units, sales_amount, gross_profit = num(r["units"]), num(r["sales_amount"]), num(r["gross_profit"])
        returned_units = num(r["returned_units"])
        core_rows.append([
            r["sku"], r["parent_name"], r["parent_asin"], r["asin"], r["product_name"], r["category"],
            r["product_line"], r["positioning"], r["status"], r["store_name"], r["owner"],
            impressions, clicks, clicks / impressions if impressions else None, spend, ad_orders,
            ad_orders / clicks if clicks else None, ad_sales, num(r["ad_units"]),
            spend / ad_sales if ad_sales else None, ad_sales / spend if spend else None,
            units, sales_amount, num(r["net_amount"]), gross_profit,
            gross_profit / sales_amount if sales_amount else None,
            spend / sales_amount if sales_amount else None, num(r["refund_amount"]),
            returned_units, returned_units / units if units else None,
        ])
    ws = wb.create_sheet("产品日汇总")
    write_rows(ws, core_headers, core_rows)
    style_sheet(ws)
    apply_formats(
        ws,
        money_headers=("广告花费", "广告销售额", "销售额", "净销售额", "毛利润", "退款金额"),
        ratio_headers=("CTR", "广告CVR", "ACOS", "毛利率", "TACOS", "退货率"),
        decimal_headers=("ROAS",),
        integer_headers=("广告曝光", "广告点击", "广告订单", "广告销量", "销量", "退货量"),
    )
    add_table(ws, table_index); table_index += 1
    h = {c.value: c.column for c in ws[1]}
    gp_letter = get_column_letter(h["毛利润"])
    spend_letter = get_column_letter(h["广告花费"])
    order_letter = get_column_letter(h["广告订单"])
    ws.conditional_formatting.add(
        f"{gp_letter}2:{gp_letter}{ws.max_row}",
        CellIsRule(operator="lessThan", formula=["0"], fill=NEG_FILL),
    )
    formula = 'AND($' + spend_letter + '2>0,$' + order_letter + '2=0)'
    ws.conditional_formatting.add(
        f"A2:{get_column_letter(ws.max_column)}{ws.max_row}",
        FormulaRule(formula=[formula], fill=WARN_FILL),
    )

    perf_records = read_raw(conn, "lx_ops_performance_scope")
    perf_headers = [
        "店铺", "SID", "Sessions", "Page Views", "销量", "订单数", "销售额", "净销售额",
        "毛利润", "毛利率", "广告曝光", "广告点击", "广告花费", "广告销售额", "ACOS", "ROAS",
        "退货量", "退货率", "可售库存", "可售天数",
    ]
    perf_rows = []
    for r in perf_records:
        inventory = r.get("availableInventory") or {}
        perf_rows.append([
            first(r, "sellerName", "store_name"), first(r, "sid", "dimensionKey"),
            num(r.get("sessionsTotal")), num(r.get("pageViewsTotal")), num(r.get("volume")),
            num(r.get("orderItems")), num(r.get("amount")), num(r.get("netAmount")),
            num(r.get("grossProfit")), num(r.get("grossRate")), num(r.get("impressions")),
            num(r.get("clicks")), abs(num(r.get("spend"))), num(r.get("adSalesAmount")),
            num(r.get("acos")), num(r.get("roas")), num(r.get("returnGoodsCount")),
            num(r.get("returnGoodsRate")), num(inventory.get("available_inventory")), num(r.get("availableDays")),
        ])
    ws = wb.create_sheet("店铺经营")
    write_rows(ws, perf_headers, perf_rows)
    style_sheet(ws)
    apply_formats(
        ws,
        money_headers=("销售额", "净销售额", "毛利润", "广告花费", "广告销售额"),
        ratio_headers=("毛利率", "ACOS", "退货率"),
        integer_headers=("Sessions", "Page Views", "销量", "订单数", "广告曝光", "广告点击", "退货量", "可售库存", "可售天数"),
        decimal_headers=("ROAS",),
    )
    add_table(ws, table_index); table_index += 1

    headers, rows = fetch_view(conn, "v_ad_product_weekly")
    mapping = OrderedDict([
        ("sku", "SKU"), ("asin", "ASIN"), ("store_name", "店铺"), ("portfolio_id", "广告组合ID"),
        ("campaign_id", "活动ID"), ("campaign_name", "活动名称"), ("ad_group_id", "广告组ID"),
        ("ad_group_name", "广告组名称"), ("ad_id", "广告ID"), ("sponsored_type", "广告类型"),
        ("impressions", "曝光"), ("clicks", "点击"), ("spend", "花费"), ("ad_orders", "广告订单"),
        ("ad_sales", "广告销售额"), ("ad_units", "广告销量"), ("ctr", "CTR(%)"), ("cvr", "CVR(%)"),
        ("acos", "ACOS(%)"), ("roas", "ROAS"),
    ])
    indices = [headers.index(k) for k in mapping]
    ws = wb.create_sheet("广告商品")
    write_rows(ws, list(mapping.values()), [[row[i] for i in indices] for row in rows])
    style_sheet(ws)
    apply_formats(ws, money_headers=("花费", "广告销售额"),
                  integer_headers=("曝光", "点击", "广告订单", "广告销量"),
                  decimal_headers=("CTR(%)", "CVR(%)", "ACOS(%)", "ROAS"))
    add_table(ws, table_index); table_index += 1

    configs = [
        ("广告活动", "lx_ad_campaign", [
            ("store_name", "店铺"), ("portfolio_name", "广告组合"), ("campaign_id", "活动ID"), ("name", "活动名称"),
            ("sponsored_type", "广告类型"), ("targeting_type", "投放方式"), ("state", "状态"), ("daily_budget", "日预算"),
            ("impressions", "曝光"), ("clicks", "点击"), ("ctr", "CTR(%)"), ("spends", "花费"),
            ("cpc", "CPC"), ("orders", "广告订单"), ("cvr", "CVR(%)"), ("sales", "广告销售额"),
            ("ad_units", "广告销量"), ("acos", "ACOS(%)"), ("roas", "ROAS")]),
        ("广告组", "lx_ad_group", [
            ("store_name", "店铺"), ("portfolio_name", "广告组合"), ("campaign_id", "活动ID"), ("campaign_name", "活动名称"),
            ("ad_group_id", "广告组ID"), ("name", "广告组名称"), ("sponsored_type", "广告类型"), ("state", "状态"),
            ("default_bid", "默认竞价"), ("impressions", "曝光"), ("clicks", "点击"), ("ctr", "CTR(%)"),
            ("spends", "花费"), ("cpc", "CPC"), ("orders", "广告订单"), ("cvr", "CVR(%)"),
            ("sales", "广告销售额"), ("ad_units", "广告销量"), ("acos", "ACOS(%)"), ("roas", "ROAS")]),
        ("关键词", "lx_ad_keyword", [
            ("store_name", "店铺"), ("campaign_name", "活动名称"), ("campaign_id", "活动ID"),
            ("ad_group_name", "广告组名称"), ("ad_group_id", "广告组ID"), ("keyword_id", "关键词ID"),
            ("keyword_text", "关键词"), ("match_type", "匹配方式"), ("state", "状态"), ("bid", "竞价"),
            ("impressions", "曝光"), ("clicks", "点击"), ("ctr", "CTR(%)"), ("spends", "花费"),
            ("cpc", "CPC"), ("orders", "广告订单"), ("cvr", "CVR(%)"), ("sales", "广告销售额"),
            ("ad_units", "广告销量"), ("acos", "ACOS(%)"), ("roas", "ROAS")]),
        ("投放", "lx_ad_targeting", [
            ("store_name", "店铺"), ("campaign_name", "活动名称"), ("campaign_id", "活动ID"),
            ("ad_group_name", "广告组名称"), ("ad_group_id", "广告组ID"), ("target_id", "投放ID"),
            ("targeting_text_zh", "投放内容"), ("exp_type_zh", "投放类型"), ("state", "状态"), ("bid", "竞价"),
            ("impressions", "曝光"), ("clicks", "点击"), ("ctr", "CTR(%)"), ("spends", "花费"),
            ("cpc", "CPC"), ("orders", "广告订单"), ("cvr", "CVR(%)"), ("sales", "广告销售额"),
            ("ad_units", "广告销量"), ("acos", "ACOS(%)"), ("roas", "ROAS")]),
        ("搜索词", "lx_ad_search_term", [
            ("store_name", "店铺"), ("campaign_name", "活动名称"), ("campaign_id", "活动ID"),
            ("ad_group_name", "广告组名称"), ("ad_group_id", "广告组ID"), ("query", "搜索词"),
            ("targeting_text_zh", "来源投放"), ("target_match_type", "来源匹配方式"), ("ads_object", "投放对象"),
            ("impressions", "曝光"), ("clicks", "点击"), ("ctr", "CTR(%)"), ("spends", "花费"),
            ("cpc", "CPC"), ("orders", "广告订单"), ("cvr", "CVR(%)"), ("sales", "广告销售额"),
            ("ad_units", "广告销量"), ("acos", "ACOS(%)"), ("roas", "ROAS")]),
    ]
    aliases = {
        "keyword_text": ("keyword_text", "targeting_text", "targeting_text_zh"),
        "match_type": ("match_type", "keyword_match_type"),
        "target_id": ("target_id", "key", "record_id"),
        "query": ("query", "search_term"),
        "target_match_type": ("target_match_type", "match_type", "exp_type_text"),
    }
    for sheet_name, table, fields in configs:
        records = read_raw(conn, table)
        rows = []
        for r in records:
            rows.append([first(r, *aliases.get(key, (key,))) for key, _ in fields])
        ws = wb.create_sheet(sheet_name)
        write_rows(ws, [label for _, label in fields], rows)
        style_sheet(ws)
        apply_formats(ws, money_headers=("日预算", "默认竞价", "竞价", "花费", "CPC", "广告销售额"),
                      integer_headers=("曝光", "点击", "广告订单", "广告销量"),
                      decimal_headers=("CTR(%)", "CVR(%)", "ACOS(%)", "ROAS"))
        add_table(ws, table_index); table_index += 1

    for sheet_name, view, money, ratios, integers in [
        ("利润明细", "v_profit_msku_weekly",
         ("sales_amount", "net_amount", "gross_profit", "ad_spend", "refund_amount", "purchase_costs",
          "fulfillment_fee", "selling_fee", "logistics_costs", "stock_fee", "other_costs"),
         ("gross_margin", "return_rate"), ("units",)),
        ("退货明细", "v_return_msku_weekly", (), ("return_rate",), ("units", "returned_units")),
        ("产品范围", "v_product_scope", (), (), ("child_count",)),
    ]:
        headers, rows = fetch_view(conn, view)
        keep = [i for i, h in enumerate(headers) if h != "raw_json"]
        ws = wb.create_sheet(sheet_name)
        write_rows(ws, [headers[i] for i in keep], [[row[i] for i in keep] for row in rows])
        style_sheet(ws)
        apply_formats(ws, money_headers=money, ratio_headers=ratios, integer_headers=integers)
        add_table(ws, table_index); table_index += 1

    order = ["使用说明", "产品日汇总", "店铺经营", "广告商品", "利润明细", "退货明细",
             "广告活动", "广告组", "关键词", "投放", "搜索词", "产品范围"]
    wb._sheets = [wb[name] for name in order]
    wb.save(args.xlsx_path)
    conn.close()

    check = load_workbook(args.xlsx_path, read_only=True, data_only=False)
    result = {
        "path": args.xlsx_path,
        "size_bytes": os.path.getsize(args.xlsx_path),
        "sheets": {ws.title: ws.max_row - 1 for ws in check.worksheets},
    }
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()

