# references/
> L2 | 父级: ../CLAUDE.md

本模块给出文案、QC、接口与 AIGC 的执行规则。
内容标准归 aigc-standards；生产步骤归 aigc-production。
本地图只索引规则，不复制规则正文。

成员清单
CLAUDE.md: 本模块地图，定位规则正文与职责边界。
aigc-production.md: 人物 AIGC 生产与返工流程；独立源素材组、生成计划与切片绑定。
aigc-standards.md: AIGC 内容标准；统一标签规则与品牌、产品画面要求。
mcp-flow.md: Clipo Remix MCP 生产步骤；异步规则、建脚本、生成、改写闸门、渲染、审核、交付与 AIGC 素材。
mcp-gaps.md: MCP 改造需求归档；生成任务查询、续生成、改写原文、建稿、幂等渲染等缺口与现行绕法。
new-brand.md: 品牌与产品接入路径；配置、平台提示词、范本与品线映射。
rework.md: 返工与交付修订的 MCP 做法、明确跳过QC的任务级直接交付、批量节奏与进度沟通。
review-blocks/: 产品线卡审库（数据）；lint 读取，AIGC 提示词据此自查；见 review-blocks/CLAUDE.md。
qc-rules.md: 四层 QC 与规则归属；区分文案校验、人审及平台内容复核；音色选择只归产品平台提示词。
writing.md: 团队底稿写法；固定卖点复用、开头文案保持差异；画面默认标签随机，用户指定才固定，开头切片可复用。

法则：成员完整、一行一文件、父级链接、技术词前置。
[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md

- lux-production-qc.md：LUX客户2026-11-25/26反馈的执行解释；文案连贯、真实多样性、音画对位、单行包装与底边小字；数值阈值在config/quality/lux.json。
