# 成片从 Clipo 分享直接入 DAM

适用于用户明确要求成片入库／分发的交付阶段。能力依据为 2026-12-14 当前 Clipo Remix MCP 定义；本次 skill 更新只核对契约，未创建真实 DAM 批次。工具可用性与返回字段以执行当轮为准。

## 入口与范围

`manage_share_distribution` 自动使用分享所属工作空间的 DAM 连接，完成 DAM 归档和抖音分发码创建。无需先下载视频、Safari 上传或自行调用 Clipo HTTP 接口；不猜 tenant、group、文件夹 id。输入是实际单份 `share_id`，不是分享分组 `group_id`；多份分享分别执行并保留对应关系。

此工具同时建分发码，并非已验证的“纯归档不建码”入口；建码也不等于发布到抖音。仅更新技能、查进度、生成素材或要求本地下载，不授权创建 DAM 批次。用户只要求纯归档且未授权伴随建码时，先预览并说明入口限制，确认该具体路径后再创建；已授权同一路径及范围不重复问。不要为规避限制自动改走浏览器或私有接口。

前置：当前版本目标成片已渲染、按授权完成平台审核、严格命名并建好分享；`get_video_share` 回读实际条数与当前输出。已有可用分享复用，不重复生成、渲染、改名或另建同份分享。

## 预览 → 创建 → 回查

1. `action="preview"`，传实际 `share_id` 和 options。回读每码分配数量、发布文案、DAM 归档位置，以及 `source_fingerprint`；给用户准确的归档位置和伴随分发码结果预期，不声称已入库。
2. 在已有授权范围内 `action="create"`，传**同一 options**、预览返回的 `source_fingerprint` 与本份分享本版的稳定 `idempotency_key`。保存返回的真实 `batch_id`。分享内容或 options 改变时先重新预览，不沿用旧 fingerprint。
3. `action="status"`，传同一 `share_id` 与 `batch_id`，按平台状态查询到终态。入库完成与建码完成分别认领，码就绪后记录真实 `claim_url`；用户登录 Clipo 可打开或下载二维码。只有实际返回的成功结果才计入完成。

当前参数：

| 字段 | 含义 |
|---|---|
| action | preview／create／status |
| share_id | 实际单份分享 id，三种 action 均需传 |
| options.platform | 当前只支持 douyin |
| options.allocation | copy_all（每码全量）／split_equal（均分）／split_custom（按 counts） |
| options.code_count | 分发码数量，按用户分发需求选择 |
| options.counts | split_custom 的数量数组，按当前校验与预览结果核对 |
| options.name_prefix | 批次／码名前缀，沿用已确认交付分类 |
| options.starts_on | 必填起始日期，按当轮 schema／服务端校验格式提交 |
| options.expires_on | 必填，可为 null；不得自行设无限期或过期日期 |
| options.per_person_limit | 可选，每人领取上限，按实际需求 |
| source_fingerprint | create 使用 preview 返回的值，不自制 |
| idempotency_key | create 稳定幂等键，同一意图重试保持不变 |
| batch_id | status 使用 create 实际返回的批次 id |

缺少日期或分配方式且现有约定不能推断时，只补问必要信息；不引入额外审批清单。预览显示归档位置不符或连接不可用时先报告实际问题，不猜目标位置、不创建后再补救。若用户指定纯 DAM 文件夹而当前工具无目标参数，说明能力缺口。

## 分享发布文案

只有本次分发需要时用 `manage_share_publish_copy`，不为了 skill 更新生成文案。

- `read(share_id)` 读取现有逐片文案与 `revision`；已有正确文案保留。
- 需要生成缺失文案时 `generate(share_id,config,cut_ids?,overwrite=false,idempotency_key)`，默认只填缺失项。config 包含 `language / topic`，可含 `tag_count / fixed_tags / optional_tags`；沿用当期事实及已授权文案范围。
- 保存实际 `generation_id`，用 `status` 回读草稿；生成成功**尚未保存**。
- `save` 的 changes 传最新 `expected_revision` 及指定 items：`cut_id`、`publish_copy.body`、可选 tags，AI 草稿附原 `generation_id`。保存后 read 回查。revision 冲突先重读、保留用户新修改，不强行 overwrite。

文案保存不等于发片，不为推进建码自动改用户已有文案。若 preview 提示文案缺失，处理对应缺口后重新预览。

## 恢复与交付记录

记录 share_id → cut_ids／当前版本 → options／fingerprint／幂等键 → batch_id → DAM 实际结果／分发码实际结果／claim_url。状态查询失败按已有 batch_id 恢复；create 超时、断线或无 id 先按当前支持能力读回，无法确定是否接收就报告未知，不重复提交。部分入库失败只处理平台支持恢复的失败范围，不另建整份批次制造重复归档。

交付分别报告：分享已就绪、DAM 已入库／在途／失败、分发码已就绪／在途／失败；平台没有返回文件级数量或位置时明确无法确认，不由分享条数推算。二维码入口不是 DAM 归档链接。不得把建码完成写成已发布到抖音。
