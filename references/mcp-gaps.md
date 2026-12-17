# 工具能力与缺口处理

当前基线与契约见 [platform.md](platform.md)。GEA 知道确切操作名与入参即可 direct 调用，需要 schema 才点名 load、下一步调用；同会话已加载的工具不重载。Unknown tool／未加载不等于业务对象不存在。脚本内连接器与其他环境按其实际入口处理。

当前音色只按人设描述 `search_tts_voices`，已有试听优先用 sample_url，指定文字试听用 `generate_speech`；音色浏览、旧试听名、贴图描述搜索、模型目录、补切片封面工具已撤下，不在必读／加载清单中保留。贴图用分类或名称关键词，模型读 [AIGC 档位](aigc-production.md#模型档位)，补封面去后台。

当前可预览未上架／reject 切片：`list_product_segments(with_urls=true)`。特效模板已有 preview_url／preview_content_type 读口，组件 code 仍不可读。素材生成先回可预览候选，用户选择后已有 `decide_material_generations(approve/dismiss)` 确认入库或放弃；批准后继续回查 segment_id／segment，success 本身不能证明入库，不按时间猜待选任务对应切片。详见 [platform.md](platform.md) 与 [AIGC](aigc-production.md)。

公开图片／视频的只读理解已有 `understand_visual`，只返回文字，不改库存或审核。它与覆盖切片元数据的 `understand_segments` 分开使用，也不增加出片 QC；对话媒体展示见 [presentation.md](presentation.md)。

生成状态、同任务续生成、批量渲染、实际改写和音色字段均已有工具。新增 `delete_video_cut_generations` 会连带删成片，不能当作缺量或列表混乱的自动修复；授权与恢复见 [rework.md](rework.md#demo-不满意重做)。

AI 起草脚本已下线，Agent 自己写；脚本 product_id 必填，原有“缺了会落null”的记录不再适用。画面时长过滤参数不再生效，material_missing 不靠调时长参数修复。调整产品所属空间、资源库／字幕样式维护、撤回分享等本轮未提供的能力，按真实边界交后台处理。

分享层实际发布文案已有 `manage_share_publish_copy(read)` 读口，可异步生成草稿并用带 revision 的 save 保存；抖音分发码已有 `manage_share_distribution(preview/create/status)`，流程见 [delivery.md](delivery.md)。不要再写成“文案只能去分享页手改”或“没有分发码工具”。

GEA 的 searchTools(query) 不搜索连接器操作名；Unknown tool 先对照新版 video-remix 用法分册上的完整名字，不缩写为 list_segments 等自造名称。

发现缺口先核本轮定义，再记报错、受影响对象与下一步。不用代码调私有接口，不新增临时平台调用脚本。
