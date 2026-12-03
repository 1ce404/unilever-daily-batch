# scripts/
> L2 | 父级: ../CLAUDE.md

本模块只做本地事：飞书排期、写稿上下文、文案门禁、人审记录与版本同步。
平台操作全部由 Agent 调 Clipo Remix MCP 完成；这里的脚本不调平台。
需要平台数据时，Agent 先用 MCP 读出并存到 $R/platform/ 或 $R/mcp/，脚本只读这些文件。
脚本名单由 tests/test_skill_budget.py 锁定；不加脚本（用户 2026-11-30）。

成员清单
CLAUDE.md: 本模块地图，记录命令职责与依赖方向。
common.py: 共享规则底座；配置合并、卡审库、lark-cli 读飞书、表格解析、文案指纹、人审与单条 demo 委托许可校验、交付方向和关键词命名。
fetch_sources.py: 飞书源文档拉取；保存排期、团队脚本与 QC 原文到 run 目录。
overview.py: 每日品线内容总览；按周标题定位日期，只报条数，不写 brief。
parse_schedule.py: 品牌日排期拆为 brief 空稿；支持周结构与固定日配额。
brief_card.py: 写稿任务卡；汇总排期、规则、素材、范本与已用开头；读 $R/platform/ 下 MCP 存的 video_script_create，缺文件即停；不代写文案。
lint_copy.py: 文案机械门禁；查底稿合规、卡审库、机制、CTA、开头差异与每段画面计划；--rewrites 查 MCP 读回的每条平台改写，违规 exit 1。
review_doc.py: 人审唯一入口；render / sync / approve / approve-aigc / approve-demo 按顺序记录原话与指纹；gate 是 MCP 提交生成前的人审闸门；--delegated 单独记委托检查。
sync_skill.py: Git 与复制安装原地同步；核验提交、文件指纹与本地改动，不创建旧版备份包。

法则：成员完整、一行一文件、父级链接、技术词前置。
[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md
