# unilever-daily-batch · 排期到批量交付

Python 3 + Clipo Remix MCP + 飞书读取工具。业务按 SKILL.md，字段摘要按 references/platform.md；以当前工具定义和平台产品口径为准。

产品标签按 references/product-tags.md 维护。产品摘要用于写稿，字典用于核实标签状态，脚本画面数用于判断缺料。清扬与 Clipo 新素材共用切片补标规则。

目录：scripts/ 管排期、任务卡、人审记录与版本同步（七个 Python 文件）；references/ 管业务流程与字段；config/ 管产品定位、资料来源和命名；gold/ 管历史范本；tests/ 管离线回归。各目录地图见同目录 CLAUDE.md。

GEA 已知确切工具名与入参可直调，需要 schema 才点名加载；同会话保留加载状态。视觉理解只读按需使用，媒体交回按 references/presentation.md 适配环境；未渲染 demo 交任务页，不为展示启动渲染。

生图按任务 id 轮询取图，图片切片按 kind 登记与展示。Clipo AI 视频先生成候选并交齐视频，用户选择后用 decide_material_generations 确认入库／放弃，选中项回查到真实 segment_id 才算入库；同一候选不因入库重复人审。整批任务按 references/platform.md 的轮询规则查齐所有 id，sleep 后查询，生成成功、用户选择和切片落地分开报告。外部 CR 任务仍按清扬原链路处理。

brief 默认 10 条／AHC 15 条，确认后直接建文案并对话改稿，文案确认后配规格与资源，再交配置放行。demo 仅组装并交任务混剪列表。失败序号回原任务补做，重算后按缺口追加。整批混剪齐备后才统一渲染、平台审核和分享。用户已授权的范围不重复询问。分享层文案与抖音分发码按需读 references/delivery.md，不把普通视频交付扩大成对外文案覆盖或发码。

QC 标准与判定归平台；不维护本地阈值、词库、自检表或机器通过结论。本地文案、配置、素材与 demo 确认分别保存用户原话和对应版本，不伪造用户或平台通过。混剪生产走 MCP。成片归档通过对应交付界面办理，不新增本地调用平台的脚本。

清扬已确认制作约定集中在 references/qingyang-production.md；清扬日常从 Remix 交付页同步到 DAM。补传、排期核对与交付文本按 references/dam-delivery.md 执行。CR 外部生成使用已有 cr-media 能力，不在本技能新增调用脚本。

修改同步目录地图，运行相关离线回归；不自动开展真实出片验证、改共享产品口径或发布 GEA Agent。
