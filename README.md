# unilever-daily-batch

联合利华清扬、力士、AHC、HC、多芬与力士沐浴的千川／逛逛批量混剪 Skill。

**确认 brief → 直接建文案、对话改稿 → 配置确认 → 1 条 demo 混剪列表人审 → 补齐整批 → 统一渲染 → 平台审核 → 分享。**

默认每 10 条拆一份 brief，AHC 每 15 条；余量单列。brief 只有编号、条数、交期和一句话方向，确认前不做素材、结构或包装规划。demo 计入总数，10 条保留 1 条 demo 就再补 9 条；本次范围的所有 brief 齐备后才进入渲染审核。QC 标准和判定统一由平台决定，本仓库不维护本地 QC 门禁。

## 安装与更新

```bash
git clone https://github.com/1ce404/unilever-daily-batch <你的skills目录>/unilever-daily-batch
python3 -I scripts/sync_skill.py --apply
```

入口是 `SKILL.md`。更新在原安装目录进行；有本地修改先保留并报告，不覆盖，不创建旧版副本。复制／ZIP 安装使用文件清单同步，旧版本可从 GitHub 历史恢复。在途任务保持原版，更新 Skill 源码时不运行自更新。

平台操作需要 Clipo Remix MCP。本地辅助命令需要 Python 3.9+（标准库）和已登录的 lark-cli。GEA 等无终端环境通过飞书连接器及工作区资源读取，使用相同业务流程，不要求运行本地命令。

## 用法与文件

对 Agent 说“跑今天的排期”“按这个 brief 来”“B02 开头改一下”“demo 通过，继续本批”“看生产进度”。进度查询只读，不触发后续生产。

| 路径 | 内容 |
|---|---|
| `SKILL.md` | 阶段、停点、计数与授权边界 |
| `references/brief.md` | 四列表、10／15 拆分、局部调整 |
| `references/mcp-flow.md` | 建稿、demo、补齐整批、统一渲染审核分享 |
| `references/platform.md` | 工具加载、两阶段脚本字段、画面编排、资源入口、批量状态与页面 |
| `references/writing.md` | 按当前口径写稿、对话修改原脚本 |
| `references/aigc-production.md` | 按需生成新素材并交人审 |
| `references/qingyang-production.md` | 清扬已确认的静帧先审、CR 2.5-r2v、自然动作、素材轮换与命名 |
| `references/dam-delivery.md` | 分享直接入 DAM 与抖音分发码、发布文案及结果回查 |
| `references/rework.md` | 指定产物返工与恢复 |
| `config/`、`gold/` | 产品定位、资料来源、命名与历史稿；须核实当前事实 |
| `scripts/` | 七个本地辅助文件：排期、任务卡、人审记录、原地更新；不调平台 |
| `tests/` | 离线回归：`python3 -I -m unittest discover -s tests` |

运行数据放技能目录外的 `runs/YYYYMMDD/`。旧版 `lint_copy.py`、QC 分册、质量阈值和卡审库已移除，人审命令只记录真实确认。

本次工具信息同步自 [video-remix](https://git.tezign.com/AI/gea-clipo-remix-ai/-/tree/main/agent/skills/video-remix) 的 `9e41e79`（2026-12-10）；同步先文案后配置、画面编排、按需加载、最新资源入口和 demo 重做能力；业务 brief 与整批交付规则仍按本技能。GitHub 更新不等于已重新发布 GEA 工作区技能或 Agent。

2026.12.14.1 基于 GitHub main `7419e60` 合并清扬用户制作约定，并按 12 月 14 日当前 MCP 定义补充分享直入 DAM。该入口同时创建抖音分发码，尚未在本次更新中执行真实入库；更新或保存发布文案不等于发布视频。未合入 main 的定制安装不得用 `sync_skill.py --apply` 覆盖，先核 `.skill-version.json` 的分支、基线和当前改动。
