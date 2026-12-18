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
2. 按产品口径配置规格、封面、字幕、音色、BGM、贴图、水印及发布文案。用产品的工作空间筛选[可见资源](platform.md#资源与试听)，随机选分类时读到分类名或文件夹 id 即可。分段音效、花字、分屏、[无口播时长与转场](platform.md#时长与转场)按已确认需求设置。
3. `update_video_script` 整份替换。以最新 `get_video_script` 返回为底，保留所有既有字段，只改指定部分。尤其要保留各段完整的 `visual`、`duration_seconds`、`transition` 和旧版效果。见[脚本字段](platform.md#脚本字段先文案后配置)。
4. 回读确认本次字段真实保存、既有字段没被写丢；配置发现文案也需修改则先交该脚本文案确认。`get_video_script_visual_counts` 重读后只列真实缺料，不自动补料或降条件。写入丢键应修正，不能把写入失败称为已配置。
5. 给脚本页与简明配置摘要，点明无口播时长、首镜和段内转场、音效、贴图、[花字播放方式](platform.md#花字播放与模板字段)和分屏分别用在哪些段；水印、音色或资源缺口等待定项一并交回，**停下等配置放行**。不以“已经核过”代替用户确认，也不增加本地 QC 标准或机器通过结论。

配置确认是在脚本人审后，不能后移到 demo，也不扩展 brief。纯配置改动只重交配置；文案与画面条件改动重交该份脚本，再核相关配置。已有明确覆盖当前对象与版本的授权不重复询问。

本地将回读的 `title / product_id / script_id / video / config / vo_rewrite_prompt` 和分段同步到 brief，正文存 `segments[].text`（或原始 `content`），`visual` 与分段设置也保留；`visual_count` 为读到的数量，null 表示数不出而非 0。`approve` 记录文案确认，`approve-config` 记录配置确认，均保留用户原话；两个凭据独立，配置改动不使已确认文案自动失效。旧版本的合并确认不自动伪造成两次确认，续做先核原话是否已覆盖当前配置，已覆盖时沿用同一授权记录。

## demo：只交本次混剪列表 ⏸

前置是对应脚本文案与配置分别已获放行、需要的新素材已获人审且实际入库，并获准做 demo。Clipo AI 候选先按 [AIGC 流程](aigc-production.md) 选择、approve，再查到真实 segment_id；待选视频不算可用素材。同一候选的选择确认可沿用为对应切片的人审，不因入库重问。本地可用 `review_doc.py gate --stage demo --brief <id>` 检查人审记录；它不做内容 QC。

1. `generate_video_cuts(script_id, quantity=1)`，配置含水印均取脚本自身 `config`，保存 `job_id`。
2. 用 `get_video_cut_generation(job_id)` 查到终态，再分页读 `list_video_cut_generation_cuts(job_id,skip,limit)`。若第 1 条组装失败，按下节[原序号补做](#补齐本批混剪)，实际拿到 demo 的 `cut_id` 后再交回。正文取 `get_video_cut` 的 `voiceover_rewrite`，需要时间轴时才加 `with_draft=true`。
3. 给本次任务的混剪列表：`https://clipo-remix.tezign.com/dashboard/products/materials/cut-generations/{job_id}?product={product_id}`，标 brief、1／目标条数与「待你确认」，停下等待用户在平台预览后回对话确认。

支持 GEA `clipo-ui` 时可按 [presentation.md](presentation.md) 嵌入本次任务页，仍保留文字与页面链接。未渲染 demo 没有成片地址，不为展示播放器启动渲染。

**到这里结束 demo，不调用渲染、成片 AI 审核、分享或分享分组，不生成下载地址。** `output_status=pending`、尚无平台审核结论均为正常；用户看列表的人审不是 `review_video_cuts`。目标只有 1 条也先等这次确认。

用户明确点名要 demo 成片文件时，只按授权导出该条；未要求分享就不建分享，且不因此跳过 demo 人审或触发量产。明确不用 demo／共用代表样按原话保留适用范围；本地跳过 demo 须同时写 `demo_first=false` 与 `demo_skip_instruction` 原话，不能只改布尔值。

生成任务与 demo cut id 记为 `job_id / demo_cut_ids`，demo 确认绑定这些实际对象；同脚本同配置重出后也须确认新的 demo。继续生产前核当前脚本版本与已确认内容／配置一致。用户确认后可用 `review_doc.py approve-demo --brief <id> --by 用户 --note "<原话>"` 记录。demo 不满意时按 [返工流程](rework.md#demo-不满意重做) 先记录问题、核删除范围及授权，再处理旧批次、改原脚本重出；不把旧版或被排除的 demo 计入目标。

## 补齐本批混剪

demo 通过并获准量产后，逐份 brief 核对脚本版本、任务与目标。**先补做失败序号，再按剩余缺口追加。** 单条 demo 失败也用原任务补做，只处理这一条。

1. 用 `get_video_cut_generation` 的 `generated_count / quantity` **查看进度**。任务即使是 `failed`，已成功的混剪仍可用。`cut_ids` 可能保留已删记录，按任务混剪列表分页去重，只计本批当前版本仍有效的 cut，含保留的 demo。
2. 任务落定后**按原序号补做**。逐条读 `issues[].position / code / message`。排除原因后，用 `continue_video_cut_generation(job_id, retry_positions=[...])` 只补本次范围内的失败序号，序号从 1 起。成功后插回原位，累计目标不变。`[]` 会补全部失败项，没有待补项时跳过调用。同因反复失败按[返工流程](rework.md#交付数量与进度)处理。
3. 重新查任务和列表，**按剩余缺口追加**。已无待补序号且仍不足目标时才用 `continue_video_cut_generation(job_id, quantity=本轮追加数)`。追加会增加累计目标，无法修复旧序号。每次只传一种参数，两个都省略会默认追加 1 条。
4. 每轮查到终态再**核对版本与结果**，重算缺口。补做按当前脚本重新组装，脚本版本已变或原任务已删时，按[返工流程](rework.md)处理，避免把两版混入同批。原任务在途、结果不明或已达目标时不追加。

例如目标 10 条，任务目标也为 10，已落库 8 条，第 3、7 条失败。只传 `retry_positions=[3,7]`，成功后总数仍为 10。若只做过 1 条成功的 demo，则追加 9 条。AHC 目标 15 条保留 1 条 demo，可先追加 10 条，齐后再加 4 条。[平台上限](platform.md#任务批次与状态)不改变业务拆分。

**本次确认范围内所有 brief 达到各自目标、任务均已落定、所需 demo 通过或被明确跳过后，才统一交付。** 用户明确分批交付或仅做混剪时按点名范围执行。

## 整批齐备后统一交付

在已有授权范围内顺序执行，不逐动作重复确认；明确暂停与范围限制按用户原话。

1. 按 brief／脚本／任务定本批目标清单，复用当前草稿已成功的导出；其余 `render_video_cuts(cut_ids,idempotency_key=本批本版稳定键)` → `get_render_jobs(job_ids)` 整批读到终态。每批 id 不超过 100。
2. 只将已渲染成功的成片 `review_video_cuts(cut_ids)`，用任务列表的 `ai_review_status / ai_review_result / ai_review_reason` 或 `get_video_cut().review` 读取结论。排队不算 pass；标准、原因与判定以平台为准。
3. **此时才按当前版本平台 pass 数计算交付缺口**。渲染失败只处理失败项；审核调用失败无判定，可按原任务状态恢复；reject 按平台原因处理。只修复／补位受影响项，新增项再渲染审核，不重做整批、不自动重走 demo。重复同因失败两次或补量后 pass 仍不增长就停下报告，变更共享口径或扩大预算须有相应授权。
4. 各 brief 达可交付目标后建分享，只纳入当前版本平台 pass 成片。默认每个 brief 一份（通常 10 条，AHC 15 条，余量单份）。清扬如按排期一行制作多稿，按已确认的归档范围合并交付，保留各方向的原文件名和序号。分享名用 `common.delivery_name` 或品牌 `delivery_naming`。
5. 单稿 `create_video_share` 带真实 `product_id / script_id`。同一产品的多稿合并交付用该产品的 `product_id` 和核准的 `cut_ids`，回读实际清单。清扬每日从各产品的「视频交付」处理这些分享。需要分组时，按[分享与分组](delivery.md#分享与分组)在对应工作空间查找或创建。
6. `get_video_share` 核视频清单与条数。另有分组分享时，用 `get_video_share_group` 核成员。从 Remix 回读实际 `share_url`；清扬每日交回下文 DAM 日期目录链接。用户要求本地文件且环境可下载时，从当前分享／渲染结果取现签地址，下载到约定目录（默认 `本地交付/YYYYMMDD-品牌/`），核文件数；无本地能力就交真实链接与状态，不声称已存到用户电脑。

回复按 brief 给「混剪完成／目标、可交付／目标」、阻塞原因、分享链接；已分享与已下载分开报。部分交付明确范围。用户要发布标题／话题或抖音分发码时，再按 [delivery.md](delivery.md) 读取或生成；文案草稿生成成功不等于已保存，分发批次已创建不等于码已就绪。普通分享不自动触发这两条支线。

### 清扬成片同步到 DAM

清扬每日交付按 [清扬每日 DAM 入库与分享](dam-delivery.md#清扬每日-dam-入库与分享) 从 Remix 交付页同步。同步完成后在 DAM 对照最新排期，交回核对结果和可复制的日期目录分享文本。

## 恢复与进度

保留 brief → 产品／脚本版本 → 生成任务／cut → 渲染任务／分享的对应关系。缺 id 时用 `list_video_cut_generations` 按脚本或产品定位本批，两者都给时脚本优先，再分页读任务混剪；范围不清就问范围，不猜 id、不从头生产。

进度查询只读：素材阶段分候选生成、待用户选择与入库状态，混剪阶段报实际已生成／目标、demo 确认状态、在途、失败序号与剩余缺口；交付阶段再报渲染、平台审核、分享、下载。异步生产按 [轮询规则](platform.md#异步轮询) 查齐本轮所有 id，单纯问进度只查状态，不因此启动生产或做候选入库决定。没有后台任务凭据，不声称正在后台持续处理。
