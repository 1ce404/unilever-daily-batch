# tests/

父级：[../CLAUDE.md](../CLAUDE.md)。离线回归，不调平台，不进行真实生成。

- test_gates.py 覆盖文案和配置独立确认、镜头编排与转场、无口播段改稿回读、素材与 demo 人审顺序、本批成片 AI 审核选择、交付命名和完整平台口径。
- test_overview.py：总排期日期、跨周与品线解析。
- test_skill_budget.py 检查入口体积、本地分册链接、七个辅助脚本边界、配置 JSON 与产品身份。
- test_sync_skill.py：原目录同步、删除已移除文件与本地修改保护。
- test_schedule.py：10／15 拆分、余量、渠道与交期、任务卡人群与卖点、按产品去重、选稿和历史参考。
