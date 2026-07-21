from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
MEMORY = SKILL_DIR / "scripts" / "memory.py"
VIDEO_MEMORY = SKILL_DIR / "scripts" / "video_memory.py"
VALIDATOR = SKILL_DIR / "scripts" / "validate_prompt.py"
BUNDLE_VALIDATOR = SKILL_DIR / "scripts" / "validate_bundle.py"


def run_script(script: Path, *args: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["python3", str(script), *args],
        input=stdin,
        text=True,
        capture_output=True,
        check=False,
    )


def image_generation_payload() -> str:
    return json.dumps(
        {
            "character": {"name": "测试角色", "source": "测试作品", "english_name": "Test Character"},
            "prompt": "完整图片 Prompt",
            "signature": {
                "support_team": "A",
                "fixture": "A-B",
                "scoreboard": "1-0",
                "expression": "专注",
                "action": "观看",
                "prop_ability": "none",
                "outfit_integration": "蓝色袖口",
                "fan_element": "座椅",
            },
            "metadata": {"scene_mode": "world_cup"},
        },
        ensure_ascii=False,
    )


def video_generation_payload() -> str:
    return json.dumps(
        {
            "subject": {"name": "测试角色", "source": "测试作品"},
            "frame": {"fingerprint": "frame-001", "summary": "可见首帧"},
            "prompt": "完整视频 Prompt",
            "signature": {
                "frame_fingerprint": "frame-001",
                "duration": "5",
                "camera_plan": "one take",
                "memory_point": "轻微欢呼",
                "action": "抬手",
                "physical_effect": "衣袖摆动",
                "dialogue": "无",
                "audio": "环境声",
                "scene_anchor": "看台",
                "negative_focus": "漂移",
            },
            "metadata": {"dialogue_eligible": False, "dialogue_used": False},
        },
        ensure_ascii=False,
    )


def image_payload_for(name: str, variant: int = 0, override: str = "") -> str:
    payload = json.loads(image_generation_payload())
    payload["character"]["name"] = name
    payload["character"]["english_name"] = f"{name} English"
    payload["prompt"] = f"完整图片 Prompt {name} {variant}"
    if variant:
        payload["signature"].update(
            {
                "support_team": f"TEAM-{variant}",
                "fixture": f"FIXTURE-{variant}",
                "scoreboard": f"{variant}-0",
                "expression": f"神态-{variant}",
                "action": f"动作-{variant}",
            }
        )
    if override:
        payload["variation_override_reason"] = override
    return json.dumps(payload, ensure_ascii=False)


def video_payload_for(name: str, variant: int, dialogue_used: bool, override: str = "") -> str:
    payload = json.loads(video_generation_payload())
    payload["subject"]["name"] = name
    payload["frame"] = {"fingerprint": f"frame-{name}-{variant}", "summary": f"首帧 {name} {variant}"}
    payload["prompt"] = f"完整视频 Prompt {name} {variant}"
    payload["signature"].update(
        {
            "frame_fingerprint": f"frame-{name}-{variant}",
            "camera_plan": f"camera-{variant}",
            "memory_point": f"memory-{variant}",
            "action": f"action-{variant}",
            "physical_effect": f"effect-{variant}",
            "dialogue": f"台词-{variant}" if dialogue_used else "无",
            "audio": f"audio-{variant}",
            "scene_anchor": f"scene-{variant}",
            "negative_focus": f"negative-{variant}",
        }
    )
    payload["metadata"] = {"dialogue_eligible": True, "dialogue_used": dialogue_used}
    if dialogue_used:
        payload["metadata"]["dialogue_language"] = "Japanese"
    if override:
        payload["metadata"]["dialogue_override"] = override
    return json.dumps(payload, ensure_ascii=False)


class PromptValidatorTests(unittest.TestCase):
    def validate(self, mode: str, prompt: str, strict: bool = False) -> subprocess.CompletedProcess[str]:
        args = ["--mode", mode]
        if strict:
            args.append("--strict")
        return run_script(VALIDATOR, *args, stdin=prompt)

    def sports_prompt(self, sport: str, event: str, venue: str, scoreboard: str, pollution: str = "") -> str:
        return (
            f"现场{sport}转播人群拍摄，highly realistic live-action Test Character from Test Source in spectator seats。"
            f"现场 {event} 转播风格的人群镜头，聚焦于{venue}上的 Test Character。"
            "他拥有亚洲人的面部结构，年轻利落，修长偏瘦，黑色短发和灰色眼睛，自然皮肤纹理清晰。"
            "保留他的标志性特征：黑色短发、灰色眼睛、左眉细疤、修长体型、年轻脸部、冷静神态。"
            f"正面轻微角度，他坐在{venue}中心，唯一动作是用手指稳住膝上的票根。{pollution}"
            f"穿符合{sport}现场的蓝色观赛上衣、深色长裤和运动鞋，银色袖口融入角色纹样。"
            f"环境锚点：{venue}、对应比赛场地方向、前景座椅、两侧裁切观众和身后虚化支持者，所有人共同看向当前{sport}比赛。"
            f"在左上角添加小型电视广播记分牌图形，显示 {scoreboard}，图层紧凑且不遮挡主角。"
            f"逼真的体育转播摄影，长焦镜头压缩，明亮的{sport}场馆灯光，自然皮肤纹理，锐利中心主体与周围略微模糊的观众，真实现场层次清楚。"
            "负面提示：错误黑色短发，错误灰色眼睛，缺少左眉细疤，壮硕体型，错误手指动作，票根漂浮，错误当前运动场地，足球记分牌，人物变成运动员，过大覆盖层，畸形手，额外手指，错误观众朝向，低细节人群"
        )

    def test_world_cup_valid_structure(self) -> None:
        prompt = (
            "现场体育转播人群拍摄，highly realistic live-action Test Character from Test Source in stadium seats，"
            "穿蓝色夏季球迷服，电视记分牌覆盖在左上角，拥挤的蓝白色球迷背景，逼真的长焦广播纹理，由直播摄像机捕获。"
            "现场足球世界杯转播风格的人群镜头，聚焦于体育场看台上的 Test Character。"
            "他拥有亚洲人的面部结构，年轻利落，修长偏瘦，黑色分层短发，灰色眼睛，自然皮肤纹理。"
            "保留他的标志性特征：黑色分层短发、灰色瞳孔、左眉细疤、修长体型、年轻脸部、冷静眼神。"
            "正面轻微角度中景，他坐在座位中心，唯一动作是抬手压住被风吹起的票根。"
            "蓝色夏季球迷服、深色长裤和运动鞋，银色袖口融入原著纹样。"
            "环境锚点：拥挤的同队支持者、蓝白球队配色、前景裁切球迷、身后模糊人群、远处球场和浅长焦压缩。"
            "在左上角添加小型电视广播记分牌图形，显示 TEAM A vs TEAM B、MATCH CLOCK 68:20、SCORE 1-0 和 GROUP 标签。"
            "逼真的体育转播摄影，长焦镜头压缩，明亮的体育场灯光，自然的皮肤纹理，锐利的中心主体与周围略为模糊的球迷，饱和的蓝白色调色板，票根被手指稳定压住。"
            "负面提示：错误黑色分层发型，缺少灰色瞳孔，错误左眉细疤，壮硕体型，成熟厚重脸，错误抬手动作，票根漂浮，错误蓝白球队色，主体偏离中心，空荡看台，过大记分牌，记分牌遮挡脸部，畸形手，额外手指"
        )
        result = self.validate("world_cup", prompt)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_world_cup_rejects_four_feature_anchors(self) -> None:
        prompt = (
            "现场体育转播人群拍摄，highly realistic live-action Test Character from Test Source in stadium seats。"
            "现场足球世界杯转播风格的人群镜头，聚焦于体育场看台上的 Test Character。"
            "保留他的标志性特征：黑发、灰眼、细疤、修长体型。"
            "环境锚点：同队支持者和远处球场。"
            "在左上角添加小型电视广播记分牌图形。"
            "逼真的体育转播摄影，长焦镜头压缩，明亮的体育场灯光，自然的皮肤纹理，锐利的中心主体与周围略为模糊的球迷，饱和的蓝色调色板。"
            "负面提示：错误发型，错误眼睛，错误细疤，错误体型，错误动作，错误服装，错误球队色，错误构图，空荡看台，过大记分牌，畸形手，额外手指"
        )
        result = self.validate("world_cup", prompt)
        self.assertEqual(result.returncode, 1)
        self.assertIn("必须保持 5–8 项", result.stdout)

    def test_world_cup_accepts_eight_feature_anchor_boundary(self) -> None:
        prompt = (
            "现场体育转播人群拍摄，highly realistic live-action Test Character from Test Source in stadium seats。"
            "现场足球世界杯转播风格的人群镜头，聚焦于体育场看台上的 Test Character。"
            "保留他的标志性特征：黑发、灰眼、细疤、修长体型、年轻脸部、冷静眼神、长手指、银色耳饰。"
            "环境锚点：同队支持者和远处球场。"
            "在左上角添加小型电视广播记分牌图形。"
            "逼真的体育转播摄影，长焦镜头压缩，明亮的体育场灯光，自然的皮肤纹理，锐利的中心主体与周围略为模糊的球迷，饱和的蓝色调色板。"
            "负面提示：错误发型，错误眼睛，错误细疤，错误体型，错误脸部，错误手指，错误耳饰，错误动作，错误服装，错误构图，过大记分牌，额外人物"
        )
        result = self.validate("world_cup", prompt)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_reference_text_prompt_rejects_reference_words(self) -> None:
        prompt = (
            "室内生活摄影，highly realistic live-action Test Character from Test Source。"
            "保留他的标志性特征：黑发、灰眼、细疤、修长体型、年轻脸部。严格复刻参考图。"
            "负面提示：错误发型，错误眼睛，错误体型，错误坐姿，错误服装，错误机位，错误光线，额外人物"
        )
        result = self.validate("reference_text_to_image", prompt)
        self.assertEqual(result.returncode, 1)
        self.assertIn("依赖图片输入", result.stdout)

    def test_sports_broadcast_valid_structure(self) -> None:
        prompt = (
            "现场篮球转播人群拍摄，highly realistic live-action Test Character from Test Source courtside seats。"
            "现场 NBA 转播风格的人群镜头，聚焦于下层座席上的 Test Character。"
            "他拥有亚洲人的面部结构，年轻利落，修长偏瘦，黑色短发和灰色眼睛。"
            "保留他的标志性特征：黑色短发、灰色眼睛、左眉细疤、修长体型、年轻脸部、冷静神态。"
            "正面轻微角度，他唯一的动作是用手指稳住膝上的票根。"
            "穿蓝色主队球衣、深色长裤和球鞋，银色袖口融入角色纹样。"
            "环境锚点：下层座席、硬木地板方向、篮架、球馆灯光、前景座椅和身后虚化观众。"
            "在左上角添加小型电视广播记分牌图形，显示 TEAM A 72 – TEAM B 68、Q3 04:18 和 24。"
            "逼真的体育转播摄影，长焦镜头压缩，明亮的球馆灯光，自然皮肤纹理，主角清晰、观众略微模糊。"
            "负面提示：错误黑色短发，错误灰色眼睛，缺少左眉细疤，壮硕体型，错误手指动作，票根漂浮，错误篮球场地，足球记分牌，人物变成运动员，过大覆盖层，畸形手，额外手指"
        )
        result = self.validate("sports_broadcast", prompt)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_basketball_rejects_football_pollution(self) -> None:
        prompt = (
            "现场篮球转播人群拍摄，highly realistic live-action Test Character from Test Source courtside seats。"
            "现场 NBA 转播风格的人群镜头，聚焦于下层座席上的 Test Character。"
            "保留他的标志性特征：黑发、灰眼、细疤、修长体型、年轻脸部。"
            "他坐在足球场方向的看台，唯一动作是观看比赛。"
            "环境锚点：硬木地板、篮架和球馆灯光。"
            "在左上角添加小型电视广播记分牌图形，显示 MATCH CLOCK 和 SCORE 1-0。"
            "逼真的体育转播摄影，长焦镜头压缩，主角清晰。"
            "负面提示：错误发型，错误眼睛，错误体型，错误动作，错误场地，错误球衣，错误构图，错误计分牌，过大图层，畸形手，额外手指，低细节人群"
        )
        result = self.validate("sports_broadcast", prompt)
        self.assertEqual(result.returncode, 1)
        self.assertIn("跨运动污染", result.stdout)

    def test_all_supported_non_football_sports_reject_football_pollution_in_strict_mode(self) -> None:
        cases = (
            ("篮球", "NBA", "球场下层座席", "TEAM A 72 – TEAM B 68, Q3 04:18, 24"),
            ("棒球", "MLB", "本垒后方看台", "TEAM A 3 – TEAM B 2, TOP 7TH, 1–2"),
            ("垒球", "SOFTBALL", "内野下层看台", "TEAM A 3 – TEAM B 2, TOP 7TH, 1–2"),
            ("网球", "GRAND SLAM", "底线后方看台", "PLAYER A 6 3 40, PLAYER B 4 2 30, SET 2"),
            ("乒乓球", "TABLE TENNIS", "场边首排", "PLAYER A 2 – PLAYER B 1, GAME 4, 8 – 6"),
            ("板球", "T20", "边界绳附近会员区", "TEAM A 168/4 (18.2 OV), TEAM B 166/7 (20 OV)"),
            ("羽毛球", "BADMINTON OPEN", "场边看台", "PLAYER A 1 – PLAYER B 0, GAME 2, 18 – 16"),
            ("高尔夫", "GOLF TOUR", "果岭绳外观众区", "LEADERBOARD, 1 PLAYER A -8, THRU 14"),
            ("美式橄榄球", "NFL", "端区后方看台", "TEAM A 21 – TEAM B 17, Q3 08:42, 2ND & 6"),
            ("英式橄榄球", "RUGBY", "球门柱方向看台", "TEAM A 17 – TEAM B 12, 2ND 63:20"),
            ("七人制橄榄球", "RUGBY SEVENS", "场边观众区", "TEAM A 17 – TEAM B 12, 2ND 63:20"),
            ("排球", "VOLLEYBALL", "球场端线看台", "TEAM A 1 – TEAM B 1, SET 3, 17 – 15"),
            ("沙滩排球", "BEACH VOLLEYBALL", "沙场侧边看台", "TEAM A 1 – TEAM B 1, SET 3, 17 – 15"),
        )
        pollution = "画面同时出现足球世界杯标识、绿茵场、足球球门、黑白足球、MATCH CLOCK、SCORE 1-0，周围足球球迷正在进球欢呼。"
        for sport, event, venue, scoreboard in cases:
            with self.subTest(sport=sport):
                result = self.validate(
                    "sports_broadcast",
                    self.sports_prompt(sport, event, venue, scoreboard, pollution),
                    strict=True,
                )
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("跨运动污染", result.stdout)
                self.assertIn("足球赛事身份", result.stdout)
                self.assertIn("足球专属场地", result.stdout)
                self.assertIn("足球专属装备", result.stdout)
                self.assertIn("足球比分/计分牌", result.stdout)
                self.assertIn("足球观众行为", result.stdout)

    def test_all_supported_sports_accept_native_scoreboards_in_strict_mode(self) -> None:
        cases = (
            ("篮球", "NBA", "球场下层座席", "TEAM A 72 – TEAM B 68, Q3 04:18, 24"),
            ("棒球", "MLB", "本垒后方看台", "TEAM A 3 – TEAM B 2, TOP 7TH, 1–2"),
            ("乒乓球", "TABLE TENNIS", "场边首排", "PLAYER A 2 – PLAYER B 1, GAME 4, 8 – 6"),
            ("网球", "法国网球公开赛", "底线后方看台", "PLAYER A 6 3 40, PLAYER B 4 2 30, SET 2"),
            ("板球", "T20", "边界绳附近会员区", "TEAM A 168/4 (18.2 OV), TEAM B 166/7 (20 OV)"),
            ("羽毛球", "BADMINTON OPEN", "场边看台", "PLAYER A 1 – PLAYER B 0, GAME 2, 18 – 16"),
            ("高尔夫", "GOLF TOUR", "果岭绳外观众区", "LEADERBOARD, 1 PLAYER A -8, THRU 14"),
            ("美式橄榄球", "NFL", "端区后方看台", "TEAM A 21 – TEAM B 17, Q3 08:42, 2ND & 6"),
            ("英式橄榄球", "RUGBY", "球门柱方向看台", "TEAM A 17 – TEAM B 12, 2ND 63:20"),
            ("排球", "VOLLEYBALL", "球场端线看台", "TEAM A 1 – TEAM B 1, SET 3, 17 – 15"),
        )
        for sport, event, venue, scoreboard in cases:
            with self.subTest(sport=sport):
                result = self.validate(
                    "sports_broadcast",
                    self.sports_prompt(sport, event, venue, scoreboard),
                    strict=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_all_supported_sports_reject_foreign_scoreboards_in_strict_mode(self) -> None:
        basketball_scoreboard = "TEAM A 72 – TEAM B 68, Q3 04:18, 24"
        tennis_scoreboard = "PLAYER A 6 3 40, PLAYER B 4 2 30, SET 2"
        cases = (
            ("篮球", "NBA", "球场下层座席", tennis_scoreboard),
            ("棒球", "MLB", "本垒后方看台", basketball_scoreboard),
            ("乒乓球", "TABLE TENNIS", "场边首排", basketball_scoreboard),
            ("网球", "法国网球公开赛", "底线后方看台", basketball_scoreboard),
            ("板球", "T20", "边界绳附近会员区", basketball_scoreboard),
            ("羽毛球", "BADMINTON OPEN", "场边看台", basketball_scoreboard),
            ("高尔夫", "GOLF TOUR", "果岭绳外观众区", basketball_scoreboard),
            ("美式橄榄球", "NFL", "端区后方看台", tennis_scoreboard),
            ("英式橄榄球", "RUGBY", "球门柱方向看台", "TEAM A 21 – TEAM B 17, 2ND 08:42, 2ND & 6"),
            ("排球", "VOLLEYBALL", "球场端线看台", basketball_scoreboard),
        )
        for sport, event, venue, scoreboard in cases:
            with self.subTest(sport=sport):
                result = self.validate(
                    "sports_broadcast",
                    self.sports_prompt(sport, event, venue, scoreboard),
                    strict=True,
                )
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("当前运动记分牌格式不匹配", result.stdout)

    def test_french_open_rejects_nba_scoreboard_in_strict_mode(self) -> None:
        result = self.validate(
            "sports_broadcast",
            self.sports_prompt(
                "网球",
                "法国网球公开赛",
                "底线后方看台",
                "PLAYER A 72 – PLAYER B 68, Q3 04:18, 24",
            ),
            strict=True,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("当前运动记分牌格式不匹配", result.stdout)
        self.assertIn("网球记分牌混入篮球/美式橄榄球节次 Q1–Q4", result.stdout)

    def test_requested_scene_valid_structure(self) -> None:
        prompt = (
            "工作室生活抓拍，逼真的智能手机肖像，看起来真正是用手机拍摄的，而不是单反或人工智能渲染的。"
            "highly realistic live-action Test Character from Test Source seated beside a worktable。"
            "他坐在工作台旁整理一张刚完成的草图，台灯从左侧照亮纸面。"
            "他拥有亚洲人的面部结构，年轻利落，修长偏瘦。"
            "保留他的标志性特征：黑色分层短发、灰色瞳孔、左眉细疤、修长体型、年轻脸部、冷静气质。"
            "唯一动作是用指尖压平卷起的纸角，纸张在灯光下轻微弯曲。"
            "穿灰色针织衫、深色长裤和室内便鞋，银色袖口融入角色纹样。"
            "前景是工作台边缘，中景是角色与草图，背景只有书架和暖色台灯，空间保留真实使用痕迹。"
            "室内自然光生活摄影，Instagram 风格的肖像、高细节、逼真、看起来像未经编辑的 iPhone手机相机照片。"
            "负面提示：错误黑色发型，错误灰色瞳孔，缺少左眉细疤，壮硕体型，错误坐姿，纸张穿模，孤立站姿，空洞背景，额外人物，错误光线方向，畸形手，额外手指"
        )
        result = self.validate("requested_scene", prompt)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_requested_scene_accepts_phone_synonyms(self) -> None:
        prompt = (
            "工作室手机实拍记录，呈现自然手机抓拍质感，highly realistic live-action Test Character from Test Source。"
            "他坐在桌边完成一张草图。保留他的标志性特征：黑发、灰眼、细疤、修长体型、年轻脸部。"
            "唯一动作是压平纸角，穿灰色针织衫，背景为台灯和书架。"
            "Instagram 生活摄影，原生未经编辑的 iPhone 相机照片。"
            "负面提示：错误发型，错误眼睛，错误细疤，错误体型，错误坐姿，错误服装，错误光线，空洞背景，额外人物，畸形手，额外手指，塑料皮肤"
        )
        result = self.validate("requested_scene", prompt)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_requested_scene_rejects_world_cup_residue(self) -> None:
        prompt = (
            "咖啡店手机实拍抓拍，highly realistic live-action Test Character from Test Source。"
            "保留他的标志性特征：黑发、灰眼、细疤、修长体型、年轻脸部。"
            "他坐在桌边喝咖啡，背景却是世界杯看台和同队支持者。"
            "Instagram 生活摄影，未经编辑的 iPhone 相机照片。"
            "负面提示：错误发型，错误眼睛，错误体型，错误动作，错误服装，错误座位，错误光线，空洞背景，额外人物，畸形手，额外手指，塑料皮肤"
        )
        result = self.validate("requested_scene", prompt)
        self.assertEqual(result.returncode, 1)
        self.assertIn("世界杯专属词", result.stdout)

    def test_reference_image_to_image_valid_structure(self) -> None:
        prompt = (
            "严格复刻参考图的机位、构图、景别、姿态、服饰、环境、光线和手机抓拍质感，替换图中人物为目标角色。"
            "highly realistic live-action Test Character from Test Source。"
            "他拥有亚洲人的面部结构，年轻利落，修长偏瘦。"
            "保留他的标志性特征：黑色分层短发、灰色瞳孔、左眉细疤、修长体型、年轻脸部、冷静气质。"
            "保持可见坐姿、手脚关系、视线、服装层次、桌椅位置、左侧光线和浅景深。"
            "负面提示：错误角色身份，错误黑色发型，错误灰色瞳孔，缺少左眉细疤，构图漂移，服装错换，错误坐姿，错误手脚关系，错误机位，错误光线，额外人物，额外道具"
        )
        result = self.validate("reference_image_to_image", prompt)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_reference_image_to_image_rejects_missing_subject_replacement(self) -> None:
        prompt = (
            "严格复刻参考图的机位、构图、姿态和光线。highly realistic live-action Test Character from Test Source。"
            "保留他的标志性特征：黑发、灰眼、细疤、修长体型、年轻脸部。"
            "负面提示：错误发型，错误眼睛，错误细疤，错误体型，错误构图，错误姿态，错误服装，错误机位，错误光线，额外人物，额外道具，塑料皮肤"
        )
        result = self.validate("reference_image_to_image", prompt)
        self.assertEqual(result.returncode, 1)
        self.assertIn("替换输入图片中的人物或主体", result.stdout)

    def test_reference_image_to_image_accepts_synonym_boundary(self) -> None:
        prompt = (
            "精确保持原图的机位、构图、姿态和光线，把原图主体换成目标角色。"
            "highly realistic live-action Test Character from Test Source。"
            "保留他的标志性特征：黑发、灰眼、细疤、修长体型、年轻脸部。"
            "负面提示：错误发型，错误眼睛，错误细疤，错误体型，错误构图，错误姿态，错误服装，错误机位，错误光线，额外人物，额外道具，塑料皮肤"
        )
        result = self.validate("reference_image_to_image", prompt)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_reference_text_to_image_valid_structure(self) -> None:
        prompt = (
            "视线高度的手机中景，一名角色坐在木桌右侧，身体向左转十五度，左手平放桌面，右手握住杯柄。"
            "highly realistic live-action Test Character from Test Source。"
            "他拥有亚洲人的面部结构，年轻利落，修长偏瘦。"
            "保留他的标志性特征：黑色分层短发、灰色瞳孔、左眉细疤、修长体型、年轻脸部、冷静气质。"
            "穿米色针织衫、深色长裤和白色便鞋，窗光从左侧落在脸部和桌面，背景有两位侧身交谈的顾客。"
            "负面提示：错误黑色发型，错误灰色瞳孔，缺少左眉细疤，壮硕体型，错误坐姿，错误手脚关系，服装错换，背景人物密度错误，错误光线方向，错误景深，畸形手，额外手指"
        )
        result = self.validate("reference_text_to_image", prompt)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_reference_text_allows_generic_clothing_replacement(self) -> None:
        prompt = (
            "视线高度的手机中景，highly realistic live-action Test Character from Test Source。"
            "保留他的标志性特征：黑发、灰眼、细疤、修长体型、年轻脸部。"
            "将外套替换为蓝色针织衫，角色坐在桌边，窗光从左侧落下。"
            "负面提示：错误发型，错误眼睛，错误细疤，错误体型，错误坐姿，服装错换，错误光线，错误景深，额外人物，畸形手，额外手指，塑料皮肤"
        )
        result = self.validate("reference_text_to_image", prompt)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_five_second_video_valid_structure(self) -> None:
        prompt = (
            "以输入图片为不可变首帧，锁定人物、服装、座位、环境、光线和已有图层，same character throughout, consistent appearance。"
            "5 秒，一镜到底，无镜头切换。0–1 秒角色已经抬起手指压住票根；1–3 秒手指落下，票根边角和衣袖产生一次轻微摆动；3–5 秒票根稳定，动作收束，人物停在可定格姿态。"
            "无台词，只保留环境声、衣料声和纸张轻响。人物保持原著年轻感、修长体型和真人同维质感。"
            "负面提示：身份漂移，发型漂移，服装变化，座位变化，错误手指动作，票根穿模，效果尺寸失控，镜头重置，跳切，字幕，水印，畸形手"
        )
        result = self.validate("image_to_video", prompt)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_five_second_video_rejects_jump_cut_and_second_event(self) -> None:
        prompt = (
            "将输入图片锁定为不可变首帧，same character throughout, consistent appearance。"
            "5 秒，一镜到底，无镜头切换。0–1 秒角色抬手；1–3 秒发生跳切并切到远景；3–5 秒新增第二事件。"
            "无台词，保留环境声。"
            "负面提示：身份漂移，发型漂移，服装变化，错误动作，镜头重置，字幕，水印，畸形手"
        )
        result = self.validate("image_to_video", prompt)
        self.assertEqual(result.returncode, 1)
        self.assertIn("镜头规则冲突", result.stdout)
        self.assertIn("单动作核心冲突", result.stdout)

    def test_video_accepts_first_frame_synonym_boundary(self) -> None:
        prompt = (
            "将输入图片锁定为不可变首帧，锁定人物、服装和环境，same character throughout, consistent appearance。"
            "5 秒，一镜到底，无镜头切换。0–1 秒角色抬手；1–3 秒衣袖轻摆；3–5 秒动作收束。"
            "无台词，只保留环境声。"
            "负面提示：身份漂移，发型漂移，服装变化，错误动作，镜头重置，跳切，字幕，水印，畸形手，额外手指，塑料皮肤"
        )
        result = self.validate("image_to_video", prompt)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_video_rejects_unsupported_duration(self) -> None:
        prompt = (
            "以输入图片为不可变首帧，same character throughout, consistent appearance。"
            "8 秒，一镜到底。0–1 秒角色抬手，6–8 秒动作收束。无台词，保留环境声。"
            "负面提示：身份漂移，发型漂移，服装变化，错误动作，镜头重置，跳切，字幕，水印"
        )
        result = self.validate("image_to_video", prompt)
        self.assertEqual(result.returncode, 1)
        self.assertIn("5 秒、10 秒或 15 秒", result.stdout)

    def test_negative_prompt_rejects_directive_language(self) -> None:
        prompt = (
            "视线高度的手机中景，highly realistic live-action Test Character from Test Source。"
            "保留他的标志性特征：黑发、灰眼、细疤、修长体型、年轻脸部。"
            "负面提示：不要错误发型，避免错误眼睛，错误体型，错误坐姿，错误服装，错误机位，错误光线，额外人物"
        )
        result = self.validate("reference_text_to_image", prompt)
        self.assertEqual(result.returncode, 1)
        self.assertIn("失败结果名词短语", result.stdout)


class MemorySafetyTests(unittest.TestCase):
    def state_dir(self, prefix: str) -> Path:
        return Path(tempfile.mkdtemp(prefix=f"ip-character-skill-{prefix}-"))

    def test_image_clear_requires_confirmation_but_not_for_dry_run(self) -> None:
        state = self.state_dir("image-clear")
        recorded = run_script(MEMORY, "--state-dir", str(state), "record-generation", stdin=image_generation_payload())
        self.assertEqual(recorded.returncode, 0, recorded.stderr)

        dry_run = run_script(MEMORY, "--state-dir", str(state), "clear", "--all", "--dry-run")
        self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
        self.assertTrue(json.loads(dry_run.stdout)["dry_run"])

        refused = run_script(MEMORY, "--state-dir", str(state), "clear", "--all")
        self.assertEqual(refused.returncode, 1)
        self.assertIn("--confirmed", refused.stderr)

        cleared = run_script(MEMORY, "--state-dir", str(state), "clear", "--all", "--confirmed")
        self.assertEqual(cleared.returncode, 0, cleared.stderr)
        self.assertTrue(json.loads(cleared.stdout)["cleared"])

    def test_duplicate_image_signature_is_rejected(self) -> None:
        state = self.state_dir("image-duplicate")
        first = run_script(MEMORY, "--state-dir", str(state), "record-generation", stdin=image_generation_payload())
        self.assertEqual(first.returncode, 0, first.stderr)
        duplicate = run_script(MEMORY, "--state-dir", str(state), "record-generation", stdin=image_generation_payload())
        self.assertEqual(duplicate.returncode, 1)
        self.assertIn("Duplicate signature", duplicate.stderr)

    def test_pending_run_ids_are_unique_for_image_and_video(self) -> None:
        state = self.state_dir("pending-unique")
        image_run_ids = []
        video_run_ids = []
        for index in range(2):
            image_result = run_script(MEMORY, "--state-dir", str(state), "record-generation", stdin=image_payload_for(f"图片角色-{index}"))
            self.assertEqual(image_result.returncode, 0, image_result.stderr)
            image_run_ids.append(json.loads(image_result.stdout)["run_id"])
            video_result = run_script(VIDEO_MEMORY, "--state-dir", str(state), "record-video-generation", stdin=video_payload_for(f"视频角色-{index}", index, False))
            self.assertEqual(video_result.returncode, 0, video_result.stderr)
            video_run_ids.append(json.loads(video_result.stdout)["run_id"])

        image_index = json.loads((state / "index.json").read_text(encoding="utf-8"))
        video_index = json.loads((state / "video_index.json").read_text(encoding="utf-8"))
        self.assertEqual(image_index["pending_run_ids"], image_run_ids)
        self.assertEqual(video_index["pending_run_ids"], video_run_ids)
        self.assertEqual(len(set(image_index["pending_run_ids"])), len(image_run_ids))
        self.assertEqual(len(set(video_index["pending_run_ids"])), len(video_run_ids))

    def test_finalize_requires_explicit_scope_and_does_not_cross_characters(self) -> None:
        state = self.state_dir("finalize-scope")
        first = run_script(MEMORY, "--state-dir", str(state), "record-generation", stdin=image_payload_for("角色甲"))
        second = run_script(MEMORY, "--state-dir", str(state), "record-generation", stdin=image_payload_for("角色乙"))
        first_id = json.loads(first.stdout)["run_id"]
        second_id = json.loads(second.stdout)["run_id"]

        missing_scope = run_script(MEMORY, "--state-dir", str(state), "finalize-pending")
        self.assertEqual(missing_scope.returncode, 2)
        finalized = run_script(MEMORY, "--state-dir", str(state), "finalize-pending", "--run-id", first_id)
        self.assertEqual(finalized.returncode, 0, finalized.stderr)
        index = json.loads((state / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(index["runs"][first_id]["status"], "accepted")
        self.assertEqual(index["runs"][second_id]["status"], "pending")
        self.assertEqual(index["pending_run_ids"], [second_id])

    def test_finalize_all_pending_requires_explicit_flag(self) -> None:
        state = self.state_dir("finalize-all")
        for name in ("角色甲", "角色乙"):
            result = run_script(MEMORY, "--state-dir", str(state), "record-generation", stdin=image_payload_for(name))
            self.assertEqual(result.returncode, 0, result.stderr)
        finalized = run_script(MEMORY, "--state-dir", str(state), "finalize-pending", "--all-pending")
        self.assertEqual(finalized.returncode, 0, finalized.stderr)
        index = json.loads((state / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(index["pending_run_ids"], [])
        self.assertTrue(all(run["status"] == "accepted" for run in index["runs"].values()))

    def test_video_finalize_does_not_cross_subjects(self) -> None:
        state = self.state_dir("video-finalize-scope")
        first = run_script(VIDEO_MEMORY, "--state-dir", str(state), "record-video-generation", stdin=video_payload_for("角色甲", 1, False))
        second = run_script(VIDEO_MEMORY, "--state-dir", str(state), "record-video-generation", stdin=video_payload_for("角色乙", 2, False))
        first_id = json.loads(first.stdout)["run_id"]
        second_id = json.loads(second.stdout)["run_id"]

        missing_scope = run_script(VIDEO_MEMORY, "--state-dir", str(state), "finalize-video-pending")
        self.assertEqual(missing_scope.returncode, 2)
        finalized = run_script(VIDEO_MEMORY, "--state-dir", str(state), "finalize-video-pending", "--run-id", first_id)
        self.assertEqual(finalized.returncode, 0, finalized.stderr)
        index = json.loads((state / "video_index.json").read_text(encoding="utf-8"))
        self.assertEqual(index["runs"][first_id]["status"], "accepted")
        self.assertEqual(index["runs"][second_id]["status"], "pending")

    def test_variation_override_reason_is_persisted(self) -> None:
        state = self.state_dir("variation-override")
        first = run_script(MEMORY, "--state-dir", str(state), "record-generation", stdin=image_payload_for("连续角色"))
        self.assertEqual(first.returncode, 0, first.stderr)
        payload = json.loads(image_payload_for("连续角色"))
        payload["signature"]["action"] = "只修改动作"
        payload["prompt"] = "只修改动作的连续版本"
        rejected = run_script(MEMORY, "--state-dir", str(state), "record-generation", stdin=json.dumps(payload, ensure_ascii=False))
        self.assertEqual(rejected.returncode, 1)
        payload["variation_override_reason"] = "用户明确要求只改动作"
        accepted = run_script(MEMORY, "--state-dir", str(state), "record-generation", stdin=json.dumps(payload, ensure_ascii=False))
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        run_id = json.loads(accepted.stdout)["run_id"]
        index = json.loads((state / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(index["runs"][run_id]["variation_override_reason"], "用户明确要求只改动作")

    def test_image_and_video_state_are_isolated(self) -> None:
        state = self.state_dir("state-isolation")
        image_result = run_script(MEMORY, "--state-dir", str(state), "record-generation", stdin=image_payload_for("隔离角色"))
        self.assertEqual(image_result.returncode, 0, image_result.stderr)
        image_before = (state / "index.json").read_text(encoding="utf-8")
        video_result = run_script(VIDEO_MEMORY, "--state-dir", str(state), "record-video-generation", stdin=video_payload_for("隔离角色", 1, False))
        self.assertEqual(video_result.returncode, 0, video_result.stderr)
        self.assertEqual((state / "index.json").read_text(encoding="utf-8"), image_before)
        self.assertTrue((state / "video_index.json").exists())
        self.assertNotIn("subjects", json.loads(image_before))
        self.assertNotIn("characters", json.loads((state / "video_index.json").read_text(encoding="utf-8")))

    def test_dialogue_window_blocks_six_of_eight_without_override(self) -> None:
        state = self.state_dir("dialogue-window")
        dialogue_pattern = [True, True, False, True, False, True, True, True]
        for index, dialogue_used in enumerate(dialogue_pattern):
            override = "user_requested_dialogue" if dialogue_used else "user_requested_silence"
            result = run_script(
                VIDEO_MEMORY,
                "--state-dir",
                str(state),
                "record-video-generation",
                stdin=video_payload_for(f"窗口角色-{index}", index, dialogue_used, override),
            )
            self.assertEqual(result.returncode, 0, result.stderr)

        blocked = run_script(
            VIDEO_MEMORY,
            "--state-dir",
            str(state),
            "record-video-generation",
            stdin=video_payload_for("窗口角色-9", 9, True),
        )
        self.assertEqual(blocked.returncode, 1)
        self.assertIn("requires silence", blocked.stderr)
        index = json.loads((state / "video_index.json").read_text(encoding="utf-8"))
        overridden_runs = [run for run in index["runs"].values() if run["metadata"].get("dialogue_override_applied")]
        self.assertEqual(len(overridden_runs), 8)

    def test_video_clear_requires_confirmation_but_not_for_dry_run(self) -> None:
        state = self.state_dir("video-clear")
        recorded = run_script(VIDEO_MEMORY, "--state-dir", str(state), "record-video-generation", stdin=video_generation_payload())
        self.assertEqual(recorded.returncode, 0, recorded.stderr)

        dry_run = run_script(VIDEO_MEMORY, "--state-dir", str(state), "clear-video", "--all", "--dry-run")
        self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
        self.assertTrue(json.loads(dry_run.stdout)["dry_run"])

        refused = run_script(VIDEO_MEMORY, "--state-dir", str(state), "clear-video", "--all")
        self.assertEqual(refused.returncode, 1)
        self.assertIn("--confirmed", refused.stderr)

        cleared = run_script(VIDEO_MEMORY, "--state-dir", str(state), "clear-video", "--all", "--confirmed")
        self.assertEqual(cleared.returncode, 0, cleared.stderr)
        self.assertTrue(json.loads(cleared.stdout)["cleared"])

    def test_doctor_reports_corrupt_state_without_overwriting(self) -> None:
        state = self.state_dir("doctor")
        state.mkdir(parents=True, exist_ok=True)
        corrupt = state / "index.json"
        corrupt.write_text("{broken", encoding="utf-8")

        result = run_script(MEMORY, "--state-dir", str(state), "doctor")
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["healthy"])
        self.assertEqual(corrupt.read_text(encoding="utf-8"), "{broken")

    def test_doctor_rejects_empty_schema_and_dangling_pending_without_rewrite(self) -> None:
        state = self.state_dir("doctor-schema")
        index_path = state / "index.json"
        global_path = state / "global.json"
        index_path.write_text("{}", encoding="utf-8")
        global_path.write_text('{"version":2,"rules":{}}', encoding="utf-8")
        before_index = index_path.read_text(encoding="utf-8")
        before_global = global_path.read_text(encoding="utf-8")
        result = run_script(MEMORY, "--state-dir", str(state), "doctor")
        self.assertEqual(result.returncode, 1)
        self.assertFalse(json.loads(result.stdout)["healthy"])
        self.assertEqual(index_path.read_text(encoding="utf-8"), before_index)
        self.assertEqual(global_path.read_text(encoding="utf-8"), before_global)

        dangling = {
            "version": 1,
            "characters": {},
            "runs": {},
            "pending_run_ids": ["missing-run"],
        }
        index_path.write_text(json.dumps(dangling), encoding="utf-8")
        dangling_before = index_path.read_text(encoding="utf-8")
        dangling_result = run_script(MEMORY, "--state-dir", str(state), "doctor")
        self.assertEqual(dangling_result.returncode, 1)
        self.assertIn("dangling pending run id", dangling_result.stdout)
        self.assertEqual(index_path.read_text(encoding="utf-8"), dangling_before)

    def test_video_doctor_rejects_empty_schema_without_rewrite(self) -> None:
        state = self.state_dir("video-doctor-schema")
        index_path = state / "video_index.json"
        index_path.write_text("{}", encoding="utf-8")
        before = index_path.read_text(encoding="utf-8")
        result = run_script(VIDEO_MEMORY, "--state-dir", str(state), "doctor")
        self.assertEqual(result.returncode, 1)
        self.assertFalse(json.loads(result.stdout)["healthy"])
        self.assertEqual(index_path.read_text(encoding="utf-8"), before)

    def test_video_doctor_reports_healthy_state(self) -> None:
        state = self.state_dir("video-doctor")
        recorded = run_script(VIDEO_MEMORY, "--state-dir", str(state), "record-video-generation", stdin=video_generation_payload())
        self.assertEqual(recorded.returncode, 0, recorded.stderr)
        result = run_script(VIDEO_MEMORY, "--state-dir", str(state), "doctor")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["healthy"])


class BundleValidationTests(unittest.TestCase):
    def test_bundle_is_complete(self) -> None:
        result = run_script(BUNDLE_VALIDATOR)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["valid"])
        self.assertEqual(payload["scope"], "bundle_integrity_and_basic_cross_file_contracts_only")

    def test_replace_then_video_route_precedes_plain_video(self) -> None:
        skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        compound = skill_text.find("参考替换后再视频（最高创作优先级）")
        plain_video = skill_text.find("**图生视频**")
        self.assertGreaterEqual(compound, 0)
        self.assertLess(compound, plain_video)
        self.assertIn("把这张普通人照片换成五条悟，然后让它动起来", skill_text)

    def test_multicharacter_contracts_exist(self) -> None:
        world_text = (SKILL_DIR / "references" / "world-cup-and-sports.md").read_text(encoding="utf-8")
        scene_text = (SKILL_DIR / "references" / "scene-and-reference.md").read_text(encoding="utf-8")
        quality_text = (SKILL_DIR / "references" / "quality-gates.md").read_text(encoding="utf-8")
        for text in (world_text, scene_text, quality_text):
            self.assertIn("多角色同框", text)
            self.assertIn("3–5", text)
            self.assertIn("一个", text)


if __name__ == "__main__":
    unittest.main()
