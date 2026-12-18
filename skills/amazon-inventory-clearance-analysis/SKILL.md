---
name: amazon-inventory-clearance-analysis
description: Analyze Amazon inventory-clearance candidates from product-age, cost, policy, storage, and optional Feishu data; compare bulk liquidation, disposal, and timed promotion-with-fallback scenarios; and generate a validated 4-sheet Excel decision report. Use for 清库存、超龄库存、卖完不卖、清货费用、弃置费用、批量清货与促销止损分析；不用于常规补货或单纯广告优化。
---

# Amazon Inventory Clearance Analysis

把不同来源的库存、成本和费用数据统一到 SKU 层级，给出可执行的清货数量、方案损益和父 ASIN 汇总。默认交付精简 Excel，不把一次性日期、广告预算、回收率或产品线假设固化到后续任务。

## 开始前

1. 检查用户提供的工作簿、表格链接和明确口径。优先识别表头名称与业务含义，不依赖固定列号。
2. 对含公式的 Excel 同时考虑公式与缓存值；关键字段为空时回查源 sheet，不把空缓存当作 0。
3. 如需结合飞书仓储费、弃置费或 SKU 映射，读取相关表并记录来源；除非用户明确要求，不回写飞书。
4. 把源数据映射为 [references/input-schema.md](references/input-schema.md) 的规范字段。字段变化或缺失时先做映射和缺口说明，再计算。

## 默认筛选与数量口径

除非用户另有定义：

- P0：卖完不卖且长期库存可售月 > 2；处理全部 FBA 可售库存。
- P1：仅卖完不卖；处理全部 FBA 可售库存。
- P2：仅长期库存可售月 > 2；只处理长期库存。
- 建议处理数量不得大于 FBA 可售库存，不得为负数。
- 售出率按普通数字展示，不转成百分比，保留 1 位小数。
- 必须明确每个 SKU 的建议处理数量，不能只给费用总额。

用户改变筛选范围或数量口径时，以用户口径为准，并在“计算口径”sheet记录。

## 方案计算

读取 [references/calculation-rules.md](references/calculation-rules.md)，按实际政策配置处理费、弃置费、佣金、仓储费、长期仓储费、广告预算、促销日期和中期检查日。

关键约束：

- 批量清货净损益必须以收入减全部成本计算；发生损失时显示负数。
- 若用户判断 5% 回收率更可能发生，则 5%为主决策口径，10%只作敏感性参考。
- 促销方案至少保留“全部按期售完”和“中期未达标转批量清货”两种情景。
- 广告费是产品线总预算时，按 SKU 建议处理数量分摊；不得把产品线预算重复计入每个 SKU。
- 中期达标线按时间进度计算；实际执行以检查日真实销量为准，预测只用于预案。
- 仓储费使用期间平均库存，不把期初库存全额重复计费；长期仓储费只作用于长期库存。

## 执行方式

对新文件先完成字段映射并生成规范 JSON，然后运行：

```powershell
python scripts/build_clearance_report.py --input-json <normalized.json> --output <report.xlsx>
```

规范 JSON 的字段、参数和缺省值见 [references/input-schema.md](references/input-schema.md)。脚本负责统一计算和生成 4 个核心 sheet；源文件格式差异由调用者在映射阶段处理，不要通过硬编码列号修改核心公式。

## 输出要求

默认只保留：

1. `汇报统计`：范围、数量、方案对比、时间线、产品线结论。
2. `产品线父ASIN汇总`：父体库存、处理量、预计促销售出、转批量清货量、方案净损益与建议。
3. `SKU清理明细`：数量、成本、清货处理费、回收金额、弃置、仓储、广告、40%/50%促销和止损结果。
4. `计算口径`：数据来源、筛选规则、公式、日期、费率、假设与缺失数据处理。

若用户要求审计底稿或中间表，再额外保留；不要默认生成大量重复 sheet。

## 验证

交付前至少验证：

- SKU 数、FBA库存、长期库存、建议处理数量在 SKU、父 ASIN 和首页三层一致。
- P0/P1/P2 数量分别符合其处理口径。
- 父 ASIN 汇总不存在遗漏或重复 SKU；未匹配项单独标识。
- 预计促销售出量 + 未达标剩余量的逻辑可追溯；转批量清货量不为负数。
- 各方案父体净损益之和等于总表净损益，允许的误差不超过 0.01。
- 损失显示为负数，货币与数量格式正确，筛选和冻结窗格可用。

如果关键费用缺失，不要伪造精确结论；输出缺口、所用替代值和敏感性区间。
