# 新增 AIGC 素材

只在用户明确需要或脚本配置后出现实际缺口时使用。内容口径读平台 `material_generation`，素材审核结果读平台；本技能不维护品牌 QC 条目、人物词表或固定素材配比。

清扬使用 [qingyang-production.md](qingyang-production.md) 的已确认制作约定：先静帧人审，再 CR 原创虚拟人像登记及 Seedance 2.5-r2v，动态另审；不使用下述通用默认 flash 替换用户指定模型。素材池数量和倍速按清扬约定及对应任务最新指令。

1. 按受影响 brief／段落列用途、目标标签、条数、时长、模型和提示词，沿用已有授权。人物静帧先审、指定模型或素材差异等本次明确要求照原话执行；没有这类要求不额外增加静帧关卡。
2. 模型目录工具已下线，按下文 [模型档位](#模型档位) 与当前工具契约选择；默认 `doubao-seedance-2-5-flash-261115`、显式 `resolution="720p"`。模型、参考图与分辨率冲突时列可用搭配，不擅换模型重提。MiniMax 只在用户点名时用，不调用旧模型查询。
3. 写 prompt 前本轮读 `get_product_prompts(product_id,"material_generation")`。prompt ≤500 字，写该镜主体、动作、镜头与声音需求；`references` 按真实工具契约给当次可读地址，不拿旧现签地址或占位对象键提交。
4. `generate_video_material(product_id,prompt,references,quantity,duration,ratio,resolution,generate_audio,model)`，quantity 1～5；有口播覆盖素材原声时 `generate_audio=false`，无口播且要原声时 true。按已确认数量分批，不自动多生。
5. 保存 `job_ids`，`get_material_generations(job_ids)` 批量读到终态。返回 `items` 与 `missing`；每行含 id／status／error／product_id／object_url，以及可空的 `segment_id / segment`。成功已转存、登记切片并完成一次理解；无需再自动全量 `understand_segments`，只有实际理解失败才补跑失败项。
6. 直接用行上的 `segment_id / segment` 保存任务与切片对应；segment 包含 id／name／tags／review／review_reason／duration_ms／width／height／video_url／cover_url。历史任务未返回对应切片时，才按产品切片列表的生成时间、ai_generated 与时长认领，不能从任务 id 推造或按邻近项猜 id。同产品一次一批。核目标标签，必要时 `update_segments(...,tags=[目标标签],tag_mode="add",ai_generated=true)` 保留其他标签。业务标签用「AI-MMDD-素材方向」，产品标签面不存在时按已有授权补必要标签，不擅改共享产品口径。
7. 本地在 brief 的 `new_aigc_tags / new_aigc_segment_ids` 记录本次新增范围（现有素材不写入），再给切片列表、素材、用途、标签与平台状态，等用户素材人审。按 [presentation.md](presentation.md) 用 object_url 或 segment.video_url 展示视频，segment.cover_url 作封面；没有摘要时只写实际已知信息。新素材确认后再进入 demo，现有素材不因为标签以 AI 开头就重做一次生成与人审。

脚本水印用 `config.compliance_watermark`，默认遵循当前口径／用户要求，不用旧生成参数。用户点名仅生成素材就到此结束，不顺手生产混剪。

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
