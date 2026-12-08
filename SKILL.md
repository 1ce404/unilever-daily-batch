---
name: unilever-daily-batch
description: 联合利华（清扬、力士、AHC、HC、多芬、力士沐浴）千川与逛逛混剪视频的批量生产流程。它读取飞书排期、拆分 brief、写分镜脚本并提交人审，通过 Clipo Remix MCP 建脚本、生成成片、渲染、审核与交付，含 AIGC 素材补镜与返工。用户提到联合华利各品牌的日常批量出片、要看当天排期、审完稿子开始生产、查看生产进度或返工已交付成片时使用。
---

# 联合利华批量混剪

**文案由 Agent 写，成片由平台剪。** 本地脚本只管飞书排期、写稿上下文、文案门禁和人审记录；平台操作全部走 Clipo Remix MCP。文案事实只来自 `config/`。

## 开工检查

- [ ] `python3 -I scripts/sync_skill.py --apply` 更新到 GitHub main，重读本文件。检测到本地改动时停止；在途任务不中途换版本
- [ ] MCP 可达：调 `clipo-remix:list_workspaces`。调不通就停，报给用户，不改用代码调接口
- [ ] 力士批量先读 [lux-production-qc.md](references/lux-production-qc.md)，阈值读 `config/quality/lux.json`

依赖：Python 3.9+（只用标准库）、`lark-cli`（读飞书文档，需先登录）、Clipo Remix MCP、ffmpeg（成片技术检查）。

在 skill 目录运行 `python3 -I scripts/<x>.py`。`$R` = `runs/YYYYMMDD`，`$C` = 品牌 key（`qingyang` `lux` `ahc` `hc` `dove` `luxpc`）。

品牌速查：清扬 `MMDD-Bxx`（2x / huxi / selenium，飞书日排期）· 力士 `Lxx`（jingyou / spray / mist，`daily_quota`）· AHC `Axx`（周排期，每结构 15 条）· HC `Hxx` / 多芬 `Dxx` / 力士沐浴 `Pxx`（每批问用户）。产品配置在 `config/<品牌>/<key>.json`，平台产品 id 是 `clipo_product_id`；开工前先看 `open_questions`。

## 流程

```
① 看排期 → ② 写脚本 → ③ 人审 ⏸ → ④ AIGC 静帧 → 人审 ⏸ → 图生视频素材 → 人审 ⏸ → ⑤ 1 条 demo → 人审 ⏸ → ⑥ 量产 → ⑦ 交付
```

每步调哪个 MCP 工具、参数形状见 [mcp-flow.md](references/mcp-flow.md)。

**① 看排期**：`overview.py --run $R --date YYYY-MM-DD` 报今天各品线条数。用户要做时跑 `fetch_sources.py`、`parse_schedule.py --date ...` 拆出 brief。HC、多芬、力士沐浴的产品和条数先问用户。

**② 写脚本**
- `clipo-remix:get_product_prompts(video_script_create)` 原文存 `$R/platform/<key>-video_script_create.txt`，再跑 `brief_card.py`。
- 照任务卡写各段：`role` / `title` / `text` / `alt` / `visual_tags`。写法见 [writing.md](references/writing.md)。
- 热梗写进 `keep_terms`。写完跑 `lint_copy.py`，错误清零。

**③ 脚本人审 ⏸**：`review_doc.py render` 出待审稿，停下等。用户通过后 `review_doc.py approve --brief <id> --by 用户 --note "<原话>"`；飞书审完用 `sync --doc <链接>`。

**④ AIGC 素材**（`visual_tags` 有「AI」开头标签时）：每个拟生成的AI视频分镜先产出对应静帧，等用户确认人物、场景与痛点表达后，再用已确认静帧图生视频，随后提交素材人审。静帧未审不提交动态生成，静帧通过不代替动态人审。已有明确确认的静帧可沿用，不重复要求确认；只重做用户点名的序号，保留其他已认可素材。批量生产的每个AI分镜按交付数量扩池，最低配比与差异标准见 [aigc-standards.md](references/aigc-standards.md)。标签统一「AI-MMDD-素材方向」，报静帧与视频条数后执行。清扬活人感写法见其中「清扬自然简洁AI镜头」；静帧审批、图生视频与风险处理见 [aigc-production.md](references/aigc-production.md#静帧先行用户2026-12-03)。

**⑤ demo ⏸**：`review_doc.py gate --stage demo` 通过才建脚本、出 1 条。通过后 `review_doc.py approve-demo`。已确认demo续产与多段CTA换源，按 [rework.md](references/rework.md#已确认demo续产与cta多段换源2026-12-02) 执行。只有用户明说「不用 demo」才写 `"demo_first": false` 并记原话。

**⑥ 量产**：一稿交付几条按产品排期和用户需求确定，8条、10条、15条都可；1:10只是常见规划值，不是下限或固定倍率。单稿需求超过15条时，先问用户是否增加脚本；已有明确选择不重复问。单稿交付绝不超过20条，超出必须拆稿。`review_doc.py gate --stage bulk` 通过后，同稿只补交付缺口，已合格demo计入交付数，不双倍产。产品实拍的跨成片换源与组合核对见 [writing.md](references/writing.md#6-每句配什么画面)。

**⑦ 交付**：清扬成片命名严格按config的delivery_video_naming，内容方向/细分取分类表对应栏，产品机制按当前任务，关键词取实际文案；分享与本地一致。按 [qc-rules.md 的交付闸门](references/qc-rules.md#交付闸门)逐条打勾；当天一个品牌一个分组，每 10 条一个分享，回读条数；下载到 `本地交付/YYYYMMDD-品牌/`。

回复用户：每个 brief 的可交付数 / 排期数、驳回原因、本地目录；最后一段写链接，分组在前，每行「链接名：链接」。返工见 [rework.md](references/rework.md)。

## 提速

- 同品牌多个 brief 并行建脚本、并行提交；读状态整批读。
- **一次渲对**：渲染前把音量、禁用画面替换、角标改进同一份草稿，一次 `clipo-remix:update_video_cut`，一次回读。
- 改写闸门、禁用画面不过的 cut 不渲染、不送审，直接补位。
- demo 算在总数里；用户一次授权的范围不重复问。
- 回复只写实数、阻塞点和下一步。已出片、审核通过、已分享、已下载分开报，不猜完成时间。

## 铁律

1. **人审节点**：脚本、AIGC 静帧、动态素材、demo。每项分别记录用户原话；静帧审批按素材计划保存，Agent 不自己标通过，`gate` 不过不提交。
2. **花钱前报数**：生成成片或素材前先报品牌、brief、条数，不超过缺口。
3. **事实只来自 config 和当天资料**：平台改写违规按驳回处理。
4. **不改共享配置和素材**：产品、素材、提示词、客户文档未经授权不改；授权后改前备份到 `$R/backup/`，改后回读。
5. **平台操作只用 MCP**：不写代码调接口。做不到时记进 [mcp-gaps.md](references/mcp-gaps.md)，报给用户，不绕路。
6. **不加脚本**：`scripts/` 只有 8 个文件，测试锁定名单。新需求先用 MCP 和现有命令解决；确需新增先问用户。
7. **一个品牌一天只由一个会话写入**。
8. **规则只写一处**：卡审词进 `references/review-blocks/` 或 config，写法进 config，AIGC 进 aigc-standards，客户认可的脚本进 `gold/`。本文件只放流程和铁律。

## 参考文件

| 文件 | 什么时候读 |
|---|---|
| [mcp-flow.md](references/mcp-flow.md) | 每一步的 MCP 工具与参数，脚本 JSON 结构 |
| [qc-rules.md](references/qc-rules.md) | 交付闸门、四层检查、规则归属 |
| [writing.md](references/writing.md) | 写分镜脚本 |
| [lux-production-qc.md](references/lux-production-qc.md) | 力士批量 |
| [aigc-standards.md](references/aigc-standards.md) | 写 AIGC 提示词 |
| [aigc-production.md](references/aigc-production.md) | 生成与绑定 AIGC 素材 |
| [rework.md](references/rework.md) | 返工、直接交付 |
| [new-brand.md](references/new-brand.md) | 接入新品牌或新产品 |
| [mcp-gaps.md](references/mcp-gaps.md) | MCP 缺什么、怎么绕 |
