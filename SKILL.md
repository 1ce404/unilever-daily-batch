---
name: unilever-daily-batch
description: 联合利华（清扬、力士、AHC、HC、多芬、力士沐浴）千川 / 逛逛混剪视频批量生产。看排期 → 写脚本 → 人审 →（要 AIGC 素材时）生成素材 → 人审 → 每个脚本出 1 条 demo → 人审 → 量产 → 交付链接并下载。用户说「跑今天的排期」「清扬今天的脚本」「力士今天的」「做 11.4 的」「审完了，开始生产」「看下今天生产结果」「今天到哪了」「联合利华批量视频」时使用。
---

# 联合利华批量混剪

**文案由 Agent 写，成片由平台剪。** 本地脚本只管飞书排期、写稿上下文、文案门禁和人审记录；**平台操作全部用 Clipo Remix MCP**（`https://clipo-remix.tezign.com/mcp`），每步调哪个工具见 [mcp-flow.md](references/mcp-flow.md)。音色只由产品平台提示词决定，skill 不覆盖、不设名单。文案事实只来自 `config/`。在技能目录运行 `python3 -I scripts/<x>.py`。`$R` = `runs/YYYYMMDD`，`$C` = 品牌 key（`qingyang` `lux` `ahc` `hc` `dove` `luxpc`）。

品牌速查：清扬 `MMDD-Bxx`（2x / huxi / selenium，飞书日排期）· 力士 `Lxx`（jingyou / spray / mist，`daily_quota`）· AHC `Axx`（周排期，每结构 15 条）· HC `Hxx` / 多芬 `Dxx` / 力士沐浴 `Pxx`（每批问用户）。产品配置在 `config/<品牌>/<key>.json`，平台产品 id 是 `clipo_product_id`；开工前先看 `open_questions`。

## 开工

1. 跑 `sync_skill.py --apply`，在原目录更新到 GitHub main 后重读本文件。检测到本地改动时停止。在途任务不中途换版本。
2. 确认 MCP 可用：调 `list_workspaces`。调不通就停，报给用户，不改用代码调接口。
3. LUX 批量先读 [lux-production-qc.md](references/lux-production-qc.md)，阈值在 `config/quality/lux.json`。

## MCP 是异步的

- 写工具只返回任务或对象 id。按 id 读回到 `success` / `failed` 才算结束。
- `pending` / `running` 只等，不重提。超时或结果不确定时先读回，读不到就停下报告，不重复提交（会重复扣费）。
- 每次提交前在 `$R/mcp/<brief_id>.json` 记意图（工具、条数、时间），返回后补 id。续跑先读这份记录。
- 一轮只调一次 `list_video_cuts(product_id)` 读整批状态，按 `script_id` 过滤；不逐条轮询。在途 ≤5 条 10 秒一轮，其余 30 秒。

## 流程（用户 11-22）

```
① 看排期 → ② 写脚本 → ③ 人审 ⏸ → ④ AIGC 素材（要用才做）→ 人审 ⏸ → ⑤ 1 条 demo → 人审 ⏸ → ⑥ 量产 → ⑦ 交付
```

**① 看排期**：`overview.py --run $R --date YYYY-MM-DD` 只报今天各品线条数。用户要做时跑 `fetch_sources.py`、`parse_schedule.py --date ...` 拆出 brief。HC、多芬、力士沐浴的产品和条数先问用户。

**② 写脚本**
- MCP `get_product_prompts(video_script_create)` 把原文存到 `$R/platform/<key>-video_script_create.txt`，再跑 `brief_card.py`。照任务卡写 `segments`：`role` / `title` / `text` / `alt` / `visual_tags`。写法见 [writing.md](references/writing.md)。
- 每段写 `visual_tags`，默认标签下全部素材随机。用户明确指定才用 `search_video_segments` 固定素材或限定候选池。开头切片可重复。
- 热梗写进 `keep_terms`。写完跑 `lint_copy.py`，错误清零。

**③ 脚本人审 ⏸**：`review_doc.py render` 出待审稿给用户，停下等。用户通过后 `review_doc.py approve --brief <id> --by 用户 --note "<原话>"`；飞书审完用 `sync --doc <链接>`。

**④ AIGC 素材**（`visual_tags` 有「AI」开头标签时）：写生成计划，标签统一「AI-MMDD-素材方向」；报条数后 `generate_video_material`，轮询 `get_material_generation`；`update_segments` 换成场景标签并标 AI；把切片地址给用户看 ⏸；通过后 `review_doc.py approve-aigc`。标准见 [aigc-standards.md](references/aigc-standards.md)。

**⑤ demo ⏸**：`review_doc.py gate --stage demo` 通过才建脚本、出 1 条，按 mcp-flow 走完改写闸门、渲染、审核，`create_video_share` 发给用户。通过后 `review_doc.py approve-demo`。只有用户明说「不用 demo」才写 `"demo_first": false` 并记原话。

**⑥ 量产**：`review_doc.py gate --stage bulk` 通过后，在同一脚本上 `generate_video_cuts`，条数 = 排期数 − 已合格数。缺几条补几条，不双倍产。

**⑦ 交付**：按 [qc-rules.md](references/qc-rules.md) 过交付闸门；当天一个品牌建一个分组，每 10 条一个分享，回读条数；用 `output_url` 下载到 `本地交付/YYYYMMDD-品牌/`。

回复用户：每个 brief 的可交付数 / 排期数、驳回原因、本地目录；最后一个代码块写链接，分组在前，每行「链接名：链接」。返工见 [rework.md](references/rework.md)。

## 提速

- 同品牌多个 brief 并行建脚本、并行提交；读状态整批读。
- **一次渲对**：渲染前把音量、禁用画面替换、角标改进同一份草稿，一次 `update_video_cut`，一次 `get_video_cut` 回读。
- 改写闸门、禁用画面不过的 cut 不渲染、不送审，直接补位。
- demo 算在总数里；用户一次授权的范围不重复问。
- 回复只写实数、阻塞点和下一步。已出片、审核通过、已分享、已下载分开报，不猜完成时间。

## 铁律

1. **三道人审**：脚本、AIGC 素材、demo。每道都要用户原话；Agent 不自己标通过，`gate` 不过不提交。
2. **花钱前报数**：`generate_video_cuts` / `generate_video_material` 提交前先报品牌、brief、条数，不超过缺口。
3. **事实只来自 config 和当天资料**：平台改写违规按驳回处理。
4. **不改共享配置和素材**：产品、素材、提示词、客户文档未经授权不改；授权后改前备份到 `$R/backup/`，改后回读。
5. **平台操作只用 MCP**：不写代码调接口。MCP 做不到时记进 [mcp-gaps.md](references/mcp-gaps.md)，报给用户，不绕路。
6. **不加脚本**：`scripts/` 只有 8 个文件，测试锁定名单。新需求先用 MCP 和现有命令解决；确需新增先问用户。
7. **一个品牌一天只由一个会话写入**。
8. **规则只写一处**：卡审词进 `references/review-blocks/` 或 config，写法进 config，AIGC 进 aigc-standards，客户认可的脚本进 `gold/`。本文件只放流程和铁律。
