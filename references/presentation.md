# 对话中的媒体展示

用户要看画面、听声音或查看页面时，按[当前同步版本](platform.md)的 message-ui 约定展示。文字、表格和可打开的页面链接照常交回。

GEA 工作台支持 `clipo-ui` 时使用下文契约。Codex 等其他环境按其实际媒体展示工具、附件或 Markdown 链接交回，不输出环境不识别的围栏，也不为展示额外生成、渲染或下载素材。纯文案与配置确认不加媒体块。

## 结果与地址

| 场景 | 类型 | 使用实际结果 |
|---|---|---|
| AI 候选选择 | video | get_material_generations 的 object_url，按本轮全部成功候选编号，caption 写序号、用途和待选状态，序号对应真实 job_id；未入库不编标签或审核结论 |
| 已入库 AI 素材 | video | 选中项取得真实 segment_id 后，用 segment.video_url 或 object_url；segment.cover_url 作 poster，caption 写实际 name／tags／review，并交切片列表 |
| 静帧、生图 | images | 从 get_image_generations 成功项取 images[].url，标明用途或尺寸。只有 job_ids 时报告进度 |
| 音色与配音试听 | audio | 优先 search_tts_voices 的 sample_url；指定文字试听用 generate_speech 的 audio_url，注明音色、语速 |
| 选片 | video／images | search_video_segments 或 list_product_segments(with_urls=true) 返回的 video_url。kind=image 时该字段是原图，放 images。只看封面取 cover_url |
| 未渲染 demo | embed | 本次混剪任务页，必要时单条 /cut/{cut_id}；继续给任务页链接，标「待你确认」，不取不存在的成片 URL |
| 渲染成片 | video | get_render_jobs 的 download_url 或 get_video_cut 的 output_url，注明实际审核结论与时长；duration_seconds 可空，不猜秒数 |
| Remix 分享交付 | embed | get_video_share／get_video_share_group 的 share_url；逐条看片才加 videos[].video_url，cover_url 作 poster |
| 按公开地址理解画面 | video／images | understand_visual 使用的同一真实地址，另附文字结论；结论不替代平台审核 |
| 其他资源 | audio／images／video | BGM／音效的 url 和实际时长，贴图 url，模板 preview_url 按 preview_content_type 选 video/webm 视频或 image/png、image/gif 图片 |

DAM 日期目录分享和其他外站页面用 Markdown 链接，交付文本仍按 [dam-delivery.md](dam-delivery.md) 给可复制的一行，不嵌入 GEA 白名单外的站点。

候选超过单块上限时按下文限额拆成多个 video 块，保留完整连续编号；超过整份上限时，余项以带编号的真实链接交齐并说明展示范围，不能静默省略后当作用户已选。用户回复保留序号后，按 [AIGC 流程](aigc-production.md) 确认入库并回查切片；候选可播放不代表已进库。

## GEA clipo-ui 契约

每条最终回复正文末尾最多一个小写 `clipo-ui` 围栏，内容为合法 JSON：`{"v":1,"blocks":[...]}`。不加注释、尾逗号或多余文字。每块包含 type、items，可有 title；不输出示例或占位地址当结果。

| type | items 必填 | items 可选 | 每块最多 |
|---|---|---|---:|
| images | url | alt、caption、href、aspect | 12 |
| video | url | poster、title、caption、aspect | 8 |
| audio | url | title、caption | 4 |
| embed | url、title | height | 2 |

- 整份 JSON 最多 32 KB，最多 6 个块，合计最多 24 项。文字字段最多 120 字，URL 最多 2048 字符。超量会优先保留前面的项，发送前按实际地址长度控制大小，余项用编号链接补齐。
- aspect 只收 16:9、4:3、9:16、3:4、1:1、21:9；视频默认16:9，图片默认4:3，按实际比例选择。embed.height 为240～720，默认480；embed.title 是必填的可访问名称。
- 媒体地址取本轮工具返回或用户提供的真实公网地址，不猜、不改写。现签 video_url／cover_url／audio_url／images[].url／download_url／output_url／object_url／preview_url 过期就重读原工具，文字同时保留长期页面链接。
- embed 只允许 `https://clipo-remix.tezign.com` 的 `/share/`、`/dashboard/`、`/cut/` 页面。任务页／编辑器按 [platform.md](platform.md#页面与地址) 用真实 id 构成；其他域名、接口地址和 http 页面用 Markdown 链接。
- 整个块只放 https 地址。写不出合法块或环境未支持时交真实链接与文字，不伪称媒体已展示。

媒体展示不触发写操作、生成授权或用户通过。业务的素材、配置、demo 确认与整批交付顺序仍按 [技能入口](../SKILL.md)。
