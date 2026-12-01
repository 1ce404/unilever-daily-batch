# Clipo Remix MCP 改造需求

2026-11-30 起平台操作全部改走 MCP，实测 `tools/list` 61 个工具与 `get_video_cut` / `get_video_script` / `list_video_cuts` 返回，确认以下缺口仍在。按影响排序。补上后更新 [mcp-flow.md](mcp-flow.md) 并删掉对应条目。

| # | 缺口 | 实测 | 现在的绕法 | 影响 | 需要的改造 |
|---|---|---|---|---|---|
| 1 | 没有生成任务查询 | `generate_video_cuts` 只回 job id，没有对应读回工具 | `clipo-remix:list_video_cuts` 按 `script_id` 过滤，比提交前多出的算这批 | 失败原因（如 `voiceover_rewrite_failed`）读不到；分不清在跑、失败，还是没提交成功 | 加 `get_video_cut_generation(job_id)`，返回状态、进度、`cut_ids`、错误码 |
| 2 | 没有在原生成任务上续生成（REST 有 `/video-cut-generations/{id}/continue`） | — | 对同一脚本再调 `generate_video_cuts` | 一个 brief 在平台上出现多条任务，量产与补位难对账 | 加 `continue_video_cut_generation(job_id, quantity)` |
| 3 | `get_video_cut` 不带草稿只回 `clip_count`，不回每条改写口播和实际音色 | 实测：带草稿每条约 27KB，不带草稿约 0.8KB，字段只有 id / 状态 / 画幅 / `clip_count` | 按 `overlay` 轨 `s<段>-<序>` 字幕拼回口播 | 字幕切句丢标点与语气词，改写闸门可能误判；实际音色无法留档 | `get_video_cut` 返回 `random_result.vo_rewrite`（按段）和 `tts_speaker_id` |
| 4 | 没有 AI 建脚本提交（REST 有 `POST /video-script-generations`） | 只有 `get_video_script_generation`，没有对应的创建工具 | 复制同产品最近脚本的 `config` 与段配置，Agent 整份写 | 平台不再按 `video_script_create` 自动配画面、BGM、贴图、音效；新产品没有可复制的模板 | 加 `create_video_script_generation(product_id, requirement)` |
| 5 | `render_video_cut` 没有 `idempotency_key` | 参数只有 `cut_id` / `codec` / `quality` / `spec` | 提交前记意图，结果不确定时先读 `get_video_cut` 再决定 | 异步超时后重试可能重复渲染、重复计费 | 支持 `idempotency_key`，同键返回同一 job |
| 6 | `list_video_cuts` 只能按 `product_id` 和 `has_output` 筛选 | 实测参数只有 skip / limit / product_id / has_output | 按产品翻页，本地过滤 | 列表按 `updated_at` 倒序，新批次在第 1–2 页；回查旧批次要翻 15–17 页 | 加 `script_id`、`generation_id`、`cut_ids` 筛选 |
| 7 | 没有删除脚本、删除切片、删除成片、撤回分享 | 工具表里都没有 | 建稿核对失败只停下报告；不合格 AI 切片标不通过 | 平台上留下废脚本与废切片 | 加删除脚本与成片；删除切片、撤回分享按团队授权开放 |
| 8 | 没有切片上传（REST `/storage/upload-tokens` + `POST /products/{id}/segments`） | — | 不支持把 AIGC 源视频切三镜后登记 | 人物 AIGC「一条一套独立源」流程跑不了，只能用整条素材 | 加上传与登记切片 |

不改也能跑：以上每条都有绕法，主链路（排期 → 写稿 → 人审 → 建脚本 → 生成 → 渲染 → 审核 → 交付）不依赖它们。

补上后最省事的三条是 #1 #3 #6：分别解决失败原因读不到、改写闸门要读 27KB 草稿、回查旧批次要翻十几页。

[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md
