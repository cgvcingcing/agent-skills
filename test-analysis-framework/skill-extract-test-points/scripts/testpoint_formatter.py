#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate and render structured test points (schema v2, backward compatible with v1)."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
from typing import Any


PRIORITIES = ("P0", "P1", "P2", "P3")
PRIORITY_RANK = {p: idx for idx, p in enumerate(PRIORITIES)}
V2_PRIORITIES = {"P0", "P1", "P2"}
V2_SCENARIOS = {"正向", "边界", "逆向", "异常", "权限", "并发", "兼容"}
BASIS_LABELS = {"explicit": "原文明示", "derived": "规则推导", "suggested": "风险建议"}
REQ_STATUS_LABELS = {"clear": "明确", "partial": "部分待确认", "conflict": "存在冲突"}
VAGUE_PATTERNS = (
    re.compile(r"^(?:验证|检查|测试)?(?:功能)?正常[。.]?$"),
    re.compile(r"^符合预期[。.]?$"),
    re.compile(r"^正常(?:显示|展示|返回|工作|运行)[。.]?$"),
    re.compile(r"^(?:核心功能|重要功能|边界测试|异常测试|主流程)[。.]?$"),
)


class ValidationError(ValueError):
    pass


def _need(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


def _nonempty_str(value: Any, context: str) -> str:
    _need(isinstance(value, str) and bool(value.strip()), f"{context}: 必须为非空文本")
    return value.strip()


def _str_list(value: Any, context: str, nonempty: bool = False) -> list[str]:
    _need(isinstance(value, list), f"{context}: 必须为数组")
    _need(not nonempty or bool(value), f"{context}: 不能为空数组")
    cleaned = [_nonempty_str(item, context) for item in value]
    _need(len(set(cleaned)) == len(cleaned), f"{context}: 存在重复项")
    return cleaned


def _cell(value: Any) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", "<br>").strip()


def _detect_schema_version(data: dict[str, Any]) -> int:
    metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    version = metadata.get("schema_version")
    if isinstance(version, int):
        return version
    points = data.get("test_points", [])
    if any(isinstance(p, dict) and ("module" in p or "check_point" in p or "basis" in p) for p in points):
        return 2
    return 1


def _normalize_v1_point(point: dict[str, Any], index: int) -> dict[str, Any]:
    """Map legacy v1 point fields to unified rendering structure without fabricating facts."""
    pid = str(point.get("id") or f"TP-{index:03d}").strip()
    priority = str(point.get("dimension_priority") or "P1").strip()
    if priority not in PRIORITY_RANK:
        priority = "P1"
    scenario = str(point.get("dimension_scenario") or "正向").strip()
    info_type = str(point.get("info_type") or "").upper()
    basis = "derived" if info_type == "I" else "explicit"
    req_id = str(point.get("requirement_id") or "").strip()
    expected = point.get("expected")
    pending = expected is None or (isinstance(expected, str) and not expected.strip())
    methods = point.get("suggested_methods")
    if not isinstance(methods, list) or not methods:
        methods = ["场景法"]
    tags = []
    for key in ("dimension_layer", "dimension_type", "dimension_lifecycle", "dimension_role"):
        val = point.get(key)
        if isinstance(val, str) and val.strip():
            tags.append(val.strip())
    return {
        "id": pid,
        "module": str(point.get("dimension_function") or "未分组").strip(),
        "feature": str(point.get("dimension_layer") or "通用").strip(),
        "title": str(point.get("title") or "").strip(),
        "priority": priority,
        "priority_reason": str(point.get("priority_reason") or "").strip(),
        "scenario": scenario,
        "basis": basis,
        "requirement_ids": [req_id] if req_id else [],
        "source_ref": str(point.get("requirement_source") or "").strip(),
        "precondition": str(point.get("precondition") or "").strip(),
        "check_point": str(point.get("description") or point.get("input") or point.get("title") or "").strip(),
        "test_data": [str(point["input"]).strip()] if isinstance(point.get("input"), str) and point["input"].strip() else [],
        "expected": None if pending else str(expected).strip(),
        "status": "needs-confirmation" if pending else "ready",
        "question_ids": [],
        "methods": [str(m).strip() for m in methods if str(m).strip()],
        "tags": list(dict.fromkeys(tags)),
    }


def _index_items(items: Any, prefix: str, context: str) -> dict[str, dict[str, Any]]:
    _need(isinstance(items, list), f"{context}: 必须为数组")
    result: dict[str, dict[str, Any]] = {}
    pattern = re.compile(rf"^{prefix}-\d{{3,}}$")
    for item in items:
        _need(isinstance(item, dict), f"{context}: 条目必须为对象")
        identity = item.get("id")
        _need(isinstance(identity, str) and bool(pattern.match(identity)), f"{context}: 非法编号 {identity!r}（应类似 {prefix}-001）")
        _need(identity not in result, f"{context}: 重复编号 {identity}")
        result[identity] = item
    return result


def validate_and_normalize(data: Any) -> tuple[dict[str, Any], dict[str, int], list[str]]:
    """Validate input JSON and return (normalized_data, stats, lint_warnings)."""
    _need(isinstance(data, dict), "输入必须是 JSON 对象")
    _need(isinstance(data.get("test_points"), list) and bool(data["test_points"]), "test_points 必须为非空数组")
    version = _detect_schema_version(data)
    warnings: list[str] = []

    if version == 1:
        seen_ids: set[str] = set()
        normalized_points = []
        for idx, raw_point in enumerate(data["test_points"], 1):
            _need(isinstance(raw_point, dict), f"test_points[{idx}]: 必须为对象")
            pid = _nonempty_str(raw_point.get("id"), f"test_points[{idx}].id")
            _need(pid not in seen_ids, f"test_points: 重复编号 {pid}")
            seen_ids.add(pid)
            _nonempty_str(raw_point.get("title"), f"{pid}.title")
            normalized_points.append(_normalize_v1_point(raw_point, idx))
        metadata = dict(data.get("metadata") or {})
        normalized = {
            "metadata": {
                "requirement_name": str(metadata.get("requirement_name") or "未命名需求").strip(),
                "sources": list(metadata.get("sources") or []),
                "summary": str(metadata.get("summary") or "").strip(),
                "schema_version": 1,
            },
            "requirements": [],
            "conflicts": [],
            "questions": [],
            "diagrams": [],
            "test_points": normalized_points,
        }
        stats = {
            "schema_version": 1,
            "requirements": 0,
            "test_points": len(normalized_points),
            "pending": sum(p["status"] != "ready" for p in normalized_points),
            "conflicts": 0,
            "questions": 0,
            "uncovered_requirements": 0,
        }
        return normalized, stats, warnings

    _need(version == 2, f"不支持的 schema_version: {version}")
    metadata = data.get("metadata")
    _need(isinstance(metadata, dict), "metadata: 必须为对象")
    req_name = _nonempty_str(metadata.get("requirement_name"), "metadata.requirement_name")
    sources = _str_list(metadata.get("sources", []), "metadata.sources", nonempty=False)
    summary = str(metadata.get("summary") or "").strip()

    raw_reqs = data.get("requirements", [])
    reqs = _index_items(raw_reqs, "REQ", "requirements") if raw_reqs else {}
    for rid, req in reqs.items():
        _nonempty_str(req.get("summary"), f"{rid}.summary")
        _nonempty_str(req.get("source_ref"), f"{rid}.source_ref")
        _need(req.get("status") in REQ_STATUS_LABELS, f"{rid}.status 必须为 clear/partial/conflict")

    raw_conflicts = data.get("conflicts", [])
    conflicts = _index_items(raw_conflicts, "C", "conflicts") if raw_conflicts else {}
    for cid, conflict in conflicts.items():
        _nonempty_str(conflict.get("description"), f"{cid}.description")
        _str_list(conflict.get("sources"), f"{cid}.sources", nonempty=True)
        if conflict.get("suggestion") is not None:
            _nonempty_str(conflict.get("suggestion"), f"{cid}.suggestion")
        c_reqs = _str_list(conflict.get("requirement_ids", []), f"{cid}.requirement_ids", nonempty=False)
        if reqs:
            unknown = set(c_reqs) - set(reqs)
            _need(not unknown, f"{cid}.requirement_ids 包含未定义需求: {', '.join(sorted(unknown))}")

    raw_questions = data.get("questions", [])
    questions = _index_items(raw_questions, "Q", "questions") if raw_questions else {}
    for qid, question in questions.items():
        _nonempty_str(question.get("question"), f"{qid}.question")
        _nonempty_str(question.get("reason"), f"{qid}.reason")
        if question.get("owner") is not None:
            _nonempty_str(question.get("owner"), f"{qid}.owner")
        q_reqs = _str_list(question.get("requirement_ids", []), f"{qid}.requirement_ids", nonempty=False)
        if reqs:
            unknown = set(q_reqs) - set(reqs)
            _need(not unknown, f"{qid}.requirement_ids 包含未定义需求: {', '.join(sorted(unknown))}")

    for rid, req in reqs.items():
        if req["status"] in {"partial", "conflict"}:
            _need(
                any(rid in (q.get("requirement_ids") or []) for q in questions.values()),
                f"{rid}: 状态为 {req['status']} 的需求必须关联至少一条待确认问题",
            )

    diagrams = data.get("diagrams", [])
    _need(isinstance(diagrams, list), "diagrams: 必须为数组")
    clean_diagrams = []
    for idx, diagram in enumerate(diagrams, 1):
        _need(isinstance(diagram, dict), f"diagrams[{idx}]: 必须为对象")
        clean_diagrams.append({
            "title": _nonempty_str(diagram.get("title"), f"diagrams[{idx}].title"),
            "mermaid": _nonempty_str(diagram.get("mermaid"), f"diagrams[{idx}].mermaid"),
        })

    points_map = _index_items(data["test_points"], "TP", "test_points")
    clean_points: list[dict[str, Any]] = []
    for pid, point in points_map.items():
        module = _nonempty_str(point.get("module"), f"{pid}.module")
        feature = _nonempty_str(point.get("feature"), f"{pid}.feature")
        title = _nonempty_str(point.get("title"), f"{pid}.title")
        priority = point.get("priority")
        _need(priority in V2_PRIORITIES, f"{pid}.priority 必须为 P0/P1/P2")
        priority_reason = _nonempty_str(point.get("priority_reason"), f"{pid}.priority_reason")
        scenario = point.get("scenario")
        _need(scenario in V2_SCENARIOS, f"{pid}.scenario 必须为 {'/'.join(sorted(V2_SCENARIOS))} 之一")
        basis = point.get("basis")
        _need(basis in BASIS_LABELS, f"{pid}.basis 必须为 explicit/derived/suggested")
        req_ids = _str_list(point.get("requirement_ids"), f"{pid}.requirement_ids", nonempty=True)
        if reqs:
            unknown = set(req_ids) - set(reqs)
            _need(not unknown, f"{pid}.requirement_ids 包含未定义需求: {', '.join(sorted(unknown))}")
        source_ref = _nonempty_str(point.get("source_ref"), f"{pid}.source_ref")
        precondition = str(point.get("precondition") or "").strip()
        check_point = _nonempty_str(point.get("check_point"), f"{pid}.check_point")
        test_data = _str_list(point.get("test_data", []), f"{pid}.test_data", nonempty=False)
        status = point.get("status")
        _need(status in {"ready", "needs-confirmation"}, f"{pid}.status 必须为 ready 或 needs-confirmation")
        q_ids = _str_list(point.get("question_ids", []), f"{pid}.question_ids", nonempty=False)
        unknown_q = set(q_ids) - set(questions)
        _need(not unknown_q, f"{pid}.question_ids 包含未定义问题: {', '.join(sorted(unknown_q))}")
        methods = _str_list(point.get("methods"), f"{pid}.methods", nonempty=True)
        tags = _str_list(point.get("tags", []), f"{pid}.tags", nonempty=False)

        expected = point.get("expected")
        if status == "ready":
            expected = _nonempty_str(expected, f"{pid}.expected")
            _need(not q_ids, f"{pid}: ready 测试点不能残留未解决问题引用")
            _need(basis != "suggested", f"{pid}: suggested（风险建议）测试点必须标为 needs-confirmation")
            _need(
                not any(reqs[r]["status"] == "conflict" for r in req_ids if r in reqs),
                f"{pid}: 关联冲突需求在确认前不能标为 ready",
            )
        else:
            _need(expected is None, f"{pid}: needs-confirmation 测试点的 expected 必须为 null")
            _need(bool(q_ids), f"{pid}: needs-confirmation 测试点必须关联至少一条问题")

        # Non-blocking quality lints
        for field_name, field_val in (("title", title), ("priority_reason", priority_reason), ("expected", expected or "")):
            if field_val and any(pat.match(field_val) for pat in VAGUE_PATTERNS):
                warnings.append(f"{pid}.{field_name} 过于泛化（{field_val!r}），建议补充具体业务结果或失败后果")

        clean_points.append({
            "id": pid,
            "module": module,
            "feature": feature,
            "title": title,
            "priority": priority,
            "priority_reason": priority_reason,
            "scenario": scenario,
            "basis": basis,
            "requirement_ids": req_ids,
            "source_ref": source_ref,
            "precondition": precondition,
            "check_point": check_point,
            "test_data": test_data,
            "expected": expected,
            "status": status,
            "question_ids": q_ids,
            "methods": methods,
            "tags": tags,
        })

    covered_reqs = {r for p in clean_points for r in p["requirement_ids"]} | {
        r for q in questions.values() for r in (q.get("requirement_ids") or [])
    }
    uncovered = sorted(set(reqs) - covered_reqs)
    if uncovered:
        warnings.append("以下需求未被任何测试点或问题引用: " + ", ".join(uncovered))

    p0_count = sum(p["priority"] == "P0" for p in clean_points)
    if len(clean_points) >= 5 and p0_count / len(clean_points) > 0.6:
        warnings.append(f"P0 占比偏高（{p0_count}/{len(clean_points)}），请复核是否把非阻断性分支标成了 P0")

    normalized = {
        "metadata": {
            "requirement_name": req_name,
            "sources": sources,
            "summary": summary,
            "schema_version": 2,
        },
        "requirements": list(reqs.values()),
        "conflicts": list(conflicts.values()),
        "questions": list(questions.values()),
        "diagrams": clean_diagrams,
        "test_points": clean_points,
    }
    stats = {
        "schema_version": 2,
        "requirements": len(reqs),
        "test_points": len(clean_points),
        "pending": sum(p["status"] != "ready" for p in clean_points),
        "conflicts": len(conflicts),
        "questions": len(questions),
        "uncovered_requirements": len(uncovered),
    }
    return normalized, stats, warnings


def load_points(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or not isinstance(data.get("test_points"), list):
        raise ValidationError("输入必须是包含 test_points 数组的 JSON 对象")
    return data


def render(data: dict[str, Any], template: Path | None = None, embed_json: bool = False) -> str:
    del template  # Kept for CLI backward compatibility.
    normalized, stats, _ = validate_and_normalize(data)
    meta = normalized["metadata"]
    points = normalized["test_points"]
    questions = {q["id"]: q for q in normalized["questions"]}
    conflicts = normalized["conflicts"]
    requirements = normalized["requirements"]
    diagrams = normalized["diagrams"]

    modules = list(dict.fromkeys(p["module"] for p in points))
    p_counts = Counter(p["priority"] for p in points)
    s_counts = Counter(p["scenario"] for p in points)
    b_counts = Counter(p["basis"] for p in points)

    lines = [
        f"# 测试点清单：{meta['requirement_name']}",
        "",
        "> 设计草稿 · 未执行测试",
        "",
    ]
    if meta.get("sources"):
        lines.extend(["来源：" + "；".join(meta["sources"]) + "。", ""])

    sec = 1
    lines.extend([f"## {sec}. 需求概述与统计", ""])
    sec += 1
    if meta.get("summary"):
        lines.extend([meta["summary"], ""])
    p_summary = " · ".join(f"{p}: {p_counts[p]}" for p in PRIORITIES if p_counts[p])
    s_summary = " · ".join(f"{k}: {v}" for k, v in s_counts.items())
    b_summary = " · ".join(f"{BASIS_LABELS.get(k, k)}: {v}" for k, v in b_counts.items())
    lines.extend([
        "| 维度 | 统计 |",
        "| --- | --- |",
        f"| 模块 / 测试点 | {len(modules)} 个模块 · {len(points)} 个测试点（待确认 {stats['pending']} 个） |",
        f"| 优先级分布 | {p_summary or '—'} |",
        f"| 场景分布 | {s_summary or '—'} |",
        f"| 依据构成 | {b_summary or '—'} |",
        f"| 冲突与待确认 | 规则冲突 {len(conflicts)} 项 · 待确认问题 {len(questions)} 项 |",
        "",
    ])

    if conflicts or questions:
        lines.extend([f"## {sec}. 规则冲突与待确认问题", ""])
        sec += 1
        if conflicts:
            lines.extend([
                "### 规则冲突（需先拍板）",
                "",
                "| 编号 | 冲突描述 | 涉及出处 | 处理建议 |",
                "| --- | --- | --- | --- |",
            ])
            for item in conflicts:
                lines.append(
                    f"| {_cell(item['id'])} | {_cell(item['description'])} | "
                    f"{_cell('；'.join(item['sources']))} | {_cell(item.get('suggestion') or '待产品确认')} |"
                )
            lines.append("")
        if questions:
            lines.extend(["### 待确认问题清单", ""])
            points_by_q: dict[str, list[dict[str, Any]]] = {}
            for p in points:
                for qid in p["question_ids"]:
                    points_by_q.setdefault(qid, []).append(p)
            ordered_q = sorted(
                normalized["questions"],
                key=lambda q: min((PRIORITY_RANK.get(p["priority"], 9) for p in points_by_q.get(q["id"], [])), default=9),
            )
            lines.extend([
                "| 编号 | 影响级别 | 建议确认方 | 待确认问题 | 原因 / 影响 | 关联测试点 |",
                "| --- | --- | --- | --- | --- | --- |",
            ])
            for q in ordered_q:
                linked = points_by_q.get(q["id"], [])
                impact = min((p["priority"] for p in linked), key=lambda x: PRIORITY_RANK.get(x, 9)) if linked else "待定"
                impact_label = f"阻塞 {impact}" if impact == "P0" else (f"影响 {impact}" if impact != "待定" else "待定")
                linked_text = "、".join(f"{p['id']} {p['title']}" for p in linked) or "—"
                lines.append(
                    f"| {_cell(q['id'])} | {_cell(impact_label)} | {_cell(q.get('owner') or '产品／开发')} | "
                    f"{_cell(q['question'])} | {_cell(q['reason'])} | {_cell(linked_text)} |"
                )
            lines.append("")

    if diagrams:
        lines.extend([f"## {sec}. 辅助分析图", ""])
        sec += 1
        for diagram in diagrams:
            lines.extend([f"### {diagram['title']}", "", "```mermaid", diagram["mermaid"].strip(), "```", ""])

    lines.extend([f"## {sec}. 分模块测试点清单", ""])
    sec += 1
    for module in modules:
        mod_points = sorted(
            [p for p in points if p["module"] == module],
            key=lambda p: (PRIORITY_RANK.get(p["priority"], 9), p["status"] != "ready", p["id"]),
        )
        mod_p = " · ".join(f"{pr}:{sum(x['priority'] == pr for x in mod_points)}" for pr in PRIORITIES if any(x["priority"] == pr for x in mod_points))
        mod_pending = sum(x["status"] != "ready" for x in mod_points)
        meta_note = f"共 {len(mod_points)} 点（{mod_p}" + (f" · 待确认:{mod_pending}" if mod_pending else "") + "）"
        lines.extend([
            f"### {module}",
            "",
            meta_note,
            "",
            "| ID | 优先级 | 功能 / 测试点 | 场景与依据 | 验证内容与关键数据 | 预期结果 / 待确认 | 方法与来源 |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ])
        for p in mod_points:
            title_cell = f"**{p['title']}**<br>功能：{p['feature']}"
            if p["priority_reason"]:
                title_cell += f"<br>理由：{p['priority_reason']}"
            scene_cell = f"{p['scenario']}<br>{BASIS_LABELS.get(p['basis'], p['basis'])}"
            if p["tags"]:
                scene_cell += "<br>标签：" + "、".join(p["tags"])
            check_parts = []
            if p["precondition"]:
                check_parts.append(f"前置：{p['precondition']}")
            check_parts.append(p["check_point"])
            if p["test_data"]:
                check_parts.append("数据：" + "；".join(p["test_data"]))
            check_cell = "<br>".join(check_parts)
            if p["status"] == "ready":
                expected_cell = p["expected"] or ""
            else:
                q_texts = [f"{qid}：{questions[qid]['question']}" if qid in questions else qid for qid in p["question_ids"]]
                expected_cell = "**待确认**：" + ("；".join(q_texts) if q_texts else "需对齐预期")
            ref_parts = ["方法：" + "、".join(p["methods"])]
            if p["requirement_ids"]:
                ref_parts.append("需求：" + ", ".join(p["requirement_ids"]))
            if p["source_ref"]:
                ref_parts.append("来源：" + p["source_ref"])
            lines.append(
                f"| {_cell(p['id'])} | {_cell(p['priority'])} | {_cell(title_cell)} | "
                f"{_cell(scene_cell)} | {_cell(check_cell)} | {_cell(expected_cell)} | {_cell('<br>'.join(ref_parts))} |"
            )
        lines.append("")

    if requirements:
        lines.extend([
            f"## {sec}. 需求追溯汇总",
            "",
            "| 需求 ID | 需求摘要 | 状态 | 来源位置 | 关联测试点 | 关联问题 |",
            "| --- | --- | --- | --- | --- | --- |",
        ])
        sec += 1
        for req in requirements:
            rid = req["id"]
            linked_tps = [p["id"] for p in points if rid in p["requirement_ids"]]
            linked_qs = [q["id"] for q in normalized["questions"] if rid in (q.get("requirement_ids") or [])]
            lines.append(
                f"| {_cell(rid)} | {_cell(req['summary'])} | {_cell(REQ_STATUS_LABELS.get(req['status'], req['status']))} | "
                f"{_cell(req['source_ref'])} | {_cell(', '.join(linked_tps) or '—')} | {_cell(', '.join(linked_qs) or '—')} |"
            )
        lines.append("")

    if embed_json:
        lines.extend([
            f"## {sec}. 测试点数据（机器可读）",
            "",
            "```json",
            json.dumps(normalized, ensure_ascii=False, indent=2),
            "```",
            "",
        ])

    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验并格式化测试点 Markdown 清单")
    parser.add_argument("--input", required=True, help="测试点 JSON 文件路径")
    parser.add_argument("--output", help="输出 Markdown 文件路径（--validate-only 时可省略）")
    parser.add_argument("--validate-only", action="store_true", help="仅校验结构与质量，不写 Markdown")
    parser.add_argument("--embed-json", action="store_true", help="在 Markdown 末尾附带机器可读 JSON 数据块")
    parser.add_argument("--json-output", help="可选：另存校验规范化后的 JSON 文件")
    parser.add_argument("--template", help="兼容旧参数；内置规范化报告模板")
    args = parser.parse_args(argv)
    try:
        raw = load_points(Path(args.input))
        normalized, stats, lint_warnings = validate_and_normalize(raw)
        for warning in lint_warnings:
            print(f"[质量提醒] {warning}", file=sys.stderr)
        if not args.validate_only:
            if not args.output:
                raise ValidationError("非 --validate-only 模式下必须指定 --output")
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                render(normalized, Path(args.template) if args.template else None, embed_json=args.embed_json),
                encoding="utf-8",
            )
            print(f"已生成测试点清单: {output}")
        if args.json_output:
            json_out = Path(args.json_output)
            json_out.parent.mkdir(parents=True, exist_ok=True)
            json_out.write_text(json.dumps(normalized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"已导出规范化 JSON: {json_out}")
        summary = ", ".join(f"{k}={v}" for k, v in stats.items())
        print(f"Validation OK: {summary}")
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"处理失败: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
