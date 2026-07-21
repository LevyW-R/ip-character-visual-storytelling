#!/usr/bin/env python3
"""Validate the local skill bundle without third-party dependencies."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Dict, List


SKILL_DIR = Path(__file__).resolve().parents[1]
SKILL_FILE = SKILL_DIR / "SKILL.md"


def parse_frontmatter(text: str) -> Dict[str, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md 缺少 YAML frontmatter 起始标记")
    try:
        end = next(index for index, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    except StopIteration as exc:
        raise ValueError("SKILL.md 缺少 YAML frontmatter 结束标记") from exc

    payload: Dict[str, str] = {}
    for line_number, line in enumerate(lines[1:end], start=2):
        if not line.strip():
            continue
        if ":" not in line:
            raise ValueError(f"frontmatter 第 {line_number} 行不是 key: value")
        key, value = line.split(":", 1)
        payload[key.strip()] = value.strip().strip('"\'')
    return payload


def main() -> None:
    errors: List[str] = []
    warnings: List[str] = []
    checks: Dict[str, bool] = {}

    try:
        skill_text = SKILL_FILE.read_text(encoding="utf-8")
        frontmatter = parse_frontmatter(skill_text)
    except (OSError, UnicodeError, ValueError) as exc:
        skill_text = ""
        frontmatter = {}
        errors.append(str(exc))

    checks["frontmatter_fields"] = set(frontmatter) == {"name", "description"}
    if not checks["frontmatter_fields"]:
        errors.append("frontmatter 必须且只能包含 name 和 description")

    checks["name_matches_folder"] = frontmatter.get("name") == SKILL_DIR.name
    if not checks["name_matches_folder"]:
        errors.append("frontmatter name 与 Skill 目录名不一致")

    checks["description_present"] = len(frontmatter.get("description", "")) >= 40
    if not checks["description_present"]:
        errors.append("description 缺失或过短")

    referenced = sorted(set(re.findall(r"`((?:references|scripts)/[^`]+)`", skill_text)))
    missing_references = [relative for relative in referenced if not (SKILL_DIR / relative).exists()]
    checks["referenced_files_exist"] = not missing_references
    if missing_references:
        errors.append(f"引用文件不存在：{', '.join(missing_references)}")

    required_files = (
        "agents/openai.yaml",
        "references/video-prompt.md",
        "references/world-cup-and-sports.md",
        "references/scene-and-reference.md",
        "references/memory-and-recovery.md",
        "references/quality-gates.md",
        "scripts/memory.py",
        "scripts/video_memory.py",
        "scripts/validate_prompt.py",
        "scripts/validate_bundle.py",
        "tests/test_skill.py",
    )
    missing_required = [relative for relative in required_files if not (SKILL_DIR / relative).exists()]
    checks["required_files_exist"] = not missing_required
    if missing_required:
        errors.append(f"必需文件不存在：{', '.join(missing_required)}")

    agent_file = SKILL_DIR / "agents" / "openai.yaml"
    try:
        agent_text = agent_file.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        agent_text = ""
        errors.append(f"无法读取 agents/openai.yaml：{exc}")
    agent_fields = ("display_name:", "short_description:", "default_prompt:")
    checks["agent_interface_fields"] = all(field in agent_text for field in agent_fields)
    if not checks["agent_interface_fields"]:
        errors.append("agents/openai.yaml 缺少界面字段")

    reference_texts: Dict[str, str] = {}
    for relative in (
        "references/world-cup-and-sports.md",
        "references/scene-and-reference.md",
        "references/video-prompt.md",
        "references/memory-and-recovery.md",
        "references/quality-gates.md",
    ):
        try:
            reference_texts[relative] = (SKILL_DIR / relative).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            reference_texts[relative] = ""
            errors.append(f"无法读取 {relative}：{exc}")

    compound_position = skill_text.find("参考替换后再视频（最高创作优先级）")
    video_position = skill_text.find("**图生视频**")
    checks["compound_route_precedes_video"] = 0 <= compound_position < video_position
    if not checks["compound_route_precedes_video"]:
        errors.append("复合参考替换+视频路由必须位于普通图生视频之前")

    memory_text = reference_texts.get("references/memory-and-recovery.md", "")
    checks["explicit_finalize_contract"] = all(
        phrase in memory_text
        for phrase in (
            "finalize-pending --run-id <RUN_ID>",
            "finalize-video-pending --run-id <RUN_ID>",
            "--all-pending",
        )
    )
    if not checks["explicit_finalize_contract"]:
        errors.append("记忆文档缺少显式 run_id 或 --all-pending 采纳契约")

    world_text = reference_texts.get("references/world-cup-and-sports.md", "")
    world_contracts = (
        "## 世界杯固定十段",
        "1. **镜头钩子**",
        "10. **风险负面提示**",
        "## 多角色同框",
        "真实参赛队",
        "视觉设定",
    )
    checks["world_cup_contracts"] = all(phrase in world_text for phrase in world_contracts)
    if not checks["world_cup_contracts"]:
        errors.append("世界杯十段、多角色或真实/创意赛事边界契约缺失")

    scene_text = reference_texts.get("references/scene-and-reference.md", "")
    video_text = reference_texts.get("references/video-prompt.md", "")
    checks["replace_then_video_contract"] = "generation_mode=reference_replace_then_video" in scene_text and "reference_replace_then_video" in video_text
    if not checks["replace_then_video_contract"]:
        errors.append("参考替换后再视频契约未在场景与视频规范中同时声明")

    prompt_validator_text = (SKILL_DIR / "scripts" / "validate_prompt.py").read_text(encoding="utf-8")
    expected_modes = (
        "world_cup",
        "sports_broadcast",
        "requested_scene",
        "reference_image_to_image",
        "reference_text_to_image",
        "image_to_video",
    )
    checks["prompt_modes_declared"] = all(f'"{mode}"' in prompt_validator_text for mode in expected_modes)
    if not checks["prompt_modes_declared"]:
        errors.append("Prompt 验证器缺少已声明模式")

    line_count = len(skill_text.splitlines())
    byte_count = len(skill_text.encode("utf-8"))
    checks["main_file_concise"] = line_count <= 220 and byte_count <= 30000
    if not checks["main_file_concise"]:
        warnings.append(f"SKILL.md 仍偏长：{line_count} 行，{byte_count} bytes")

    payload = {
        "valid": not errors,
        "scope": "bundle_integrity_and_basic_cross_file_contracts_only",
        "skill_dir": str(SKILL_DIR),
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
        "metrics": {"skill_lines": line_count, "skill_bytes": byte_count, "referenced_files": len(referenced)},
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    raise SystemExit(0 if not errors else 1)


if __name__ == "__main__":
    main()
