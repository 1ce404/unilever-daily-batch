# 分享、发布文案与抖音分发码

只在整批混剪齐备、渲染与平台审核完成后交付；日常顺序与数量按 [mcp-flow.md](mcp-flow.md)。本册的发布文案和分发码是按需动作，普通分享不自动附带生成文案、保存文案或发码授权。

工具按用途读取：分享 `create_video_share / get_video_share / update_video_share / list_video_shares / rename_share_video`；分组 `create_video_share_group / get_video_share_group / update_video_share_group / list_video_share_groups`；发布文案 `manage_share_publish_copy`；分发码 `manage_share_distribution`。GEA direct 按 [工具加载](platform.md#工具加载) 点名，其他环境使用本轮真实工具入口。

## 分享与分组

- `create_video_share` 只收已经导出的成片，本业务只点名当前版本平台审核 pass 的 cut。`product_id / script_id` 标记归属；跨多脚本只给产品归属。用户已授权本批交付时继续执行，不逐动作重复问。
- 默认每 brief 一份分享，保持 10／AHC 15 条与余量规则，不按 API 上限重拆 brief。使用品牌当天的分组时先查后复用。分组清单更新先读现状，再整份回写，保留本次范围外成员。
- 清扬常规交付从对应产品的「视频交付」选取实际分享，同步到当天 DAM 目录并交回该目录链接。另有分组分享需求时处理分组。多稿归并与归档按 [清扬每日 DAM 入库与分享](dam-delivery.md#清扬每日-dam-入库与分享)。
- 分享 `cut_ids` 与分组 `video_share_ids` 每份按≤200；标题、视频名前缀和分组名≤100字，单条视频名称≤120字。名称放不下时说明受限字段，不能擅改已确认产品、分类或命名内容。
- `get_video_share` 回读 videos 的实际 cut_id、条数与 share_url；videos[] 还含 name／duration_seconds／现签 video_url／可空 cover_url，可按 [presentation.md](presentation.md) 展示。分组用 `get_video_share_group` 核成员。改分享清单是整份替换，不能用空清单清空；只改单条名称用 `rename_share_video`。
- share_url 是长期页面，视频／下载地址是现签媒体；分享页没有人审按钮。完成后贴当前真实链接，并区分已分享、已下载、文案已保存和分发码已就绪。

## 分享层发布文案

使用 `manage_share_publish_copy`，固定链路 **read → generate → status → save**；用户已给具体文案时可 read 后直接 save，不额外调用 AI 生成。

| action | 必要入参 | 实际作用 |
|---|---|---|
| read | share_id | 读 revision、config、逐条 publish_copy／needs_review 与 latest_generation_id |
| generate | share_id、idempotency_key，可给 cut_ids／overwrite／config | 提交异步草稿任务，尚未保存到对外分享 |
| status | share_id、generation_id | 回查该次草稿进度与逐条文案 |
| save | share_id、changes | 以最新 revision 保存指定范围的最终文案 |

1. 先 read 看现状与缺口，保留原内容、revision 和用户点名范围。`publish_copy=null` 才表示没有文案；needs_review 如实保留，不自行解释成已确认。
2. 要生成草稿时，给 `idempotency_key`：1～128 位 `[A-Za-z0-9_-]`，不是渲染工具的 8～64 字符规则。同一计划的响应不明或重试沿用原 key，先回查已有 generation，不换 key 重复提交。
3. config 按“本次入参 → 分享配置 → 来源脚本配置”取值，至少 topic 与 language；tag_count 为0～20，fixed_tags≤20、optional_tags≤100。只补缺文案默认 `overwrite=false`；要覆盖已有内容或点名 cut_ids 时，必须有该范围的明确授权。
4. 记录 generate 实际返回的 `latest_generation_id` 或生成任务 id，再用 status 查询；不凭分享 id 推造任务 id。取不到 id 就回读已有对象、说明缺口，不重放生成来找结果。
5. 生成成功只得到草稿。交回拟保存的 body／tags、对应 cut 和覆盖范围；已有同一内容／范围的保存授权可沿用，否则取得确认后才 save。不给“已生成”冒充“已保存”。
6. save 的结构为 `changes={expected_revision, config?, items:[{cut_id,publish_copy:{body,tags,generation_id?}}]}`。body≤2000字、tags≤20条；AI 来源的条目保留 generation_id。expected_revision 取最近一次 read／save 返回值，不猜数字或自行加一。
7. revision 过期先重读、对照并发修改，只重新提交本次已授权的变更；不拿旧整批清单覆盖别人刚保存的文案。save 后再 read 核真实结果，贴原分享页，无需重建分享。

脚本 `config.publish_copy` 控制之后新成片自动生成文案；分享层工具用于读取、补写或重生成已分享视频的文案，不改脚本、共享提示词或成片。`publish_copy_generate` 提示词依然没有读口，不能与分享上实际文案的 read 混淆。

## 抖音分发码

使用 `manage_share_distribution`，固定链路 **preview → create → status**。先确认用户需要发码及具体计划；已有相同分享、数量、分配与有效期的明确授权就沿用，不重复确认同一计划。

使用实际单份 `share_id`。该工具通过分享所属工作空间的连接归档成片，同时创建抖音分发码。首次归档按 [确认入库位置](dam-delivery.md#确认入库位置) 核目标。预览位置有出入时，先报告差异。只需归档时走 [Remix 交付页同步到 DAM](dam-delivery.md#通过-remix-交付页同步到-dam)。

| action | 必要入参 | 实际作用 |
|---|---|---|
| preview | share_id、options | 读码的分配数量、发布文案、DAM 归档位置与 source_fingerprint |
| create | share_id、同一 options、source_fingerprint、idempotency_key | 创建分发批次，返回 batch_id |
| status | share_id、batch_id | 回查入库／建码结果，就绪后读取 claim_url |

options 使用本轮工具契约：

```yaml
platform: douyin                 # 当前只支持抖音
code_count: 3                    # 1～20，实际值按用户已确认计划
allocation: copy_all             # copy_all / split_equal / split_custom
counts: []                       # 仅 split_custom 提供，每条≥1，最多20个
name_prefix: <确认的名称前缀>     # 必填，≤75字
starts_on: <开始日期>            # 必填，取用户约定，不猜日期
expires_on: <到期日期或null>     # 必须显式提供，null也需有依据
per_person_limit: 1              # 1～10000，按本次约定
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
