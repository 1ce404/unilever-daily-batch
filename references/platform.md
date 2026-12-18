# 平台字段与工具摘要

2026-12-18 同步自 [video-remix 与同版 message-ui](https://git.tezign.com/AI/gea-clipo-remix-ai/-/tree/3b176a0175318566ae0126d56a514d1126e6b21b/agent/skills/video-remix)。main 提交 `3b176a0`，最近一次技能变更 `4466528`。业务流程见 [mcp-flow.md](mcp-flow.md)，字段以当前环境为准。

## 工具加载

GEA 启用工具分档时，schema 默认不在上下文里，**已知确切操作名与入参可直接调用 `clipo-remix__<操作名>`，不用先 load**。首次直调后运行时自动将该工具的 schema 加入本会话后续步骤。

需要 schema 或不确定入参时，用 `searchTools({load:["clipo-remix__get_product","clipo-remix__get_product_prompts"]})` 这类完整名字点名加载，只取当前步骤需要的几个。显式 load 在**下一步**生效，同一响应里 load 并调用仍会被拒。同会话加载过就持续可用，用户说「继续」或回到人审节点不用重载。

`searchTools({query})` 只搜目录、不加载 schema，也搜不到连接器操作名。名字照抄用法分册，须带 `clipo-remix__` 前缀；库存是 `list_product_segments`，没有 `list_segments`。一次 load 错一个名字会使整次失败；`Unknown tool or Connector` 先核完整名字，不改几个字反复试。只有核全量工具清单才整包加载 `connector:clipo-remix`。

GEA 的 `executeJavaScript` 内连接器目录仍是全量，不受 direct 分档限制；常驻 `loadSkill / sleep / webSearch / readImageByUrl / getArtifact / 飞书 call` 不加载。Codex 等其他环境按实际暴露的 MCP 名称与工具发现机制，不要求不存在的 searchTools，也不照搬 GEA 前缀。

## 上游分册与读取范围

新版 video-remix 把流程用法与参数契约拆开，硬约束落在各主题分册，不再使用旧 rules.md／tools/README.md 入口。本技能已有业务摘要时只读当前步骤相关小节，不加载整包，也不把上游 QC 自查重新复制进来。

| 当前任务 | 上游用法 | 上游契约 |
|---|---|---|
| 文案、规格与脚本配置 | references/video-script.md | references/tools/script.md |
| BGM、音色、字幕、花字 | references/resources.md | references/tools/resources.md |
| 产品与提示词 | references/product.md、references/prompts.md | references/tools/product.md |
| 选片与加工 | references/segments.md、references/materials.md | references/tools/segments.md |
| 生成、续产、渲染与审核 | references/cuts.md、references/video-remix.md、references/jobs.md | references/tools/cuts.md |
| 分享、发布文案与分发码 | references/delivery.md | references/tools/delivery.md |
| 试听、生图、AI 视频素材与视觉理解 | references/creative.md | references/tools/creative.md |

这些路径相对 **video-remix** 根目录，不在本技能下猜同名文件；有哪一份就按所属技能读取入口读取。独立使用时，本技能的 mcp-flow／platform／aigc-production／delivery 分册足够路由常见动作，字段仍以本轮真实工具契约为准。

对话媒体展示另同步同一基线的 `message-ui/SKILL.md`，本技能可独立使用的摘要见 [presentation.md](presentation.md)；不要求其他环境支持 GEA 的展示围栏。

## 产品与口径

`get_product_prompts(product_id,prompt_type)` 一次一类，可读 `video_script_create / material_generation / material_segment_tags / material_segment_review / video_cut_review`。写／改文案、配置脚本前本轮读 `video_script_create` 全文；生成 AI 素材前读 `material_generation`，服务端不自动拼进 prompt。空 prompt 是未配置，读取失败才是阻塞。

`video_script_rewrite / publish_copy_generate` 只能写不能读，不能列入必读清单或假称已读；分享上实际发布文案可用 `manage_share_publish_copy(action="read")`，见 [交付分册](delivery.md#分享层发布文案)。QC 标准与判定由平台维护；改共享口径需明确授权，整份覆盖，不凭空编原文备份。`update_product` 只改 name／description／tags，已不接收 workspace_id；迁移产品所属空间去后台。

`list_products` 只返回 id、name 和 workspace_id，详细资料、数量与切片标签查 `get_product`。读取和更新产品时均可从返回值取得 workspace_id，用它选资源、建分享分组。

脚本标签取 `get_product().segment_tags`，已登记的标签即使 count 为 0 也能写稿。产品分类 tags 和库存系统筛选项不写入脚本。`get_video_script_visual_counts` 的 null 表示无法计数，原因查 failed。

## 脚本字段：先文案，后配置

create／update 共用顶层 `title / product_id / video / config / vo_rewrite_prompt / segments`，无嵌套 script 对象；`script_id` 仅为 update 的定位入参。**product_id 现在必填**，漏交或空串直接 422，形状合法也不代表实际存在。

第一阶段直接创建正文，只交标题、产品、语言、分段文案与画面条件，不查资源、不提前配 video／TTS／BGM：

```json
{
  "product_id":"<真实产品id>",
  "title":"<品牌命名>",
  "config":{"language":"中文"},
  "segments":[{"id":"1","type":"dubbing","content":"<纯口播正文>","ai_rewrite":true,
    "visual":{"mode":"material_segment","props":{"product_id":"<同一产品id>","tags":["<产品真实标签>"]}}}]
}
```

示例只有形状，不能提交占位 id。video 未交按 9:16／30fps／1080×1920，其他配置按当前工具缺省；**此时没 TTS 不是错误，不可直接生成口播混剪**。创建只回 id、标题、产品、段数；完整真身靠 get_video_script，文案确认后才配置资源。

第二阶段读取最新 `get_video_script`，整份回写六个顶层字段和定位用的 script_id。保留已有 `vo_rewrite_prompt`，空值不自行编写。完整保留 config 及每段的设置，特别是 `duration_seconds`、`transition`、存量 `effect` 和整个 `visual` 对象。后者包含 mode、props、arrangement_mode、shot_transitions 及旧版 shot_transition。只改指定字段，回读核对。

- content 只放纯文案，不写 `【】 / [#...] / （停顿）` 等标记。成片 voiceover_rewrite 中的标记属于后端改写层，原样理解，不倒改脚本。
- 一段一个标签。material_segment 的 props.product_id 显式填本脚本产品；按模式设置 props，query 非空才向量检索。额外键可原样保存和返回，组装只解释该模式支持的键。**没有时长过滤键**，不写 duration_ms_lt，长素材按语义窗口取景。
- 用户点名切片才用 material_segment_ids + props.segment_ids；该模式绕过自动审核筛选，应说明使用范围。type 仅用 dubbing／original，不写未实现的 digital_human。
- **vo_rewrite_prompt 默认不填**。优先调整原稿，必须逐字保留的段用 ai_rewrite=false；仅用户明确要脚本级护栏，或本批实际改写普遍跑偏且需局部修复时再补。已有明确要求的值不能被整份替换清掉。
- 配置有口播的脚本必须有真实音色，config.tts 至少 volume + voices，speech_rate 按当前口径；每片候选随机一个，整片共用。分段指定用 segments[].tts.voice。配置确认后才允许做 demo。
- BGM 用 category + props.categories（分类名）或 ids + props.ids；水印用 config.compliance_watermark={enabled,mode,position}，mode 为 segments／global，生成工具不收旧水印参数。
- 字幕只用 v2 的 style_ids／font_ids。贴图 mode 目前只支持 category；音效只在分段 sound_effects，mode 为 category／ids。新花字用 remotion_effects：folder + props.folder_id 或 ids + props.ids，props.params 必填；旧 effect 仅保留存量。分段所需设置按当前口径落到对应段，不能只写全局摘要。
- 发布文案按需配 config.publish_copy={topic,language,tag_count,fixed_tags,optional_tags}；固定标签数≤总数≤候选总数。只影响之后新成片，不声称已回填历史视频。

## 花字播放与模板字段

`segments[].remotion_effects.props.play_mode` 只收 `segment / once`，默认 segment：

- segment：随本段铺满，模板动画较短时停在末帧，不是循环重播。
- once：按模板自身时长播完即止；模板比本段长时在本段结尾截断。

它与 `props.x / y / scale` 都是特效片段自己的排版与时长字段，与 `props.params` 同级；不能塞进 params、写到全局 config 或用贴图 play_mode 代替。只改指定段的播放方式，保留文案、选片与其他轨道；整份回写保留原值，配置确认与 demo 确认按当前版本核对。枚举错误按 422 提示修正。

`list_effect_templates(folder_id,...)` 的 folder_id 必填，返回 params 与 width／height／fps／duration_in_frames，以及可空的 `preview_url / preview_content_type`。预览现签地址按 `video/webm` 展示视频，`image/png / image/gif` 展示图片；没有预览时不编造。`update_effect_template` 返回相同形状，组件 code 仍没有读取入口。只改模板参数时按真实同名键修改，拿不到源码就不覆盖 code。模板 params 整组替换；修改共享模板需有该范围授权，普通脚本配置不隐含修改模板库。

## 画面编排

`segments[].visual.arrangement_mode` 与 mode、props 同级，**不放 props 或全局 config**。

| 值 | 行为 | 使用时机 |
|---|---|---|
| random_interval（缺省，不必写） | 按 config.shot_interval 切镜，在素材内随机取一段 | 常规混剪，保留当前默认 |
| full_sequence | 本段每条素材从开头整段播完再接下一条，最后一条按段剩余时长截取 | 用户明确要“素材整段播完／不要随机截取”时，仅对指定段使用 |

两种模式都按相同条件选材，只影响口播段的镜头长度。`full_sequence` 按素材自身时长备料。画面候选数看 visual_count。无口播段忽略 arrangement_mode。

## 时长与转场

| 分段 | 时长与换镜 |
|---|---|
| 口播 `dubbing` | 跟随实际口播音频。按镜头间隔或上节的整段顺播方式铺画面 |
| 无口播 `original`，未指定时长 | 完整播放一条视频，图片显示一个 `config.shot_interval` |
| 无口播 `original`，指定时长 | `segments[].duration_seconds` 取大于 0、最多 3600 的秒数。按全局 shot_interval 换素材并铺满指定时长 |

无口播段不生成口播与字幕，视频保留原声。`config.shot_interval` 默认 3 秒，取值大于 0 且不超过 60 秒。指定时长的无口播段可用时长除以换镜间隔，向上取整估算镜头数。预计总时长按各段相加给区间，图片按显示时间计。成片实际秒数取 `composition.duration_in_frames / fps`。

新稿无转场要求就硬切。用户指定时按接缝所在位置配置，改其他内容时保留现有值。

| 接缝 | 字段 | 生效方式 |
|---|---|---|
| 分段首镜入场 | `segments[].transition` | 数组中第一个受支持的条目 |
| 同段第二镜起 | `segments[].visual.shot_transitions` | 最多 30 个候选，每个接缝随机取一个。指定一种就只写一个。空数组直接切换，未配置时才沿用旧版单个 `shot_transition` |

每项都要给中文名 `name`、已实现的 `type`（各 1～60 字）及正整数帧数 `durationInFrames`。段内转场实际长度不超过对应镜头。快速淡化可写成 `{"name":"快速淡化","type":"quickFade","durationInFrames":6}`。

平台没有转场清单查询工具，可按下表选取。

| 名称 | type | 名称 | type |
|---|---|---|---|
| 右推滑入 | slideInFromRight | 底部擦入 | wipeFromBottom |
| 左推滑入 | slideInFromLeft | 快速淡化 | quickFade |
| 硬切闪光 | hardCutFlash | 径向缩放模糊 | radialZoomBlur |
| 交叉变焦模糊 | crossZoomBlur | 缩小进入 | zoomOutEnter |
| 梦幻变焦白闪 | dreamyZoomWhiteFlash | 胶片灼烧 | filmBurn |

## 资源与试听

用产品的 `workspace_id` 查可见资源，包含本空间和公用资源。省略时查全库。按分类随机选取时，拿到真实分类名或文件夹 id 就停。只有用户要选具体条目、预览或需要模板参数时才查明细。

| 资源 | 可按 workspace_id 筛选 | 查具体条目时必填 |
|---|---|---|
| BGM | list_background_music_catalogs | list_background_music 的 catalog |
| 音效 | list_sound_effect_catalogs、search_sound_effects | list_sound_effects 的 catalog |
| 贴图 | list_sticker_catalogs | list_stickers 的 catalog |
| 花字 | list_effect_template_folders，行上带 workspace_id | list_effect_templates 的 folder_id |
| 字体、字幕 | list_fonts、list_subtitle_styles_v2 | 按需传关键词及分页参数 |

前四行的明细工具不收 workspace_id。catalog 取分类返回的 name，keyword 不能替代它。

音色只有 `search_tts_voices(queries,limit)`：queries 1～10 条描述，每组最多 50 条（缺省 5），返回 query + voices[] 的 voice_type／platform／resource_id／name／score，以及可空的 `sample_url`。跨描述分数不比较；按语气、人群、场景写有区分度的描述。空结果先换 3～5 个描述、limit=10 再查一次，仍空就报告环境查不到可用音色，不造 id、不把试听当检索。

火山音色 config.resource_id 用真实返回；其他平台按自己的参数。试听优先播放已有 `sample_url`；用户需要指定文字试听时用 `generate_speech(text,voice_type,resource_id,speed_ratio,voice?)`，显式给已检索到的 voice_type，返回 audio_url／duration_ms，没有 force／cache_hit。已明确要这次单条试听时可直接做，不另加一次确认。同参数可能复用；不为验证而额外生成整批音频，成片口播由混剪任务生成。资源展示见 [presentation.md](presentation.md)。

当前已撤下：list_tts_voices（音色浏览）、synthesize_speech（旧试听名）、search_stickers（按描述找贴图）、list_video_generation_models（模型目录）、request_segment_covers（补封面）。不要加载或调用它们；贴图先查分类，再带 catalog 和可选的名称关键词查条目，补封面去后台。模型档位见 [aigc-production.md](aigc-production.md#模型档位)。

## 切片预览与视觉理解

- `list_product_segments(product_id,tag?,skip,limit,with_urls=false)` 只列未过期切片，最新在前。total 是过滤后的条数。行上含 `kind`，不含 product_id。库存筛选可用真实标签或系统项「全部、未分类、风险、缺封面、横屏、< 1.6秒」。
- 预览含未上架或 reject 的切片时加 `with_urls=true`。按 `kind` 选播放器或图片，`kind=image` 的 `video_url` 就是图片原图地址。需要封面时取 cover_url。
- 按描述召回仍用 `search_video_segments`，只回已发布且 pass 的切片。能预览 reject／未上架素材不代表它可自动入混剪，不改平台结论来凑候选。
- 用户要理解某段视频或图片时，`understand_visual(prompt,url,file_type="video",fps=1)` 只读返回 `{content}` 文字，不入库，不改切片名称、标签或审核，也不需要增加确认节点。它按需使用，不成为出片步骤、素材人审的替代品或额外 QC。
- url 为公网可直取的 http(s)，本轮刚取得的现签地址可用，私网、localhost 和本地路径不可用。file_type 为 video／image；视频 fps 为 1～5，图片忽略 fps。需要结构化结论就在 prompt 写明格式，返回字段本身仍只有 content。
- 一次一文件、同步返回，默认超时上限 300 秒。`invalid_arguments` 修入参，`visual_understanding_failed` 核地址与失败原因，`visual_understanding_not_configured` 报凭据配置缺口；不靠重复调用猜结果。要重跑并写回切片理解才用 `understand_segments`，它会覆盖名称、描述、标签及平台审核，须有相应修改授权。

## 登记图片与视频切片

只在用户要导入已准备好的素材时使用。平台生成的视频走[候选确认与入库](aigc-production.md)。

1. `create_upload_tokens(uploads)` 每次最多 20 个文件，逐项给 filename、content_type、content_length。purpose 默认 material，登记切片用 segment，只有这种用途可关联父素材 material_id。音乐、音效、贴图、字体、成片和效果预览的后续登记走后台。
2. 按 `tokens[].index` 对齐文件。用已授权的上传能力在一天内按返回的 headers 向 upload_url 执行 PUT，保留 object_key。未签出的项按 failed 定位，全部失败先读 `failed[0].error`。环境不能上传时改走后台，未传成功不登记。
3. `register_uploaded_segment(product_id, object_key, ai_generated, kind)` 只用已上传的受管对象键。默认 video，直接登记剪好的视频，不裁剪或转码。单张图片给 image，作为 ImageClip 候选。AI 生成的素材标明 ai_generated=true。
4. 从返回值核对 id、kind 和 video_url。新切片按授权用 `understand_segments` 写入理解、标签和平台审核结果，再走素材人审。下载用 `create_download_tokens`，每次最多 20 个受管对象键，按 failed 的 index、object_key 和 error 处理缺项。

## 任务、批次与状态

| 用途 | 提交与回读 | 关键区别 |
|---|---|---|
| 生成 | generate_video_cuts → get_video_cut_generation(job_id) | 逐条落库，无幂等。failed 时保留成功项，逐条查 issues |
| 续做 | continue_video_cut_generation(job_id, quantity? 或 retry_positions?) | 追加数量或补做失败序号，见[补齐本批混剪](mcp-flow.md#补齐本批混剪) |
| 回查 | list_video_cut_generations → list_video_cut_generation_cuts(job_id,skip,limit) | product_id、script_id 至少给一个，同传时脚本优先。最新任务在前，按实际存在的 cut 计数 |
| 删批次 | delete_video_cut_generations(job_ids) | 连带删除同批成片、不可回滚；授权与回读见 rework.md，不执行自动清理 |
| 单条 | get_video_cut(cut_id,with_draft) | voiceover_rewrite／tts_speaker_id／review／composition／publish_copy。需要全时间轴才取 draft |
| 删单条 | delete_video_cut(cut_id) | 按明确授权删除，核返回的 id 和 deleted，再查清单 |
| 渲染 | render_video_cuts(cut_ids,codec,quality,idempotency_key) → get_render_jobs(job_ids) | jobs 与 failed 分开处理；duration_seconds 是画布总时长，cut 已删时可为 null |
| 平台审核 | review_video_cuts(cut_ids) → 任务列表或单条 review | 只收已导出；审核 success 且 pass 才计可交付 |
| 生图 | generate_image → get_image_generations(job_ids) | 提交只拿任务。成功后从 images 取图，见[生图与参考图](aigc-production.md#按需生图与参考图) |
| AI 素材候选 | generate_video_material → get_material_generations(job_ids) | 单条也传数组；success + approval_status=pending 仅可预览，未入库 |
| 候选入库／放弃 | decide_material_generations(job_ids,decision) → get_material_generations(job_ids) | 用户选中才 approve，其余按明确选择 dismiss；success + segment_id 非空才算入库 |
| 素材任务历史 | list_material_generations(product_id?,status?,skip,limit) | total + items，含 id／product_id／status／approval_status／object_url／created_at |
| 分享发布文案 | manage_share_publish_copy 的 read／generate／status／save | 异步生成草稿与保存分开；save 带最新 revision |
| 抖音分发码 | manage_share_distribution 的 preview／create／status | 同一 options 与 source_fingerprint；就绪才给 claim_url |

**混剪容量与进度**

新建或追加每轮可给 1～300 条，单任务累计最多 3000 条，单轮组装预算 600 秒。日常先做 1 条 demo，后续每轮最多追加 10 条。`quantity` 为累计目标，失败不回退。`generated_count` 为已落库数。`error` 只报首个问题，完整缺口看 `issues[]`，`retry_positions` 在本轮结束后清空。

只对 failed 任务中仍列在 issues 的序号补做。选中已成功或重复的序号、任务仍在跑时，遇到 `video_cut_generation_busy` 先刷新状态和缺项。追加和补做同传会报 `invalid_arguments`。原任务已删时不能续做。

**批量与分页**

列表默认 20 条，每页最多 100 条，工作空间、分类、文件夹不分页。普通批量按 100 个 id 以内提交，list_segment_task_statuses 最多 100 个，update_segments 建议每批不超过 200 条，便于处理 failed。删除批次无通用 100 条限制。get_render_jobs 和 get_image_generations 超过 50 个 id 自动拆批。

**渲染与交付**

渲染另有 queued／canceled。渲染幂等基键用 8～55 字符，同稿原样重试复用，改草稿换新键。`update_video_cut(cut_id,draft)` 整份替换，沿用来源脚本，不传 script_id。改后重渲重审，旧导出不代表新稿。生成、导出、审核分开报，暂无审核结论不算 reject。

[分享与分组](delivery.md#分享与分组)、发布文案和分发码各自的数量限制、幂等与恢复见交付分册。成片没有 artifactId，不把 download_url 当飞书附件 id。

## 异步轮询

- 提交返回 pending／queued 只表示受理。记住本轮全部 id，用上表对应查询工具跟到本阶段终态；没有通用 get_job，不用生成调用充当查询。
- 首次等5秒再查；状态无变化时按8／16／30秒延长，单次等待封顶30秒。GEA 用 `sleep({ms:5000})`，其他环境用实际等待能力；不在一段执行脚本里循环阻塞。
- 等待返回 aborted=true 或用户打断时停止轮询，交回已知状态；未中断则等待后必须查询，不能用等待结果代替任务结果，也不以 sleep 作为本轮最后一步。
- 整批按 id 对齐 items／missing，每个已受理任务都查到 success／failed 才报告生成结束；渲染 canceled 单独记录。缺失 id 或未到终态的项明确报最后查询状态，不算完成、不重提交。素材另分「候选可预览」与「用户选中后入库完成」，后者还要核 segment_id。
- 一次只等当前阶段，等待期间不启动其他生产阶段，不跳过确认。list／get 同步返回，本身无需先等；任务持续无进展时核实际状态与错误并报告，不猜完成时间或承诺后台继续。

## 页面与地址

Host：`https://clipo-remix.tezign.com`。

| 交回 | 路径 |
|---|---|
| demo 本次列表 | /dashboard/products/materials/cut-generations/{job_id}?product={product_id} |
| 脚本页 | /dashboard/products/materials/scripts/{script_id}?product={product_id} |
| 单条编辑器 | /cut/{cut_id} |
| 切片列表 | /dashboard/products/materials?product={product_id} |
| Remix 视频交付 | /dashboard/products/materials/shares?product={product_id} |
| 分享／分组 | 使用 get_video_share／get_video_share_group 读回的 share_url |
| 抖音分发码 | 使用 manage_share_distribution 的 status 读回的 claim_url |

share_url 是长期页面地址；video_url／output_url／object_url／download_url 为短时效地址，过期重读原工具或按对象键重签，不从 URL 猜对象键。页面“审核”触发平台 AI 审核，demo 用户看列表后在对话回意见即可。

`get_video_share().videos[]` 包含 `cut_id / name / duration_seconds / video_url / cover_url`，cover_url 可空；现签视频与封面只供本轮展示，不取代 share_url。对话展示方式与允许嵌入的页面见 [presentation.md](presentation.md)。
