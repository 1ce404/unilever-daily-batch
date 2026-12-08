# Clipo Remix MCP 生产步骤

服务 `https://clipo-remix.tezign.com/mcp`，工具名前缀 `clipo-remix:`。平台操作只用这些工具，不写代码调接口。工具做不到的记 [mcp-gaps.md](mcp-gaps.md)。

## 目录

- [异步规则](#异步规则)
- [脚本 JSON 真实结构](#脚本-json-真实结构)
- [② 写稿前读平台规则](#-写稿前读平台规则)
- [⑤ demo：建脚本到审核](#-demo建脚本到审核)
- [⑥ 量产与补位](#-量产与补位)
- [⑦ 交付](#-交付)
- [④ AIGC 素材](#-aigc-素材)
- [返工](#返工)
- [平台共享数据](#平台共享数据)

## 异步规则

写工具只返回 id，按 id 读回到 `success` / `failed` 才算结束。

1. 提交前在 `$R/mcp/<brief_id>.json` 记意图：工具、参数摘要、条数、时间。返回后补 id。续跑先读它。
2. `pending` / `running` 只等，不重提。超时或断线先读回；读回找不到就停下报告，不重复提交（会重复扣费）。
3. 提交是异步的：同品牌所有 brief 一轮全部提交，不等上一条完成。
4. 读整批状态用 `clipo-remix:list_video_cuts(product_id, limit=100)` 读第 1–2 页（列表按时间倒序，新批次在前），按 `script_id` 过滤。不逐条轮询。
5. 带草稿的 `clipo-remix:get_video_cut` 每条约 27KB，每条 cut 只在出片后读一次。
6. `output_url`、`video_url`、`cover_url` 是现签地址，过期重读，不当长期链接保存。

## 脚本 JSON 真实结构

以下是平台上一条生产脚本的实际结构（力士 1202-L01），写回时按这个形状：

```json
{
  "title": "1202-L01-力士精油香氛洗发水-洗完就顺",
  "product_id": "<产品 id>",
  "video": {"aspect_ratio": "9:16", "fps": 30, "width": 1080, "height": 1920},
  "config": {
    "language": "中文",
    "cover": {"mode": "random_frame", "files": []},
    "subtitle_enabled": true,
    "subtitle_style": {"version": "v2", "x": 0, "y": 310, "font_size": 36, "align": "center",
                       "padding": 30, "style_ids": ["…5 个样式…"], "font_ids": ["…3 个字体…"]},
    "shot_interval": 1.7,
    "edit_type": "zoom_black_bg",
    "bgm": {"mode": "ids", "volume": 0.2, "props": {"categories": [], "ids": ["…6 首…"]}},
    "tts": {"volume": 1, "speech_rate": 1.4, "voices": [{"id": "…", "platform": "volcengine", "voice_type": "…"}]},
    "sticker": null
  },
  "vo_rewrite_prompt": "# 用户要求\n- ……",
  "segments": [
    {
      "id": "1", "type": "dubbing", "content": "审过的口播原文", "ai_rewrite": true,
      "visual": {"mode": "material_segment", "props": {"tags": ["头发干枯毛躁"]}},
      "transition": [], "effect": null, "sticker": null, "show_subtitle": true, "tts": null, "split_screen": null
    }
  ]
}
```

两个要点：

- **画面有两种写法。** 默认 `{"mode": "material_segment", "props": {"tags": [...]}}`，平台在标签下全部素材随机选片。用户明确指定素材或限定候选时才写 `{"mode": "material_segment_ids", "props": {"segment_ids": [...]}}`。
- **花字和音效挂在段上。** `effect: {"template_id": "...", "params": {"text": "一梳到底"}}`；`sound_effects: {"mode": "ids", "volume": 0.1, "props": {"category": "产品出场", "ids": [...]}}`。结尾箭头是 `sticker: {"mode": "category", "props": [{"category": "戳直播间头像-箭头", "position": "center", "x": 0, "y": 0, "scale": 1, "rotation": 0}]}`。

## ② 写稿前读平台规则

| 工具 | 用法 |
|---|---|
| `clipo-remix:get_product(product_id)` | 产品能打开、描述、各标签切片数。标签为 0 的段画面会落空，告诉用户 |
| `clipo-remix:get_product_prompts(product_id, "video_script_create")` | 原文存 `$R/platform/<key>-video_script_create.txt`，`brief_card.py` 读它 |
| `clipo-remix:search_video_segments(query, product_id, tags)` | 用户指定素材或限定候选池时选片段 |
| `clipo-remix:list_product_segments(product_id, tag)` | 核对某个标签下到底有几条可用素材 |

## ⑤ demo：建脚本到审核

**0. 闸门**：`review_doc.py gate --brief <id> --stage demo`，exit 0 才继续。它同时打印脚本标题、分享名、分组名。

**1. 取模板**（每个产品只做一次）：`clipo-remix:list_video_scripts(product_id)` 找到该产品最近一条脚本，`clipo-remix:get_video_script(script_id)` 读出 `config` 与各段挂的 `effect` / `sound_effects` / `sticker`。后续新脚本沿用同一份 `config`，不改音色。

**2. 建脚本**：`clipo-remix:create_video_script(title, product_id)`。标题取闸门打印的值。

**3. 整份写**：`clipo-remix:update_video_script(script_id, script)`。

- 段数 = brief 段数；每段 `content` 逐字等于审过的文案，`ai_rewrite: true`。
- `visual` 按上面的两种写法之一。
- `vo_rewrite_prompt` 的「# 用户要求」写禁用词、`keep_terms`、各段 `alt`。
- `config` 原样沿用模板。

**4. 回读核对**：`clipo-remix:get_video_script(script_id)`。段数一致、每段一字不差、每段 `ai_rewrite` 为真。不一致就停，报给用户，不生成。

**5. 生成**：先报条数。`clipo-remix:generate_video_cuts(script_id, quantity, add_compliance_watermark=true, compliance_watermark_position="bottom_right", compliance_watermark_mode=<config watermark.mode>)`。demo 只出 1 条。

**6. 读回新 cut**：`clipo-remix:list_video_cuts(product_id)` 按 `script_id` 过滤，比提交前多出来的就是这批。

**7. 改写闸门**：每条 `clipo-remix:get_video_cut(cut_id, with_draft=true)`，按 `overlay` 轨 clip id `s<段>-<序>` 把同段字幕按序号用「，」拼回该段口播，写进 `$R/mcp/rewrites.json`：`{cut_id: {"brief_id": "...", "texts": ["每段全文"]}}`。跑：

```Bash
python3 -I scripts/lint_copy.py --config $C --run $R --rewrites $R/mcp/rewrites.json
```

被拦的 cut 不渲染，记驳回原因。不用「，」拼接会把多句连成一句，误报短句超长。

**8. 改草稿（一次渲对）**：`clipo-remix:update_video_cut(cut_id, draft)` 后 `clipo-remix:get_video_cut(cut_id, with_draft=true)` 回读。这一轮一次改完：

- 音量：`audio` 轨 `bgm_volume`，`voiceover` 轨 `voice_volume`，`sound_effects` 轨 `sfx_volume`（产品 config 优先）。
- BGM：配了 `bgm_categories` 时用 `clipo-remix:list_background_music` 从这些分类换。
- 禁用画面：`main` 轨命中 `banned_footage_words` 或 `banned_footage_files` 的，换同标签下的合格素材，时长不变。
- 角标：`watermark.ai_only` 时「内容由AI生成」只盖 AI 镜头，右下角。
- `no_confetti` 为真时删礼花贴图，只留结尾箭头。
- `clipo-remix:check_video_cut_assets(cut_id)` 报失效素材时先换。

**9. 按 [qc-rules.md 的交付闸门清单](qc-rules.md#交付闸门)逐条自查**，不过的当场修。

**10. 渲染**：`clipo-remix:render_video_cut(cut_id)` → `clipo-remix:get_render_job(job_id)` 到终态。失败只重提这一条。

**11. 审核**：渲染成功的整批 `clipo-remix:review_video_cuts(cut_ids)`；用 `clipo-remix:list_video_cuts` 读 `review_status`，`clipo-remix:get_video_cut` 读 `review.result` / `review.reason`。

**12. 发 demo**：`clipo-remix:create_video_share(cut_ids, title, group_id)`，标题加「demo待检查」。

## ⑥ 量产与补位

1. `review_doc.py gate --brief <id> --stage bulk` 通过后再生成；单稿需求超过15条，先按用户对增稿与否的选择分配；单稿交付上限20条。
2. `clipo-remix:generate_video_cuts(script_id, quantity=缺口)`。条数 = 该稿目标交付数 − 已合格数（含demo），不双倍产。
3. 新 cut 先执行第 6–8 步，并按交付顺序回读产品实拍真实源片；依据 [writing.md 的非AI产品实拍规则](writing.md#6-每句配什么画面)核对整批组合与相邻换源分镜数，不达标先换合格源。再执行第 9–11 步质检、渲染和审核。缺几条补几条。

## ⑦ 交付

1. 当天一个品牌一个分组：`clipo-remix:list_video_share_groups` 找同名；没有才 `clipo-remix:create_video_share_group(name)`。
2. 每 10 条一个分享：`clipo-remix:create_video_share(cut_ids, title, group_id)`。
3. 回读：`clipo-remix:get_video_share` 核条数，`clipo-remix:get_video_share_group` 核分享数。
4. 下载：用 `clipo-remix:get_video_cut` 现签的 `output_url` 下载到 `本地交付/YYYYMMDD-品牌/`，核对文件数。
5. 换版本用 `clipo-remix:update_video_share(share_id, cut_ids=...)`；改标题用 `title`；单条改名用 `clipo-remix:rename_share_video`。

## ④ AIGC 素材

1. `clipo-remix:generate_video_material(product_id, prompt, quantity, duration, ratio="9:16", generate_audio)`，每条单独计费，先报条数。
2. `clipo-remix:get_material_generation(job_id)` 或 `clipo-remix:list_material_generations` 读到终态。
3. 成功后成为切片：`clipo-remix:update_segments(segment_ids, tags=["AI-MMDD-素材方向"], tag_mode="replace", ai_generated=true)`；`clipo-remix:list_segment_task_statuses` 等理解完成。
4. 不合格的：`update_segments(..., review_result="reject")` 或设 `expire_at`，不进素材池。删除不在工具面上。

## 返工

| 场景 | 做法 |
|---|---|
| 改某段口播 | 用户批准新稿后 `rewrite_video_cut_segment_voiceover(cut_id, segment_id, content)` → 重渲 → 重审 |
| 去花字 / 换禁用源片 / 补角标 / 调音量 | `get_video_cut(with_draft=true)` 存原稿 → 改 draft → `clipo-remix:update_video_cut` → 回读 → 渲染 → 审核 |
| 只改 BGM | 同上，只动 `audio` 轨；解码视频帧哈希全同才可沿用旧视觉检查 |
| 换开头 | `clipo-remix:search_video_segments` 选新素材 → 只改第 1 段 main clip → 渲染 → 审核 |
| 已交付分组换新版 | `clipo-remix:update_video_share` 换清单，旧独立分享保留 |
| 只重审 | `review_video_cuts(cut_ids)`，不重新生成 |
| 画标签重钉 | `clipo-remix:get_video_script` 存原稿 → `clipo-remix:update_video_script` 只改 `visual` → 回读 |

## 平台共享数据

`clipo-remix:update_product`、`clipo-remix:update_product_prompt`、`clipo-remix:update_segments`、`clipo-remix:create_effect_template`、`clipo-remix:update_effect_template` 改团队共用数据。先说清改什么，用户同意再做；原值存 `$R/backup/`，改后读回核对。

[PROTOCOL]: 变更时更新此头部，然后检查 CLAUDE.md
