# 工具能力与缺口处理

先核本轮工具定义。若仍无法处理，说明实际报错、受影响的对象和下一步。平台操作只用当前环境的工具，不另写接口脚本。

| 遇到的情况 | 先做什么 |
|---|---|
| GEA 提示 Unknown tool | 对照[工具加载](platform.md#工具加载)核完整名称。已知名字和参数可直调，显式 load 后下一步生效。searchTools(query) 搜不到连接器操作名 |
| 资源查不到 | 按[资源与试听](platform.md#资源与试听)核工作空间与分类。贴图先取 catalog，再加可选关键词。音色按描述搜索，已有试听用 sample_url |
| 想看素材或模板 | 切片用 `list_product_segments(with_urls=true)`，未上架或 reject 也可预览。模板按 preview_content_type 展示 preview_url，组件源码不可读。只读分析用[视觉理解](platform.md#切片预览与视觉理解) |
| 生图只返回 job_ids | [查询原任务](aigc-production.md#按需生图与参考图)。再次提交会新生成并计费 |
| 视频候选可播放却没有切片 id | 按[候选选择与入库](aigc-production.md)核 approval_status 和 segment_id，不按时间猜切片 |
| 脚本缺画面或报 material_missing | 核 product_id 和[目标标签](product-tags.md#找到目标标签)，再看该段实际画面数。时长过滤参数已失效，duration_seconds 只管无口播段播放时长 |
| 缺少标签字典工具 | 按当前环境能核实的标签继续写稿。未查到字典时不推断停用或未登记，不用旧版产品更新接口替代[按条维护](product-tags.md#按条维护字典) |
| 切片报 segment_tag_not_allowed | 读 rejected 和 allowed，按[切片补标规则](product-tags.md#给切片补标签)处理失败项，不重写已成功的切片 |
| 混剪任务 failed 但已有成片 | 读任务与混剪列表，按[原序号补做](mcp-flow.md#补齐本批混剪)。[删除批次](rework.md#demo-不满意重做)会连带删除已成功项 |
| 成片有文案却没看到 revision | 用[分享层文案](delivery.md#分享层发布文案)的 read。发码另走[分发码流程](delivery.md#抖音分发码) |
| 要迁移产品、维护资源库或字幕样式、补封面、撤回分享 | 当前工具未提供这些操作，转后台处理 |
