# Clipo Remix 生产流程

阶段、停点与授权按 [技能入口](../SKILL.md)，参数摘要见 [platform.md](platform.md)。下文工具名不含环境前缀，以本轮实际工具定义为准。平台操作只用 MCP。

## 脚本：brief 确认后直接建稿

1. 按当前产品读取 `get_product` 与 `get_product_prompts(product_id, prompt_type="video_script_create")` 全文；只在写稿时按需读团队脚本。空 `prompt` 表示未配口径，按工具缺省并说明；读取失败报告阻塞。
2. 按 [writing.md](writing.md) 写正文、分段和脚本级 `vo_rewrite_prompt`。用 `get_product().segment_tags` 及资源工具的真实返回填写画面、音色、字幕、BGM。建稿不先盘库存，也不把缺料当作不能写脚本的原因。
3. `create_video_script(product_id,title,video,config,vo_rewrite_prompt,segments)` **顶层一次交齐六个字段** → `get_video_script(script_id)` 回读保存结果，记录 brief → `script_id`。不强制先建空稿再更新。
4. 给完整脚本页链接与正文（简明分段或「段号／文案」表），等待对应脚本确认。技术参数留在平台脚本，用户要求时再展开。

对话改稿：`get_video_script` 读全量 → 只改指定内容及确受影响配置 → `update_video_script(script_id, title, product_id, video, config, vo_rewrite_prompt, segments)` 整份回写 → 回读。省略字段会恢复默认；沿用原 `script_id`。改完交该份最新版正文，其他脚本不重置。不新增本地 QC 表、固定阈值检查或循环自检关卡。

脚本配完用 `get_video_script_visual_counts(script_id)` 一次读取各段供给，缺料只列受影响段、标签和用途。用户要看具体画面或明确要求查库时再 `search_video_segments`。不自动降低条件、跨产品选片或补料。新 AIGC 见 [aigc-production.md](aigc-production.md)。

## demo：只交本次混剪列表 ⏸

前置是对应脚本已确认、需要的新素材已获人审，并获准做 demo。本地可用 `review_doc.py gate --stage demo --brief <id>` 检查人审记录；它不做内容 QC。

1. `generate_video_cuts(script_id, quantity=1)`，配置含水印均取脚本自身 `config`，保存 `job_id`。
2. 用 `get_video_cut_generation(job_id)` 查询到终态；分页 `list_video_cut_generation_cuts(job_id,skip,limit)` 回查实际落库 `cut_id`。需要正文用 `get_video_cut` 的 `voiceover_rewrite`，需要时间轴才加 `with_draft=true`。
3. 给本次任务的混剪列表：`https://clipo-remix.tezign.com/dashboard/products/materials/cut-generations/{job_id}?product={product_id}`，标 brief、1／目标条数与「待你确认」，停下等待用户在平台预览后回对话确认。

**到这里结束 demo，不调用渲染、成片 AI 审核、分享或分享分组，不生成下载地址。** `output_status=pending`、尚无平台审核结论均为正常；用户看列表的人审不是 `review_video_cuts`。目标只有 1 条也先等这次确认。

用户明确点名要 demo 成片文件时，只按授权导出该条；未要求分享就不建分享，且不因此跳过 demo 人审或触发量产。明确不用 demo／共用代表样按原话保留适用范围；本地跳过 demo 须同时写 `demo_first=false` 与 `demo_skip_instruction` 原话，不能只改布尔值。

本地在交脚本人审前将回读的 `product_id / script_id / video / config / vo_rewrite_prompt` 和分段正文同步到该 brief（正文用 `segments[].text`，画面配置也保留）；完整原文可另存 `platform_script`。生成任务与 demo cut id 记为 `job_id / demo_cut_ids`。继续生产前核平台版本与已确认内容一致，外部改动交回对应脚本，不混用旧确认。用户确认后可用 `review_doc.py approve-demo --brief <id> --by 用户 --note "<原话>"` 记录；修改只重做受影响 demo，被排除的旧 demo 不计目标。

## 补齐本批混剪

用户通过 demo 并授权继续本批后：

- 缺口 = 各 brief 目标 − **当前脚本版本、本批有效落库且去重的 `cut_id` 数**，包括保留的 demo。不要按审核通过数计算混剪缺口；不要累计旧批次、已删除、排除或旧版结果。
- 复用对应且已落定的任务：`continue_video_cut_generation(job_id,quantity=本轮追加数)`；参数是追加条数，不是目标总数。先核脚本版本，改稿后的旧 cut 不混入新版目标。
- 生成一轮全有全无、共享 600 秒预算；**每轮最多 10 条**，任务轮次与默认 10／AHC 15 条 brief 拆分无关。AHC 15 条保留 1 条 demo，先补 10 再补 4。
- 每轮用生成状态和任务混剪列表回读实际结果，轮次落定才补下一轮。在途不重提，缺几条补几条。

**本次确认交付范围内所有 brief 都达到自己的混剪目标、生成任务均已落定、所需 demo 人审通过或被明确跳过，才进入下节。** 不能第一份 brief 齐就先渲染；用户明确分批交付或仅做混剪时按点名范围执行。

## 整批齐备后统一交付

在已有授权范围内顺序执行，不逐动作重复确认；明确暂停与范围限制按用户原话。

1. 按 brief／脚本／任务定本批目标清单，复用当前草稿已成功的导出；其余 `render_video_cuts(cut_ids,idempotency_key=本批本版稳定键)` → `get_render_jobs(job_ids)` 整批读到终态。每批 id 不超过 100。
2. 只将已渲染成功的成片 `review_video_cuts(cut_ids)`，用任务列表的 `ai_review_status / ai_review_result / ai_review_reason` 或 `get_video_cut().review` 读取结论。排队不算 pass；标准、原因与判定以平台为准。
3. **此时才按当前版本平台 pass 数计算交付缺口**。渲染失败只处理失败项；审核调用失败无判定，可按原任务状态恢复；reject 按平台原因处理。只修复／补位受影响项，新增项再渲染审核，不重做整批、不自动重走 demo。重复同因失败两次或补量后 pass 仍不增长就停下报告，变更共享口径或扩大预算须有相应授权。
4. 各 brief 达可交付目标后建分享，只纳入当前版本平台 pass 成片。默认每个 brief 一份（通常 10 条，AHC 15 条，余量单份），用户指定其他交付分包时遵照约定。分享名用 `common.delivery_name` 或品牌 `delivery_naming`，不因 API 每轮 10 条重拆业务 brief。
5. 同品牌当天分组先 `list_video_share_groups` 找已有，没有再 `create_video_share_group`；分享 `create_video_share` 带真实 `product_id / script_id` 归属及 `group_id`。更新分组清单先读全量再整份交回，保留本次范围外成员。demo 不预建空分组。
6. `get_video_share` 核视频清单与条数，`get_video_share_group` 核成员；回读的 `share_url` 才是交付链接。用户要求本地文件且环境可下载时，从当前分享／渲染结果取现签地址，下载到约定目录（默认 `本地交付/YYYYMMDD-品牌/`），核文件数；无本地能力就交真实链接与状态，不声称已存到用户电脑。

回复按 brief 给「混剪完成／目标、可交付／目标」、阻塞原因、分享链接；已分享与已下载分开报。部分交付明确范围。

## 恢复与进度

保留 brief → 产品／脚本版本 → 生成任务／cut → 渲染任务／分享的对应关系。缺 id 时 `list_video_cut_generations(product_id,script_id)` 定位本批，再分页读任务混剪；范围不清就问范围，不猜 id、不从头生产。

进度查询只读：混剪阶段报已生成、目标、demo 待确认／已确认、在途与缺口；交付阶段再报渲染、平台审核、分享、下载。每次异步查询间隔 5 秒，无变化逐步延至 30 秒；不在一段执行脚本里循环阻塞。没有后台任务凭据，不声称正在后台持续处理。
