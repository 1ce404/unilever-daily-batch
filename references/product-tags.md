# 产品标签与切片

日常写稿先看产品摘要中的画面标签。找不到目标名称、要给新素材打标或用户要求维护标签时，再查该产品的标签字典。

## 找到目标标签

| 想知道什么 | 查哪里 | 怎么用 |
|---|---|---|
| 哪些标签已有切片 | `get_product(product_id).segment_tags` | 只列已启用且有切片命中的 `{tag,count}`，count 大于 0。脚本 `visual.props.tags` 每段取一个真实名称 |
| 某个标签是否登记或停用 | `list_product_tags(product_id,scope="all",skip,limit)` | 读 `items[].name / enable / id`，包含已停用和还没挂切片的标签。修改用 id，打标用名称 |
| 这段脚本能选几条画面 | `get_video_script_visual_counts` | 以该段实际条件计算。0 表示缺料，null 表示无法计数，查 failed |

字典默认 `scope="enable"`，只看停用项用 `scope="disable"`。从 skip=0 开始，默认每页 20 条，最多 100 条。启用项在前，同一状态按创建时间倒序。每项返回 id、name、enable、created_at、updated_at，不带 product_id，按查询的产品保存对应关系。判定未登记前，按 total 查完 all 的所有页。

**脚本需要「通勤」，产品摘要里却没有时**，照常写稿，按字典结果处理画面缺口。

- 已启用但暂无切片，标明待补料，不重复建标签。
- 已停用，说明现状。确需恢复且获授权时，按原 id 启用。
- 尚未登记，保留画面意图，按授权新增。未核实的名称不直接写进脚本。

## 给切片补标签

1. 核对产品、切片和目标标签。AI 理解按 `material_segment_tags` 从启用项挑一个，没有启用项就留空。已命中时跳过写入，缺新名称时先[登记并核实启用状态](#按条维护字典)。
2. 仅给本次选中的切片追加时，显式用 `update_segments(segment_ids=[...],tags=[目标名称],tag_mode="add")`。默认 replace 会整组替换。**add 和 remove 都会清掉切片上已停用或不属于当前字典的旧标签**，先读原值。若会改到授权范围外的标签，先说明影响，保留原状。
3. 逐项核 `failed[]`。遇到 `segment_tag_not_allowed`，按 rejected 和 allowed 回查所属产品与启用状态，只修复失败项。回读实际标签，挂回脚本时再核该段画面数。

仍找不到画面时，核对名称、上架与平台审核状态、重新理解后的标签和脚本检索条件。系统筛选项只用于[查库存](platform.md#切片预览与视觉理解)。单条标错只改该条。整批同类误标先核标签提示词，按授权修改并仅对受影响切片重跑 `understand_segments`，它会覆盖手工标签及审核结果。

## 按条维护字典

写前说明影响，沿用已明确覆盖本次产品和操作的授权。登记、修改、删除每批最多 100 项。改名、启停和删除的 tag_id 取自本产品全量字典。

| 操作 | 入参 | 结果与影响 |
|---|---|---|
| 新增 | `create_product_tag(product_id,names,enable?)`，名称去首尾空白后 1～64 字，默认启用 | 核 created 与 failed。只登记名称，不会给已有切片打标。重名报 product_tag_name_taken，空白或超长报 invalid_arguments，全部失败时整批报错 |
| 改名或启停 | `update_product_tag(product_id,updates)`，每项给 tag_id 和需要改的 name 或 enable，至少改一项，不能传 null | 核 updated 与 failed。改名会同步改掉该产品切片上的旧名。停用会让标签退出后续选用，已有切片上暂时保留 |
| 删除 | `delete_product_tag(product_id,tag_ids)`，自动去重 | **不可恢复，同时摘除该产品所有切片上的同名标签**。只对明确授权删除的项执行。分开核 deleted、missing 和 failed，missing 可能是不属于此产品 |

写后回查字典和受影响的切片。部分成功时按 index、名称或 tag_id 对齐结果，不重放整批。改名或删除不会同步修改 `material_segment_tags` 的文本。若提示词或脚本仍引用旧名，列明影响，只改已授权范围。

当前环境没有字典工具时，继续用已核实的画面写稿，标明无法核实的标签状态。需要维护的项交后台处理，不向 `update_product` 传 tags 覆盖整组。
