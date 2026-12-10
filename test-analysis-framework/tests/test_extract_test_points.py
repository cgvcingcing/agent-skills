import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skill-extract-test-points" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import diagram_generator as dg
import testpoint_formatter as tf


def sample_v2_payload():
    return {
        "metadata": {
            "requirement_name": "会议室预约",
            "sources": ["docs/需求.md", "docs/原型.png"],
            "summary": "员工预约会议室需校验身份、人数区间与时段唯一占用。",
            "schema_version": 2,
        },
        "requirements": [
            {
                "id": "REQ-001",
                "summary": "预约人数为 1～5 人，超限拒绝提交且不建单。",
                "source_ref": "需求.md §预约规则",
                "status": "clear",
            },
            {
                "id": "REQ-002",
                "summary": "已确认预约是否允许取消尚未确定。",
                "source_ref": "需求.md §状态变化",
                "status": "partial",
            },
        ],
        "conflicts": [
            {
                "id": "C-001",
                "description": "文档写上限 5 人，原型图标注上限 6 人。",
                "sources": ["需求.md §预约规则", "原型.png 表单区"],
                "suggestion": "以产品最终拍板口径为准。",
                "requirement_ids": ["REQ-001"],
            }
        ],
        "questions": [
            {
                "id": "Q-001",
                "question": "已确认预约是否允许取消？若允许，时段是否释放？",
                "reason": "原文明确未定，影响状态流转与资源释放验收。",
                "owner": "产品",
                "requirement_ids": ["REQ-002"],
            }
        ],
        "diagrams": [
            {
                "title": "预约状态流转",
                "mermaid": "stateDiagram-v2\n    [*] --> 待确认: 提交\n    待确认 --> 已确认: 确认",
            }
        ],
        "test_points": [
            {
                "id": "TP-001",
                "module": "预约提交",
                "feature": "人数校验",
                "title": "人数上下限边界与越界拦截",
                "priority": "P0",
                "priority_reason": "边界校验失效会造成超容量或 0 人预约入库。",
                "scenario": "边界",
                "basis": "derived",
                "requirement_ids": ["REQ-001"],
                "source_ref": "需求.md §预约规则",
                "precondition": "已登录员工选择空闲时段",
                "check_point": "提交端点与越界人数，核对响应和预约记录。",
                "test_data": ["1人", "5人", "0人", "6人"],
                "expected": "1/5人创建待确认预约；0/6人拒绝提交且不建单。",
                "status": "ready",
                "question_ids": [],
                "methods": ["边界值分析", "等价类划分"],
                "tags": ["接口校验"],
            },
            {
                "id": "TP-002",
                "module": "预约状态",
                "feature": "取消预约",
                "title": "已确认预约取消规则待定",
                "priority": "P1",
                "priority_reason": "取消行为直接决定已确认时段是否被误释放。",
                "scenario": "逆向",
                "basis": "suggested",
                "requirement_ids": ["REQ-002"],
                "source_ref": "需求.md §状态变化",
                "precondition": "存在一条已确认预约",
                "check_point": "尝试取消已确认预约，检查状态与时段占用。",
                "test_data": [],
                "expected": None,
                "status": "needs-confirmation",
                "question_ids": ["Q-001"],
                "methods": ["状态迁移"],
                "tags": ["状态机"],
            },
        ],
    }


class TestPointFormatterTests(unittest.TestCase):
    def test_v2_validation_and_clean_markdown_render(self):
        payload = sample_v2_payload()
        normalized, stats, warnings = tf.validate_and_normalize(payload)
        self.assertEqual(stats["test_points"], 2)
        self.assertEqual(stats["pending"], 1)
        self.assertEqual(stats["uncovered_requirements"], 0)
        self.assertEqual(warnings, [])

        md = tf.render(normalized, embed_json=False)
        self.assertIn("# 测试点清单：会议室预约", md)
        self.assertIn("## 2. 规则冲突与待确认问题", md)
        self.assertIn("文档写上限 5 人，原型图标注上限 6 人。", md)
        self.assertIn("影响 P1", md)
        self.assertIn("1人；5人；0人；6人", md)
        self.assertIn("需求追溯汇总", md)
        self.assertNotIn("```json", md)

        md_with_json = tf.render(normalized, embed_json=True)
        self.assertIn("```json", md_with_json)
        self.assertIn('"TP-001"', md_with_json)

    def test_suggested_or_conflict_cannot_be_ready(self):
        payload = sample_v2_payload()
        payload["test_points"][1].update(status="ready", expected="允许取消", question_ids=[])
        with self.assertRaisesRegex(tf.ValidationError, "suggested"):
            tf.validate_and_normalize(payload)

        payload = sample_v2_payload()
        payload["requirements"][0]["status"] = "conflict"
        payload["questions"].append({
            "id": "Q-002",
            "question": "上限是 5 人还是 6 人？",
            "reason": "图文冲突。",
            "requirement_ids": ["REQ-001"],
        })
        with self.assertRaisesRegex(tf.ValidationError, "冲突需求"):
            tf.validate_and_normalize(payload)

    def test_pending_point_requires_null_expected_and_question(self):
        payload = sample_v2_payload()
        payload["test_points"][1]["expected"] = "瞎猜结果"
        with self.assertRaisesRegex(tf.ValidationError, "null"):
            tf.validate_and_normalize(payload)

        payload = sample_v2_payload()
        payload["test_points"][1]["question_ids"] = []
        with self.assertRaisesRegex(tf.ValidationError, "至少一条问题"):
            tf.validate_and_normalize(payload)

    def test_quality_lints_flag_vague_expected_and_uncovered_req(self):
        payload = sample_v2_payload()
        payload["requirements"].append({
            "id": "REQ-003",
            "summary": "列表展示会议室名称。",
            "source_ref": "需求.md §展示",
            "status": "clear",
        })
        payload["test_points"][0]["expected"] = "符合预期"
        _, stats, warnings = tf.validate_and_normalize(payload)
        self.assertEqual(stats["uncovered_requirements"], 1)
        self.assertTrue(any("REQ-003" in w for w in warnings))
        self.assertTrue(any("过于泛化" in w for w in warnings))

    def test_v1_backward_compatibility(self):
        legacy = {
            "metadata": {"requirement_name": "旧版需求"},
            "test_points": [
                {
                    "id": "TP-001",
                    "title": "登录成功",
                    "dimension_function": "主流程",
                    "dimension_layer": "接口层",
                    "dimension_priority": "P0",
                    "dimension_scenario": "正常场景",
                    "requirement_id": "REQ-001",
                    "requirement_source": "文档第1段",
                    "description": "输入正确账号密码登录",
                    "expected": "返回登录态并进入首页",
                    "suggested_methods": ["ST"],
                }
            ],
        }
        md = tf.render(legacy)
        self.assertIn("TP-001", md)
        self.assertIn("返回登录态并进入首页", md)

    def test_cli_validate_only_and_json_export(self):
        with tempfile.TemporaryDirectory(prefix="extract-tp-test-") as tmp:
            root = Path(tmp)
            src = root / "in.json"
            out_md = root / "out.md"
            out_json = root / "clean.json"
            src.write_text(json.dumps(sample_v2_payload(), ensure_ascii=False), encoding="utf-8")

            check = subprocess.run(
                [sys.executable, str(SCRIPTS / "testpoint_formatter.py"), "--input", str(src), "--validate-only"],
                capture_output=True, text=True,
            )
            self.assertEqual(check.returncode, 0, check.stderr)
            self.assertIn("Validation OK", check.stdout)

            run = subprocess.run(
                [
                    sys.executable, str(SCRIPTS / "testpoint_formatter.py"),
                    "--input", str(src), "--output", str(out_md), "--json-output", str(out_json),
                ],
                capture_output=True, text=True,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertTrue(out_md.is_file())
            self.assertTrue(out_json.is_file())


class DiagramGeneratorTests(unittest.TestCase):
    def test_flowchart_keeps_per_edge_conditions_and_quotes_special_chars(self):
        gen = dg.MermaidDiagramGenerator()
        steps = [
            dg.FlowStep("start", "开始 (入口)", "start", ["check"]),
            dg.FlowStep("check", "人数 1~5 [含边界]?", "decision", ["ok", "fail"],
                        condition="不应误用于多出边", next_conditions={"ok": "是", "fail": "否"}),
            dg.FlowStep("ok", "创建预约", "process"),
            dg.FlowStep("fail", "拒绝提交", "end"),
        ]
        code = gen.generate_flowchart(steps)
        self.assertIn('start(["开始 (入口)"])', code)
        self.assertIn('check{"人数 1~5 [含边界]?"}', code)
        self.assertIn('check -->|"是"| ok', code)
        self.assertIn('check -->|"否"| fail', code)
        self.assertNotIn("不应误用于多出边", code)

    def test_state_diagram_keeps_start_end_events(self):
        gen = dg.MermaidDiagramGenerator()
        code = gen.generate_state_diagram([
            dg.StateTransition("[*]", "待确认", "提交预约"),
            dg.StateTransition("待确认", "已取消", "员工取消"),
            dg.StateTransition("已取消", "[*]", ""),
        ])
        self.assertIn("[*] --> 待确认: 提交预约", code)
        self.assertIn("已取消 --> [*]", code)


if __name__ == "__main__":
    unittest.main()
