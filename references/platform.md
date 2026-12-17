# 平台字段与工具摘要

同步来源：[video-remix main](https://git.tezign.com/AI/gea-clipo-remix-ai/-/tree/main/agent/skills/video-remix)，基线提交 `f93d7b1c0551e0a92270af6dc1a53f83a67f7720`（2026-12-17）。本页摘录当前字段、两阶段建稿与工具使用方法；不复制本地 QC 规则、自检表或额外 brief 规划。业务流程见 [mcp-flow.md](mcp-flow.md)。具体 schema、可用性与服务端错误以本轮环境为准。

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

`get_product().segment_tags` 包含产品登记但没有切片的标签（count=0），不包含“风险／未分类／缺封面”等系统口径。0 不拦写稿；`get_video_script_visual_counts` 的 null 表示数不出、原因看 failed，不能当作 0。标签和资源 id 只取真实返回。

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

第二阶段以最新 get_video_script 为底整份 update：video／config／segments 带全，vo_rewrite_prompt 已有非空值也保留；默认空串不自行填。遗漏其他字段可能回默认，分段少写会丢失。逐段保留 `visual / sticker / sound_effects / remotion_effects / tts / split_screen / show_subtitle / effect（存量）`；visual 三项 mode／props／arrangement_mode 整段带回。config 的 language／subtitle_enabled／shot_interval／edit_type／cover／compliance_watermark／subtitle_style／bgm／tts／sticker／publish_copy 同样保留。新增或删除分段只影响本次指定范围。

- content 只放纯文案，不写 `【】 / [#...] / （停顿）` 等标记。成片 voiceover_rewrite 中的标记属于后端改写层，原样理解，不倒改脚本。
- 一段一个标签。material_segment 的 props.product_id 显式填本脚本产品；props 只用 product_id／tags／query／score，query 非空才向量检索。**没有时长过滤键**，不写 duration_ms_lt，长素材按语义窗口取景。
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

两者使用同一套选材条件，只改变镜长，不改口播／字幕／音效／贴图／特效；某段启用不影响其他段。full_sequence 的镜数按素材自身时长算，候选数量仍由 visual_count 返回；original 段本来整段播，不读取这个键。枚举写错当场 422；整体更新时已有编排值不能丢。

## 资源与试听

分类／文件夹随机只读对应 catalogs／folders，取得分类名／folder_id 就停；只有锁定具体资源 id 或需看模板规格才翻条目。默认资源选择以产品当前口径与本次要求为准，不设本地名单或固定资源数量。

音色只有 `search_tts_voices(queries,limit)`：queries 1～10 条描述，每组最多 50 条（缺省 5），返回 query + voices[] 的 voice_type／platform／resource_id／name／score，以及可空的 `sample_url`。跨描述分数不比较；按语气、人群、场景写有区分度的描述。空结果先换 3～5 个描述、limit=10 再查一次，仍空就报告环境查不到可用音色，不造 id、不把试听当检索。

火山音色 config.resource_id 用真实返回；其他平台按自己的参数。试听优先播放已有 `sample_url`；用户需要指定文字试听时用 `generate_speech(text,voice_type,resource_id,speed_ratio,voice?)`，显式给已检索到的 voice_type，返回 audio_url／duration_ms，没有 force／cache_hit。已明确要这次单条试听时可直接做，不另加一次确认。同参数可能复用；不为验证而额外生成整批音频，成片口播由混剪任务生成。资源展示见 [presentation.md](presentation.md)。

当前已撤下：list_tts_voices（音色浏览）、synthesize_speech（旧试听名）、search_stickers（按描述找贴图）、list_video_generation_models（模型目录）、request_segment_covers（补封面）。不要加载或调用它们；贴图用 list_sticker_catalogs／list_stickers 的分类或名称关键词，补封面去后台。模型档位见 [aigc-production.md](aigc-production.md#模型档位)。

## 切片预览与视觉理解

- 盘标签库存用 `list_product_segments(product_id,tag?,skip,limit,with_urls=false)`，`total` 是当前过滤条件的数量，只返回未过期切片、最新在前；行上没有 product_id。默认不带地址，要预览任意切片（含 reject／未上架）时加 `with_urls=true`，取得现签 `video_url / cover_url`。
- 按描述召回仍用 `search_video_segments`，只回已发布且 pass 的切片。能预览 reject／未上架素材不代表它可自动入混剪，不改平台结论来凑候选。
- 用户要理解某段视频或图片时，`understand_visual(prompt,url,file_type="video",fps=1)` 只读返回 `{content}` 文字，不入库，不改切片名称、标签或审核，也不需要增加确认节点。它按需使用，不成为出片步骤、素材人审的替代品或额外 QC。
- url 为公网可直取的 http(s)，本轮刚取得的现签地址可用，私网、localhost 和本地路径不可用。file_type 为 video／image；视频 fps 为 1～5，图片忽略 fps。需要结构化结论就在 prompt 写明格式，返回字段本身仍只有 content。
- 一次一文件、同步返回，默认超时上限 300 秒。`invalid_arguments` 修入参，`visual_understanding_failed` 核地址与失败原因，`visual_understanding_not_configured` 报凭据配置缺口；不靠重复调用猜结果。要重跑并写回切片理解才用 `understand_segments`，它会覆盖名称、描述、标签及平台审核，须有相应修改授权。

## 任务、批次与状态

| 用途 | 提交与回读 | 关键区别 |
|---|---|---|
| 生成 | generate_video_cuts → get_video_cut_generation(job_id) | 每轮全有全无，无幂等；业务每轮最多 10 条 |
| 补量 | continue_video_cut_generation(job_id,quantity) | quantity 是追加数；先等任务 success／failed，已删任务不能继续 |
| 回查 | list_video_cut_generations(product_id,script_id,skip,limit) → list_video_cut_generation_cuts(job_id,skip,limit) | 定位本批并分页去重，以实际存在的 cut 为准 |
| 删批次 | delete_video_cut_generations(job_ids) | 连带删除同批成片、不可回滚；授权与回读见 rework.md，不执行自动清理 |
| 单条 | get_video_cut(cut_id,with_draft) | voiceover_rewrite／tts_speaker_id／review／composition；需要全时间轴才取 draft |
| 渲染 | render_video_cuts(cut_ids,codec,quality,idempotency_key) → get_render_jobs(job_ids) | jobs 与 failed 分开处理；duration_seconds 是画布总时长，cut 已删时可为 null |
| 平台审核 | review_video_cuts(cut_ids) → 任务列表或单条 review | 只收已导出；审核 success 且 pass 才计可交付 |
| AI 素材候选 | generate_video_material → get_material_generations(job_ids) | 单条也传数组；success + approval_status=pending 仅可预览，未入库 |
| 候选入库／放弃 | decide_material_generations(job_ids,decision) → get_material_generations(job_ids) | 用户选中才 approve，其余按明确选择 dismiss；success + segment_id 非空才算入库 |
| 素材任务历史 | list_material_generations(product_id?,status?,skip,limit) | total + items，含 id／product_id／status／approval_status／object_url／created_at |
| 分享发布文案 | manage_share_publish_copy 的 read／generate／status／save | 异步生成草稿与保存分开；save 带最新 revision |
| 抖音分发码 | manage_share_distribution 的 preview／create／status | 同一 options 与 source_fingerprint；就绪才给 claim_url |

通用 pending／running／success／failed，渲染另有 queued／canceled；生成、导出与审核状态分开。无审核结论不是 reject。list limit 缺省 20，按≤100 分页；普通批量 id 按≤100，list_segment_task_statuses 最多100，create_upload_tokens／create_download_tokens 最多20。update_segments 与分享／分组清单按≤200；删除批次不受通用100条限制，仍只提交明确授权对象。

渲染幂等基键用 8～55 字符，同稿原样重试复用，改草稿换新键。没有通用 get_job；响应不明先回查，不重放生成调用。update_video_cut(cut_id,draft) 整份替换，来源脚本沿用，不额外塞 script_id；改后重渲重审，旧导出不代表新稿。

分享标题／视频名前缀各≤100字、单条视频名称≤120字；分组名≤100字，share 的 cut_ids／分组 video_share_ids 每份≤200。业务分包仍按已确认 brief，不因 API 上限擅改数量。成片是对象存储的现签媒体，没有 artifactId，不把 download_url 当飞书附件 id。

发布文案与分发码的完整入参、幂等键、用户确认与恢复见 [delivery.md](delivery.md)，不把渲染的幂等规则套到这两个工具。

`get_material_generations` 按 job id 回 items／missing，每项除生成 status 外还含 approval_status、object_url 与可空的 segment_id／segment；生成成功不等于已入库。`decide_material_generations` 只收真实 job_ids 和 decision（approve／dismiss），返回 items 的 id／status／approval_status；确认后继续回查所选项的切片映射，不能把待选项当历史映射缺失来猜 id。具体流程见 [AIGC 素材](aigc-production.md)。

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
