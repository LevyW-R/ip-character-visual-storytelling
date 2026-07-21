#!/usr/bin/env python3
"""Validate structural prompt rules for ip-character-visual-storytelling."""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Dict, List


MODES = (
    "world_cup",
    "sports_broadcast",
    "requested_scene",
    "reference_image_to_image",
    "reference_text_to_image",
    "image_to_video",
)

NEGATIVE_DIRECTIVES = ("不要", "禁止", "不得", "避免")
REFERENCE_DEPENDENT_PATTERNS = (
    r"(?:严格|精确)?(?:复刻|照搬|保持)(?:这张图|参考图|原图)(?:的)?(?:机位|构图|姿态|人物|主体|画面)?",
    r"(?:替换|换掉)(?:这张图|参考图|原图|图中)(?:的)?(?:人物|主体)",
    r"把(?:这张图|参考图|原图|图中)(?:的)?(?:人物|主体).{0,16}(?:换成|替换为)",
    r"(?:与|和)(?:这张图|参考图|原图)(?:完全)?(?:相同|一致)",
)
ASPECT_TERMS = ("画幅", "宽高比", "分辨率", "16:9", "9:16", "4:3", "3:4", "1:1", "1024x", "2048x")
SUPPORTED_NON_FOOTBALL_SPORTS = (
    ("basketball", "篮球", r"篮球|NBA|FIBA"),
    ("baseball", "棒球/垒球", r"棒球|垒球|MLB|SOFTBALL"),
    ("table_tennis", "乒乓球", r"乒乓球|TABLE\s+TENNIS"),
    ("tennis", "网球", r"网球|TENNIS|GRAND\s+SLAM|2ND\s+SERVE"),
    ("cricket", "板球", r"板球|T20|ODI|TEST\s+MATCH|OVERS?|WICKETS?|INNINGS"),
    ("badminton", "羽毛球", r"羽毛球|BADMINTON"),
    ("golf", "高尔夫", r"高尔夫|GOLF|LEADERBOARD|THRU\s+\d+"),
    ("american_football", "美式橄榄球", r"美式橄榄球|NFL|端区|码线|\d+(?:ST|ND|RD|TH)\s*&\s*\d+"),
    ("rugby", "英式/七人制橄榄球", r"英式橄榄球|七人制橄榄球|(?<!美式)橄榄球|RUGBY"),
    ("volleyball", "排球/沙滩排球", r"排球|沙滩排球|VOLLEYBALL"),
)
FOOTBALL_POLLUTION_PATTERNS = (
    ("足球赛事身份", r"足球世界杯|FIFA(?:\s+WORLD\s+CUP)?|足球赛事"),
    ("足球专属场地", r"足球场|绿茵场|足球球门|足球门框|禁区线|点球点|角旗区|球门后方"),
    ("足球专属装备", r"黑白足球|圆形足球|足球鞋|守门员手套|足球围巾|足球角旗"),
    (
        "足球比分/计分牌",
        r"足球比分|足球记分牌|足球计分牌|MATCH\s+CLOCK|\bSCORE\s+\d+\s*[-–:]\s*\d+|FIRST\s+HALF|SECOND\s+HALF|1ST\s+HALF|2ND\s+HALF|HALF\s+TIME|FULL\s+TIME|GROUP\s+STAGE|(?:45|90):00",
    ),
    ("足球观众行为", r"足球球迷|进球欢呼|为进球庆祝|看向球门|挥舞足球旗|足球助威歌|高唱足球歌曲"),
)
SPORT_SCOREBOARD_RULES = {
    "basketball": (
        ("节次标记 Q1–Q4 或 OT", r"\b(?:Q[1-4]|OT)\b"),
        ("比赛时钟", r"\b\d{1,2}:\d{2}\b"),
    ),
    "baseball": (
        ("局数标记 TOP/BOT/BOTTOM + inning", r"\b(?:TOP|BOT|BOTTOM)\s+(?:[1-9]|1[0-9])(?:ST|ND|RD|TH)\b|\bINNING\s+(?:[1-9]|1[0-9])\b"),
    ),
    "table_tennis": (
        ("GAME 局数标记", r"\bGAME\s+\d+\b"),
        ("当前局双方分数", r"\b(?:[0-9]|1[0-9]|2[0-1])\s*[-–:]\s*(?:[0-9]|1[0-9]|2[0-1])\b"),
    ),
    "tennis": (
        ("SET 盘数标记", r"\bSET\s+\d+\b"),
        ("网球局分或发球标记", r"\b(?:LOVE|15|30|40|AD|DEUCE|1ST\s+SERVE|2ND\s+SERVE)\b"),
    ),
    "cricket": (
        ("runs/wickets 格式", r"\b\d{1,3}/\d{1,2}\b"),
        ("overs 或 innings 标记", r"\b\d+(?:\.\d+)?\s*(?:OV|OVERS)\b|\bINNINGS\b"),
    ),
    "badminton": (
        ("GAME 局数标记", r"\bGAME\s+\d+\b"),
        ("当前局双方分数", r"\b(?:[0-9]|1[0-9]|2[0-9])\s*[-–:]\s*(?:[0-9]|1[0-9]|2[0-9])\b"),
    ),
    "golf": (
        ("LEADERBOARD 标记", r"\bLEADERBOARD\b"),
        ("THRU 或 HOLE 进度", r"\b(?:THRU|HOLE)\s+\d+\b"),
    ),
    "american_football": (
        ("节次标记 Q1–Q4 或 OT", r"\b(?:Q[1-4]|OT)\b"),
        ("down and distance", r"\b\d+(?:ST|ND|RD|TH)\s*&\s*\d+\b"),
    ),
    "rugby": (
        ("上下半场标记", r"\b(?:1ST|2ND|H1|H2)\b"),
        ("比赛时钟", r"\b\d{1,3}:\d{2}\b"),
    ),
    "volleyball": (
        ("SET 局数标记", r"\bSET\s+\d+\b"),
        ("当前局双方分数", r"\b(?:[0-9]|1[0-9]|2[0-9])\s*[-–:]\s*(?:[0-9]|1[0-9]|2[0-9])\b"),
    ),
}
SPORT_SCOREBOARD_EXCLUSIVE_MARKERS = (
    ("篮球/美式橄榄球节次 Q1–Q4", r"\bQ[1-4]\b", frozenset(("basketball", "american_football"))),
    ("棒球局数 TOP/BOT/BOTTOM", r"\b(?:TOP|BOT|BOTTOM)\s+(?:[1-9]|1[0-9])(?:ST|ND|RD|TH)\b", frozenset(("baseball",))),
    ("网球专属局分", r"\b(?:LOVE|DEUCE|AD|1ST\s+SERVE|2ND\s+SERVE)\b", frozenset(("tennis",))),
    ("板球 overs", r"\b\d+(?:\.\d+)?\s*(?:OV|OVERS)\b", frozenset(("cricket",))),
    ("高尔夫 LEADERBOARD/THRU", r"\b(?:LEADERBOARD|THRU\s+\d+)\b", frozenset(("golf",))),
    ("美式橄榄球 down-and-distance", r"\b\d+(?:ST|ND|RD|TH)\s*&\s*\d+\b", frozenset(("american_football",))),
)


class Report:
    def __init__(self, mode: str) -> None:
        self.mode = mode
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.checks: Dict[str, bool] = {}

    def require(self, name: str, condition: bool, message: str) -> None:
        self.checks[name] = bool(condition)
        if not condition:
            self.errors.append(message)

    def warn(self, name: str, condition: bool, message: str) -> None:
        self.checks[name] = bool(condition)
        if not condition:
            self.warnings.append(message)

    def require_phrase(self, name: str, prompt: str, phrase: str) -> None:
        self.require(name, phrase in prompt, f"缺少必需短语：{phrase}")

    def require_order(self, prompt: str, phrases: List[str]) -> None:
        positions = [prompt.find(phrase) for phrase in phrases]
        valid = all(position >= 0 for position in positions) and positions == sorted(positions)
        self.require("required_block_order", valid, "必需结构块缺失或顺序错误")

    def payload(self, strict: bool) -> Dict[str, object]:
        errors = list(self.errors)
        if strict:
            errors.extend(f"严格模式警告：{warning}" for warning in self.warnings)
        return {
            "valid": not errors,
            "mode": self.mode,
            "errors": errors,
            "warnings": self.warnings,
            "checks": self.checks,
        }


def negative_segment(prompt: str) -> str:
    marker = "负面提示："
    index = prompt.rfind(marker)
    return prompt[index + len(marker) :] if index >= 0 else ""


def validate_common(prompt: str, report: Report, minimum_length: int) -> None:
    report.require("nonempty", bool(prompt.strip()), "Prompt 为空")
    report.require_phrase("negative_prompt", prompt, "负面提示：")
    negative = negative_segment(prompt)
    report.require(
        "negative_non_directive",
        bool(negative) and not any(term in negative for term in NEGATIVE_DIRECTIVES),
        "负面提示必须使用失败结果名词短语，不能包含“不要/禁止/不得/避免”",
    )
    negative_items = [item.strip() for item in re.split(r"[，,；;]", negative) if item.strip()]
    report.warn("negative_item_count", len(negative_items) >= 8, "负面提示少于 8 项，可能未覆盖主要承诺")
    report.warn("prompt_density", len(prompt) >= minimum_length, f"Prompt 少于 {minimum_length} 个字符，信息密度可能不足")


def validate_feature_anchors(prompt: str, report: Report, require_count: bool = False) -> None:
    match = re.search(r"保留(?:他|她|其)的标志性特征：([^。]+)", prompt)
    report.require("feature_anchor_heading", match is not None, "缺少“保留他/她/其的标志性特征：”段")
    if not match:
        return
    items = [item.strip() for item in re.split(r"[、，,；;]", match.group(1)) if item.strip()]
    if require_count:
        report.require("feature_anchor_count", 5 <= len(items) <= 8, f"不可变特征检测到 {len(items)} 项，必须保持 5–8 项")
    else:
        report.warn("feature_anchor_count", 5 <= len(items) <= 8, f"不可变特征检测到 {len(items)} 项，建议保持 5–8 项")


def validate_no_aspect_terms(prompt: str, report: Report) -> None:
    found = [term for term in ASPECT_TERMS if term.casefold() in prompt.casefold()]
    report.require("no_aspect_or_resolution", not found, f"不应写画幅、比例或分辨率：{', '.join(found)}")


def identify_supported_sports(positive: str) -> List[tuple[str, str]]:
    opening = re.match(r"^现场([^，]{1,30})转播人群拍摄，", positive)
    search_text = opening.group(1) if opening else positive
    identified = [
        (sport_key, sport_label)
        for sport_key, sport_label, pattern in SUPPORTED_NON_FOOTBALL_SPORTS
        if re.search(pattern, search_text, re.IGNORECASE)
    ]
    if identified or not opening:
        return identified
    return [
        (sport_key, sport_label)
        for sport_key, sport_label, pattern in SUPPORTED_NON_FOOTBALL_SPORTS
        if re.search(pattern, positive, re.IGNORECASE)
    ]


def scoreboard_segment(positive: str) -> str:
    marker = "在左上角添加小型电视广播记分牌图形"
    start = positive.find(marker)
    if start < 0:
        return ""
    end_candidates = [
        position
        for phrase in ("逼真的体育转播摄影", "真实的体育转播摄影", "体育转播摄影")
        if (position := positive.find(phrase, start + len(marker))) >= 0
    ]
    end = min(end_candidates) if end_candidates else len(positive)
    return positive[start:end]


def validate_world_cup(prompt: str, report: Report) -> None:
    validate_common(prompt, report, 500)
    validate_feature_anchors(prompt, report, require_count=True)
    validate_no_aspect_terms(prompt, report)
    report.require("world_cup_opening", prompt.startswith("现场体育转播人群拍摄，"), "世界杯 Prompt 必须以固定体育转播钩子开头")
    report.require_phrase("live_action_anchor", prompt, "highly realistic live-action")
    report.require_phrase("world_cup_identity", prompt, "现场足球世界杯转播风格的人群镜头")
    report.require_phrase("environment_anchor", prompt, "环境锚点：")
    report.require_phrase("scoreboard", prompt, "在左上角添加小型电视广播记分牌图形")
    report.require("single_scoreboard_instruction", prompt.count("小型电视广播记分牌图形") == 1, "小型电视广播记分牌指令必须只出现一次")
    photography = "逼真的体育转播摄影，长焦镜头压缩，明亮的体育场灯光，自然的皮肤纹理，锐利的中心主体与周围略为模糊的球迷，饱和的"
    report.require_phrase("fixed_photography", prompt, photography)
    report.require_order(
        prompt,
        [
            "现场体育转播人群拍摄，",
            "现场足球世界杯转播风格的人群镜头",
            "标志性特征：",
            "环境锚点：",
            "在左上角添加小型电视广播记分牌图形",
            photography,
            "负面提示：",
        ],
    )


def validate_sports(prompt: str, report: Report) -> None:
    validate_common(prompt, report, 480)
    validate_feature_anchors(prompt, report)
    validate_no_aspect_terms(prompt, report)
    report.require("sports_opening", re.match(r"^现场[^，]{1,30}转播人群拍摄，", prompt) is not None, "体育赛事 Prompt 必须以对应赛事的转播人群拍摄钩子开头")
    report.require_phrase("live_action_anchor", prompt, "highly realistic live-action")
    report.require_phrase("environment_anchor", prompt, "环境锚点：")
    report.require_phrase("scoreboard", prompt, "在左上角添加小型电视广播记分牌图形")
    report.require("single_scoreboard_instruction", prompt.count("小型电视广播记分牌图形") == 1, "小型电视广播记分牌指令必须只出现一次")
    report.require_phrase("sports_photography", prompt, "逼真的体育转播摄影，长焦镜头压缩")
    positive = prompt.split("负面提示：", 1)[0]
    identified_sports = identify_supported_sports(positive)
    report.checks["identified_supported_sport"] = bool(identified_sports)
    pollution: List[str] = []
    for _, sport_label in identified_sports:
        pollution.extend(
            f"{sport_label}模式：{category}"
            for category, pattern in FOOTBALL_POLLUTION_PATTERNS
            if re.search(pattern, positive, re.IGNORECASE)
        )
    pollution = list(dict.fromkeys(pollution))
    report.require("no_cross_sport_pollution", not pollution, f"检测到跨运动污染：{', '.join(pollution)}")
    scoreboard = scoreboard_segment(positive)
    scoreboard_errors: List[str] = []
    for sport_key, sport_label in identified_sports:
        for requirement, pattern in SPORT_SCOREBOARD_RULES.get(sport_key, ()):
            if not re.search(pattern, scoreboard, re.IGNORECASE):
                scoreboard_errors.append(f"{sport_label}记分牌缺少{requirement}")
        for marker_name, pattern, allowed_sports in SPORT_SCOREBOARD_EXCLUSIVE_MARKERS:
            if sport_key not in allowed_sports and re.search(pattern, scoreboard, re.IGNORECASE):
                scoreboard_errors.append(f"{sport_label}记分牌混入{marker_name}")
    report.require(
        "scoreboard_matches_identified_sport",
        not scoreboard_errors,
        f"当前运动记分牌格式不匹配：{', '.join(scoreboard_errors)}",
    )
    report.require_order(
        prompt,
        [
            "转播人群拍摄，",
            "标志性特征：",
            "环境锚点：",
            "在左上角添加小型电视广播记分牌图形",
            "逼真的体育转播摄影，长焦镜头压缩",
            "负面提示：",
        ],
    )


def validate_requested_scene(prompt: str, report: Report) -> None:
    validate_common(prompt, report, 420)
    validate_feature_anchors(prompt, report)
    report.require(
        "smartphone_opening",
        re.search(r"(?:智能手机|手机).{0,20}(?:拍摄|抓拍|实拍)", prompt) is not None,
        "现实场景必须明确真实手机拍摄或抓拍质感",
    )
    report.require_phrase("live_action_anchor", prompt, "highly realistic live-action")
    report.require(
        "instagram_closing",
        "Instagram" in prompt and "iPhone" in prompt and any(term in prompt for term in ("未经编辑", "原生", "未修饰")),
        "现实场景摄影收束必须包含 Instagram、iPhone 和未经编辑/原生质感",
    )
    unrelated = [term for term in ("现场足球世界杯", "世界杯看台", "同队支持者", "足球记分牌") if term in prompt]
    report.require("no_unrelated_world_cup_terms", not unrelated, f"现实场景残留世界杯专属词：{', '.join(unrelated)}")
    smartphone_match = re.search(r"(?:智能手机|手机).{0,20}(?:拍摄|抓拍|实拍)", prompt)
    report.require(
        "required_block_order",
        smartphone_match is not None
        and smartphone_match.start() < prompt.find("highly realistic live-action") < prompt.find("标志性特征：") < prompt.find("Instagram") < prompt.find("负面提示："),
        "现实场景结构块缺失或顺序错误",
    )


def validate_reference_image_to_image(prompt: str, report: Report) -> None:
    validate_common(prompt, report, 380)
    validate_feature_anchors(prompt, report)
    report.require(
        "strict_reference_lock",
        re.search(r"(?:严格|精确)(?:复刻|保持)(?:这张图|参考图|原图)", prompt) is not None,
        "图生图版必须明确严格复刻或精确保持输入图片",
    )
    report.require(
        "subject_replacement",
        re.search(r"(?:替换|换掉)(?:这张图|参考图|原图|图中)(?:的)?(?:人物|主体)", prompt) is not None
        or re.search(r"把(?:这张图|参考图|原图|图中)(?:的)?(?:人物|主体).{0,16}(?:换成|替换为)", prompt) is not None,
        "图生图版必须明确替换输入图片中的人物或主体",
    )
    report.require_phrase("live_action_anchor", prompt, "highly realistic live-action")
    reference_match = re.search(r"(?:严格|精确)(?:复刻|保持)(?:这张图|参考图|原图)", prompt)
    live_action_position = prompt.find("highly realistic live-action")
    feature_position = prompt.find("标志性特征：")
    negative_position = prompt.find("负面提示：")
    report.require(
        "required_block_order",
        reference_match is not None
        and 0 <= reference_match.start() < live_action_position < feature_position < negative_position,
        "图生图版结构块缺失或顺序错误",
    )


def validate_reference_text_to_image(prompt: str, report: Report) -> None:
    validate_common(prompt, report, 380)
    validate_feature_anchors(prompt, report)
    found = [pattern for pattern in REFERENCE_DEPENDENT_PATTERNS if re.search(pattern, prompt)]
    report.require("self_contained", not found, f"文生图版包含依赖图片输入的词：{', '.join(found)}")
    report.require_phrase("live_action_anchor", prompt, "highly realistic live-action")
    report.require_order(prompt, ["highly realistic live-action", "标志性特征：", "负面提示："])


def validate_video(prompt: str, report: Report) -> None:
    validate_common(prompt, report, 300)
    report.require(
        "first_frame_opening",
        re.match(r"^(?:以输入图片为不可变首帧|将输入图片锁定为不可变首帧)", prompt) is not None,
        "图生视频 Prompt 必须先明确输入图片是不可变首帧",
    )
    report.require_phrase("identity_continuity", prompt, "same character throughout, consistent appearance")
    durations = [duration for duration in (5, 10, 15) if re.search(rf"(?<!\d){duration}\s*秒", prompt)]
    report.require("single_supported_duration", len(durations) == 1, "必须且只能选择 5 秒、10 秒或 15 秒之一")
    if len(durations) == 1:
        duration = durations[0]
        report.require("first_second_timeline", "0–1 秒" in prompt or "0-1 秒" in prompt, "时间轴必须包含 0–1 秒首秒事件")
        ending_ranges = {5: ("3–5 秒", "3-5 秒"), 10: ("6–10 秒", "6-10 秒"), 15: ("12–15 秒", "12-15 秒")}
        report.require("timeline_end", any(value in prompt for value in ending_ranges[duration]), "时间轴缺少动作收束阶段")
        if duration == 5:
            report.require("five_second_one_take", "一镜到底" in prompt and "无镜头切换" in prompt, "5 秒视频必须一镜到底且无镜头切换")
        else:
            report.require("limited_cut", "最多一次" in prompt and "切镜" in prompt, "10/15 秒视频必须明确最多一次有动机的切镜")
    positive = prompt.split("负面提示：", 1)[0]
    normalized_positive = positive.replace("无镜头切换", "").replace("没有镜头切换", "").replace("无跳切", "").replace("不切镜", "")
    cut_conflicts: List[str] = []
    if durations == [5]:
        five_second_conflicts = {
            "跳切": r"跳切",
            "切到远景": r"切(?:换)?到(?:新的)?远景",
            "额外切镜": r"(?:一次|第二次|再次|随后)切镜|镜头切换到",
        }
        cut_conflicts.extend(label for label, pattern in five_second_conflicts.items() if re.search(pattern, normalized_positive))
    else:
        if re.search(r"第二次切镜|再次切镜|多次切镜|两个切镜", normalized_positive):
            cut_conflicts.append("超过一次切镜")
    report.require("camera_continuity", not cut_conflicts, f"镜头规则冲突：{', '.join(cut_conflicts)}")
    story_conflicts = [
        label
        for label, pattern in {
            "第二动作": r"第二(?:个)?动作|另一个动作|新增动作",
            "第二事件": r"第二(?:个)?事件|另一个事件|新增事件",
        }.items()
        if re.search(pattern, positive)
    ]
    report.require("single_action_core", not story_conflicts, f"单动作核心冲突：{', '.join(story_conflicts)}")
    report.require("audio_decision", any(term in prompt for term in ("无台词", "台词", "环境声", "音频")), "必须明确音频和有无台词")
    first_frame_match = re.match(r"^(?:以输入图片为不可变首帧|将输入图片锁定为不可变首帧)", prompt)
    report.require(
        "required_block_order",
        first_frame_match is not None
        and first_frame_match.start() <= prompt.find("same character throughout, consistent appearance") < prompt.find("0–1 秒") < prompt.find("负面提示："),
        "图生视频结构块缺失或顺序错误",
    )


VALIDATORS = {
    "world_cup": validate_world_cup,
    "sports_broadcast": validate_sports,
    "requested_scene": validate_requested_scene,
    "reference_image_to_image": validate_reference_image_to_image,
    "reference_text_to_image": validate_reference_text_to_image,
    "image_to_video": validate_video,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate an IP character image or video prompt")
    parser.add_argument("--mode", choices=MODES, required=True)
    parser.add_argument("--strict", action="store_true", help="Treat quality warnings as validation errors")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    prompt = sys.stdin.read().strip()
    if not prompt:
        print(json.dumps({"valid": False, "mode": args.mode, "errors": ["stdin 中没有 Prompt"], "warnings": [], "checks": {}}, ensure_ascii=False, indent=2))
        raise SystemExit(2)

    report = Report(args.mode)
    VALIDATORS[args.mode](prompt, report)
    payload = report.payload(args.strict)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    raise SystemExit(0 if payload["valid"] else 1)


if __name__ == "__main__":
    main()
