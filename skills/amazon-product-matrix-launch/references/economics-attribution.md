# 单件经济、归因和预算

## 费用先归一化

逐项核对采购、包装、头程/到仓、平台销售佣金、FBA履约、预期仓储、退货退款净损、促销手续费和其他单件可变成本。采购/包装/头程若已合并成到仓成本，不再单扣。到仓、含FBA或含佣金的“完整成本”不是同一口径。

正常标价、价格折扣、Coupon面额/承担、Coupon手续费、价格折扣活动费分别核对。价格折扣是否收费须看当前类型、站点、资格和官方规则，不能把案例里的“无手续费”永久化。佣金15%不是所有商品的事实。

净销售收入R=标价−卖家承担的价格折扣−Coupon折让。按实际计费基数计算佣金，不能无条件用R或标价。实际广告报表的归因销售额口径可能不同，ACOS分母另记。

广告前单件贡献M=R−无重复的单件成本−佣金−促销变动手续费。

广告后单件贡献=M−分摊广告花费/实际销售件数；广告后贡献率=广告后贡献/R。毛利/贡献不等于含全部固定费用的净利润。

每订单含q件时：保本CPA=q×M；目标CPA=q×(M−目标单件保留贡献)。CPA是每订单，不能直接从每件利润中扣除而忽略q。

保本直接ACOS=q×M/每直接订单对应的广告销售额；目标直接ACOS=目标CPA/该广告销售额。混SKU/共享活动要按实际购买件数与各自利润计算，不能用一个父体平均数遮盖亏损。

## 直接购买与70%示例

先声明“直接”是被推广的同子ASIN，还是这次新品家族中任一ASIN。分别保留同子ASIN、兄弟子ASIN、家族外其他产品、品牌总归因四层；跨活动和归因窗口去重后才汇总。

- 已知直接购买CVR d：直接CPA=CPC/d，所需点击=直接订单目标/d。
- 只有总归因CVR v且直接订单占比s：d=v×s，直接CPA=CPC/(v×s)。
- 如果输入已经是直接CVR，不能再除以s。订单比例s也不等于直接销售额比例。
- “100%新品订单来自广告”是来源依赖假设；“70%广告归因订单买新品”是流向假设，两者可同时成立。
- 其他商品关联销售单独核算贡献；不计入新品销量目标，不据整体ACOS好看就扩大新品预算。

TACOS须注明范围：SKU广告费/该SKU总销售额、产品线广告费/产品线总销售额、店铺广告费/店铺总销售额分别记录；分子分母不能混用范围。共享广告成本的子ASIN分摊是显式假设，保留未分配费用。

自然销量为0的冷启动情景中，目标销量全部由直接广告购买支撑；自然增量未验证时不提前抵扣预算。不要把多渠道归因累计值当新增订单。

## 预算与CPC

按项目选CVR情景，案例5%/8%/10%仅是测算假设。所需预算=(目标直接订单/CVR直接)×CPC。

日预算B对应的保本直接订单=ceil(B/保本CPA)；目标保留贡献订单=ceil(B/目标CPA)，只有分母>0时有意义。预算$100/$150/$200不是通用推荐，而是用户给定金额时可测的情景。

保本CPC=保本CPA×CVR直接；目标CPC=目标CPA×CVR直接。建议CPC范围结合真实同窗口关键词参考、预期流量质量和经济上限。市场参考高于承受线时写明冲突，不压低数字制造“可行”。

固定渠道启用时，剩余可分配预算=总上限−固定渠道预算；余量不足就给出可审议替代方案，不凭空降低渠道最低预算。30天额度是累计花费上限场景，不是每天预算一定花满；预估销量超过可售和补货能力时停止机械外推。

Vine/视频制作/达人费等固定启动投入单列；赠品的产品成本、履约、额外运输按实际费用计入一次，不把零销售额赠品按售价计收入。产品线结果同时显示各款亏损与一次性项目费用。

## 计算脚本的数据约定

`scripts/launch_economics.py INPUT.json --output OUTPUT.json` 只做本地计算，不调用API、不生成真实市场数据。

```json
{
  "products": [{
    "id": "example-child",
    "scenario_kind": "assumption",
    "source": "合成测算例，非实际成本",
    "list_price": 80,
    "price_discount": 10,
    "coupon_discount": 0,
    "units_per_direct_order": 1,
    "ad_sales_per_direct_order": 70,
    "target_profit_per_unit": 5,
    "costs": {"mode": "itemized", "landed": 20, "fba": 5, "storage": 0.2, "returns": 1, "coupon_fee": 0, "other_variable": 0.3},
    "referral": {"kind": "rate", "rate": 0.15, "base_per_unit": 70},
    "conversion": {"kind": "direct", "cvr": 0.08},
    "cpc": 1.6,
    "daily_budgets": [100, 150, 200]
  }]
}
```

`conversion.kind=all_attributed`时必须给cvr和direct_order_share；`direct`时不得重复提供share。有实际测量时用对应source和scenario_kind=fact/estimate，不能把assumption标签改成事实而无来源。

itemized必须显式给出所有上述单件费用，缺失/null输出missing_data；0表示有依据的零费用。佣金也可用`kind=fixed, amount`。

若无法拆分含佣金总成本，只允许`costs.mode=all_in_snapshot, total, includes`，includes须列出上述费用及referral；referral.kind=included，reference_net_revenue必须等于本次R，reference_price_discount/reference_coupon_discount也须分别等于本次折扣/Coupon。改变价格/优惠时脚本拒绝沿用该快照，要求重拆变动费，避免重复扣费或错套佣金。

脚本不自动分摊共享广告，不合成自然订单/复购/增量，不把缺失字段视为0。输出缺失项和未达标情景供后续Excel/报告使用。
