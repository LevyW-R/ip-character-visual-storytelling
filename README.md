# IP角色真人化视觉创作

把动漫、影视和游戏角色真人化，放进世界杯、其他体育赛事或现实场景。支持 GPT Image 2 生图提示词、参考图主体替换，以及基于首帧的图生视频提示词。

## 30 秒开始

将本仓库中的 `ip-character-visual-storytelling` Skill 安装到你的 Agent 后，直接这样说：

- `把五条悟真人化。`
- `给黑崎一护写一段法国网球公开赛现场的提示词。`
- `参考这张图，把人物换成日向雏田。`
- `让这张已经是五条悟的图片动起来，5 秒。`

## 能做什么

- 默认生成世界杯看台中的 IP 角色真人化 Prompt。
- 扩展到篮球、网球、棒球、乒乓球、板球、羽毛球、高尔夫、橄榄球、排球等体育赛事。
- 扩展到婚礼、泳池、片场、咖啡店、旅行、训练等现实场景。
- 按参考图的构图、光线、姿态和空间关系替换为指定 IP 角色。
- 根据上传的首帧，生成 5 / 10 / 15 秒中文图生视频 Prompt。
- 在本机记录角色偏好与修订反馈，降低同一角色的重复创意。

## 安装

### Codex

```bash
mkdir -p ~/.codex/skills
cd ~/.codex/skills
git clone https://github.com/LevyW-R/ip-character-visual-storytelling.git
```

重启 Codex 后即可使用。

### Claude Code 或其他支持本地 Skill 的 Agent

克隆本仓库后，将 `ip-character-visual-storytelling` 文件夹放入该 Agent 的本地 Skills 目录，并重启 Agent。不同 Agent 的 Skills 目录和加载方式不同，请以对应 Agent 的官方文档为准。

## 案例展示

> 这里会持续补充实际生成案例图。

### 世界杯与体育赛事

<!-- 待补充案例图 -->

### 现实场景

<!-- 待补充案例图 -->

### 参考图主体替换

<!-- 待补充案例图 -->

### 图生视频

<!-- 待补充案例图 -->

## 本地记忆与隐私

- 完整 Prompt、创意签名和反馈仅保存在本机状态目录，不会写入本仓库。
- 本仓库不包含用户历史 Prompt、图片素材、图片 token 或 API key。

## 开发验证

```bash
python3 -m py_compile \
  scripts/memory.py \
  scripts/video_memory.py \
  scripts/validate_prompt.py \
  scripts/validate_bundle.py \
  tests/test_skill.py

python3 scripts/validate_bundle.py

PYTHONDONTWRITEBYTECODE=1 \
python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
