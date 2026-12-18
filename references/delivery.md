# 分享、发布文案与抖音分发码

只在整批混剪齐备、渲染与平台审核完成后交付；日常顺序与数量按 [mcp-flow.md](mcp-flow.md)。本册的发布文案和分发码是按需动作，普通分享不自动附带生成文案、保存文案或发码授权。

工具按用途读取：分享 `create_video_share / get_video_share / update_video_share / list_video_shares / rename_share_video`；分组 `create_video_share_group / get_video_share_group / update_video_share_group / list_video_share_groups`；发布文案 `manage_share_publish_copy`；分发码 `manage_share_distribution`。GEA direct 按 [工具加载](platform.md#工具加载) 点名，其他环境使用本轮真实工具入口。

## 分享与分组

默认每份 brief 一个分享，数量按已确认的 10 条、AHC 15 条及余量规则执行。用户已授权本批交付时直接办理。清扬每日从对应产品的「视频交付」选取实际分享，按[清扬每日 DAM 入库与分享](dam-delivery.md#清扬每日-dam-入库与分享)归档并交回日期目录链接。

| 操作 | 单份分享 | 分享分组 |
|---|---|---|
| 查找 | `list_video_shares(product_id?,skip,limit)`，不传 script_id 筛选 | `list_video_share_groups(name?,workspace_id?,skip,limit)`，优先复用同空间、同品牌、同日期的组 |
| 新建 | `create_video_share` 带 title、已导出且本版审核 pass 的 cut_ids 和 product_id。单稿另带 script_id | `create_video_share_group(name,workspace_id,video_share_ids?)`，必填产品所属的非空工作空间 id |
| 改清单 | `update_video_share` 的 cut_ids 为 1～1000 条，新建同限，不能传空数组清空 | `update_video_share_group` 的 video_share_ids 最多 200 份，不能重复 |
| 回读 | `get_video_share` 核 cut_id、条数与 share_url。videos 另含 name、duration_seconds、video_url 和可空的 cover_url | `get_video_share_group` 核 workspace_id、成员与 share_url。列表、新建和更新结果也含 workspace_id |

两种清单都是整份替换，先读后改，保留本次范围外的成员。标题、视频名前缀和分组名各限 100 字。未给前缀时沿用标题，加序号后单条名称限 120 字。只改单条名称用 `rename_share_video`。名称放不下时说明受限字段，不擅改已确认的命名。

交回长期 share_url，分享页没有人审按钮。现签视频与封面按[媒体展示](presentation.md)使用。已分享、已下载、文案已保存和分发码已就绪分别说明。

## 分享层发布文案

只查单条已有文案，用 `get_video_cut` 或 `list_video_cut_generation_cuts`。`publish_copy` 为空表示没有文案，有值时含 body、tags、source、可选 generation_id、source_fingerprint 和 updated_at。要读分享配置、核版本或修改文案，用 `manage_share_publish_copy`。下列操作均传 share_id 和 action。

先用 `action=read` 取 revision、config、latest_generation_id 和每条的 cut_id、publish_copy、needs_review、current_fingerprint。按用户授权的范围选择下一步。

| 用户要做什么 | 如何处理 |
|---|---|
| 只补空缺 | `generate` 默认 overwrite=false。未点名 cut_ids 且已有全部文案时返回 `already_complete`，没有新任务，直接结束，无需轮询或保存 |
| 重写指定条目 | 给本分享内的 cut_ids（最多 1000 条）。只有确认整批覆盖时才用 overwrite=true |
| 已提供最终文案 | 跳过生成，直接准备 save |
| 成片变动后沿用原文 | needs_review=true 时先确认沿用。保持 body、tags 原样，在同一条目内把 current_fingerprint 传给与 publish_copy 同级的 `confirm_fingerprint`。改写文案时省略该字段 |

需要草稿时，用 `action=generate` 并传入 1～128 位 `[A-Za-z0-9_-]` 的 idempotency_key。同计划重试复用原键，响应不明先回查。配置依次取本次入参、分享配置、来源脚本配置，至少含 topic 和 language。tag_count 为 0～20，fixed_tags 最多 20 个，optional_tags 最多 100 个。取本次返回的 `latest_generation_id` 作为 `generation_id` 查 `action=status`，缺任务 id 时先重读，不能借用旧任务。成功得到的是草稿，交回对应视频、正文、标签和覆盖范围。

保存已确认的内容时，用 `action=save` 并传入 `changes={expected_revision,config?,items:[{cut_id,publish_copy:{body,tags,generation_id?},confirm_fingerprint?}]}`。同一范围和内容已有保存授权可沿用。items 最多 1000 条，body 最多 2000 字，tags 最多 20 个，AI 草稿保留来源 generation_id。expected_revision 用最近一次 read 或 save 的实际值。版本冲突、指纹过期或确认沿用时改了原文都可能返回 409，重读后只处理仍获授权的变更。保存后再 read 核结果，沿用原分享页。

脚本 `config.publish_copy` 控制之后新成片的文案。分享层保存不改脚本、共享提示词或成片。`publish_copy_generate` 提示词没有读口。

## 抖音分发码

使用 `manage_share_distribution`，固定链路 **preview → create → status**。先确认用户需要发码及具体计划；已有相同分享、数量、分配与有效期的明确授权就沿用，不重复确认同一计划。

使用实际单份 `share_id`。该工具通过分享所属工作空间的连接归档成片，同时创建抖音分发码。首次归档按 [确认入库位置](dam-delivery.md#确认入库位置) 核目标。预览位置有出入时，先报告差异。只需归档时走 [Remix 交付页同步到 DAM](dam-delivery.md#通过-remix-交付页同步到-dam)。

| action | 必要入参 | 实际作用 |
|---|---|---|
| preview | share_id、options | 读码的分配数量、发布文案、DAM 归档位置与 source_fingerprint |
| create | share_id、同一 options、source_fingerprint、idempotency_key | 创建分发批次，返回 batch_id |
| status | share_id、batch_id | 回查入库／建码结果，就绪后读取 claim_url |

按实际约定填写 options。只有自定义分配（split_custom）才带 counts，最多 20 个正整数。

```yaml
platform: douyin                 # 当前只支持抖音
code_count: 1                    # 默认 1，范围 1～20
allocation: copy_all             # copy_all / split_equal / split_custom
name_prefix: <确认的名称前缀>     # 必填，≤75字
starts_on: <开始日期>            # 必填，取用户约定，不猜日期
expires_on: <到期日期或null>     # 必须显式提供，null也需有依据
per_person_limit: 1              # 默认 1，可给 1～10000 或 null
```

- preview 先展示平台、码数、分配方式、日期、每人份数、文案与 DAM 归档位置。未明确的参数只追问缺失项，示例默认值不等于用户授权。
- create 必须使用 preview 的同一 options 和返回的 source_fingerprint；参数或来源内容有变化就重新 preview。幂等键为1～128位 `[A-Za-z0-9_-]`，同计划重试用同一 key；响应不明先回查已有 batch，不换 key 重建。
- 发码对外且不可回滚，可能被领取。用户尚未授权这份具体计划时，先交可核对的预览，确认后才 create；生成普通分享不隐含发码授权。
- status 返回就绪结果前只报真实进度。claim_url 是登录 Clipo 打开／下载二维码的地址，不能用 share_url 或现签视频地址替代。
- 分别记录 DAM 入库与发码结果。平台缺少文件级数量或实际位置时明确写出未核实的项，按实际结果计算入库条数。部分入库失败仅恢复平台支持的失败范围。
- `distribution_unavailable` 表示工作空间未配成片存放位置或未启用分发码，报告实际阻塞，不改参数硬试；`distribution_not_found` 核分享／批次 id；缺 options 的 domain_error 按字段错误修正。

## 恢复与边界

保留 share_id → 文案 revision／generation_id 或分发 batch_id → 幂等键／预览 fingerprint／用户原话的对应关系。只查文案或进度就只 read／status；只要分享链接就不创建分发码。变更分享清单或文案后重新核发码来源，不能复用旧预览假称仍一致。

成片不在 Artifacts，download_url／video_url 不是 artifactId；发飞书消息或文件需有相应明确指令和真实可用的文件入口，不因已建分享自动发送给其他人。
