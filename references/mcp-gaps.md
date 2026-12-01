# Clipo Remix MCP 改造需求（归档）

2026-11-30 把 skill 的平台脚本全部改成 MCP 后，只读实测 `tools/list`（61 个工具）与 `clipo-remix:get_video_cut` / `clipo-remix:get_video_script` 返回，发现以下缺口。按影响排序。补上后更新 [mcp-flow.md](mcp-flow.md) 并删掉对应条目。

| # | 缺口 | 现在的绕法 | 影响 | 需要的改造 |
|---|---|---|---|---|
| 1 | 没有生成任务查询。`clipo-remix:generate_video_cuts` 异步提交后，没有 `get_video_cut_generation` 读 `status`、`generated_count`、`cut_ids` | `clipo-remix:list_video_cuts` 按 `script_id` 过滤，比提交前多出的算这批 | 失败原因（如 `voiceover_rewrite_failed`）读不到；分不清在跑、失败、还是没提交成功 | 加 `get_video_cut_generation(job_id)`，返回状态、进度、`cut_ids`、错误码 |
| 2 | 没有在原生成任务上续生成（REST 有 `/video-cut-generations/{id}/continue`） | 对同一脚本再调 `clipo-remix:generate_video_cuts` | 一个 brief 在平台上出现多条任务，量产与补位难对账 | 加 `continue_video_cut_generation(job_id, quantity)` |
| 3 | `clipo-remix:get_video_cut` 不返回 `random_result`（每条改写口播 `vo_rewrite`、实际音色 `tts_speaker_id`） | 按 `overlay` 轨 `s<段>-<序>` 字幕拼回口播 | 字幕切句会丢标点与语气词，改写闸门可能误判；实际音色无法留档 | `clipo-remix:get_video_cut` 返回 `random_result.vo_rewrite`（按段）和 `tts_speaker_id` |
| 4 | 没有 AI 建脚本提交（REST `POST /video-script-generations`）；只有 `clipo-remix:get_video_script_generation` | 复制同产品最近脚本的 `config` 与段配置，Agent 整份写 | 平台不再按 `video_script_create` 自动配画面、BGM、贴图、音效；新产品没有可复制的模板 | 加 `create_video_script_generation(product_id, requirement)` |
| 5 | `clipo-remix:render_video_cut` 没有 `idempotency_key` | 提交前记意图，结果不确定时先读 `clipo-remix:get_video_cut` 再决定 | 异步超时后重试可能重复渲染、重复计费 | 支持 `idempotency_key`，同键返回同一 job |
| 6 | `clipo-remix:list_video_cuts` 不能按 `script_id` / 生成任务筛选，也不能按一批 id 查 | 按产品翻页，本地过滤 | 列表大致按时间倒序，新批次在第 1–2 页；回查旧批次要翻 15–17 页 | 加 `script_id`、`generation_id`、`cut_ids` 筛选 |
| 7 | 没有删除脚本、删除切片、撤回分享 | 建稿核对失败只停下报告；不合格 AI 切片标不通过 | 平台上留下废脚本与废切片 | 加删除脚本；删除切片与撤回分享按团队授权开放 |
| 8 | 没有切片上传（REST `/storage/upload-tokens` + `POST /products/{id}/segments`） | 不支持把 AIGC 源视频切三镜后登记 | 人物 AIGC「一条一套独立源」流程跑不了，只能用整条素材 | 加上传与登记切片 |
| 9 | 改写原文只能从完整草稿取。`get_video_cut(with_draft=true)` 每条约 27KB；不带草稿只有约 0.8KB（2026-11-30 实测） | 每条 cut 只在出片后读一次草稿，拼回改写；状态轮询只用 `clipo-remix:list_video_cuts`（每条约 0.5KB，新批次在第 1–2 页） | 不影响出片时间（生成、渲染、审核都是平台异步）；370 条批次读草稿约 10MB，占 Agent 上下文 | 同 #3：`clipo-remix:get_video_cut` 不带草稿也返回 `vo_rewrite`；或按 `cut_ids` 批量返回改写原文 |

[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md
