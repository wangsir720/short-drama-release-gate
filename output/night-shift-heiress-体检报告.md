# 上线体检报告：night-shift-heiress

结论：发不了：BR、ID、US。阻断 8 项，警告 4 项，建议 0 项，风险分 100。

## 分市场结论

| 市场 | 结论 | 阻断 | 警告 | 依据 |
|---|---|---|---|---|
| BR | 不可上线 | 5 | 2 | 阻断 5 项：C01_LANG_MISSING、C05_AXIS_MISMATCH、C11_PAYWALL_SELF、C15_TELEMETRY_CORE、C18_SAFE_AREA；警告 2 项：C12_CLIFFHANGER_EARLY、C16_TELEMETRY_MARKET |
| ID | 不可上线 | 7 | 1 | 阻断 7 项：C01_LANG_MISSING、C05_AXIS_MISMATCH、C11_PAYWALL_SELF、C14_RATING_EXCEED、C15_TELEMETRY_CORE、C18_SAFE_AREA；警告 1 项：C12_CLIFFHANGER_EARLY |
| US | 不可上线 | 6 | 3 | 阻断 6 项：C01_LANG_MISSING、C05_AXIS_MISMATCH、C11_PAYWALL_SELF、C14_RATING_EXCEED、C15_TELEMETRY_CORE、C18_SAFE_AREA；警告 3 项：C12_CLIFFHANGER_EARLY、C16_TELEMETRY_MARKET |

## 按集排优先级

| 集 | 阻断 | 警告 | 建议 | 风险分 |
|---|---|---|---|---|
| night-shift-heiress-E03 | 6 | 2 | 0 | 100 |
| night-shift-heiress-E01 | 1 | 2 | 0 | 28 |
| night-shift-heiress-E02 | 1 | 0 | 0 | 20 |

## 阻断项（上线后补不回来）

| 代码 | 集 | 市场 | 问题 | 怎么改 |
|---|---|---|---|---|
| C01_LANG_MISSING | night-shift-heiress-E03 | 全市场 | 声明要发 id，但 id 字幕一条都没有 | 补 id 字幕，或从本集 languages 里去掉 id，别让空语言进发布包 |
| C05_AXIS_MISMATCH | night-shift-heiress-E02 | 全市场 | 各语言字幕条数不一致：en=10，pt=9，多语言切换时画面与台词会错位 | 以 en（10 条）为基准重新对齐时间轴，合并或拆分其余语言 |
| C11_PAYWALL_SELF | night-shift-heiress-E03 | 全市场 | 第 3 集既是免费集又要求解锁，用户会看到付费墙但已解锁 | 把解锁集推到免费集之后，或把本集移出免费区间 |
| C15_TELEMETRY_CORE | night-shift-heiress-E03 | 全市场 | 缺核心埋点：付费点击。这部分数据上线后补不回来 | 上线前把事件接进埋点表，缺一个都别发 |
| C18_SAFE_AREA | night-shift-heiress-E03 | 全市场 | 封面文字进入安全区外，机型裁切后会被切掉 | 重出封面，文字收进中间 80% 区域 |
| C14_RATING_EXCEED | night-shift-heiress-E01 | ID | 按 印尼 的 13+ 判定，violence 到 moderate（上限 mild），sexual 到 mild（上限 none） 超出上限 | 该市场单独换剪辑版：删掉超限镜头，或按 13+ 重新送审 |
| C14_RATING_EXCEED | night-shift-heiress-E03 | ID | 按 印尼 的 13+ 判定，violence 到 strong（上限 mild），language 到 moderate（上限 mild），sexual 到 mild（上限 none） 超出上限 | 该市场单独换剪辑版：删掉超限镜头，或按 13+ 重新送审 |
| C14_RATING_EXCEED | night-shift-heiress-E03 | US | 按 北美 的 PG-13 判定，violence 到 strong（上限 moderate） 超出上限 | 该市场单独换剪辑版：删掉超限镜头，或按 PG-13 重新送审 |

## 警告项（能改，但会掉留存或转化）

| 代码 | 集 | 市场 | 问题 | 怎么改 |
|---|---|---|---|---|
| C12_CLIFFHANGER_EARLY | night-shift-heiress-E03 | 全市场 | 悬念落点距本集结束还有 18.0s，超过 8s，尾段会泄气 | 把悬念推到结尾 8s 内，或剪掉尾段铺垫 |
| C16_TELEMETRY_MARKET | night-shift-heiress-E01 | BR | BR 口径要求的事件缺：次日留存 | 按该市场口径补齐，否则留存与转化无法归因 |
| C16_TELEMETRY_MARKET | night-shift-heiress-E01 | US | US 口径要求的事件缺：次日留存 | 按该市场口径补齐，否则留存与转化无法归因 |
| C16_TELEMETRY_MARKET | night-shift-heiress-E03 | US | US 口径要求的事件缺：次日留存 | 按该市场口径补齐，否则留存与转化无法归因 |

## 建议项

无。

## 口径说明

- 严重度按「上线后还能不能补救」定：埋点缺失与多语言轴错位判阻断，因为它上线即永久失真。
- 分级结论按市场分别出，同一集在 A 市场能发、B 市场不能发是常态。
- 语速与行宽取该集覆盖市场里最严格的那个阈值，并标出是哪个市场。
- 卡点前的信息密度用该集字幕条数衡量，因为制作侧不一定给信息点标注，字幕一定有。
