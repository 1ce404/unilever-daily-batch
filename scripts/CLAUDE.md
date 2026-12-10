# scripts/

父级：[../CLAUDE.md](../CLAUDE.md)。只做本地辅助，不调平台，不新增脚本。

- common.py：配置、飞书与表格读取、文案／配置／demo 分域指纹、命名。
- fetch_sources.py：默认只拉排期；写稿阶段按需拉当前／历史脚本，不读取 QC 文档。
- overview.py：按日期展示品线条数，只读不生产。
- parse_schedule.py：当期排期或本次需求拆空 brief，默认 10／AHC 15，保留已存在稿件。
- brief_card.py：确认后展示任务、历史产品资料与平台写稿原文，不代写或检查 QC。
- review_doc.py：brief 四列表与确认；脚本文档、文案与配置分别确认、用户原话、素材／demo 人审与提交前记录检查。
- sync_skill.py：原地更新、版本及本地改动保护，不创建旧版副本。
