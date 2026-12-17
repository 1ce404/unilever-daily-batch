---
name: unilever-daily-batch
description: 联合利华清扬、力士、AHC、HC、多芬、力士沐浴的千川／逛逛批量混剪：读取排期、拆 brief、建稿与配置确认、按需生成 AI 素材，demo 人审后补齐整批，再统一渲染、平台审核、分享及按授权直接入 DAM。用于日常排期生产、续做、查进度、指定成片返工和交付入库。
---

# 联合利华批量混剪

**确认 brief → 直接建文案、对话改稿 → 配置确认 → demo 混剪列表人审 → 补齐整批混剪 → 统一渲染、平台审核、分享。**

本技能管理业务阶段、数量与人审。QC 标准和判定由平台当前配置及审核结果决定；技能不维护本地 QC 清单、阈值、卡审库或成片自检门禁。

## 执行与资料

- 混剪生产与分享管理走当前环境的 Clipo Remix MCP，字段以本轮工具定义为准。清扬每日入库优先使用 Remix 交付页的「同步到 DAM」。GEA 已知确切工具名与入参可直接调用，需要 schema 才点名加载；同会话不重复加载。其他环境按实际工具入口，详见 [platform.md](references/platform.md#工具加载)。平台不可达时报告阻塞，不改用代码调接口。
- 有终端时，可在本技能目录用 `python3 -I scripts/<命令>.py`；运行资料放技能目录外的 `$R`，品牌 `$C` 为 `qingyang / lux / ahc / hc / dove / luxpc`。本地命令只辅助读资料、拆排期和记录人审。GEA 无终端时用飞书连接器及本次资源的读取入口，按相同流程执行，不要求本地文件或命令回执。
- 本地安装开工前可用 `scripts/sync_skill.py --apply` 原地更新；有本地改动先保留并报告，在途生产保持原版本。不要在更新本技能源码时运行自更新。
- `config/` 保留品牌映射、产品定位、历史事实与命名；它不是当前库存、机制或平台口径的证明。事实取 Remix 当前产品资料与飞书当期原文；价格、促销和已过期日期须重新核实。只读本阶段需要的资料。
- 清扬制作时另读 [qingyang-production.md](references/qingyang-production.md)：保留用户已确认的静帧先审、CR Seedance 2.5-r2v、自然动作、每 AI 分镜 4 条池、实拍轮换、包装和严格命名。它是清扬约定，不扩展为其他品牌的通用门禁；任务最新明确指令优先。
- 有 `video-remix` 时按新版“用法／工具契约”分册读取，入口与字段地图见 [platform.md](references/platform.md#上游分册与读取范围)；本业务的阶段与停点以这里为准。通用方案确认并入 brief 确认；脚本按最新流程先文案与画面条件、后规格与资源，两阶段分别交回。brief 不扩展为素材／包装规划或 QC 对照表。独立使用的工具摘要在 [mcp-flow.md](references/mcp-flow.md) 与 [platform.md](references/platform.md)。

## 阶段与停止点

| 阶段 | 做什么 | 交回与下一步 |
|---|---|---|
| ① 当期需求 | 只读取产品、渠道、总条数、交期、脚本方向 | 信息齐就出 brief，不盘库存或提前规划制作 |
| ② brief 确认 ⏸ | 四列：编号、生产条数、交付日期、一句话脚本方向 | 表上方交代产品、渠道、总条数与 brief 数；等用户确认 |
| ③a 直接建文案、对话改稿 ⏸ | 每 brief 一份脚本，只定标题、语言、分段文案与画面条件；不提前查资源 | 给脚本页与「段／文案／画面／画面数量」表，等对应脚本确认 |
| ③b 配置规格与资源 ⏸ | 文案确认后再配置视频、音色、BGM、字幕、水印与分段设置 | 回读保存值，给简明配置摘要及分段设置，等配置放行；配完不直接出 demo |
| ④ 新 AIGC 素材（需要才做）⏸ | 按脚本实际缺口与用户要求生成候选，编号交回用户选择 | Clipo 候选选中后确认入库，回读真实切片；同一候选不重复人审，用已有素材不加此步骤 |
| ⑤ demo 混剪 ⏸ | 每 brief 默认只生成 1 条，给本次任务混剪列表 | 用户在平台预览后回对话确认；此阶段不渲染、不送成片审核、不建分享 |
| ⑥ 补齐本批混剪 | demo 通过后，按实际落库混剪数补到各 brief 目标 | 本次确认范围的所有 brief 齐备前，不启动交付处理 |
| ⑦ 统一处理与交付 | 整批齐备后按已授权范围渲染 → 平台审核 → 分享。清扬每日成片从 Remix 交付页同步到 DAM | 回读条数与真实分享链接；清扬另核 DAM 入库与最新排期，同一条回复给核对结果和日期目录分享文本 |

拆分仍为默认 **每 10 条一份，AHC 每 15 条一份**；不足一份的余量单列，同方向也按数量拆。产品、渠道、交期、原需求方向不同分别计算。用户明确指定其他拆法时按原话执行。见 [brief.md](references/brief.md)。

每位使用者首次为当前交付范围入 DAM 时，先按 [确认入库位置](references/dam-delivery.md#确认入库位置) 弹出提问，收集目标路径或文件夹链接。清扬两条线按 [清扬每日 DAM 入库与分享](references/dam-delivery.md#清扬每日-dam-入库与分享) 执行，常规首入库从 Remix「视频交付」同步，补传已有子组时按需走 DAM 网页。需要创建分发码时走 [抖音分发码](references/delivery.md#抖音分发码)。

## 两种数量与确认

- **混剪缺口 = 目标数 − 本批有效落库混剪数**。保留使用的 demo 计入目标；10 条目标保留 1 条 demo，只再补 9 条。未渲染、未提交成片审核是正常状态，不按 pass 数补混剪。
- **交付缺口 = 目标数 − 当前版本平台审核通过数**，只在交付阶段使用。去重 `cut_id`，不拿历史批次、已删／被排除／旧脚本版本、提交数或在途数充数。
- 每个 brief 都达到混剪目标、关联生成任务落定、demo 人审通过或被用户明确跳过，才统一交付。目标仅 1 条也先等 demo 确认。用户明确分批交付、只做混剪或点名要 demo 成片文件时，只处理该明确范围；导出 demo 不等于人审通过或获准量产。
- brief 确认授权直接创建对应初稿，不再问混剪方案或是否建稿；它不授权自动生成 demo。文案与画面条件、配置、需要时的新素材、demo 分别保留用户确认；已有同对象同范围的明确放行可沿用。已授权范围不重复问，用户暂停优先。
- 改稿沿用原 `script_id`，不限轮数：文案／画面条件改动交回该脚本，纯资源配置改动只重交配置，不把两种确认互相替代。只改日期不重写。改条数按 10／15 重算受影响行，复用已有脚本，新增 brief 确认后建稿。

## 续做与边界

保留 brief → `product_id / script_id / job_id / cut_id` → 渲染任务／分享的对应关系、版本与当前阶段。先回查，结果不明不重提，已完成不重做。只问进度就只读，分别报告混剪、demo 确认、渲染、平台审核、分享和下载状态，不连带生产、不猜完成时间。

异步任务按 [轮询规则](references/platform.md#异步轮询) 查齐本轮所有 id。素材生成成功只表示候选可预览，用户选中并入库后取得 segment_id 才算切片落地；只要素材时到此结束，不接脚本或出片。详见 [aigc-production.md](references/aigc-production.md)。

产品资料、平台提示词、已有素材和客户文档未经明确授权不改；新素材按本次生成授权补必要标签。共享变更先留原值、改后回读。事实冲突交回用户，不编造卖点、机制、价格或 id。不新增本地平台调用脚本。删除生成批次会连带删除同批成片，按 [rework.md](references/rework.md#demo-不满意重做) 核范围与授权，不能把普通改稿当删除许可。

发布文案与抖音分发码按用户需求执行，流程见 [delivery.md](references/delivery.md)。普通交付授权不自动扩展成文案覆盖、发码或飞书发送授权；已有同对象同范围的明确授权不重复问。

## 页面与参考

Host：`https://clipo-remix.tezign.com`。demo 优先给 `/dashboard/products/materials/cut-generations/{job_id}?product={product_id}`；脚本给 `/dashboard/products/materials/scripts/{script_id}?product={product_id}`。链接写全、id 只取真实返回，标明 brief、已生成／目标和「待你确认」。用户的 demo 人审不是 `review_video_cuts`。

需要看图、看片或试听时按 [presentation.md](references/presentation.md) 展示；GEA 支持 `clipo-ui`，其他环境用实际展示能力或链接。demo 展示任务页，不为展示额外渲染；视觉理解按需使用，不增加 QC 关卡。

| 文件 | 读取时机 |
|---|---|
| [brief.md](references/brief.md) | 排期读取、四列表、10／15 拆分与局部调整 |
| [mcp-flow.md](references/mcp-flow.md) | 建稿、demo、整批补量、渲染审核与分享 |
| [platform.md](references/platform.md) | 工具加载、两阶段脚本字段、画面编排、资源与任务 |
| [presentation.md](references/presentation.md) | 图片、视频、试听与页面的对话展示 |
| [writing.md](references/writing.md) | 实际写／改脚本时 |
| [aigc-production.md](references/aigc-production.md) | 用户要新增 AI 素材时 |
| [qingyang-production.md](references/qingyang-production.md) | 清扬人物、AI 素材池、实拍轮换、包装与命名 |
| [dam-delivery.md](references/dam-delivery.md) | 清扬每日 DAM 同步、补传、排期核对与交付文本 |
| [rework.md](references/rework.md) | 指定成片返工与异常恢复 |
| [delivery.md](references/delivery.md) | 分享变更、发布文案读写、抖音分发码与状态恢复 |
| [new-brand.md](references/new-brand.md) | 用户要求接入品牌／产品时 |
