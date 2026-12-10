#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mermaid 图表生成器
按需生成测试点分析中的状态图、流程图、时序图与功能结构树图（纯标准库，Python 3.9+）。
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from enum import Enum
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional


class DiagramType(Enum):
    """图表类型枚举"""
    TREE = "tree"
    FLOWCHART = "flowchart"
    SEQUENCE = "sequence"
    STATE = "state"
    PIE = "pie"


@dataclass
class ModuleNode:
    """模块节点"""
    id: str
    name: str
    children: List["ModuleNode"] = field(default_factory=list)


@dataclass
class FlowStep:
    """流程步骤"""
    id: str
    text: str
    type: str = "process"  # process, decision, start, end
    next_steps: List[str] = field(default_factory=list)
    condition: Optional[str] = None  # 仅在单出边且未指定 next_conditions 时生效
    next_conditions: Dict[str, str] = field(default_factory=dict)


@dataclass
class APICall:
    """接口调用"""
    from_actor: str
    to_actor: str
    message: str
    is_return: bool = False


@dataclass
class StateTransition:
    """状态转换"""
    from_state: str
    to_state: str
    event: str


class MermaidDiagramGenerator:
    """Mermaid 图表生成器"""

    def __init__(self) -> None:
        self.node_counter = 0

    def _get_node_id(self) -> str:
        self.node_counter += 1
        return f"N{self.node_counter}"

    def generate_tree_diagram(self, root: ModuleNode, direction: str = "TD") -> str:
        lines = [f"graph {direction}"]

        def traverse(node: ModuleNode, parent_id: Optional[str] = None) -> None:
            node_id = self._sanitize_id(node.id)
            label = self._quote_label(node.name)
            lines.append(f"    {node_id}[{label}]")
            if parent_id:
                lines.append(f"    {parent_id} --> {node_id}")
            for child in node.children:
                traverse(child, node_id)

        traverse(root)
        return "\n".join(lines)

    def generate_flowchart(self, steps: List[FlowStep], direction: str = "TD") -> str:
        lines = [f"flowchart {direction}"]

        for step in steps:
            step_id = self._sanitize_id(step.id)
            label = self._quote_label(step.text)

            if step.type in {"start", "end"}:
                lines.append(f"    {step_id}([{label}])")
            elif step.type == "decision":
                lines.append(f"    {step_id}{{{label}}}")
            else:
                lines.append(f"    {step_id}[{label}]")

            for next_id in step.next_steps:
                next_id_clean = self._sanitize_id(next_id)
                condition = step.next_conditions.get(next_id)
                if condition is None and step.condition and len(step.next_steps) == 1:
                    condition = step.condition
                if condition:
                    lines.append(f"    {step_id} -->|{self._quote_label(condition)}| {next_id_clean}")
                else:
                    lines.append(f"    {step_id} --> {next_id_clean}")

        return "\n".join(lines)

    def generate_sequence_diagram(self, calls: List[APICall], actors: List[str]) -> str:
        lines = ["sequenceDiagram"]
        seen: List[str] = []
        for actor in actors:
            if actor not in seen:
                seen.append(actor)
        for call in calls:
            for actor in (call.from_actor, call.to_actor):
                if actor not in seen:
                    seen.append(actor)

        for actor in seen:
            actor_clean = self._sanitize_actor(actor)
            lines.append(f"    participant {actor_clean} as {self._clean_inline(actor)}")

        for call in calls:
            from_actor = self._sanitize_actor(call.from_actor)
            to_actor = self._sanitize_actor(call.to_actor)
            message = self._clean_inline(call.message)
            arrow = "-->>" if call.is_return else "->>"
            lines.append(f"    {from_actor}{arrow}{to_actor}: {message}")

        return "\n".join(lines)

    def generate_state_diagram(self, transitions: List[StateTransition]) -> str:
        lines = ["stateDiagram-v2"]
        for trans in transitions:
            from_state = self._sanitize_state(trans.from_state)
            to_state = self._sanitize_state(trans.to_state)
            event = self._clean_inline(trans.event)
            if event:
                lines.append(f"    {from_state} --> {to_state}: {event}")
            else:
                lines.append(f"    {from_state} --> {to_state}")
        return "\n".join(lines)

    def generate_pie_chart(self, title: str, data: Dict[str, int]) -> str:
        lines = [f"pie title {self._clean_inline(title)}"]
        for label, value in data.items():
            lines.append(f"    {self._quote_label(label)} : {value}")
        return "\n".join(lines)

    def _sanitize_id(self, text: str) -> str:
        cleaned = "".join(c if c.isalnum() or c == "_" else "_" for c in str(text))
        return cleaned or "node"

    def _sanitize_actor(self, text: str) -> str:
        cleaned = "".join(c if c.isalnum() or c == "_" else "_" for c in str(text))
        return cleaned or "actor"

    def _sanitize_state(self, text: str) -> str:
        if text == "[*]":
            return text
        cleaned = "".join(c if c.isalnum() or c == "_" else "_" for c in str(text))
        return cleaned or "state"

    def _clean_inline(self, text: str) -> str:
        return " ".join(str(text).splitlines()).replace('"', "'").strip()

    def _quote_label(self, text: str) -> str:
        escaped = " ".join(str(text).splitlines()).replace('"', "&quot;").replace("|", "／").strip()
        return f'"{escaped}"'


def _load_input(value: str) -> Any:
    path = Path(value)
    if path.exists() and path.is_file():
        return json.loads(path.read_text(encoding="utf-8-sig"))
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return {"text": value}


def _diagram_from_data(data: Any, diagram_type: str) -> str:
    generator = MermaidDiagramGenerator()
    if isinstance(data, str):
        data = {"text": data}
    if not isinstance(data, dict):
        raise ValueError("图表输入必须是 JSON 对象")

    if diagram_type == "tree":
        def node(item: Dict[str, Any], fallback: str) -> ModuleNode:
            return ModuleNode(
                str(item.get("id", fallback)),
                str(item.get("name", item.get("text", fallback))),
                [node(child, f"{fallback}_{i}") for i, child in enumerate(item.get("children", []), 1)],
            )
        return generator.generate_tree_diagram(node(data, "root"), str(data.get("direction", "TD")))
    if diagram_type == "flowchart":
        raw_steps = data.get("steps")
        if not raw_steps:
            raw_steps = [{"id": "input", "text": data.get("text", "需求"), "type": "process"}]
        steps = [
            FlowStep(
                str(s["id"]),
                str(s.get("text", s["id"])),
                str(s.get("type", "process")),
                list(s.get("next_steps", [])),
                s.get("condition"),
                dict(s.get("next_conditions", {})),
            )
            for s in raw_steps
        ]
        return generator.generate_flowchart(steps, str(data.get("direction", "TD")))
    if diagram_type == "sequence":
        calls = [
            APICall(str(c["from_actor"]), str(c["to_actor"]), str(c.get("message", "")), bool(c.get("is_return", False)))
            for c in data.get("calls", [])
        ]
        return generator.generate_sequence_diagram(calls, [str(a) for a in data.get("actors", [])])
    if diagram_type == "state":
        transitions = [
            StateTransition(str(t["from_state"]), str(t["to_state"]), str(t.get("event", "")))
            for t in data.get("transitions", [])
        ]
        return generator.generate_state_diagram(transitions)
    if diagram_type == "pie":
        return generator.generate_pie_chart(
            str(data.get("title", "统计")),
            {str(k): int(v) for k, v in data.get("data", {}).items()},
        )
    raise ValueError(f"不支持的图表类型: {diagram_type}")


def cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成 Mermaid 图表")
    parser.add_argument("--input", required=True, help="JSON 文件路径、JSON 文本或普通文本")
    parser.add_argument("--type", choices=[item.value for item in DiagramType], required=True)
    parser.add_argument("--output", required=True, help="输出 .mmd 文件")
    args = parser.parse_args(argv)
    try:
        diagram = _diagram_from_data(_load_input(args.input), args.type)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(diagram + "\n", encoding="utf-8")
        print(f"已生成 Mermaid 图表: {output}")
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"生成失败: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(cli())
