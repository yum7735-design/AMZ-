import sqlite3
import sys


db_path = sys.argv[1]
conn = sqlite3.connect(db_path)
conn.executescript(
    """
    CREATE INDEX IF NOT EXISTS idx_scope_sku ON lx_product_scope(json_extract(raw_json, '$.SKU'));
    CREATE INDEX IF NOT EXISTS idx_scope_asin ON lx_product_scope(json_extract(raw_json, '$.ASIN'));
    CREATE INDEX IF NOT EXISTS idx_ad_product_sku ON lx_ad_product(json_extract(raw_json, '$.sku'));
    CREATE INDEX IF NOT EXISTS idx_ad_product_asin ON lx_ad_product(json_extract(raw_json, '$.asin'));
    CREATE INDEX IF NOT EXISTS idx_profit_msku ON lx_order_profit_msku(json_extract(raw_json, '$.price_list[0].seller_sku'));
    CREATE INDEX IF NOT EXISTS idx_return_msku ON lx_return_analysis_msku(json_extract(raw_json, '$.msku'));
    CREATE INDEX IF NOT EXISTS idx_return_date_msku ON lx_return_analysis_msku_return_date(json_extract(raw_json, '$.msku'));

    DROP VIEW IF EXISTS v_product_scope;
    CREATE VIEW v_product_scope AS
    SELECT
      json_extract(raw_json, '$.SKU') AS sku,
      json_extract(raw_json, '$.父体品名') AS parent_name,
      json_extract(raw_json, '$.父ASIN') AS parent_asin,
      json_extract(raw_json, '$.ASIN') AS asin,
      json_extract(raw_json, '$.品名') AS product_name,
      json_extract(raw_json, '$.小类') AS category,
      CAST(json_extract(raw_json, '$.子体数') AS INTEGER) AS child_count,
      json_extract(raw_json, '$.产品线') AS product_line,
      json_extract(raw_json, '$.定位') AS positioning,
      json_extract(raw_json, '$.状态') AS status,
      json_extract(raw_json, '$.店铺') AS store_name,
      json_extract(raw_json, '$.负责人') AS owner,
      json_extract(raw_json, '$.售价') AS listed_price,
      json_extract(raw_json, '$.利润') AS listed_profit,
      raw_json
    FROM lx_product_scope;

    DROP VIEW IF EXISTS v_ad_product_weekly;
    CREATE VIEW v_ad_product_weekly AS
    SELECT
      json_extract(raw_json, '$.sku') AS sku,
      json_extract(raw_json, '$.asin') AS asin,
      json_extract(raw_json, '$.profile_id') AS profile_id,
      json_extract(raw_json, '$.store_name') AS store_name,
      json_extract(raw_json, '$.portfolio_id') AS portfolio_id,
      json_extract(raw_json, '$.campaign_id') AS campaign_id,
      json_extract(raw_json, '$.campaign_name') AS campaign_name,
      json_extract(raw_json, '$.ad_group_id') AS ad_group_id,
      json_extract(raw_json, '$.ad_group_name') AS ad_group_name,
      json_extract(raw_json, '$.record_id') AS ad_id,
      json_extract(raw_json, '$.sponsored_type') AS sponsored_type,
      CAST(json_extract(raw_json, '$.impressions') AS REAL) AS impressions,
      CAST(json_extract(raw_json, '$.clicks') AS REAL) AS clicks,
      CAST(json_extract(raw_json, '$.spends') AS REAL) AS spend,
      CAST(json_extract(raw_json, '$.orders') AS REAL) AS ad_orders,
      CAST(json_extract(raw_json, '$.sales') AS REAL) AS ad_sales,
      CAST(json_extract(raw_json, '$.ad_units') AS REAL) AS ad_units,
      CAST(json_extract(raw_json, '$.ctr') AS REAL) AS ctr,
      CAST(json_extract(raw_json, '$.cvr') AS REAL) AS cvr,
      CAST(json_extract(raw_json, '$.acos') AS REAL) AS acos,
      CAST(json_extract(raw_json, '$.roas') AS REAL) AS roas,
      raw_json
    FROM lx_ad_product;

    DROP VIEW IF EXISTS v_profit_msku_weekly;
    CREATE VIEW v_profit_msku_weekly AS
    SELECT
      json_extract(raw_json, '$.price_list[0].seller_sku') AS sku,
      json_extract(raw_json, '$.price_list[0].asin') AS asin,
      json_extract(raw_json, '$.price_list[0].parent_asin') AS parent_asin,
      json_extract(raw_json, '$.seller_store_countries[0].name') AS store_name,
      CAST(json_extract(raw_json, '$.volume') AS REAL) AS units,
      CAST(json_extract(raw_json, '$.amount') AS REAL) AS sales_amount,
      CAST(json_extract(raw_json, '$.net_amount') AS REAL) AS net_amount,
      CAST(json_extract(raw_json, '$.gross_profit') AS REAL) AS gross_profit,
      CAST(json_extract(raw_json, '$.gross_margin') AS REAL) AS gross_margin,
      CAST(json_extract(raw_json, '$.spend') AS REAL) AS ad_spend,
      CAST(json_extract(raw_json, '$.refund_amount') AS REAL) AS refund_amount,
      CAST(json_extract(raw_json, '$.return_rate') AS REAL) AS return_rate,
      CAST(json_extract(raw_json, '$.purchase_costs') AS REAL) AS purchase_costs,
      CAST(json_extract(raw_json, '$.fulfillment_fee') AS REAL) AS fulfillment_fee,
      CAST(json_extract(raw_json, '$.selling_fee') AS REAL) AS selling_fee,
      CAST(json_extract(raw_json, '$.logistics_costs') AS REAL) AS logistics_costs,
      CAST(json_extract(raw_json, '$.total_stock_fee') AS REAL) AS stock_fee,
      CAST(json_extract(raw_json, '$.other_costs') AS REAL) AS other_costs,
      raw_json
    FROM lx_order_profit_msku;

    DROP VIEW IF EXISTS v_return_msku_weekly;
    CREATE VIEW v_return_msku_weekly AS
    SELECT
      json_extract(raw_json, '$.msku') AS sku,
      json_extract(raw_json, '$.sellerName') AS store_name,
      CAST(json_extract(raw_json, '$.curVolume') AS REAL) AS units,
      CAST(json_extract(raw_json, '$.curReturnGoodsCount') AS REAL) AS returned_units,
      CAST(json_extract(raw_json, '$.curReturnGoodsVolumeRatio') AS REAL) AS return_rate,
      raw_json
    FROM lx_return_analysis_msku_return_date;

    DROP VIEW IF EXISTS v_return_msku_order_cohort;
    CREATE VIEW v_return_msku_order_cohort AS
    SELECT
      json_extract(raw_json, '$.msku') AS sku,
      json_extract(raw_json, '$.sellerName') AS store_name,
      CAST(json_extract(raw_json, '$.curVolume') AS REAL) AS units,
      CAST(json_extract(raw_json, '$.curReturnGoodsCount') AS REAL) AS returned_units,
      CAST(json_extract(raw_json, '$.curReturnGoodsVolumeRatio') AS REAL) AS return_rate,
      raw_json
    FROM lx_return_analysis_msku;

    DROP VIEW IF EXISTS v_product_weekly_core;
    CREATE VIEW v_product_weekly_core AS
    WITH ad AS (
      SELECT sku,
             SUM(impressions) AS ad_impressions,
             SUM(clicks) AS ad_clicks,
             SUM(spend) AS ad_spend,
             SUM(ad_orders) AS ad_orders,
             SUM(ad_sales) AS ad_sales,
             SUM(ad_units) AS ad_units
      FROM v_ad_product_weekly
      GROUP BY sku
    )
    SELECT
      p.sku, p.parent_name, p.parent_asin, p.asin, p.product_name,
      p.category, p.product_line, p.positioning, p.status, p.store_name, p.owner,
      COALESCE(ad.ad_impressions, 0) AS ad_impressions,
      COALESCE(ad.ad_clicks, 0) AS ad_clicks,
      COALESCE(ad.ad_spend, 0) AS ad_spend,
      COALESCE(ad.ad_orders, 0) AS ad_orders,
      COALESCE(ad.ad_sales, 0) AS ad_sales,
      COALESCE(ad.ad_units, 0) AS ad_units,
      COALESCE(pr.units, 0) AS units,
      COALESCE(pr.sales_amount, 0) AS sales_amount,
      COALESCE(pr.net_amount, 0) AS net_amount,
      COALESCE(pr.gross_profit, 0) AS gross_profit,
      COALESCE(pr.refund_amount, 0) AS refund_amount,
      COALESCE(rt.returned_units, 0) AS returned_units,
      COALESCE(rt.return_rate, 0) AS return_rate
    FROM v_product_scope p
    LEFT JOIN ad ON ad.sku = p.sku
    LEFT JOIN v_profit_msku_weekly pr ON pr.sku = p.sku
    LEFT JOIN v_return_msku_weekly rt ON rt.sku = p.sku;
    """
)
conn.commit()
conn.close()

