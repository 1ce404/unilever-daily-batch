# unilever-daily-batch

Agent skill：联合利华千川 / 逛逛混剪视频批量生产（清扬、力士、AHC、HC、多芬、力士沐浴）。

```
看排期 → 写脚本 → 人审 →（要 AIGC 素材时）静帧 → 人审 → 图生视频 → 人审 → 每个脚本 1 条 demo → 人审
→ 量产（同一任务续生成）→ 交付闸门 → 每 10 条一个分享链接 + 本地文件夹
```

片子怎么剪（画面、配音、BGM、字幕、贴图、音效、审核标准）由 Clipo Remix 上每个产品的提示词决定；skill 管文案、流程和检查。平台操作全部通过 Clipo Remix MCP。
音色以产品当前平台提示词为唯一来源。skill 不覆盖音色、不设本地黑白名单、不筛配音性别；保留实际音色记录与音量检查。
非AI实拍画面默认从标签下全部合格素材随机初选；用户明确指定才固定素材或限定候选池。产品实拍量产按交付顺序核对整批组合和相邻换源，详见 [writing.md](references/writing.md#6-每句配什么画面)；普通非AI开头切片可重复。

## 品牌和产品

| 品牌 | 产品 | 条数从哪来 |
|---|---|---|
| 清扬 `qingyang` | 控油蓬松、控油呼吸瓶、二硫化硒 | 飞书排期（按天） |
| 力士 `lux` | 精油香氛洗发水、护发精油喷雾、小香瓶 | 每天固定条数 |
| AHC `ahc` | 超水光水乳、黄金绷带面膜 | 飞书排期（按周，按结构） |
| HC `hc` | 奥妙 9 个、金纺 12 个 | 每批问用户 |
| 多芬 `dove` | 磨砂膏、沐浴露、小金碗发膜、洗发水、鎏金千金瓶等 13 个 | 每批问用户 |
| 力士沐浴 `luxpc` | 精油香氛沐浴露、柑橘香氛磨砂沐浴露 7 个 | 每批问用户 |

所有品牌都先出 1 条 demo，人审通过后才量产（用户 11-22）。

人物 AIGC 先用原创静帧确认人物、人群与场景，再用已审静帧生成自然动作视频；静帧确认与动态素材确认分别记录。批量生产时每脚本每个 AI 分镜按交付数以 4:10 配比扩池，至少 4 条可用素材；同池素材在人物服饰、场景、动作或镜头语言上保持可见差异。具体流程见 [aigc-production.md](references/aigc-production.md)，数量和人物动作要求见 [aigc-standards.md](references/aigc-standards.md)。

脚本到成片的交付数量按产品排期和用户需求确定；一稿 8、10、15 条都可以，1:10只是常见规划值，不是下限或固定倍率。单稿需求超过 15 条时先问用户是否增加脚本，已有明确选择无需重复确认。单稿交付绝不超过 20 条，超出必须拆稿；demo 计入交付数。排期默认按各品牌 `brief_size` 拆稿，已确认单稿需要其他条数时可在首次拆稿时用 `parse_schedule.py --brief-size <条数>`。

清扬交付按 `YYMMDD-TZ-产品机制-AIGC-内容方向-方向细分-关键词` 命名，单条末尾加自然数序号 `-1/-2/-3`；产品机制短名取对应产品配置或已确认的任务机制；内容方向与细分取用户分类表的对应栏，不用剧情形式替代内容方向。

## 安装

克隆到你的 agent 读取 skills 的目录：

```bash
git clone https://github.com/1ce404/unilever-daily-batch <你的 skills 目录>/unilever-daily-batch
```

入口是 `SKILL.md`，Claude Code、Codex、Cursor 等支持 skills 的 agent 都能用。每次开工前更新并核对版本：

```bash
python3 -I scripts/sync_skill.py --apply
```

更新固定使用原安装目录，不新增 skill 包，不创建旧版备份。Git clone 安装只允许干净工作树快进；复制/ZIP 安装在原目录替换仓库文件并更新校验清单。旧版从 GitHub 历史恢复；检测到本地改动时停止，不直接覆盖。首次更新缺少 `sync_skill.py` 的旧安装时，先把更新脚本放入原目录，不另装一份 skill。提交入口会核对 GitHub main 提交号；离线、无仓库权限或本地改动时明确报阻塞，不声称另一台电脑已更新。

依赖：Python 3.9+（只用标准库）、[`lark-cli`](https://github.com/larksuite)（读飞书文档，要先登录）、Clipo Remix MCP（agent 的 MCP 配置里加 `{"clipo-remix": {"url": "https://clipo-remix.tezign.com/mcp"}}`）；成片技术检查用 ffmpeg。

## 用法

对 agent 说「跑今天的排期」「做 11.18 的清扬」「审完了，开始生产」「今天到哪了」。完整流程见 [SKILL.md](SKILL.md)。

## 目录

| 路径 | 内容 |
|---|---|
| `SKILL.md` | 入口：开工检查、七步流程、提速、铁律、参考文件索引 |
| `config/lines.json` | 总排期里的品线对到哪个品牌 / 产品、品线脚本文档、没切的素材 |
| `config/<品牌>.json` | 品牌共用：资料来源、条数、禁用词、命名、生产参数 |
| `config/<品牌>/<产品>.json` | 每个产品的卖点、机制、CTA、禁用词、素材标签、写法要求 |
| `gold/<品牌>.json` | 范本稿 |
| `scripts/` | 8 个本地命令：看总排期、拉资料、拆排期、任务卡、lint（含平台改写闸门）、人审文档与提交闸门、版本同步。平台操作走 MCP，不加脚本 |
| `references/mcp-flow.md` | 每一步调哪个 MCP 工具；`mcp-gaps.md` 记 MCP 还缺的能力 |
| `references/` | 写法、MCP 步骤、QC 与交付闸门、AIGC 素材标准、人物 AIGC 流程、力士规则、接入新品牌 |
| `tests/` | 单测：`python3 -I -m unittest discover -s tests` |

每天的运行数据写在 skill 目录外的 `runs/YYYYMMDD/`，不进仓库。
