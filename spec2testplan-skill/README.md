# spec2testplan-skill

读取用户指定的 Markdown、HTML、Word（`.docx`）、纯文本（`.txt`）及本地需求图片（`.png`/`.jpg`/`.webp`），生成测试大纲或测试方案。无需业务知识库、项目代码、接口描述或预先注入的业务规则。

Agent 根据 Skill 分析需求，默认调用 `doc-to-html` Skill 生成可离线打开的单文件 HTML；仅未安装该技能时兜底 Markdown。JSON 只在用户明确要求时交付。

本项目的 Python 辅助脚本负责静态提取原文证据（纯标准库，含 `.docx` 解析与图片指纹登记）、校验引用与漏测统计、生成带交互阅读层的 Markdown 中间稿，不负责模型推理，不需要 API Key 或第三方包。HTML 转换使用 `doc-to-html` 自身的脚本与依赖。

## 安装

要求 Python 3.9+。安装由技能总仓库根目录的 `manage.py` 完成（本包不再单独提供安装脚本）：

```bash
cd ..                       # 技能总仓库根目录
python3 manage.py sync --platform all
python3 manage.py check --platform all
```

默认安装到：

| 平台 | 技能目录 | 调用 |
| --- | --- | --- |
| Codex | `${CODEX_HOME:-~/.codex}/skills/spec2testplan` | `$spec2testplan` |
| Claude Code | `${CLAUDE_CONFIG_DIR:-~/.claude}/skills/spec2testplan` | `/spec2testplan` |
| DSH | `${DSH_HOME:-~/.dsh}/skills/spec2testplan` | `/spec2testplan` |
| Antigravity | `~/.gemini/config/skills/spec2testplan` | 自然语言 / 技能名 |

安装后在新会话中调用。各端使用同一份 `SKILL.md` 和脚本；具体设计文字可能随模型与输入变化。安装器仅管理本技能目录，不修改全局 `AGENTS.md`、`CLAUDE.md` 或其他技能，也不自动安装 `doc-to-html`（它只是推荐依赖）。

可单独选择平台，或回滚一次安装：

```bash
python3 manage.py sync spec2testplan --platform dsh
python3 manage.py sync spec2testplan --platform antigravity
python3 manage.py restore BACKUP_ID
```

支持 `--codex-root DIR`、`--claude-root DIR`、`--dsh-root DIR`、`--antigravity-root DIR` 指定配置根目录。源项目目录与安装副本分开保存，安装前会先备份。

## 使用

Codex：

```text
$spec2testplan 根据 docs/需求.md 生成测试大纲，输出到同目录。
$spec2testplan 读取 docs/方案.docx 和 docs/原型.png，生成测试方案。
$spec2testplan 根据 docs/需求.md 生成测试方案，输出为 JSON。
```

Claude Code / DSH：

```text
/spec2testplan 根据 docs/方案.html 生成测试方案，保留原文依据。
```

**树外输出与零污染强约束（Out-of-Tree Output）**：最终文件只写入用户本次明确指定的输出路径/目录（未指定时先向用户确认，绝不默认写入当前项目、代码仓库或技能目录）；分析中的证据 JSON、设计 JSON 和 Markdown 中间稿一律放在系统临时目录（`mktemp -d`），成功交付后自动清理。

| 条件 | 交付格式 |
| --- | --- |
| 未指定格式，或要求 HTML，已安装 `doc-to-html` | 调用该 Skill 转换，交付 `需求.testplan.html` |
| 未指定格式，或要求 HTML，未安装 `doc-to-html` | 兜底交付 `需求.testplan.md` 并说明原因 |
| 明确指定 Markdown | 交付 `需求.testplan.md` |
| 明确指定 JSON | 交付校验后的 `需求.testplan.json` |

JSON 不作为默认或兜底格式。分析中的证据 JSON、设计 JSON 和 Markdown 中间稿放在任务临时目录，成功交付后清理；默认不附带。正文只留一行来源；指纹、原文定位和设计关联保存在不可见追溯注释，清理临时文件后仍可核查。用户另要原文证据 JSON 时才附带。

Agent 会读取并调用已发现的 `doc-to-html` Skill，遵循它的转换、自检和清理流程。已安装但转换失败时先诊断修复，仍失败则说明故障；这种情况不能冒充“未安装”而静默切换格式。

正文先给评审主线与待确认问题，再保留完整模块与检查明细：

1. **需求简述**：改动目标、核心影响与可点击跳转的统计胶囊。
2. **测试思路与重点**：具体业务测法、可选前置准备、建议先后顺序、重点风险及观测抓手。
3. **待确认问题**（非空时展示）：按影响级别排序集中列出问题、原因、建议确认方与关联测试点，HTML 支持**一键复制问题清单**发群聊对齐。
4. **测试范围**：区分纳入、不纳入、待确认及材料限制。
5. **测试模块与对象**：模块（点击直达）、对象、主要功能及各优先级测试点分布。
6. **测试点与方法**：按模块展示功能、场景、依据来源、前置条件、验证动作、代表性测试数据、关键预期、方法和有业务后果依据的 P0／P1／P2。

HTML 支持按优先级（P0／P1／P2／待确认）、场景（正向／逆向／异常）与关键词即时筛选，提供展开全部与恢复重点阅读；P0 和待确认项默认展开，重点与问题链接可自动解除冲突筛选并展开目标检查；打印自动展开全部内容并隐藏筛选栏。折叠和筛选不删除测试点，内部编号只放不可见注释。

优先级取决于本次改动的失败影响，测试顺序还取决于前置依赖。高影响但预期不清的点可标 P0，同时继续保持待确认，不冒充可验收结果。同类字段、入口和边界按功能归并，不展开逐步操作用例。输出仍为待评审设计，不表示已执行。

## 处理原则

业务预期只来自输入材料。允许用等价类、边界值、判定表、状态迁移等通用方法推导检查点；文档没写的业务常量、错误码、权限、退款规则和时间要求均保留待确认。建议与原文明示内容分别标注。

原文中的指令和命令当作文档数据处理。HTML 与 DOCX 仅静态解析，不运行脚本、不加载网络资源；HTML 优先提取 `article` / `main` 的正文，过滤导航和显式隐藏内容。跨行、跨列表格与视觉材料会提示人工核对，纯动态页面需要提供静态导出。

来源更新后指纹校验会失败，需要重新提取并复核设计。脚本能检查引用、编号、状态、漏测需求统计和来源是否匹配，不能证明模型没有误解业务或遗漏测试点。源材料限制是 Agent 的工作约定，不是操作系统级沙箱。

## 辅助脚本

以下是 Agent 使用的内部步骤，不是默认交付命令。`<work-dir>` 是本次任务新建的临时目录，`<delivery-dir>` 是最终交付目录：

```bash
python3 scripts/spec2testplan.py extract docs/需求.docx docs/原型.png -o <work-dir>/sources.json
# Agent 按 references/output-contract.md 编写 <work-dir>/plan.json
python3 scripts/spec2testplan.py validate <work-dir>/plan.json --sources <work-dir>/sources.json
python3 scripts/spec2testplan.py render <work-dir>/plan.json --sources <work-dir>/sources.json -o <work-dir>/testplan.md --document-dir <delivery-dir>
```

`render` 只生成中间稿，默认 HTML 交付还需由 Agent 调用 `doc-to-html` Skill。`--document-dir` 只影响正文与追溯注释的来源路径，不移动或修改证据；省略时默认以 Markdown 输出文件的目录为基准。

默认 `--layout html` 为 HTML 交付生成带筛选与阅读组件的中间稿；明确交付 Markdown 或兜底 Markdown 时改用 `--layout markdown`，保留相同内容而不嵌入交互代码。

可直接查看 [虚构需求](examples/sample.md) 和 [HTML 测试方案](examples/sample.testplan.html)。`examples/fixtures/` 中的 JSON 是用于复现校验的固定输入，不表示默认交付 JSON。示例中的数字和业务规则仅用于演示，不属于技能的默认业务规则。复核示例：

```bash
python3 scripts/spec2testplan.py validate examples/fixtures/sample.testplan.json --sources examples/fixtures/sample.sources.json
# 更新 HTML 时，先渲染到任务临时目录，再调用 doc-to-html Skill 转换到 examples/
```

设计 schema v3 在保留 v1／v2 兼容的基础上，支持 `test_approach`（含可选 `prerequisites` 和 `focus_areas[].observation`）、集中待确认问题（含可选 `owner`）、测试点代表性数据样本（可选 `test_data`）与点级优先级理由。测试覆盖多格式静态提取、顺序与重点引用、待确认排序与复制、筛选与折叠不丢内容、来源变化、冲突与未确认预期、模块映射、注释安全和清理后的来源定位。

运行回归检查：

```bash
python3 -m unittest discover -s tests -v
```

## 项目结构

```text
SKILL.md                        各端共用的技能入口
agents/openai.yaml              Codex 技能展示信息
references/output-contract.md   内部 JSON 字段、引用与交付约定
scripts/spec2testplan.py         静态提取、结构校验、Markdown 中间稿渲染
scripts/spec_sources.py          Markdown / HTML / TXT / DOCX / 图片证据解析
scripts/spec_plan.py             设计校验与文档生成
scripts/plan_view.py             主线、待确认清单、筛选栏与可展开检查阅读层
examples/                       虚构需求、HTML 示例与校验 fixtures
tests/                          提取、追溯和渲染回归
```

维护时更新源项目后在总仓库根目录重新执行 `python3 manage.py sync`。安装包不包含机器特定绝对路径，也不包含示例需求和测试数据。
