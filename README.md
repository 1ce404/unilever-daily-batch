# unilever-daily-batch

联合利华清扬、力士、AHC、HC、多芬与力士沐浴的千川／逛逛批量混剪。用对话完成排期拆分、脚本与配置确认、样片人审、整批交付和按需入库。

## 接入 MCP v2

在宿主中连接 [Clipo Remix MCP v2](https://clipo-remix.tezign.com/mcp/v2)。Codex 可在 `~/.codex/config.toml` 使用以下设置。已有同名配置时只替换原地址，保留其他选项。

```toml
[mcp_servers.clipo-remix]
url = "https://clipo-remix.tezign.com/mcp/v2"
```

重新连接或新开会话。确认同一连接器提供 `list_skills`、`get_skill_files` 和 `execute`。只读验证可以说「列出 Remix 提供的技能，读混剪入口，告诉我本次应该读哪几节」。如果仍只见旧版独立工具，先刷新宿主连接。

[技能入口](SKILL.md)只保留业务流程。每次开始平台工作时按[读取规则](references/platform.md)获取服务端的 `video-remix`。服务端更新普通动作、字段、模型、限制或分册内容时，下次读取即可使用。只有连接协议、业务规则、品牌例外、本地辅助命令或返回结果与本地记录的对应关系发生变化时，才需要检查本仓库。

## 常用说法

| 对 Agent 说 | 接下来会做什么 |
|---|---|
| 跑今天的排期 | 按每份 10 条、AHC 每份 15 条拆分，先给四列 brief |
| B02 开头改成通勤场景 | 在原脚本改指定部分，只重交受影响的稿件 |
| 这条 demo 不合适，换个开头 | 保留旧任务，改稿确认后另做一条，不把两版混在一起 |
| demo 通过，这批不开成片 AI 审核 | 保留 demo，按实际缺口补齐，统一渲染成功后交付 |
| 看进度 | 只读混剪、渲染、审核与交付状态，不启动下游任务 |

确认 demo 时一起问本批是否开启成片 AI 审核。已有明确选择就不重复问。整批齐备后统一渲染，开启按平台通过数交付，关闭按渲染成功数交付。清扬另按[制作约定](references/qingyang-production.md)和[每日 DAM 交付](references/dam-delivery.md)执行。平台负责 QC，仓库不维护本地判定标准。

## 批量写稿

同产品本轮提示词共用一份。逐稿保留人群、测试卖点和结构，不给客户的四列确认表加列。只写指定稿时可以重复使用 `--brief`，需要历史产品资料和范本才加 `--history`。详见[写稿任务卡](references/writing.md#本地任务卡)。

## 安装和业务版本更新

```bash
git clone https://github.com/1ce404/unilever-daily-batch.git ~/.codex/skills/unilever-daily-batch
```

已安装时只在需要升级联合利华业务规则时运行下列命令。在途任务保留原版，有本地改动先保存。维护源码时不要运行自更新。

```bash
cd ~/.codex/skills/unilever-daily-batch
python3 -I scripts/sync_skill.py --apply
```

本地命令需要 Python 3.9+，读取飞书还需要已登录的 lark-cli。运行数据放在技能目录外。GEA 等无终端环境通过飞书连接器和工作区资料执行。更新 GitHub 或 Codex 不会自动发布 GEA 工作区技能。

## 回到精简前的版本

[2026.12.22.2](https://github.com/1ce404/unilever-daily-batch/tree/pre-optimize-2026.12.22.2) 对应 `e22a176`，已使用 MCP v2 并支持可选成片审核。保留当前连接器地址。干净的 Git 安装可依次执行 `git fetch origin tag pre-optimize-2026.12.22.2` 和 `git switch --detach pre-optimize-2026.12.22.2`。复制安装恢复该版本的安装快照。保留运行目录，回退期间暂停更新到 main。

## 回到迁移前的版本

[`2026.12.21.1` 的 Git 标签](https://github.com/1ce404/unilever-daily-batch/tree/pre-mcp-v2-2026.12.21.1)固定在 `973ef91`。需要回退时请同时恢复旧版 Skill 和旧连接器地址，保留独立的运行资料。

- Git 安装且工作区干净时，在安装目录执行 `git fetch origin tag pre-mcp-v2-2026.12.21.1`，再执行 `git switch --detach pre-mcp-v2-2026.12.21.1`。复制安装则从迁移前的安装快照恢复，避免把新旧文件混在一起。
- 把同一个连接器的 URL 改回 `https://clipo-remix.tezign.com/mcp`，重连并核实旧工具是否仍可用。停留在旧版期间不运行面向 main 的 `--apply`。
- 回退只影响工具接入与业务说明，不能撤销已提交的平台任务、交付或数据修改。
