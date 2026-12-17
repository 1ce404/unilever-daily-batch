# Clipo Remix 生产流程

阶段、停点与授权按 [技能入口](../SKILL.md)，参数摘要见 [platform.md](platform.md)。下文工具名不含环境前缀，以本轮实际工具定义为准。平台操作只用 MCP。

## 脚本文案：brief 确认后直接建稿 ⏸

一个 brief 一份脚本，脚本数不按视频出片条数增加。GEA 已知工具名与入参时可直调，需要 schema 才按 [工具加载](platform.md#工具加载) 点名，显式 load 后下一步调用；同会话已加载不重载。建文案时不查音色／BGM 等资源工具。

1. 读取 `get_product` 和本轮 `get_product_prompts(product_id,prompt_type="video_script_create")` 全文，只在写稿时按需读团队参考。空 prompt 与读取失败分开处理。产品 `segment_tags` 中已登记且 count 为 0 的标签也可用于脚本，不因当前缺料改方向。
2. 按 [writing.md](writing.md) 写标题、语言、各段纯文案与画面条件：`id / type / content / ai_rewrite / visual`。`visual` 用当前产品真实标签，一段一个。此时不查音色、BGM、字体等资源，不提前配成片规格；`vo_rewrite_prompt` 默认不填。
3. `create_video_script(product_id,title,config={language},segments)` 直接建有正文的初稿，`video` 和其他 config 走工具缺省；不是先建空壳。`product_id` 为必填真实产品 id。`get_video_script` 回读一次，记录 brief → `script_id`，再 `get_video_script_visual_counts` 读各段画面数量，只报数，缺料不挡脚本。
4. 给每份脚本页链接和四列表 **段／文案／画面／画面数量**；时长依据用一行说明，秒数、字数不加进表头。偏差／疑问简短说明，不加 QC 对照表或循环自检关卡，停下等对应脚本人审。

用户明确点名改稿即授权修改：`get_video_script` 读全量 → 只改指定内容 → `update_video_script` 整份回写 → 回读一次 → 交该份最新版。沿用原 id，用户要改多少轮都可以，不宣称有编辑次数／版本额度。其他已确认脚本保留。

## 配置规格与资源：文案确认后再做 ⏸

1. 文案与画面条件获用户放行后，重读当前脚本及本轮 `video_script_create`；本地可用 `review_doc.py gate --stage config --brief <id>` 核记录。
2. 按当前口径与明确要求配 `video`、封面、字幕开关／样式、BGM、TTS、贴图、水印、发布文案，以及分段 `sticker / sound_effects / remotion_effects / tts / split_screen / show_subtitle`；花字 `remotion_effects.props.play_mode` 支持 segment／once，按需求选择并保留，字段含义见 [platform.md](platform.md#花字播放与模板字段)。资源全部取真实返回；分类／文件夹随机只读 catalogs／folders，到此即停，只有点名 id 或需要模板规格才翻条目。音色只用 `search_tts_voices`，详见 [platform.md](platform.md#资源与试听)。
3. `update_video_script(script_id,title,product_id,video,config,segments,vo_rewrite_prompt)` 是整份替换：六字段中原有值带全，未填写的 `vo_rewrite_prompt` 不自行编写。每段 `visual` 的 `mode / props / arrangement_mode` 与既有分段设置原样保留，只改本次要求的字段；旧 `effect` 也不能因整体回写被意外清掉。遗漏产品 id 报 422，遗漏其他配置可能恢复缺省。
4. 回读确认本次字段真实保存、既有字段没被写丢；配置发现文案也需修改则先交该脚本文案确认。`get_video_script_visual_counts` 重读后只列真实缺料，不自动补料或降条件。写入丢键应修正，不能把写入失败称为已配置。
5. 给脚本页与简明配置摘要，点明分段音效／贴图／花字／分屏等落在哪些段；水印、音色或资源缺口等待定项一并交回，**停下等配置放行**。不以“已经核过”代替用户确认，也不增加本地 QC 标准或机器通过结论。

配置确认是在脚本人审后，不能后移到 demo，也不扩展 brief。纯配置改动只重交配置；文案与画面条件改动重交该份脚本，再核相关配置。已有明确覆盖当前对象与版本的授权不重复询问。

本地将回读的 `title / product_id / script_id / video / config / vo_rewrite_prompt` 和分段同步到 brief，正文存 `segments[].text`（或原始 `content`），`visual` 与分段设置也保留；`visual_count` 为读到的数量，null 表示数不出而非 0。`approve` 记录文案确认，`approve-config` 记录配置确认，均保留用户原话；两个凭据独立，配置改动不使已确认文案自动失效。旧版本的合并确认不自动伪造成两次确认，续做先核原话是否已覆盖当前配置，已覆盖时沿用同一授权记录。

## demo：只交本次混剪列表 ⏸

前置是对应脚本文案与配置分别已获放行、需要的新素材已获人审且实际入库，并获准做 demo。Clipo AI 候选先按 [AIGC 流程](aigc-production.md) 选择、approve，再查到真实 segment_id；待选视频不算可用素材。同一候选的选择确认可沿用为对应切片的人审，不因入库重问。本地可用 `review_doc.py gate --stage demo --brief <id>` 检查人审记录；它不做内容 QC。

1. `generate_video_cuts(script_id, quantity=1)`，配置含水印均取脚本自身 `config`，保存 `job_id`。
2. 用 `get_video_cut_generation(job_id)` 查询到终态；分页 `list_video_cut_generation_cuts(job_id,skip,limit)` 回查实际落库 `cut_id`。需要正文用 `get_video_cut` 的 `voiceover_rewrite`，需要时间轴才加 `with_draft=true`。
3. 给本次任务的混剪列表：`https://clipo-remix.tezign.com/dashboard/products/materials/cut-generations/{job_id}?product={product_id}`，标 brief、1／目标条数与「待你确认」，停下等待用户在平台预览后回对话确认。

支持 GEA `clipo-ui` 时可按 [presentation.md](presentation.md) 嵌入本次任务页，仍保留文字与页面链接。未渲染 demo 没有成片地址，不为展示播放器启动渲染。

**到这里结束 demo，不调用渲染、成片 AI 审核、分享或分享分组，不生成下载地址。** `output_status=pending`、尚无平台审核结论均为正常；用户看列表的人审不是 `review_video_cuts`。目标只有 1 条也先等这次确认。

用户明确点名要 demo 成片文件时，只按授权导出该条；未要求分享就不建分享，且不因此跳过 demo 人审或触发量产。明确不用 demo／共用代表样按原话保留适用范围；本地跳过 demo 须同时写 `demo_first=false` 与 `demo_skip_instruction` 原话，不能只改布尔值。

生成任务与 demo cut id 记为 `job_id / demo_cut_ids`，demo 确认绑定这些实际对象；同脚本同配置重出后也须确认新的 demo。继续生产前核当前脚本版本与已确认内容／配置一致。用户确认后可用 `review_doc.py approve-demo --brief <id> --by 用户 --note "<原话>"` 记录。demo 不满意时按 [返工流程](rework.md#demo-不满意重做) 先记录问题、核删除范围及授权，再处理旧批次、改原脚本重出；不把旧版或被排除的 demo 计入目标。

## 补齐本批混剪

用户通过 demo 并授权继续本批后：

- 缺口 = 各 brief 目标 − **当前脚本版本、本批有效落库且去重的 `cut_id` 数**，包括保留的 demo。不要按审核通过数计算混剪缺口；不要累计旧批次、已删除、排除或旧版结果。
- 复用对应且已落定的任务：`continue_video_cut_generation(job_id,quantity=本轮追加数)`；参数是追加条数，不是目标总数。已删除的任务不能续产，须用 `generate_video_cuts` 新建。先核脚本版本，改稿后的旧 cut 不混入新版目标。
- 生成一轮全有全无、共享 600 秒预算；**每轮最多 10 条**，任务轮次与默认 10／AHC 15 条 brief 拆分无关。AHC 15 条保留 1 条 demo，先补 10 再补 4。
- 每轮用生成状态和任务混剪列表回读实际结果，轮次落定才补下一轮。在途不重提，缺几条补几条。

**本次确认交付范围内所有 brief 都达到自己的混剪目标、生成任务均已落定、所需 demo 人审通过或被明确跳过，才进入下节。** 不能第一份 brief 齐就先渲染；用户明确分批交付或仅做混剪时按点名范围执行。

## 整批齐备后统一交付

在已有授权范围内顺序执行，不逐动作重复确认；明确暂停与范围限制按用户原话。

1. 按 brief／脚本／任务定本批目标清单，复用当前草稿已成功的导出；其余 `render_video_cuts(cut_ids,idempotency_key=本批本版稳定键)` → `get_render_jobs(job_ids)` 整批读到终态。每批 id 不超过 100。
2. 只将已渲染成功的成片 `review_video_cuts(cut_ids)`，用任务列表的 `ai_review_status / ai_review_result / ai_review_reason` 或 `get_video_cut().review` 读取结论。排队不算 pass；标准、原因与判定以平台为准。
3. **此时才按当前版本平台 pass 数计算交付缺口**。渲染失败只处理失败项；审核调用失败无判定，可按原任务状态恢复；reject 按平台原因处理。只修复／补位受影响项，新增项再渲染审核，不重做整批、不自动重走 demo。重复同因失败两次或补量后 pass 仍不增长就停下报告，变更共享口径或扩大预算须有相应授权。
4. 各 brief 达可交付目标后建分享，只纳入当前版本平台 pass 成片。默认每个 brief 一份（通常 10 条，AHC 15 条，余量单份）。清扬如按排期一行制作多稿，按已确认的归档范围合并交付，保留各方向的原文件名和序号。分享名用 `common.delivery_name` 或品牌 `delivery_naming`，不因 API 每轮 10 条重拆业务 brief。
5. 单稿 `create_video_share` 带真实 `product_id / script_id`。同一产品的多稿合并交付用该产品的 `product_id` 和核准的 `cut_ids`，回读实际清单。清扬每日从各产品的「视频交付」处理这些分享。交付另有分组分享需求时，先用 `list_video_share_groups` 回查，缺少才用 `create_video_share_group`。更新分组成员前先读全量，保留本次范围外成员。
6. `get_video_share` 核视频清单与条数。另有分组分享时，用 `get_video_share_group` 核成员。从 Remix 回读实际 `share_url`；清扬每日交回下文 DAM 日期目录链接。用户要求本地文件且环境可下载时，从当前分享／渲染结果取现签地址，下载到约定目录（默认 `本地交付/YYYYMMDD-品牌/`），核文件数；无本地能力就交真实链接与状态，不声称已存到用户电脑。

回复按 brief 给「混剪完成／目标、可交付／目标」、阻塞原因、分享链接；已分享与已下载分开报。部分交付明确范围。用户要发布标题／话题或抖音分发码时，再按 [delivery.md](delivery.md) 读取或生成；文案草稿生成成功不等于已保存，分发批次已创建不等于码已就绪。普通分享不自动触发这两条支线。

### 清扬成片同步到 DAM

清扬每日交付按 [清扬每日 DAM 入库与分享](dam-delivery.md#清扬每日-dam-入库与分享) 从 Remix 交付页同步。同步完成后在 DAM 对照最新排期，交回核对结果和可复制的日期目录分享文本。

## 恢复与进度

保留 brief → 产品／脚本版本 → 生成任务／cut → 渲染任务／分享的对应关系。缺 id 时 `list_video_cut_generations(product_id,script_id)` 定位本批，再分页读任务混剪；范围不清就问范围，不猜 id、不从头生产。

进度查询只读：素材阶段分候选生成、待用户选择与入库状态，混剪阶段报已生成、目标、demo 待确认／已确认、在途与缺口；交付阶段再报渲染、平台审核、分享、下载。异步生产按 [轮询规则](platform.md#异步轮询) 查齐本轮所有 id，单纯问进度只查状态，不因此启动生产或做候选入库决定。没有后台任务凭据，不声称正在后台持续处理。
