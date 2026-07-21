# IP角色真人化视觉创作

把动漫、影视和游戏角色真人化，放进世界杯、其他体育赛事或现实场景，生成更适合社交媒体分享的角色视觉内容。支持 GPT Image 2 生图提示词、参考图主体替换，以及基于首帧的图生视频提示词。

## 能做什么

- 默认生成世界杯看台中的 IP 角色真人化 Prompt。
- 也能生成篮球、网球、棒球、乒乓球、板球、羽毛球、高尔夫、橄榄球、排球等体育现场的社交媒体感角色图。
- 也能生成婚礼、泳池、片场、咖啡店、旅行、训练等现实场景中，人物和空间自然融合的社交媒体感画面。
- 按参考图的构图、光线、姿态和空间关系替换为指定 IP 角色。
- 根据上传的首帧，生成 5 / 10 / 15 秒中文图生视频 Prompt。
- 在本机记录角色偏好与修订反馈，降低同一角色的重复创意。

## 安装

### 方式一：一行命令安装（推荐）

```bash
npx skills add https://github.com/LevyW-R/ip-character-visual-storytelling --skill ip-character-visual-storytelling
```

### 方式二：直接让 Agent 安装

把下面这段直接发给 Codex：

```text
请帮我安装这个 Codex Skill：
https://github.com/LevyW-R/ip-character-visual-storytelling

请将它安装到 ~/.codex/skills/ip-character-visual-storytelling，
确认 SKILL.md、references 和 scripts 都存在；完成后告诉我如何触发它。
```

### 方式三：手动安装

```bash
mkdir -p ~/.codex/skills
cd ~/.codex/skills
git clone https://github.com/LevyW-R/ip-character-visual-storytelling.git
```

安装后重启 Codex 即可使用。其他支持本地 Skill 的 Agent，可将整个仓库放入对应的 Skills 目录后重启。

## 怎么用

### 常见触发方式

- `把五条悟真人化。`
- `给黑崎一护写一段法国网球公开赛现场的提示词。`
- `给夏油杰写一段教堂婚礼现场的提示词。`
- `参考这张图，把人物换成日向雏田。`
- `让这张已经是五条悟的图片动起来，5 秒。`

### 使用流程

1. 告诉 Agent 角色名；也可以只给作品名，让它自动选角。
2. 不写场景时默认世界杯；指定体育赛事、现实场景或上传参考图时，优先按你的要求创作。
3. 需要视频时上传首帧，再选择 `5 / 10 / 15 秒`。
4. 有生图工具时可直接生成；没有工具时会输出可复制的中文 Prompt。

## 案例展示

### 世界杯与体育赛事

<table>
  <tr>
    <td><img src="./examples/images/world-cup-and-sports/01.png" width="320" alt="世界杯与体育赛事案例 1"></td>
    <td><img src="./examples/images/world-cup-and-sports/02.png" width="320" alt="世界杯与体育赛事案例 2"></td>
  </tr>
  <tr>
    <td><img src="./examples/images/world-cup-and-sports/03.png" width="320" alt="世界杯与体育赛事案例 3"></td>
    <td><img src="./examples/images/world-cup-and-sports/04.png" width="320" alt="世界杯与体育赛事案例 4"></td>
  </tr>
</table>

### 现实场景

<table>
  <tr>
    <td><img src="./examples/images/real-world/01.png" width="320" alt="现实场景案例 1"></td>
    <td><img src="./examples/images/real-world/02.png" width="320" alt="现实场景案例 2"></td>
  </tr>
  <tr>
    <td><img src="./examples/images/real-world/03.png" width="320" alt="现实场景案例 3"></td>
    <td><img src="./examples/images/real-world/04.png" width="320" alt="现实场景案例 4"></td>
  </tr>
</table>

### 参考图主体替换

| 原参考图 | IP 替换结果 |
| --- | --- |
| <img src="./examples/images/reference-replacement/pair-01-source.webp" width="300" alt="参考图主体替换案例 1 原图"> | <img src="./examples/images/reference-replacement/pair-01-result.png" width="300" alt="参考图主体替换案例 1 结果"> |
| <img src="./examples/images/reference-replacement/pair-02-source.webp" width="300" alt="参考图主体替换案例 2 原图"> | <img src="./examples/images/reference-replacement/pair-02-result.png" width="300" alt="参考图主体替换案例 2 结果"> |

### 图生视频

<a href="./examples/videos/01.mp4"><img src="./examples/video-covers/01.png" width="320" alt="播放图生视频案例 1"></a>
<a href="./examples/videos/02.mp4"><img src="./examples/video-covers/02.png" width="320" alt="播放图生视频案例 2"></a>

点击封面播放完整案例视频。

<details>
<summary>开发验证</summary>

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

</details>

## License

[MIT](LICENSE)
