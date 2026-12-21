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

| 对 Agent 说 | 接下来会做什么 |
|---|---|
| 跑今天的排期 | 先给四列 brief，确认后建稿 |
| B02 开头换成通勤场景 | 在原脚本改指定部分，交回这一稿 |
| 为什么「通勤」标签找不到画面 | 查所属产品的标签状态和该段可用画面数，说明缺口，查询时不改库 |
| demo 通过，继续本批 | 保留 demo，按实际缺口补齐整批 |
| 目标 10 条，第 3 和第 7 条失败了，补一下 | 先核对任务，只[补做失败序号](references/mcp-flow.md#补齐本批混剪)，其余 8 条保留 |
| 看生产进度 | 只查状态，列出已完成数、在途项和失败原因 |

| 路径 | 内容 |
|---|---|
| `SKILL.md` | 阶段、停点、计数与授权边界 |
| `references/brief.md` | 四列表、10／15 拆分、局部调整 |
| `references/mcp-flow.md` | 建稿、demo、补齐整批、统一渲染审核分享 |
| `references/platform.md` | 工具加载、两阶段脚本字段、画面编排、资源入口、批量状态与页面 |
| [`references/product-tags.md`](references/product-tags.md) | 写稿选标签、排查缺料、给切片补标、按条维护标签字典 |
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

## 当前版本

[版本号](VERSION)和[上游提交](references/platform.md)分别记录本技能发布版本与同步的 video-remix、message-ui 来源。GitHub 更新与 GEA 工作区发布分开进行。

- [产品标签](references/product-tags.md)按条管理。产品摘要只显示已有切片的启用标签。遇到缺项再查字典，区分暂无素材、已停用和未登记。
- 混剪按失败序号补做，额外需要的条数单独追加。只改无口播段时长或转场时，保留文案确认，重新确认配置与 demo。
- [生图](references/aigc-production.md#按需生图与参考图)先拿任务再取图。[图片切片](references/platform.md#登记图片与视频切片)可独立登记。AI 视频仍由用户选中后入库，回查到真实 segment_id 才算完成。
- [资源](references/platform.md#资源与试听)按产品所属空间筛选。[分享](references/delivery.md)区分补缺、改写和确认沿用，分组按工作空间管理。

清扬沿用 [PR #6](https://github.com/1ce404/unilever-daily-batch/pull/6) 的[制作约定](references/qingyang-production.md)和[每日 DAM 交付](references/dam-delivery.md#清扬每日-dam-入库与分享)。首次入库确认位置，复用或创建交付日的 `MMDD-成片交付` 目录。交付前核对最新排期、实际入库数及链接的免登录下载、永久有效设置。
