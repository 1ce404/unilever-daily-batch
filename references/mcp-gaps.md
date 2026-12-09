# 工具能力与缺口处理

当前契约摘要见 [platform.md](platform.md)。旧的“无生成任务查询／无法同任务续生成／无批量渲染／读不到实际改写与音色”记录已过时，不再据此绕行。

- 生成进度用 `get_video_cut_generation`；同任务补量用 `continue_video_cut_generation`。
- 本批混剪用 `list_video_cut_generation_cuts`，不再用旧的 `list_video_cuts`。
- 渲染用 `render_video_cuts / get_render_jobs`，素材轮询用 `get_material_generations`。
- `get_video_cut` 可返回实际 `voiceover_rewrite` 与音色字段，无需从字幕猜回口播。
- AI 起草脚本链路已下线；Agent 按当前 `video_script_create` 自己写。`video_script_rewrite / publish_copy_generate` 无读口，不尝试读取。
- 资源库／字幕样式维护、撤回分享等不在本轮工具面时如实报告，交用户在平台处理。不用代码调私有接口，也不新增临时平台调用脚本。

发现能力缺口时，先核本轮工具定义，再记实际报错、受影响对象和可行下一步。未经确认的缺口不写成永久限制。
