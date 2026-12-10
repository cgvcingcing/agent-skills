# 测试点数据契约 v2

`testpoints.json` 使用 UTF-8 编码，作为 `scripts/testpoint_formatter.py` 的校验与渲染输入。脚本同时向后兼容旧版 v1 字段，新产出统一使用 v2 结构。

## 顶层结构

```json
{
  "metadata": {
    "requirement_name": "会议室预约",
    "sources": ["docs/需求.md", "docs/原型.png"],
    "summary": "一两句话概括本次需求的核心改动与主要影响。",
    "schema_version": 2
  },
  "requirements": [
    {
      "id": "REQ-001",
      "summary": "每次预约人数为 1～5 人，超出范围拒绝提交且不创建记录。",
      "source_ref": "需求.md §预约规则",
      "status": "clear"
    }
  ],
  "conflicts": [
    {
      "id": "C-001",
      "description": "PRD 文字写最多 5 人，原型图标注最多 6 人。",
      "sources": ["需求.md §预约规则", "原型.png 表单区"],
      "suggestion": "以产品最终拍板口径为准，确认前暂不写死上限预期。",
      "requirement_ids": ["REQ-001"]
    }
  ],
  "questions": [
    {
      "id": "Q-001",
      "question": "人数为空或输入非整数时，前端拦截还是后端返回错误？具体提示是什么？",
      "reason": "原文只给出 1～5 人区间，未定义空值与格式校验行为。",
      "owner": "产品",
      "requirement_ids": ["REQ-001"]
    }
  ],
  "diagrams": [
    {
      "title": "预约状态流转图",
      "mermaid": "stateDiagram-v2\n    [*] --> 待确认: 提交预约\n    待确认 --> 已确认: 管理员确认\n    待确认 --> 已取消: 员工取消"
    }
  ],
  "test_points": [
    {
      "id": "TP-001",
      "module": "预约提交",
      "feature": "人数校验",
      "title": "人数上下限边界与越界拦截",
      "priority": "P1",
      "priority_reason": "边界校验失效会导致超容量或 0 人非法预约入库。",
      "scenario": "边界",
      "basis": "derived",
      "requirement_ids": ["REQ-001"],
      "source_ref": "需求.md §预约规则",
      "precondition": "已登录员工选择未占用时段",
      "check_point": "分别提交区间端点与越界相邻值，核对提交响应与预约记录。",
      "test_data": ["1人（下限）", "5人（上限）", "0人（下限-1）", "6人（上限+1）"],
      "expected": "1人、5人提交成功并创建待确认预约；0人、6人拒绝提交且不创建记录。",
      "status": "ready",
      "question_ids": [],
      "methods": ["边界值分析", "等价类划分"],
      "tags": ["接口校验", "数据一致性"]
    }
  ]
}
```

## 必填规则与校验红线

1. **ID 唯一且规范**：
   - `requirements[].id`：`REQ-001` 起唯一；`status` 为 `clear` / `partial` / `conflict`。
   - `conflicts[].id`：`C-001` 起唯一（数组可省略或为空）。
   - `questions[].id`：`Q-001` 起唯一（数组可省略或为空）；`owner` 可选（如 `产品`、`开发`、`产品／开发`）。
   - `test_points[].id`：`TP-001` 起唯一，非空数组。
2. **测试点核心字段**：
   - 必填：`id`、`module`、`feature`、`title`、`priority`（`P0`/`P1`/`P2`）、`priority_reason`、`scenario`（`正向`/`边界`/`逆向`/`异常`/`权限`/`并发`/`兼容`）、`basis`（`explicit`/`derived`/`suggested`）、`requirement_ids`（非空数组）、`source_ref`、`check_point`、`expected`（字符串或 `null`）、`status`（`ready`/`needs-confirmation`）、`question_ids`（数组）、`methods`（非空数组）。
   - 可选：`precondition`（字符串）、`test_data`（去重字符串数组）、`tags`（去重轻量标签数组，替代冗长的 8 维度强制字段）。
3. **事实与待确认硬约束（脚本强制拦截）**：
   - `status == "ready"`：`expected` 必须为非空具体文本；`question_ids` 必须为空；`basis` 不能是 `suggested`；关联的 `requirements` 中不能有 `status == "conflict"`。
   - `status == "needs-confirmation"`：`expected` 必须为 `null`；`question_ids` 必须非空且指向已定义的 `questions`。
   - 凡 `requirements[].status` 为 `partial` 或 `conflict`，必须至少被一条 `questions` 引用。
   - 凡提供了 `requirements` 数组，`test_points[].requirement_ids`、`questions[].requirement_ids`、`conflicts[].requirement_ids` 引用的 ID 必须全部存在。
4. **质量自检提醒（非阻塞警告）**：
   - 存在未被任何测试点或问题引用的 `REQ`；
   - `expected` 或 `priority_reason` 过于泛化（如仅写“功能正常”“符合预期”“核心功能”）；
   - 测试点数 ≥ 5 且 `P0` 占比超过 60%（提示重新校准优先级）。
