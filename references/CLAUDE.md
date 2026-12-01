# references/
> L2 | 父级: ../CLAUDE.md

本模块存放流程规则与平台知识，供 SKILL.md 按需读取。
SKILL.md 只放流程和铁律；细节写在这里。
内容标准归 aigc-standards，生产步骤归 aigc-production。
本地图只索引规则，不复制规则正文。

成员清单
- aigc-production.md: 人物 AIGC 生成与绑定流程；三层差异、生成计划、失败处理、检查与交付。
- aigc-standards.md: AIGC 素材内容标准；统一标签规则、所有品牌通用要求、各品牌与产品要求。
- lux-production-qc.md: 力士批量执行规则；文案、素材池、字幕、花字、声音、结尾引导、AI 钩子、质检。阈值在 `config/quality/lux.json`。
- mcp-flow.md: Clipo Remix MCP 生产步骤；异步规则、脚本 JSON 结构、建脚本、生成、改写闸门、渲染、审核、交付、AIGC 素材、返工。
- mcp-gaps.md: MCP 能力缺口与现行绕法；补上后删条目。
- new-brand.md: 接入新品牌与新产品；配置字段来源、平台提示词分工、范本库、总排期品线。
- qc-rules.md: 四层检查、交付闸门清单、规则归属；音色只归产品平台提示词。
- review-blocks/: 产品线卡审库（数据）；lint 读取，AIGC 提示词据此自查；见 review-blocks/CLAUDE.md。
- rework.md: 成片返工、用户接管检查或直接出片、交付节奏与进度沟通。
- writing.md: 团队底稿写法；固定卖点复用、开头保持差异、画面默认标签随机。

阅读顺序：开工读 SKILL.md → 写稿读 writing.md → 平台操作读 mcp-flow.md → 交付读 qc-rules.md。

法则：成员完整、一行一文件、父级链接、技术词前置。
[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md
