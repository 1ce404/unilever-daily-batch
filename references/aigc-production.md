# 新增 AIGC 素材

只在用户明确需要或脚本配置后出现实际缺口时使用。内容口径读平台 `material_generation`，素材审核结果读平台；本技能不维护品牌 QC 条目、人物词表或固定素材配比。

清扬使用 [qingyang-production.md](qingyang-production.md) 的已确认制作约定：先静帧人审，再 CR 原创虚拟人像登记及 Seedance 2.5-r2v，动态另审；不使用下述通用默认 flash 替换用户指定模型。素材池数量和倍速按清扬约定及对应任务最新指令。

下列候选确认链路用于 Clipo 的 `generate_video_material` 任务。外部 CR 产物仍按清扬约定人审后登记，不把 CR task_id 当作 Clipo job_id 交给 `decide_material_generations`。

1. 按受影响 brief／段落列用途、目标标签、条数、时长、模型和提示词，沿用已有授权。人物静帧先审、指定模型或素材差异等本次明确要求照原话执行；没有这类要求不额外增加静帧关卡。
2. 模型目录工具已下线，按下文 [模型档位](#模型档位) 与当前工具契约选择；默认 `doubao-seedance-2-5-flash-261115`、显式 `resolution="720p"`。模型、参考图与分辨率冲突时列可用搭配，不擅换模型重提。MiniMax 只在用户点名时用，不调用旧模型查询。
3. 写 prompt 前本轮读 `get_product_prompts(product_id,"material_generation")`。prompt ≤500 字，写该镜主体、动作、镜头与声音需求；`references` 按真实工具契约给当次可读地址，不拿旧现签地址或占位对象键提交。
4. `generate_video_material(product_id,prompt,references,quantity,duration,ratio,resolution,generate_audio,model)`，quantity 1～5；有口播覆盖素材原声时 `generate_audio=false`，无口播且要原声时 true。按已确认数量分批，不自动多生。
5. 保存本轮全部 `job_ids`，按 [异步轮询](platform.md#异步轮询) 用 `get_material_generations(job_ids)` 查到每个任务生成终态，对齐 `items / missing`，失败项逐条报 error，在途不重复提交。每行含 id／status／approval_status／error／product_id／object_url，以及可空的 `segment_id / segment`。**success 且 approval_status=pending 只表示候选视频可预览，尚未入库**；不能因此说已进切片列表，也不能用历史切片列表猜对应 id。
6. 查齐本轮后，把所有成功的待选候选按 1、2、3 编号，保存序号与真实 job_id 的对应，按 [presentation.md](presentation.md) 展示 object_url，并附用途与各候选实际状态，请用户选择保留哪些。此时 segment_id、标签或平台审核未返回就不编写。生成授权不自动等于候选通过；已有同对象同版本的明确选择可沿用，不重复问。
7. 用户明确选择后，对保留项 `decide_material_generations(job_ids=[选中的真实任务id],decision="approve")`；在本轮完整选择范围内，其余待选项用 decision="dismiss" 放弃。只处理已生成、待确认的候选；选择范围不清时不擅自弃用。返回 items 含 id／status／approval_status，提交成功不等于切片已落地。结果不明先查询原任务，已确认或放弃的不重复决定。
8. 对保留项继续 `get_material_generations`，直到 **status=success 且 segment_id 非空** 才报告入库完成。此时已转存、登记并完成一次理解，无需再全量 `understand_segments`，只有实际理解失败才补跑失败项。直接保存 job_id → segment_id／segment；segment 含 id／name／tags／review／review_reason／duration_ms／width／height／video_url／cover_url。历史已入库任务确无映射时，才用产品切片列表、生成时间、ai_generated 与时长核实，仍不能从任务 id 推造或按邻近项猜 id。已放弃、失败、待选或入库在途的候选不计入可用素材。
9. 核入库项的目标标签，必要时 `update_segments(...,tags=[目标标签],tag_mode="add",ai_generated=true)` 保留其他标签。业务标签用「AI-MMDD-素材方向」，产品标签面不存在时按已有授权补必要标签，不擅改共享产品口径。给切片列表与真实用途、标签、平台状态；本地仅在 brief 的 `new_aigc_tags / new_aigc_segment_ids` 记录本次选中且实际入库的范围。候选选择原话绑定到对应切片，可沿用记录素材人审，不因入库重问；未曾获人审的外部新增素材仍须确认。素材确认不替代配置或 demo 放行，现有素材不因为标签以 AI 开头就重做生成与人审。

脚本水印用 `config.compliance_watermark`，默认遵循当前口径／用户要求，不用旧生成参数。用户点名仅生成素材时，完成候选交回、用户选择、入库回查与切片链接后结束，不接脚本、混剪或渲染。

失败只处理受影响项，生成重提会创建新任务；结果不明先查。需要超出本次素材数量或授权范围时先报告具体缺口，不通过放宽审核结果凑数。

## 模型档位

来源为本次 video-remix 的创作分册；工具或厂商有更新时按实际参数错误处理，不猜档位，也不以一次报错自动改换厂商。

| model | resolution | duration（整数秒） | 参考素材 |
|---|---|---|---|
| doubao-seedance-2-5-flash-261115（默认） | 480p／720p | 4～10 | 图≤9、视频≤3；参考生至少有图／视频，不收音频 |
| doubao-seedance-2-5-260628 | 480p／720p／1080p | 4～10 | 同上；1080p 为10bit H.265 |
| happywan | 480p／720p／1080p | 2～45 | 图≤9、视频≤3、音频≤3，可只给音频 |
| minimax-video-h3-highspeed（用户点名才用） | 480p／768p | 4～15 | 支持参考生及音频，按本轮契约提交 |

references[] 是 `{url,kind}`，kind=image／video／audio，使用本次现签且在生成期间可读的完整 https 地址；不要与 generate_image 的对象键引用混用。表外模型不硬套参数，说明支持范围。素材比例按当前脚本画布，声音开关按是否用素材原声。

## 按需生图与参考图

用户要封面、贴图或生成参考图时使用 `generate_image`，不把生成图当产品实拍或直接作为视频切片。按已明确的用途、数量与本轮契约调用；单次生图不改已有库存时可直接做，不另加确认停点。清扬已约定的静帧／动态人审仍分别保留；只要文案或混剪列表时不额外生图。

- prompt≤2000字；size 用宽x高，常用竖屏720x1280／1080x1920；output_format 为 png／jpeg，watermark 按当前明确要求。
- 模型取工具实际枚举：默认 `doubao-seedream-5-5-261028`，需要更快时可选 `doubao-seedream-5-0-flash-260915`，不从 Agent 的对话模型名称推断生图或视频生成模型。
- 生图 references 是本服务管理的**对象键数组**（≤10），可用已有 generate_image 返回的 images[].object_key；不是 https 地址，切片 cover_url 不能直接填。用户附件不自动变成受管对象键，缺可用入口就说明缺口，不猜键或伪称已上传。
- 视频素材的 references 仍是 `{url,kind}`，与生图的对象键数组分开，不能互换。
- 回读 id、images[].url／object_key／width／height；地址过期用 `get_image_generation(generation_id)` 取新地址，不把它当永久链接。图片是否可见按真实读取范围说明，不凭 prompt 反推生成结果。
- 生图没有对应的产品提示词类别，不拿 material_generation 套它；视频素材仍在写 prompt 前读该类平台口径。

给用户看图按 [presentation.md](presentation.md) 展示本轮 images[].url。用户要分析公开图片或视频时，用 [understand_visual](platform.md#切片预览与视觉理解) 只读理解；不为此改切片标签、重新送审核或新增自动质检。
