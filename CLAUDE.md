# unilever-daily-batch · 维护约定

本仓库维护联合利华业务规则。入口见 [SKILL.md](SKILL.md)，MCP v2 接入与错误恢复见 [references/platform.md](references/platform.md)。

- 服务端发布 `video-remix`。动作、参数、模型、限额、页面与失败码按当轮清单和契约读取。不本地镜像服务端技能，不把动作列表或分册路径固化到脚本、测试和配置中。
- 联合利华保留四列 brief、10／15 拆分、文案与配置分开确认、新素材选择、demo 人审和整批交付。成片 AI 审核跟随 MCP 的可选流程，交 demo 时一起确认本批选择，不预设开关。QC 标准归平台。已有授权按原范围沿用。
- 清扬保留外部 CR 制作约定和每日 DAM 入库。共享产品、客户资料、标签、提示词、交付或删除按实际授权处理。维护本仓库不运行真实生产，不发布 GEA。
- `scripts/` 的七个本地助手只做资料读取、排期、任务卡、确认和安装更新。`references/` 管业务细节，`config/` 管产品定位、资料来源与命名，`gold/` 存历史范本。目录变化同步同目录 CLAUDE.md。
- 提交前运行 `python3 -I -m unittest discover -s tests`，检查链接、差异和版本。接口迁移前保存可恢复版本，业务版本号在 VERSION。旧版与连接器的配对方式见 [README](README.md#回到迁移前的版本)。
