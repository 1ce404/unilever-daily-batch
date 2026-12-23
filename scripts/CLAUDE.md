# scripts/

父级：[../CLAUDE.md](../CLAUDE.md)。只做本地辅助，不调平台，不新增脚本。

- common.py 管理配置、表格读取、分阶段确认与命名。无口播时长、首镜和段内转场随配置确认。
- fetch_sources.py：默认只拉排期；写稿阶段按需拉当前／历史脚本，不读取 QC 文档。
- overview.py：按日期展示品线条数，只读不生产。
- parse_schedule.py：当期排期或本次需求拆空 brief，默认 10／AHC 15，保留已存在稿件。
- brief_card.py 依原顺序保留每稿产品和排期条件。已读口径的对话可用 `--rows-only`。独立任务卡按产品附完整提示词，`--section` 只摘本地说明，`--history` 按需加载历史参考。
- review_doc.py 输出四列 brief 和脚本文档，回读改稿时保留无口播段，分别记录文案、配置、素材与 demo 人审。成片 AI 审核选择可随 demo 一起记录，也可单独记录。
- sync_skill.py：原地更新、版本及本地改动保护，不创建旧版副本。
