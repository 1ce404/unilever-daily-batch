# 工具能力与缺口处理

当前基线与契约见 [platform.md](platform.md)。GEA direct 工具先点名加载、下一步调用，Unknown tool／未加载不等于业务对象不存在。脚本内连接器与其他环境按其实际入口处理。

当前音色只按人设描述 `search_tts_voices`，试听用 `generate_speech`；音色浏览、旧试听名、贴图描述搜索、模型目录、补切片封面工具已撤下，不在必读／加载清单中保留。贴图用分类或名称关键词，模型读 [AIGC 档位](aigc-production.md#模型档位)，补封面去后台。

生成状态、同任务续生成、批量渲染、实际改写和音色字段均已有工具。新增 `delete_video_cut_generations` 会连带删成片，不能当作缺量或列表混乱的自动修复；授权与恢复见 [rework.md](rework.md#demo-不满意重做)。

AI 起草脚本已下线，Agent 自己写；脚本 product_id 必填，原有“缺了会落null”的记录不再适用。画面时长过滤参数不再生效，material_missing 不靠调时长参数修复。调整产品所属空间、资源库／字幕样式维护、撤回分享等本轮未提供的能力，按真实边界交后台处理。

分享层实际发布文案已有 `manage_share_publish_copy(read)` 读口，可异步生成草稿并用带 revision 的 save 保存；抖音分发码已有 `manage_share_distribution(preview/create/status)`，流程见 [delivery.md](delivery.md)。不要再写成“文案只能去分享页手改”或“没有分发码工具”。

GEA 的 searchTools(query) 不搜索连接器操作名；Unknown tool 先对照新版 video-remix 用法分册上的完整名字，不缩写为 list_segments 等自造名称。

发现缺口先核本轮定义，再记报错、受影响对象与下一步。不用代码调私有接口，不新增临时平台调用脚本。
