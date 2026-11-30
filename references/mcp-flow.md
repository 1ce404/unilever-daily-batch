# Clipo Remix MCP 生产步骤

服务：`https://clipo-remix.tezign.com/mcp`。平台操作只用这里的工具；不写代码调 REST。工具做不到的记进 [mcp-gaps.md](mcp-gaps.md)。

## 异步规则

- 写工具只返回 id。按 id 读回到终态：`success` / `failed`。`pending` / `running` 只等，不重提。
- 提交前在 `$R/mcp/<brief_id>.json` 写意图：工具、参数摘要、条数、时间。返回后补上 id。续跑先读这份记录。
- 结果不确定（超时、断线）时先读回。读回找不到就停下报告，不重复提交。
- 读整批状态：`list_video_cuts(product_id, limit=100)` 读第 1–2 页（列表大致按时间倒序，新批次在前），按 `script_id` 过滤。不逐条调 `get_video_cut` 轮询；带草稿的 `get_video_cut` 每条只在出片后读一次。
- 提交是异步的：同品牌所有 brief 一轮全部提交，不等上一个完成。出片时间由平台决定，Agent 只负责轮询和推进下一步。
- `output_url`、`video_url`、`cover_url` 是现签地址，过期重读，不保存为长期链接。

## ② 写稿前读平台规则

| 工具 | 用法 |
|---|---|
| `get_product(product_id)` | 产品能打开、描述与切片标签计数（标签为 0 时画面会落空，告诉用户） |
| `get_product_prompts(product_id, "video_script_create")` | 原文存 `$R/platform/<key>-video_script_create.txt`，`brief_card.py` 读它 |
| `list_product_segments(product_id, tag)` / `search_video_segments` | 用户指定素材或限定候选池时才用；默认只写 `visual_tags` |

## ⑤⑥ 建脚本 → 生成 → 改写闸门 → 渲染 → 审核

1. **闸门**：`review_doc.py gate --brief <id> --stage demo|bulk`，exit 0 才继续。
2. **建脚本**（每个 brief 一条，demo 和量产共用）：
   - 取模板：`list_video_scripts(product_id)` 找本产品最近一条已出片脚本，`get_video_script` 读出 `config`、各段 `visual` / `sticker` / `sound_effects` 的配置写法。
   - `create_video_script(title, product_id)`，标题按 config `naming`。
   - `update_video_script(script_id, script)` 整份写：段数 = brief 段数；每段 `content` 逐字等于审过的文案，`ai_rewrite: true`，`visual.props.tags` = 该段 `visual_tags`（不带 query/score）；用户指定素材时才写 `material_segment_ids`；`vo_rewrite_prompt` 的「# 用户要求」写各段 `alt` 和禁用词。`config` 沿用模板，不改音色。
   - `get_video_script` 回读核对：段数一致、每段一字不差、每段开改写。不一致就停，报给用户。
3. **生成**：先报条数。`generate_video_cuts(script_id, quantity, add_compliance_watermark=true, compliance_watermark_position="bottom_right", compliance_watermark_mode=<config watermark.mode>)`。demo `quantity=1`；量产 = 排期数 − 已合格数。
4. **读回新 cut**：`list_video_cuts(product_id)` 按 `script_id` 过滤，比提交前多出的就是这批。
5. **改写闸门**：每条 `get_video_cut(cut_id, with_draft=true)`，按 `overlay` 轨 clip id `s<段>-<序>` 把同段字幕按序号用「，」拼回该段口播（不用「，」拼会把多句连成一句，误报短句超长），写进 `$R/mcp/rewrites.json`：`{cut_id: {"brief_id": ..., "texts": [每段全文]}}`。跑 `lint_copy.py --config $C --run $R --rewrites $R/mcp/rewrites.json`。被拦的 cut 不渲染，记驳回原因。
6. **改草稿（一次渲对）**：按品牌 config 一次改完，`update_video_cut(cut_id, draft)` 后 `get_video_cut(with_draft=true)` 回读：
   - 音量：`audio` 轨用 `bgm_volume`，`voiceover` 轨用 `voice_volume`，`sound_effects` 轨用 `sfx_volume`（产品 config 优先）。
   - BGM 分类：配了 `bgm_categories` 时从这些分类的 `list_background_music` 里换。
   - 禁用画面：`main` 轨素材描述命中 `banned_footage_words` 或在 `banned_footage_files` 里的，用同段标签下合格素材替换，时长不变。
   - 角标：`watermark.ai_only` 时「内容由AI生成」只盖 AI 镜头，位置右下角。
   - `no_confetti` 为真时删掉礼花贴图，只留结尾箭头。
   - `check_video_cut_assets` 有失效素材时先换。
7. **渲染**：`render_video_cut(cut_id)` → `get_render_job(job_id)` 到终态。失败只重提这一条。
8. **审核**：渲染成功的整批 `review_video_cuts(cut_ids)`，用 `list_video_cuts` 读 `review_status`，`get_video_cut` 读 `review.result` / `review.reason`。
9. **可交付** = 改写闸门通过 + 渲染成功 + `review.result == "pass"`。不够数回到第 3 步补缺口。

## ⑦ 交付

1. 当天一个品牌一个分组：`list_video_share_groups` 先找同名分组，没有才 `create_video_share_group(name)`。
2. 每 10 条一个分享：`create_video_share(cut_ids, title, group_id)`。标题按 config `naming`，单条改名用 `rename_share_video`。
3. 回读：`get_video_share` 核视频条数，`get_video_share_group` 核分享数。
4. 下载：用 `get_video_cut` 现签的 `output_url` 下载到 `本地交付/YYYYMMDD-品牌/`，核对文件数。
5. 换版本用 `update_video_share` 改清单；旧独立分享不撤回（撤回不在工具面上）。

## ④ AIGC 素材

- `generate_video_material(product_id, prompt, quantity, duration, ratio="9:16", generate_audio)` → `get_material_generation(job_id)` 或 `list_material_generations` 到终态。每条单独计费，先报条数。
- 成功后成为切片：`update_segments` 把标签整组换成「AI-MMDD-素材方向」并标 AI 生成；`list_segment_task_statuses` 等理解完成。
- 不合格的：`update_segments` 标审核不通过或过期，不进素材池（删除不在工具面上）。

## 平台共享数据（不在每日流程里）

`update_product`、`update_product_prompt`、`update_segments`、`create_effect_template`、`update_effect_template` 改的是团队共用数据。先说清改什么，用户同意再做；改前把原值存 `$R/backup/`，改后读回核对。

[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md
