# scripts/
> L2 | 父级: ../CLAUDE.md

本模块把排期推进为待审 brief，再驱动批量成片。
common 提供共享规则；各命令复用其配置与人审校验。
平台批量入口为 clipo_batch；内容复核不等同结构检查。
State 原地合并条目，保留批量循环引用。
复审固定最新输出对象，并核对受理数量。
复审前备份状态，提交前保存对象与请求意图。
按 brief 换分享前保存旧分组与旧分享。
新分享逐条回读输出对象；旧独立链接不删除。
报告与交付清单分列平台结论和用户复核。
产品平台提示词是日常音色选择的唯一来源。
本地不覆盖或按音色名单、配音性别否决。
实际音色留档；音量与声音质量门禁保留。

成员清单
sku_av_sync.py: 当前共性音画语义规则同步51项创建/改写/视频审核提示词，普通审核补入实际语义错误条目，保留SKU例外及其他规则，完整回读；不改素材/旧任务、不出片。
sku_subtitle_sync.py: 用户暂定全部51项主字幕36号，三类平台提示词备份/差异/完整回读，保存本地产品ID策略，不改旧任务或出片。
subtitle_size.py: 按当前产品ID策略应用、核对脚本和草稿主字幕字号；保留坐标、花字、封面、水印及源内烧录文字。
subtitle_layout_audit.py: 只读盘点链接/直播间标准箭头，全动画透明像素范围测量，并用已交付成片做字幕区域对照图；候选位置待用户看图确认，不改提示词或旧成片、不云渲染。
sku_cover_sync.py: 国内三品线16项封面要求同步到平台创建/改写/视频审核提示词，保存精确差异与全字段回读，不改旧任务、不出片。
sku_cta_sync.py: 用户明确确认的SKU入口清单，精确差异/备份/逐产品回读三类提示词与本地CTA字段；保留音色BGM坐标，不出片。
cta_categories.py: CTA箭头仅复用三类标准资源，API写入口拦截临时分类及重复登记箭头。
sticker_category_cleanup.py: 用户明确删除的四类历史分类，plan备份并扫描依赖，apply先修提示词/脚本引用再归类，保留素材ID与文件。
cyber_scope.py: Cyber排期单品/CP分流、显式绿先黄后顺序、专属标签及实际源片产品范围门禁；不写平台对象。
CLAUDE.md: 本模块地图，记录命令职责与依赖方向。
ai_tags.py: AI 素材标签规则唯一出处；新标签统一「AI-MMDD-素材方向」（new_tag / name_problem），检查、备份修复与恢复标签。
aigc_gen.py: AIGC 场景生成与轮询；本地参考图上传缓存；提交前拦截不合规标签名（已提交的旧计划只提醒）、脸谱化及产品禁用（女生、慢动作）提示词，提醒卡审画面；按独立源切片入库并写 visual_sets；reject 先存旧槽位再删不合格切片，按 plan redo 换提示词补生成，每槽位每轮只重做一次（redo round 记轮次）。
aigc_materials.py: AIGC 素材组映射、源素材去重与 draft 绑定校验；不审内容。
batch_completion.py: 九组合格数量补齐；音色不设本地名单，逐条音高证据保留；只续原任务，复用目检窗口，不改文案或人审。
brief_card.py: 文案任务卡；汇总排期、规则、素材与范本；声明默认标签随机、用户指定才固定素材，不写文案；必须现读平台 video_script_create，读不到即停；卡审库只打一行指引。
clipo_batch.py: Clipo Remix 批量入口；保留平台音色配置并记录实际音色；校验人审后建脚本、生成、渲染与交付；所有品牌默认首轮 1 条 demo，用 AI 素材的须先有素材人审；submit 并发建脚本；poll 按 brief 并发读平台，素材索引与源片下载加锁只取一次，尾部缩短轮询；画面默认标签随机，用户指定才固定或限定候选；开头默认按整片差异规则分配，只有明确任务例外才复用；渲染前 prepare_draft 一次写入包装、禁用画面替换与角标，闸门不过记 failed 不渲染；只按 1 倍生成，无匹配 dry-run 收据不提交；按产品优先配置调 BGM 与口播音量，AI 角标可只盖 AI 镜头；rename-shares 按命名规则重建手建分享，split-group 按店铺拆分组，可用 --store 限定店铺，refresh-group 换成重渲后的成片，rerender 重渲临时失败的成片，sync-visuals 先备份再按 brief 重钉画面标签；poll/share 按 --brief 限定写入；pack 分享仅聚合同店铺、同产品、同日 brief；素材池可显式固定一条合格来源，不放宽风险过滤；分享视频附 cut_id，固定已审核输出，线上重渲不替换交付对象；restyle 去花字但保留转场，禁用源片按原段标签与实测时长替换；add-footage 上传本地爆款开头并等理解完成后打标签；spread-hooks 先备份，保留已错开的合格来源，只替换重复钩子；以素材 ID 识别派生切片，不重渲同源片；按 brief 分享保留旧独立链接；pack 旧路径仍删除被替换的分享。
common.py: 共享规则底座；配置、卡审库读取、飞书表格、文案指纹与三道人审凭据校验（脚本、AIGC 素材、demo）；demo 默认开启。
delivery_share.py: share 定点修订、batch 整批交付、pack 合并同产品十条新版、collect 收组、replace 替换并规范命名；默认要求平台审核通过，用户检查原话仅豁免内容审核；产品、脚本与新版对象门禁不变；写前意图、完整回读；pack 不创建分组，所有入口保留原分享。
effects.py: 力士透明特效入口；固定五个 brief 各十条与源码，同批命令排他；上传后完整回读；保留素材对象、仅续签地址；新审核受理收据与参数证据通过后才批量；只改 effect 轨道。
fetch_sources.py: 飞书源文档拉取；保存排期、团队脚本与 QC 到 run 目录。
footage_qc.py: 分类快照、画面返工与右下角 AI 角标（整片或只盖 AI 镜头）；默认保护声音；清单含用户原话时只调音量与 AI 角标；完整原草稿拒绝并发覆盖；整数源帧，替换窗口须有实测源时长，未变窗口沿用原剪辑；回读按同域媒体对象忽略签名刷新；备份续跑不重复 PUT，渲染意图防重复 POST；review 只审收据指定的新输出并核对受理数量，--wait 等整批终态后汇报驳回，不重复提交，允许重渲自动封面更新，不放宽轨道校验，不下载整批成片。
resume_batch.py: 原任务缺口续产、终态等待与本地返工契约；记录实际音色，不按名单否决；review-status 仅 GET，finish 下载送审；不改文案、不建分享。
lint_copy.py: 统一文案机械门禁；检查合规、卡审库（high 报错）、机制、CTA、开头文案差异与每段画面计划；素材分组/容量及整片差异另由production_diversity检查，明确同开头按任务授权。
overview.py: 每日品线内容总览；按周标题定位日期，不写 brief、不调用平台。
qc.py: 交付闸门；按草稿查角标、音量、禁用画面和标签；share 复核已配置的整组质量要求；独立命令汇总当前成片验收凭据；默认整片差异化，具体任务明确共用开头可登记例外。
quality_contract.py: 配置级质量契约；检查原生配置、单片、整组及当前输出凭据；开头素材不按交付条数补池。
opener_refresh.py: 已交付分组返工；固定分享成员与文案人审，逐条独立新开头，显式调音与 AI 角标；不写共享 state，下载只取指定组，旧本地交付保留恢复目录。
parse_schedule.py: 品牌日排期拆为 brief 空稿；支持周结构与固定日配额。
progress.py: 唯一进度入口，区分条件授权批量与待客户demo并显示生成任务错误，只读离线；每个 brief 的合格/目标、在途、驳回原因、交付（含 delivery_share 收据）、AIGC 计划、dry-run 收据、poll 存活与下一条完整命令；--json 给 agent，--brief 列逐条原因；clipo_batch status 调用它。
review_doc.py: 人审文档生成与飞书结果同步；approve / approve-aigc / approve-demo 按顺序记录审核者、原话与文案指纹或素材标签。
voice_check.py: 只读查询分段配音，依赖 NumPy 与 ffmpeg 记录音高比；不维护音色名单或修改交付状态；输出可指定路径，不替代听审。

法则：成员完整、一行一文件、父级链接、技术词前置。
[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md

sync_skill.py: 日常入口assert_local只核验本地SKILL/VERSION，不联网；用户明确更新或核验时才用apply/assert_current比对main与文件指纹，保护本地修改，不创建旧版备份包。

- quality_contract.py 回读配置/检查单片与整组；media_qc.py 生成本轮视频技术检查与逐镜头复核证据；asset_health.py 在渲染前拦截失效媒体。LUX本次返工辅助命令以lux_*命名；lux_final_qc.py逐镜头留证、只替换问题镜头及失效音效，提交前校验源可用性和精确dry-run，幂等区分修复轮次。只在该任务配置启用，不能把样片、批准、阈值带入其他客户。

lux_upper_rework.py: 本次brief4十条上方花字返工；4套Clipo现有模板轮换，锁定花字原文/时段以及其他轨道，原生脚本与草稿回读、媒体可用性、单次幂等渲染留证。

group_quality_rework.py: 已有分享分组只读快照、原片逐镜证据与原生资源复核；不替换产品事实。
group_rework_apply.py: 本次清扬30条授权返工，保护原声/文案/字幕时间，受检源分配、跨片频率留证、代表片后续量、原生箭头音效及当前输出交付回读；不新生成TTS/AIGC。

group_headline_fix.py: 当前30条的4处花字局部返工，三个仅改花字出现时段、一个仅缩短上方卖点关键词；保护原声、主字幕和正确的右侧头像箭头。

group_no_transitions.py: 仅删除当前已授权30条的原生转场，锁定其他完整草稿；同步四个脚本、单帧黑屏和切点逐帧检查，复核后原路径原合集回读交付。

group_bgm_rework.py: 本次清扬30条按飞书用户参考匹配已上传Clipo曲库，7首快消配乐轮换；只改BGM，实际对齐波形而非跨时刻峰值相加，渲染前门禁；解码视频帧哈希完全一致才沿用前版实际视觉检查。

reference_study.py: 参考片学习阶段只读盘点Clipo花字、贴图、音效、字幕和动画，分页留资源证据并核对近似模板字段；不上传、不生成、不改产品提示词。

task_configuration.py: 新批次只读资源/产品提示词/模板盘点，以及任务独占脚本配置；完整已审文案指纹、真实素材ID、写前意图、同名消歧、并发变化拦截与全字段回读；不生成视频，不改共享资源，不代替AI人审。

product_scene.py: AI布景与真实包装原像素的Clipo原生合成；真实PNG哈希及裁边来源锁定、dry-run、同产品代表片先检、幂等云渲染、逐条检查后AI标记入库，不代替人审。

task_demo.py: 当日已审无AI demo同剪辑精修；原生整篇1.4TTS、真实词级字幕、同标签原速足长且片内不重复镜头、原生包装重定时；精确预算与读回后同cut幂等云渲染；gain保留原音频做峰值受限线性增益并回传，patch只改授权音量及已核高光源区间，不重新配音，不自动量产。

task_bulk.py: 本批已审demo续产的整篇配音预算与回调；当前标签全库选片，按真实时间轴，原生样式/BGM/音色轮换，花字从当前已核全风格候选随机选择并保存幂等组合，按源码指纹绑定的模板坐标适配而非混用参数，产品名及成分短cue高亮；不改共享资源，不豁免审核；repair只定点换已核源窗，保护音频/字幕/包装/时间轴并重新审核。

review_rule.py: 用户明确批准后只替换产品审核的一条原文；完整备份、精确dry-run、回读，不覆盖其他条款，不豁免审核。

task_bulk.py: 使用每条实际改写全文合成；整组来源先allocate核验人物组频次，再按分配选片，不偏向旧镜头；hold保留demo并撤下用户退回批量。task_demo.build接受已核来源分配，拒绝越池与同源重复。

task_bulk copies: 导出每条实际Clipo改写和实际已采用人物组/源频次，与计划计数分开；客户退回视频不当作待媒体验收拦住返工。

task_caption_repair.py: 本次LUX新批量字幕局部重排；沿用原生产快照依赖与已缓存词级时间轴，完整产品名/成分独立短cue并高亮，保护其他轨道、声音及总时长；精确dry-run、写前备份、完整回读、同cut幂等渲染，不改在跑的生产代码或新增TTS。

task_variant_repair.py: 用户明确批准单条新稿及1次整篇TTS后的原cut修订；沿用原音色/1.4倍、已核整组选片计划与包装，独立修订目录保存原/新收据，不覆盖历史TTS；恢复后重新审核，不新增视频、不自动扩大预算。

task_variant_repair --resume: 只在已写回草稿与原计划完整一致时续渲，不再次TTS或PUT；仅接受原生补齐的空motion/transition默认值，不放宽实际轨道差异。aigc_gen的max_retries=0模式保存请求意图，禁止网络结果不确定时重复扣费。

字幕修复接受逐条完整caption_chunks且锁定全文；task_demo只在任务显式批准AI开头ID时允许该首段并保留AI角标。task_configuration可凭完整当前摘要只换首段visual，保留平台其他修改。rereview支持video-key且跳过客户退回旧片；source repair同步实际选片证据，可仅清除清单指定的main转场。reference_study previews只下载现有贴纸并检查原生透明画布的实际可见区域。

demo_authorization.py: 用户明确先做demo、稍后检查的单条制作许可；指纹和AI标签绑定，不写任何人审通过，不允许V02或批量续产。

preview_delivery.py: 单条待客户检查demo的导出清单、当前输出核验、登记与官方下载；配合delivery_share share，不伪造QC或人审通过。

title_audio.py: 从当次真实短音效库逐处同步花字出场，随机轮换并保留原轨；原生demo/batch准备接入，quality_contract检查至少一处花字及每处可发声的同步音效。

checked_batch_authorization.py: 用户明确委托检查后量产的纯本地条件校验，不写人审通过；当前demo、实际证据和数量范围每次从权威状态重新绑定。

独立字幕修复可合并明确已核实拍源替换：校验同角色、源窗、证据SHA、片内去重，保留配音/其他包装并更新实际来源凭据；原生产快照不变。

renderer_inspect.py: 只读抓当前Clipo剪辑页同源前端模块与SHA，用真实VideoClip变换源码核参数，不写平台/State，不把本地裁图当云端验收。

明确main_framing返工仅改指定VideoClip的scale/x/y，绑定已核renderer证据SHA并拒绝露出画布边缘；保留箭头、声音、字幕与所有其他轨道。

单条被退demo改稿需绑定当前原生脚本指纹、用户重做原话和新文案指纹；连续开箱可跨字幕句保持一个源，足时原速，不沿用客户批准。

连续demo角标按实际AI主镜头跨度覆盖，独立产品全名用足时完整外观，避免沿用旧短分段提前切断。

delivery_share consolidate以现有品牌组作唯一总入口，写前核全部成员、拒绝跨品牌，PATCH后回读并核原分享内容不变；不新建总组、不删视频。

task_demo snow仅给用户已确认的雪吻首5秒添加顶部背景轻雪；绑定当前render/object及新增原话，保留其余轨道，不再生成AI。

delegated_review_resolution.py仅在用户明确委托先检查后批量时逐条复核平台误报，绑定当前render/object/实际媒体SHA/原驳回及看图证据，保留AI原结论与人审字段，不适用未检/真问题。

task_voice_revision按新整篇真实词轴重定时已确认demo，不重新随机选源；只接受精确换源/去特效计划，保留前5秒与轻雪，验证所有源足时。可用已审原画面的最后实帧作8帧匹配叠化，不补长AI主镜头。

既有新分享已在总组时，replace按分享ID去重替换旧demo；consolidate重跑核实际组名并同步拥有State的总入口名，不新建组。

已批准连续开箱批量保留首5秒完整动作，第二语义段只分配5秒后实际可见时长；每个AI源绑定独立核查证据。continuous_batch_visuals只加已授权轻雪/8帧匹配叠化及精确CTA主画面构图，字幕字体/原生花字保持批量轮换。仅换朗读人时固定既有叠化出场，不随新声音移动。

product_scene 的任务级 native_code_file 绑定源码SHA和真实图SHA；单条最多6秒，可保留明确AI背景原声，跟随参数不得覆盖真实图绑定。

caption_segmentation.py: 全51SKU实际产品词保护、跨段短句规划、至少3字、无主字幕重叠/换行、真实词级时间及现有cue安全合并；通用prepare在样式分配前运行并按实际字体预检宽度，写回核全文/时段。task_demo和task_caption_repair共用，缺时间不猜；media_qc逐cue留首中尾帧，须实际逐屏看自动折行。见references/caption-segmentation.md。旧“成分必须独立cue”服从不少于3字和完整短句新规则。

bgm_policy.py: 2026-11-30全51SKU按用户分类选BGM，caliber仅清扬专用、Core/Cyber三类、HC逛逛五类、MKT优先三类、其他四类；建脚本清旧ID和品牌覆盖，原生category回读、当前源池渲染前核验、BGM时段音量回读，bulk不索引旧小池。明确任务例外需用户原话，仅限任务；不重做旧片或改混音。sku_bgm_sync.py维护153份提示词与审计，见references/bgm-categories.md。

caliber_voices.py/caliber_voice_sync.py: 用户2026-11-30最终限定仅caliber长期加入并优先直率英子2.0和译制片男2.0，实际1.2倍、无到期。Core男女声要求保留、Cyber不变；新建任务/手动配置校验、native demo/bulk实际请求和QC接入，原有候选有具体原因可回退。仅3份提示词更新，另3个清扬产品对比不变，见references/caliber-voices.md。

production_diversity.py/sku_diversity_sync.py: 用户2026-11-30确认至少4种并覆盖整片；51SKU单片实际源/近似分组去重，整组开头/正文组合/结尾/包装至少4且均衡，完整画面序列不照搬。计划前容量不足先确认AI，禁止自动凑数；opening_reuse_authorization仅按明确原话、brief及指定视觉组放行开头。模块接提交/补量/建脚本/prepare/手动配置/原生demo/bulk/交付检查，需真实预览证据，不冒充视觉自动判重。见references/production-diversity.md。

单条demo差异计划限当前V01；task_demo的demo_original_openings保留有源证据的开场原声，正文TTS单独接入。

任务批量适配花字保存逐clip的当前模板原码与适配后源码SHA，供最终来源闸门核对；进度详情展示待处理草稿的实际last_error，不把已配音误称已渲染。


task_batch_revoice.py：客户明确整批重做时，按精确当前cut/render清单一次预算整篇TTS和同cut渲染；每条保留叙述标点、统一实际speed_ratio，字幕独立按完整词组去句末标点。保留AI、原生包装与所有旧收据；无新视频或AI，TTS意图不确定不重试。

task_demo支持本任务已听审短音效palette覆盖旧默认花字音效；patch以精确prepared hash复用本地待渲染草稿，只换音效不重复包裹花字或重新TTS。
