# 新增 AIGC 素材

只在用户明确需要或脚本配置后出现实际缺口时使用。内容口径读平台 `material_generation`，素材审核结果读平台；本技能不维护品牌 QC 条目、人物词表或固定素材配比。

清扬使用 [qingyang-production.md](qingyang-production.md) 的已确认制作约定：先静帧人审，再 CR 原创虚拟人像登记及 Seedance 2.5-r2v，动态另审；不使用下述通用默认 flash 替换用户指定模型。素材池数量和倍速按清扬约定及对应任务最新指令。

1. 按受影响 brief／段落列用途、目标标签、条数、时长、模型和提示词，沿用已有授权。人物静帧先审、指定模型或素材差异等本次明确要求照原话执行；没有这类要求不额外增加静帧关卡。
2. 模型目录工具已下线，按下文 [模型档位](#模型档位) 与当前工具契约选择；默认 `doubao-seedance-2-5-flash-261115`、显式 `resolution="720p"`。模型、参考图与分辨率冲突时列可用搭配，不擅换模型重提。MiniMax 只在用户点名时用，不调用旧模型查询。
3. 写 prompt 前本轮读 `get_product_prompts(product_id,"material_generation")`。prompt ≤500 字，写该镜主体、动作、镜头与声音需求；`references` 按真实工具契约给当次可读地址，不拿旧现签地址或占位对象键提交。
4. `generate_video_material(product_id,prompt,references,quantity,duration,ratio,resolution,generate_audio,model)`，quantity 1～5；有口播覆盖素材原声时 `generate_audio=false`，无口播且要原声时 true。按已确认数量分批，不自动多生。
5. 保存 `job_ids`，`get_material_generations(job_ids)` 批量读到终态。成功已转存、登记切片并完成一次理解；无需再自动全量 `understand_segments`，只有实际理解失败才补跑失败项。
6. 用当前产品切片列表认领真实新增素材；同产品一次一批，记录任务与切片对应。不从任务 id 推造 segment id。核目标标签，必要时 `update_segments(...,tags=[目标标签],tag_mode="add",ai_generated=true)` 保留其他标签。业务标签用「AI-MMDD-素材方向」，产品标签面不存在时按已有授权补必要标签，不擅改共享产品口径。
7. 本地在 brief 的 `new_aigc_tags / new_aigc_segment_ids` 记录本次新增范围（现有素材不写入），再给切片列表、素材、用途、标签与平台状态，等用户素材人审；新素材确认后再进入 demo。现有素材不因为标签以 AI 开头就重做一次生成与人审。

脚本水印用 `config.compliance_watermark`，默认遵循当前口径／用户要求，不用旧生成参数。用户点名仅生成素材就到此结束，不顺手生产混剪。

失败只处理受影响项，生成重提会再次计费；结果不明先查。需要超出本次素材数量或授权范围时先报告具体缺口，不通过放宽审核结果凑数。

## 模型档位

来源为本次 video-remix 的创作分册；工具或厂商有更新时按实际参数错误处理，不猜档位，也不以一次报错自动改换厂商。

| model | resolution | duration（整数秒） | 参考素材 |
|---|---|---|---|
| doubao-seedance-2-5-flash-261115（默认） | 480p／720p | 4～10 | 图≤9、视频≤3；参考生至少有图／视频，不收音频 |
| doubao-seedance-2-5-260628 | 480p／720p／1080p | 4～10 | 同上；1080p 为10bit H.265 |
| happywan | 480p／720p／1080p | 2～45 | 图≤9、视频≤3、音频≤3，可只给音频 |
| minimax-video-h3-highspeed（用户点名才用） | 480p／768p | 4～15 | 支持参考生及音频，按本轮契约提交 |

references[] 是 `{url,kind}`，kind=image／video／audio，使用本次现签且在生成期间可读的完整 https 地址；不要与 generate_image 的对象键引用混用。表外模型不硬套参数，说明支持范围。素材比例按当前脚本画布，声音开关按是否用素材原声。
