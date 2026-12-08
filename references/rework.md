# 返工与交付修订

本文件收成片返工、任务级直接交付及进度沟通规则。主流程见 ../SKILL.md，工具用法见 [mcp-flow.md](mcp-flow.md)。改动前先报范围与条数；写前备份原草稿或原清单到 `$R/backup/`，写后回读；旧独立链接不撤回。

| 场景 | MCP 做法 |
|---|---|
| 不够数 | 对原脚本 `clipo-remix:generate_video_cuts`，条数 = 缺口；新 cut 走完改写闸门、渲染、审核 |
| 生成失败 | 先读回确认没有新 cut，再对原脚本重提同样条数 |
| 渲染失败 | `clipo-remix:render_video_cut` 只重提失败的那条 → `clipo-remix:get_render_job` |
| 改了平台审核提示词 | 不重新生成；`clipo-remix:review_video_cuts` 重审指定 cut |
| 去花字 / 换禁用源片 / 补 AI 角标 / 调音量 | `get_video_cut(with_draft=true)` 存原稿 → 改 draft → `clipo-remix:update_video_cut` → 回读 → `clipo-remix:render_video_cut` → `clipo-remix:review_video_cuts` |
| 改某段口播 | 用户批准新稿后 `clipo-remix:rewrite_video_cut_segment_voiceover` → 重新渲染、审核 |
| 用户明确要求换开头 | `clipo-remix:search_video_segments` 选新素材 → 只改第 1 段 main clip → 同上渲染、审核；默认允许开头重复，不自动执行 |
| 已交付分组换新版 | `clipo-remix:update_video_share` 换清单或 `clipo-remix:create_video_share` 新建后 `clipo-remix:update_video_share_group` 收组；回读条数 |
| 分享改名 | `clipo-remix:update_video_share`（标题）/ `clipo-remix:rename_share_video`（单条） |
| 按店铺拆组 | `clipo-remix:create_video_share_group` 新组 → `clipo-remix:update_video_share_group` 调整清单 |
| 画面标签重钉 | `clipo-remix:get_video_script` 存原稿 → `clipo-remix:update_video_script` 只改 `visual.props.tags` → 回读 |
| 透明特效 | `clipo-remix:create_effect_template` / `clipo-remix:update_effect_template`（模板库）；旧成片要改 draft 的 effect clip 才生效，只改 effect 轨，先试 1 条 |

## Clipo自定义Remotion兼容性（2026-12-02实测）

- 沙箱只开放截图/实际报错列出的Remotion导出：AbsoluteFill、useCurrentFrame、useVideoConfig、interpolate、interpolateColors、spring、measureSpring、Easing、random、Sequence、Series、Loop、Freeze、Img、staticFile。禁止直接使用delayRender、continueRender、cancelRender；不能将标准Remotion运行环境的可用API当作Clipo已开放能力。
- 需要保留确定花字的字体时，可将已授权本地字体的指定文字转为SVG字形路径，避免模板运行时依赖异步字体加载。只改模板库不足以证明旧cut已更新，改后回读cut实际code与params，再重渲。
- RemotionClip.props.params序列化最多32000字符；准备图片数据等参数时检查真实文件成功与有效编码，失败输出不能作为图片或代码参数继续提交。
- 现MCP未提供转场目录/原生transition字段完整结构，不能猜枚举。当前单条demo可用切点前原镜头的真实末帧和沙箱公开函数制作4/5帧短衔接，主字幕在其上、声音和时间轴不变；不拿非对应封面或出错成片帧冒充原素材。
- 导出状态success不能证明自定义模板实际正常；用户退回运行错误时，修复后必须检查受影响的三处花字和转场实际帧，确认无错误卡/空白文字，再交该修正版。不把这项技术验证扩为全批内容审核，也不伪造用户demo通过。

## 用户接管检查或直接出片

先按用户原话区分范围。只接管平台内容审核时，通过skill命令在brief或state顶层记录 `content_review: {mode: "user", instruction: "原话", by: "用户"}`；这不自动免除其他检查。用户明确说“别QC了直接出”时，停止当次范围内新增QC、抽帧和由此展开的新返工，按现有已完成输出直接分享、下载；不把该次指令改为以后默认免检。

直接交付单独保存用户原话、批次/brief、精确视频键、当前render和输出对象清单及链接/下载数量，不修改技术QC、实际看图、平台审核或三道人审的通过字段。渲染尚未完成的只报在途；用户先前退回的旧片不自动复活。直接出片不扩大视频、TTS或AIGC预算；已提交的修正版完成后可更新对应交付，不另起任务凑数。直接交付记录存 `$R/mcp/direct-delivery.json`，不伪造通过。

## 先做demo、稍后客户检查

用户明确委托先选素材/钩子并制作demo、稍后再检查时，按原话在brief的`demo_production_authorization`保存`mode: demo_only_before_review`、`by: 用户`、`quantity: 1`、当前文案指纹与AI标签、`review_pending: true`。brief仍为draft，不填写脚本/AI素材/demo通过。此许可只让每组首条demo进入制作；原生成任务已存在后仍由demo人审拦住续产，新增或改稿使指纹失效。单条AI试样用任务`preview_ai_hook_ids`绑定，不能冒充人审批准池或扩为量产5条。原生剪辑先停在`demo_prepare_pending`，整篇配音与时间轴准备好才渲染；分享标为待客户检查。

导出这类demo时，`clipo-remix:create_video_share` 标题注明“待客户检查”，回读后下载。进度单列“demo待客户检查”，不要求追加QC或自动补齐量产。

## 交付节奏与进度

- 已批准的demo及时续产；一个组的检查或修复不阻塞其他组独立的素材、demo和已授权批量。已授权范围继续执行，只有新增收费或超出用户已授权的变更范围才需要补充确认；不能重复问同一授权。
- 进度先用 `clipo-remix:list_video_cuts` 整批读一次，按组报“已出片/在途、检查通过、已分享、已下载”，并说明数据更新时间。严格检查数不能代替实际出片数；提交、渲染完成、分享、下载也不是同一阶段。有直接交付时引用其导出收据，与严格通过数分开。
- 完成时间基于当前队列、剩余步骤和实际进度给出；没有可靠依据就报阻塞点，不给“15–25分钟”等猜测。可能赶不上用户时间点时立即说明，并先交已完成组，不让用户反复催问才发现仍缺demo或尚未量产。
- 返工先汇总同一cut的已知修改；未变的render复用现有有效凭据，改动条目一次重检。不要把技术抽帧说成全片听审或抖音UI验证；不要因修后才发现的轻微观感问题无限延后已授权交付。
- 交付分组按本次约定的产品、组号和顺序核对。一个产品/组只保留当前约定的一条链接；修正版替换旧版/单条demo的分组成员，独立旧链接和退回证据保留。不要让旧版/新版同名brief2并列造成重复或缺组误解，也不能仅为去重擅改产品编号。
- 完成时分别回读分享条数和本地下载条数。按用户要求直接导出的写“已导出/已下载”，不能写“全部QC通过”。

[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md

## 用户委托检查后量产

用户明确说“你确认满足要求后批量”时，保存原话与精确brief/V02..V10范围。先实际检查当前demo、字体/音色/素材与包装数量、声音资源及时间轴、改写与人物/包装分配计划。检查有未过项就先修；不能将条件授权写成客户亲自看过或伪造approval/demo_approval。检查通过后用 `review_doc.py approve-demo --brief <id> --delegated "<用户原话>" --note "<检查项与证据>"` 记录，`gate --stage bulk` 才放行。它不增加预算，仍按缺口生成并逐条复核。默认三道人审流程保持；本分支只适用这份明确委托、已履行检查的范围。

用户明确立即重做被退demo时，改稿后重新走脚本人审；新稿不沿用旧批准。

用户要求Clipo内统一品牌入口时，复用指定已有分组，`clipo-remix:update_video_share_group` 合并分享清单；保留旧独立分享。

在有效委托下，已实际检查的单条平台误报，只在交付记录里写独立结论与证据；不改AI结果，不伪装用户看过，不因模板随机就豁免真实遮挡/断词/音画问题。

## 已确认demo续产与CTA多段换源（2026-12-02）

- demo通过确认的是已审脚本语义、人物标准和剪辑包装，不代表量产复制整份时间轴。量产按writing.md开启所有分段ai_rewrite，在语义、术语及机制不变的范围内逐条换说法；实拍按相应标签从合格源初选，回读后按writing.md的产品实拍组合规则调整。仅用户明确要求逐字固定口播或固定某一源时执行该限定，不能把单条demo的临时ai_rewrite=false与固定实拍源推广到整批。AI素材按aigc-standards.md的交付数配比与差异要求扩池并绑定。
- 保留已确认包装方法，使用各条实际改写后的配音、字幕与时间槽；不能用demo音轨或整份draft覆盖平台生成的差异。按本条素材选择记录绑定AI源，S3产品外观、S4真实质地、S6匹配机制的CTA分别从合格源随机组合。新素材需更新对应前镜末帧，花字位置和CTA推进时间跟随本条关键词。花字和声音按用户当前授权执行：本次非CTA不加贴纸；CTA保留引导直播间头像的箭头，不加装饰特效或新增音效（用户2026-12-02最新补充），不因通用花字音效清单擅自补声音。
- CTA推进可能由多段VideoClip构成。换套组必须替换整个S6时间窗内的所有段，包括逐帧推进与尾部停留；source startFrom连续，保留scale曲线、字幕、花字与口播。只换6-0会导致后半回到旧素材。回读全部引用，再检查实际结尾的完整套组与标识不裁切。
- 整份更新脚本时始终携带原product_id，回读确认关联仍在；不能因工具省略字段导致产品关联丢失。

- 分享范围限制（Clipo实测2026-12-02）：update_video_share只能纳入原分享来源生成批次，跨批次返回video_share_cut_out_of_scope时，先确认原清单未变；create_video_share用完整已导出cut_ids创建一份分享，再将品牌分组里的旧demo成员替换为新分享，保留旧独立链接。回读新清单条数、顺序和分组成员。
