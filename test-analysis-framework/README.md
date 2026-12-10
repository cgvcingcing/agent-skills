# 测试分析框架（提炼测试点）

维护 `extract-test-points`（提炼测试点）技能，专注从 PRD、需求变更、原型图、截图或零散需求说明中深度拆解可追溯的高质量测试点，主动识别规则冲突、隐性边界与漏测盲区。

> 说明：原 `generate-test-cases` 技能已移除，本包仅保留并持续优化 `extract-test-points`。

## 目录结构

```text
test-analysis-framework/
├── skill-extract-test-points/      # 提炼测试点技能
│   ├── SKILL.md                    # 各端共用的技能入口
│   ├── agents/openai.yaml          # Codex 展示信息
│   ├── references/                 # 扫描视角、解析规则、数据契约与按需图模板
│   └── scripts/                    # 校验渲染脚本与 Mermaid 生成器
├── tests/                          # 单元测试
├── clean.sh                        # 可选工作区清理脚本
├── CLEAN_USAGE.md                  # 清理脚本说明
└── README.md                       # 本文件
```

## 核心能力

- **树外输出与零污染（Out-of-Tree Output）**：直接读取用户指定的文件、截图或对话正文，无需搬运到固定目录；临时文件统一隔离在系统临时目录（`mktemp -d`）并在交付后清理；最终产物只写入用户明确指定的输出路径（未指定先确认），绝不污染项目或仓库。
- **三层事实分级**：严格区分 `explicit`（原文明示）、`derived`（规则推导）与 `suggested`（风险建议）；未确认预期与风险建议强制 `expected: null` + 关联待确认问题。
- **7 大漏测扫描视角（按需触发）**：主干与业务规则、输入与边界、状态机与生命周期、交互联动与数据一致性、异常幂等与并发、权限角色与数据隔离、存量兼容与时间边界——有信号才展开，拒绝按 8 维度机械贴标签注水。
- **冲突与问题前置**：把图文冲突、规则矛盾与待确认问题集中置于清单顶部，方便评审会直接对齐。
- **校验与质量提醒**：`scripts/testpoint_formatter.py` 强制检查编号唯一性、需求追溯引用、待确认防呆规则，并给出漏覆盖需求、泛化描述与 P0 占比偏高等质量提醒。

## 安装与使用

要求 Python 3.9+（纯标准库）。由总仓库根目录的 `manage.py` 统一安装与检查：

```bash
cd ..                       # 技能总仓库根目录
python3 manage.py sync extract-test-points --platform all
python3 manage.py check extract-test-points --platform all
```

支持平台与调用方式：

| 平台 | 调用方式 |
| --- | --- |
| Codex | `$extract-test-points 根据 docs/需求.md 和 docs/原型.png 提炼测试点` |
| Claude Code | `/extract-test-points 根据 docs/需求.md 提炼测试点` |
| DSH | `/extract-test-points 根据 docs/需求.md 提炼测试点` |
| Antigravity | 自然语言或点名 `extract-test-points` |

## 运行测试

```bash
python3 -m unittest discover -s tests -v
```
