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
7. 用户明确选择后，按决定分批调用 `decide_material_generations(job_ids,decision)`，每批最多 50 个真实任务 id。保留项用 approve，完整选择范围内其余待选项用 dismiss。只处理成功且待选的候选，不猜测未表态的范围。核对 items 的 id、status、approval_status，结果不明先查原任务，已决定的不重复提交。
8. 对保留项继续 `get_material_generations`，直到 **status=success 且 segment_id 非空** 才报告入库完成。此时已转存、登记并完成一次理解，无需再全量 `understand_segments`，只有实际理解失败才补跑失败项。直接保存 job_id → segment_id／segment；segment 含 id／kind／name／tags／review／review_reason／duration_ms／width／height／video_url／cover_url。历史已入库任务确无映射时，才用产品切片列表、生成时间、ai_generated 与时长核实，仍不能从任务 id 推造或按邻近项猜 id。已放弃、失败、待选或入库在途的候选不计入可用素材。
9. 逐条核对 `segment.tags` 与脚本所需的画面标签。业务标签沿用「AI-MMDD-素材方向」。缺少的标签先核产品字典，未登记时按授权新增，再[给选中的切片补标签](product-tags.md#给切片补标签)，保留 `ai_generated=true`。挂回脚本后回查该段画面数，分别说明已入库和可供本段使用的数量。

交回切片列表、用途、实际标签与平台状态。brief 的 `new_aigc_tags / new_aigc_segment_ids` 只记录本次选中且实际入库的范围。候选选择原话可沿用为对应切片的人审，未获人审的外部新增素材仍须确认。素材确认不替代配置或 demo 放行。已有素材不因标签以 AI 开头就重新生成或人审。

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

只在用户需要封面、贴图或参考图时生图。单次生图不改库存时沿用用户的请求，清扬静帧与动态人审仍分别保留。生图没有单独的产品提示词类别，`material_generation` 用于视频素材。

1. 用 `generate_image` **提交任务**，返回 job_ids、pending、model 和 size。每次提交都会独立生成并计费，查进度只用查询工具。prompt 最多 2000 字，size 按宽x高填写，默认 720x1280，output_format 选 png 或 jpeg，watermark 按用户要求。默认模型 `doubao-seedream-5-5-261028`，快速档 `doubao-seedream-5-0-flash-260915`。
2. **查图时**按[异步轮询](platform.md#异步轮询)查 `get_image_generations(job_ids)`，单张也传数组。按 id 核对 items 与 missing，逐项读 status、prompt、size 和 error。在途和失败时 images 为空，只有 success 且有图才交回 `images[].url` 和实际宽高。地址过期重查原 id，单条也可用 `get_image_generation(generation_id)`。
3. **展示结果时**按[媒体展示](presentation.md)交图。GEA 需要看画面时用 `readImageByUrl`，单张最多 1 MiB，无法读取就说明，不凭提示词猜画面。图片不会自动加入产品库，用户要求入库时按[切片登记](platform.md#登记图片与视频切片)处理。

**生图和视频使用不同的参考图参数。** 生图 references 最多 10 个受管对象键，取自已有生图结果的 `images[].object_key`。附件、封面链接和 https 地址不能直接填，缺对象键时说明限制。视频素材的 references 仍用上节的 `{url,kind}`。

| 失败阶段 | 处理 |
|---|---|
| 提交未受理 | `image_generation_not_configured` 查配置，`invalid_object_key` 核对象键，`invalid_arguments` 修参数 |
| 任务失败 | `image_generation_rejected` 核提示词、尺寸、格式与审核原因。`image_generation_operation_failed` 为上游失败或等待超过 3 分钟，`image_generation_empty_result` 为未回图，`storage_*` 为转存失败。只报告对应任务的实际原因，不盲目重提 |

只分析已有图片或视频时，按[视觉理解](platform.md#切片预览与视觉理解)只读处理，不改标签或审核。
