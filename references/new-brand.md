# 接入新品牌 / 新产品

品牌共用的放 `config/<brand>.json`（复制 `config/qingyang.json` 改），每个产品一份放 `config/<brand>/<product_key>.json`（复制 `config/qingyang/2x.json` 改；产品的 key 要和 `store_to_product` 里的一致）。逐项改：

| 字段 | 从哪来 |
|---|---|
| `sources.schedule` | 该品牌的排期文档（清扬的是《【清扬】排期》；其他品牌问用户要） |
| `sources.recent_scripts_section` | 近期脚本合集里的 `#` 一级标题，如 `LUX 1.0`、`HC-逛逛` |
| `sources.qc_custom_sections` | QC 文档「定制化标准」里对应的小节名 |
| `store_to_product` | 排期「店铺」列的写法 → 产品 key |
| `products.*.clipo_product_id` | MCP `clipo-remix:list_products` 按名字找；`clipo-remix:get_product` 确认能打开、有切片 |
| `products.*.selling_points` / `mechanism` / `cta_required` | 近期脚本合集该品牌开头的卖点表与 callout；机制写 `source` 和 `verified_on` |
| `products.*.foreign_claims` | 同品牌其他 SKU 的卖点关键词，防串系列 |
| `banned_words` | 通用三类保留；加上该品牌定制段（例：Lux 1.0「国际」「拉满」；Dove-PC「最」「修护」「提亮」→ 焕亮；Lux「养生」「头皮健康」） |
| `products.*.footage` | 看该产品平台素材（非风险切片）的描述，按段写下有哪些画面，任务卡（`brief_card.py`）会列出来 |
| `products.*.collection_labels` | 脚本合集里这个产品那几行怎么称呼（如「控油蓬松洗发水」「小香瓶」），任务卡靠它找团队交付过的稿 |
| `naming` | 品牌的命名规则 |
| `daily_quota` / `schedule_format` / `brief_prefix` | 没有排期表的品牌写每天固定的产品和条数（例 `config/lux.json`）；按周、按结构排期的写 `"schedule_format": "weekly"` 和 `structures`（例 `config/ahc.json`）；brief 编号前缀区分品牌 |
| `demo_first` | 默认 `true`（所有品牌先出 demo）；只有用户明说不用 demo 时写 `false` |

**音色以产品当前平台提示词为唯一来源**：skill 不覆盖、不设本地黑白名单、不筛配音性别。字幕、BGM 类别、画面、贴图与音效由平台提示词 `video_script_create` 指定。口播与 BGM 音量仍可由本地生产参数控制。平台提示词由用户维护，修改须单独授权。

QC 文档里只能靠人判断的定制要求（如「Dove-Hair 提到仿生氨基酸时换成分画面」「HC-逛逛 结尾箭头往左下角」）文案相关的写进该产品 config 的 `rules`（任务卡会列出来）；画面、贴图、音效相关的写进该产品在平台上的提示词 `video_script_create`（告诉用户去改）。

**范本库**：从该品牌近期脚本合集里每个产品挑几条客户接受过的，按 `gold/qingyang.json` 的格式建 `gold/<brand>.json`，每条写 `product` 和 `direction`。团队稿里有违规词的先按规则改干净再放进来。任务卡按产品和方向列范本，lint 拿它查开头撞车。

**加一个产品**（同品牌）：建 `config/<brand>/<key>.json`，在 `store_to_product` 加店铺映射，在 gold 里加几条该产品的范本，MCP `clipo-remix:get_product` 与 `clipo-remix:get_product_prompts` 确认能打开、有提示词、有切片。

**总排期里的品线**：在 `config/lines.json` 的 `lines` 加一条（品线名照总排期第一列写），写 `brand`、`products`、`line_doc`（产品总表「相关文档」那一列）。`overview.py` 靠它把品线对到品牌。

接完跑一遍：`overview`（确认品线对上了）→ `fetch_sources` → `parse_schedule`（确认店铺都映射上）→ MCP `clipo-remix:get_product` 与 `clipo-remix:get_product_prompts` 确认能打开、有提示词、有切片→ `brief_card.py --brief <一个>` 写一条 → `lint_copy` → 按 [mcp-flow.md](mcp-flow.md) 出 1 条 demo。
