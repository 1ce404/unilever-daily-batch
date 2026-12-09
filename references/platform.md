# 平台字段与工具摘要

同步来源：[video-remix main](https://git.tezign.com/AI/gea-clipo-remix-ai/-/tree/main/agent/skills/video-remix)，基线提交 `8820750f8e25b3bdf486133188a4764e0eda9251`（2026-12-09）。本页只摘字段与组装方法，不复制其 QC、自检表或通用确认关卡；业务流程见 [mcp-flow.md](mcp-flow.md)。服务端变更后以本轮工具定义为准。

## 产品口径

`get_product_prompts(product_id,prompt_type)` 一次一类，目前可读五类：`video_script_create / material_generation / material_segment_tags / material_segment_review / video_cut_review`。

- 写／改／配置脚本前本轮读 `video_script_create` 全文，按当前口径选择段数、资源和配置。空 prompt 是没配口径，读取失败是阻塞，两者分开。
- 生成 AI 素材前读 `material_generation`；服务端不会自动把它拼进你提交的 prompt。
- `video_script_rewrite` 与 `publish_copy_generate` **不能读取**；不要放入必读清单、也不要假称已读。出片改写层自行消费前者，脚本级 `vo_rewrite_prompt` 另按本稿写。
- QC 标准与结论由平台维护。用户要求改平台口径时才 `update_product_prompt`；整份覆盖，先保留有依据的原文。不可读口径不能编造“原文备份”，缺原文时说明并取得所需内容。

## 平台脚本

`create_video_script` 与 `update_video_script` 的内容字段都在顶层：`title / product_id / video / config / vo_rewrite_prompt / segments`，不是嵌套 `script` 对象。更新是整份替换，先读全量，六项带全；漏 `product_id` 会清成 null。创建只回 id、标题、产品和段数，完整内容靠 `get_video_script`。

```json
{
  "product_id": "<真实产品id>",
  "title": "<品牌命名>",
  "video": {"aspect_ratio":"9:16","fps":30,"width":1080,"height":1920},
  "config": {
    "language":"中文","subtitle_enabled":true,"shot_interval":3,"edit_type":"zoom_black_bg",
    "tts":{"volume":1,"speech_rate":1.4,"voices":[{"id":"<实际voice_type>","platform":"<实际platform>","voice_type":"<实际voice_type>","config":{}}]}
  },
  "vo_rewrite_prompt":"按本稿卖点与各段预算改措辞，不新增事实、价格或场景。",
  "segments":[{"id":"1","type":"dubbing","content":"<纯口播正文>","ai_rewrite":true,
    "visual":{"mode":"material_segment","props":{"product_id":"<同一产品id>","tags":["<产品真实标签>"]}}}]
}
```

示例只展示形状，不能直接提交占位 id；时长、段数、音色、BGM、字幕等取本次需求与平台口径，不把示例变成默认模板。

- 脚本 `content` 只写纯文案，不手写 `【】 / [#...] / （停顿）` 等标记。成片 `voiceover_rewrite[].content` 中的高亮与念法标记是后端改写产物，读到原样理解，不据此删成片标记或倒改脚本。
- 一段一个画面标签；`visual.mode="material_segment"` 时 `props.product_id` 显式填本脚本产品，`tags` 只含该产品 `segment_tags` 的一个真实值。不要把两个卖点的两个标签并在一段，也不省产品去跨库选片。
- 默认画面按标签随机选；`query` 非空才向量检索，`score` 只在有 query 时生效。不为凑数自动降条件。用户明确点名才用 `material_segment_ids` + `props.segment_ids`，id 来自真实查询。
- `type` 用 `dubbing`（口播）或 `original`（无口播，时长随素材），不写未实现的 `digital_human`。
- 有口播必须有实际音色；全局 `config.tts.voices` 候选每片随机取一个，整片共用。分段点名用 `segments[].tts.voice`。火山音色须携带工具返回的 `config.resource_id`，其他平台按其返回写，不套火山参数。
- BGM：`{mode:"category",volume,props:{categories:[真实分类]}}` 或 `mode:"ids"` + `props.ids`。字幕只用 v2 的 `style_ids / font_ids`。资源值只取 `list_* / search_*` 真实返回；不设本地音色黑白名单，不自动覆盖产品当前配置。
- 水印只写 `config.compliance_watermark={enabled,mode,position}`；mode 为 `segments / global`，位置用工具枚举。按当前口径或本次明确要求配置，不再向生成工具传旧水印参数。
- 新花字用 `segments[].remotion_effects`，旧 `effect` 已弃用：`mode="folder"` + `props.folder_id`，或 `mode="ids"` + `props.ids`；`props.params` 必填。贴图／音效／花字只在需求或口径要求时配置。
- 发布文案只在用户需要时配置 `config.publish_copy={topic,language,tag_count,fixed_tags,optional_tags}`。固定标签数不超过总数、总候选数不少于总数；开启影响之后新生成成片，不能声称已补到历史视频。

## 任务与状态

| 用途 | 提交与回读 | 关键区别 |
|---|---|---|
| 生成 | `generate_video_cuts` → `get_video_cut_generation(job_id)` | 每轮全有全无，生成无幂等；业务每轮最多 10 条 |
| 同任务补量 | `continue_video_cut_generation(job_id,quantity)` | quantity 为追加数，先等任务 success／failed |
| 回查任务 | `list_video_cut_generations(product_id,script_id,skip,limit)` | 产品和脚本都必填，不用已下线的 `list_video_cuts` |
| 回查本批混剪 | `list_video_cut_generation_cuts(job_id,skip,limit)` | 分页去重；任务 cut_ids 可能还留已删除项，以实际列表为准 |
| 单条 | `get_video_cut(cut_id,with_draft)` | 可读 `voiceover_rewrite / tts_speaker_id / review / composition`，需要全时间轴才读 draft |
| 批量渲染 | `render_video_cuts(cut_ids,codec,quality,idempotency_key)` → `get_render_jobs(job_ids)` | 不用旧单条渲染工具；返回 jobs 与 failed 分开处理 |
| 平台审核 | `review_video_cuts(cut_ids)` → 任务列表或单条 review | 只收已导出；审核 status=success 且 result=pass 才计可交付 |
| AI 素材 | `generate_video_material` → `get_material_generations(job_ids)` | 单条也传 id 数组；成功已完成一次理解，按需补失败项 |

通用任务 `pending / running / success / failed`，渲染还可能 `queued / canceled`。成片 `output_status`、审核 `ai_review_status` 与生成任务状态分开；无审核结论不等于 reject。列表 limit 和单批 id 不超过 100；大结果只取本阶段需要字段。

渲染 `idempotency_key` 批量基键用 8～55 字符，同稿原样重试复用，改草稿必须换新键。无通用 get_job；提交结果不明先回查原对象，不能重放生成调用来找结果。素材失效在渲染的 failed 中返回，不再要求旧 `check_video_cut_assets`。

`update_video_cut(cut_id,draft)` 是整份替换时间轴，来源脚本由平台沿用，不额外塞 `script_id`；回修后必须重渲重审，旧导出不代表新稿。删除成片不可回滚，不能当作自动补量的清理步骤。

## 页面与地址

Host：`https://clipo-remix.tezign.com`。

| 交回 | 路径 |
|---|---|
| demo 本次任务列表 | `/dashboard/products/materials/cut-generations/{job_id}?product={product_id}` |
| 脚本页 | `/dashboard/products/materials/scripts/{script_id}?product={product_id}` |
| 单条编辑器 | `/cut/{cut_id}` |
| 切片列表 | `/dashboard/products/materials?product={product_id}` |
| 分享／分组 | 使用 `get_video_share / get_video_share_group` 读回的 `share_url` |

`share_url` 是长期页面地址，可用于交付；媒体 `video_url / output_url / object_url / download_url` 为短时效现签地址，过期重读原工具或按工具契约重签，不当永久链接存进脚本。页面上的“审核”触发平台成片 AI 审核，用户看 demo 后把意见回到对话即可。
