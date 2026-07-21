# 记忆、反馈与故障恢复

图片和视频状态目录均为 `~/.codex/state/ip-character-visual-storytelling/`。脚本仅使用 Python 标准库。完整 Prompt、创意签名和反馈只保存在本机，不写入 Skill 目录、仓库或外部文档。

首次需要写入持久记忆时，简短告知用户本机将保存角色偏好和历史 Prompt，并允许用户说“本次不记录”或关闭记忆。用户退出时跳过所有写入。

## 图片记忆

命令格式：

```bash
python3 scripts/memory.py --state-dir ~/.codex/state/ip-character-visual-storytelling <action>
```

业务参数通过 JSON stdin 传入。

### 生成前读取

```json
{"character":{"name":"规范中文名","source":"作品名","english_name":"English Name","aliases":["简称"]}}
```

使用 `prepare`。先满足原著锚点、全局规则、角色锁定项和错题，再设计新版本。

### 记录图片生成

使用 `record-generation`：

```json
{
  "character":{"name":"规范中文名","source":"作品名","english_name":"English Name"},
  "prompt":"完整中文 Prompt",
  "signature":{
    "support_team":"阵营或场景归属",
    "fixture":"对阵或场景子设定",
    "scoreboard":"信息图层或 none",
    "expression":"神态",
    "action":"唯一动作",
    "prop_ability":"道具/宠物/能力或 none",
    "outfit_integration":"服装融合",
    "fan_element":"环境元素"
  },
  "metadata":{
    "scene_mode":"world_cup|sports_broadcast|requested_scene",
    "scene_type":"场景类型",
    "scene_elements":["元素"],
    "overlay_type":"图层或 none",
    "photography_style":"摄影风格",
    "reference_delivery_mode":"dual|image_to_image|text_to_image"
  }
}
```

同一角色默认至少改变四项签名。用户要求连续性、复刻已确认版本或只改单维度时传入 `variation_override_reason`，但不得绕过用户锁定项。

### 记录反馈

使用 `record-feedback`。明确认可写 `accepted`；明确否定写 `rejected` 或 `needs_revision`。将反馈提炼为：

- `locks`：需要保留的维度和说明；
- `avoid`：需要避免的错误维度和说明；
- `scope`：默认 `character`；只有“所有角色、每次、整个 Skill、以后都”等明确泛化措辞才使用 `global`。

当前消息是对上一版的评价时先记录反馈，不自动采纳旧版。新角色生成请求没有修正上一版时，只采纳当前会话明确关联的上一条记录：

```bash
python3 scripts/memory.py --state-dir ~/.codex/state/ip-character-visual-storytelling \
  finalize-pending --run-id <RUN_ID> --reason implicit_new_generation_request
```

不得省略 `--run-id`。只有用户明确要求采纳全部待确认图片版本时才使用 `--all-pending`。

### 查看与清除

- 查看：`view`，stdin 必须使用 `{"character":{...}}` 包装；完整历史添加 `--full`。
- 清除：先运行 `clear --dry-run` 展示影响数量，再请求明确二次确认；确认后运行 `clear --confirmed`。
- 未确认前不执行实际清除，不手工编辑状态文件。

## 视频记忆

命令格式：

```bash
python3 scripts/video_memory.py --state-dir ~/.codex/state/ip-character-visual-storytelling <action>
```

### 生成前读取

先调用图片 `prepare` 读取角色锁定项，再使用 `prepare-video`：

```json
{
  "subject":{"name":"规范中文名","source":"作品名"},
  "frame":{"fingerprint":"稳定首帧指纹","summary":"首帧可见信息摘要"}
}
```

### 记录视频生成

使用 `record-video-generation`，记录完整视频 Prompt、首帧摘要和十项签名：`frame_fingerprint`、`duration`、`camera_plan`、`memory_point`、`action`、`physical_effect`、`dialogue`、`audio`、`scene_anchor`、`negative_focus`。

元数据必须包含：

- `dialogue_eligible`；
- `dialogue_used`；
- 使用台词时的 `dialogue_language`。
- 用户明确要求台词时的 `dialogue_override: user_requested_dialogue`，或明确要求静音时的 `dialogue_override: user_requested_silence`。脚本会记录 `dialogue_override_applied` 和生成当时的滚动配额策略，确保 override 可追踪。

同一首帧/角色再次生成时默认至少改变三项签名，并且 `action`、`physical_effect`、`dialogue` 不能全部重复。视频反馈只写视频私有状态，不修改图片记忆。

### 视频采纳、查看与清除

- 新视频请求没有修正上一版时，只对当前会话明确关联的上一条记录运行：

  ```bash
  python3 scripts/video_memory.py --state-dir ~/.codex/state/ip-character-visual-storytelling \
    finalize-video-pending --run-id <RUN_ID> --reason implicit_new_video_request
  ```

  不得省略 `--run-id`；全量采纳只允许显式 `--all-pending`。
- 查看使用 `view-video`，stdin 必须包装为：

  ```json
  {"subject":{"name":"规范中文名","source":"作品名"},"frame":{"fingerprint":"稳定首帧指纹","summary":"首帧摘要"}}
  ```

  完整历史示例：

  ```bash
  printf '%s' '{"subject":{"name":"五条悟","source":"咒术回战"},"frame":{"fingerprint":"frame-001"}}' | \
    python3 scripts/video_memory.py --state-dir ~/.codex/state/ip-character-visual-storytelling view-video --full
  ```
- 清除先运行 `clear-video --dry-run`，展示影响并请求二次确认；确认后运行 `clear-video --confirmed`。

## 故障恢复

### 资料不确定

更换更高优先级来源；仍冲突时锁定具体时期或形态。只有会改变角色身份或关键外形时询问用户。

### 图片不可读取

不要进入参考替换或图生视频，不要声称已识别画面；要求重新上传可读取图片。

### 生图工具不可用或调用失败

自动降级为已验证中文 Prompt，不索要 API key。调用失败时不记录成功 generation；如果 Prompt 已写入 pending，立即记录 `needs_revision` 或说明该记录只代表 Prompt、不代表图片成功。

### Prompt 校验失败

读取验证器返回的具体错误，只修改失败维度及直接相关负面项，再次运行验证。不要借校验失败重写已确认变量。

### 记忆写入失败

可交付已验证 Prompt，但明确说明“本机记忆未保存”。不要声称偏好已记录，不要手工覆盖状态文件。

### 状态文件损坏

停止写入并运行对应脚本的 `doctor`。报告损坏文件和解析错误；不自动删除、清空或覆盖历史。需要修复或清除时先向用户说明影响并取得确认。

### 去重与用户连续性冲突

用户显式要求保持的内容优先。通过 `variation_override_reason` 记录原因，只改变未锁定的场景、神态、环境、摄影或细节变量。

### 反馈含糊

默认采用最小影响范围和角色级作用域。只有不同解释会显著影响下一版时，询问一个必要问题。
