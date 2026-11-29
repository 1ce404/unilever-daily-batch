# unilever-daily-batch

Agent skill：联合利华千川 / 逛逛混剪视频批量生产（清扬、力士、AHC、HC、多芬、力士沐浴）。

```
看排期 → 写脚本 → 人审 →（要 AIGC 素材时）生成素材 → 人审 → 每个脚本 1 条 demo → 人审
→ 量产（同一任务续生成）→ 交付闸门 → 每 10 条一个分享链接 + 本地文件夹
```

Clipo Remix产品提示词规定SKU制作要求；skill把已确认的规则落实到任务配置、素材/包装分配、原生合成与回读检查，再核实际成片。规则、候选与最终实际使用分别留档，配置通过不代替看图/试听。

当前版本：`2026.11.30.158`。

- 清扬caliber＝官方旗舰店＝控油蓬松；Core分樱花套组与青少年单瓶；Cyber共用素材库、按brief区分共用或两款单品。
- CTA按SKU入口，复用三类标准箭头；封面、36号单行字幕、完整断句/黄色重点、样式双路线和字体轮换分别执行。
- 花字通常3～4处、单片每款一次；每片至少一处合理且轻柔的音效，装饰贴图适配画面，转场不自动增加。
- BGM按品线指定分类现读；仅caliber长期加入并优先直率英子2.0、译制片男2.0，两款1.2倍；Core男声限制保留。
- 单片不回用相同/近似素材；同brief10条开头、正文组合、结尾及包装至少4种且均衡，整片画面组合不同。用户明确指定本次同一开头时按任务例外；素材不足先确认是否AI补充。

细则入口见[SKILL.md](SKILL.md)，包括[音画对应](references/av-semantic-alignment.md)、[字幕双路线](references/subtitle-two-modes.md)、[BGM分类](references/bgm-categories.md)和[整片差异化](references/production-diversity.md)。

## 品牌和产品

| 品牌 | 产品 | 条数从哪来 |
|---|---|---|
| 清扬 `qingyang` | 控油蓬松、控油樱花套组、青少年海盐控油单瓶、Cyber绿蓬蓬/二硫化硒及共用入口 | 飞书排期（按天） |
| 力士 `lux` | 精油香氛洗发水、护发精油喷雾、小香瓶 | 每天固定条数 |
| AHC `ahc` | 超水光水乳、黄金绷带面膜 | 飞书排期（按周，按结构） |
| HC `hc` | 奥妙 9 个、金纺 12 个 | 每批问用户 |
| 多芬 `dove` | 磨砂膏、沐浴露、小金碗发膜、洗发水、鎏金千金瓶等 13 个 | 每批问用户 |
| 力士沐浴 `luxpc` | 精油香氛沐浴露、柑橘香氛磨砂沐浴露 7 个 | 每批问用户 |

所有品牌都先出 1 条 demo，人审通过后才量产（用户 11-22）。

## 安装

克隆到你的 agent 读取 skills 的目录：

```bash
git clone https://github.com/1ce404/unilever-daily-batch <你的 skills 目录>/unilever-daily-batch
```

入口是`SKILL.md`，Claude Code、Codex、Cursor等支持skills的agent都能使用。日常直接使用当前本地目录，不因新对话自动联网更新。仅在用户明确要求更新到最新时，先保护本地修改，再手动执行：

```bash
python3 -I scripts/sync_skill.py --apply
python3 -I scripts/sync_skill.py --check
```

只在原安装目录更新，遇本地改动/网络/权限阻塞不覆盖、不假称成功；不重启在途任务。日常生产只核本地入口和版本，不因未推送本地修改而强制同步远端。编辑、测试、提交或安装更新不构成推送授权，见[维护与同步](references/skill-maintenance.md)。

## 依赖与验证

Python 3.9+。媒体/整篇配音处理使用NumPy，字幕字体与宽度检查使用Pillow；系统另需ffmpeg/ffprobe，读取飞书需已登录的lark-cli，制作需能访问Clipo Remix。

推荐独立虚拟环境，避免依赖用户级包目录。`-I`会忽略用户级site-packages，但保留虚拟环境本身的依赖：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -I -m unittest discover -s tests
```

日常脚本也可使用`.venv/bin/python -I scripts/<命令>.py`。测试使用离线fixture/mock和临时目录，不启动Clipo生产。运行数据和`.venv`不进入Git仓库。

## 用法

对 agent 说「跑今天的排期」「做 11.18 的清扬」「审完了，开始生产」「今天到哪了」。完整流程见 [SKILL.md](SKILL.md)。

## 目录

| 路径 | 内容 |
|---|---|
| `SKILL.md` | 入口：品牌、九步流程、铁律 |
| `config/lines.json` | 总排期里的品线对到哪个品牌 / 产品、品线脚本文档、没切的素材 |
| `config/<品牌>.json` | 品牌共用：资料来源、条数、禁用词、命名、生产参数 |
| `config/<品牌>/<产品>.json` | 每个产品的卖点、机制、CTA、禁用词、素材标签、写法要求 |
| `gold/<品牌>.json` | 范本稿 |
| `scripts/` | 看总排期、拉资料、拆排期、任务卡、lint、待审文档、Clipo 批量生产 / 分享 / 下载、AI 素材生成、AI 素材打标、分类复核与画面返工 |
| `references/` | 写法、平台接口、QC、AIGC 素材标准、人物 AIGC 流程、接入新品牌 |
| `tests/` | 离线单测：`.venv/bin/python -I -m unittest discover -s tests` |

每天的运行数据写在 skill 目录外的 `runs/YYYYMMDD/`，不进仓库。
