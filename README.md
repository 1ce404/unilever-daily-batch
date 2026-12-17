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

混剪生产需要 Clipo Remix MCP。清扬常规入库走 Remix 交付页「同步到 DAM」。入库后对照最新排期，随核对结果交回可复制的 `分享链接 《MMDD-成片交付》`。本地辅助命令需要 Python 3.9+（标准库）和已登录的 lark-cli。GEA 等无终端环境通过飞书连接器及工作区资源读取，使用相同业务流程，不要求运行本地命令。

## 用法与文件

对 Agent 说“跑今天的排期”“按这个 brief 来”“B02 开头改一下”“demo 通过，继续本批”“看生产进度”。进度查询只读，不触发后续生产。

| 路径 | 内容 |
|---|---|
| `SKILL.md` | 阶段、停点、计数与授权边界 |
| `references/brief.md` | 四列表、10／15 拆分、局部调整 |
| `references/mcp-flow.md` | 建稿、demo、补齐整批、统一渲染审核分享 |
| `references/platform.md` | 工具加载、两阶段脚本字段、画面编排、资源入口、批量状态与页面 |
| `references/presentation.md` | 对话中的图片、视频、试听、页面展示与环境兼容 |
| `references/writing.md` | 按当前口径写稿、对话修改原脚本 |
| `references/aigc-production.md` | 按需生成候选、用户选择、确认入库与切片回查 |
| `references/qingyang-production.md` | 清扬已确认的静帧先审、CR 2.5-r2v、自然动作、素材轮换与命名 |
| `references/dam-delivery.md` | Remix 交付页同步到 DAM、原组补传、排期核对与日期目录分享 |
| `references/rework.md` | 指定产物返工与恢复 |
| `references/delivery.md` | 分享层发布文案、抖音分发码、revision／幂等与状态恢复 |
| `config/`、`gold/` | 产品定位、资料来源、命名与历史稿；须核实当前事实 |
| `scripts/` | 七个本地辅助文件：排期、任务卡、人审记录、原地更新；不调平台 |
| `tests/` | 离线回归：`python3 -I -m unittest discover -s tests` |

运行数据放技能目录外的 `runs/YYYYMMDD/`。旧版 `lint_copy.py`、QC 分册、质量阈值和卡审库已移除，人审命令只记录真实确认。

本次工具信息同步自 [video-remix](https://git.tezign.com/AI/gea-clipo-remix-ai/-/tree/main/agent/skills/video-remix) 的 `f93d7b1`（2026-12-17），并摘录同提交的 message-ui。2026.12.17.1 同步素材候选先展示、用户选择后 approve／dismiss、入库后回查真实切片，以及整批异步轮询规则。生成 success 且 approval_status=pending 只表示候选可预览，取得真实 segment_id 才报告切片入库。用户只要素材时到切片交回为止，同一候选选择不因入库重问。

已知工具直调、会话内保留 schema、只读视觉理解、资源预览、对话媒体展示、两阶段建稿、发布文案与分发码等既有能力继续适用。业务 brief 与整批交付规则仍按本技能。GitHub 更新不等于已重新发布 GEA 工作区技能或 Agent。

2026.12.15.1 合并 [PR #6](https://github.com/1ce404/unilever-daily-batch/pull/6) 的清扬制作约定与每日 DAM 交付，并同步上述工具更新。首次入库确认归档位置，复用或创建交付日的 `MMDD-成片交付` 目录。同步后一次核对实际入库与排期，再交回每日目录分享文本。清扬既定链接设置为互联网用户无需登录即可下载，永久有效，交付前回查实际设置。
