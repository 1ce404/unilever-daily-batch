# unilever-daily-batch · 排期到批量交付

Python 3 + Clipo Remix MCP + 飞书读取工具。业务按 SKILL.md，字段摘要按 references/platform.md；以当前工具定义和平台产品口径为准。

目录：scripts/ 管排期、任务卡、人审记录与版本同步（七个 Python 文件）；references/ 管业务流程与字段；config/ 管产品定位、资料来源和命名；gold/ 管历史范本；tests/ 管离线回归。各目录地图见同目录 CLAUDE.md。

brief 默认 10 条／AHC 15 条，确认后直接建文案并对话改稿，文案确认后配规格与资源，再交配置放行。demo 仅组装并交任务混剪列表；整批混剪齐备后才统一渲染、平台审核和分享。用户已授权的范围不重复询问。

QC 标准与判定归平台；不维护本地阈值、词库、自检表或机器通过结论。本地文案、配置、素材与 demo 确认分别保存用户原话和对应版本，不伪造用户或平台通过。平台操作只走 MCP，不新增本地调用平台的脚本。

清扬已确认制作约定集中在 references/qingyang-production.md；交付入 DAM 与分发码走 references/dam-delivery.md 的当前 MCP 契约。只更新技能不创建入库批次或码。CR 外部生成使用已有 cr-media 能力，不在本技能新增调用脚本。

修改同步目录地图，运行相关离线回归；不自动开展真实出片验证、改共享产品口径或发布 GEA Agent。
