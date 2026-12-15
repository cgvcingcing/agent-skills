# doc-to-html 平台适配协议（PROTOCOL v1.12）

本文件是 doc2html-skill 的**契约**：定义同一份技能如何映射到 Claude Code、Codex、ZCode、DSH、Antigravity 五个平台，以及各平台副本必须遵守的路径与接口规则。改动任何一侧（SKILL.md / prompt / 脚本 CLI）前先读本文件。

## 1. 平台映射

| 平台 | 指令文件（入口） | 脚本锚点（与入口的相对关系） |
| --- | --- | --- |
| Claude Code | `~/.claude/skills/doc-to-html/SKILL.md` | 同目录 `scripts/md2html.py` |
| ZCode | `~/.zcode/skills/doc-to-html/SKILL.md` | 同目录 `scripts/md2html.py` |
| DSH | `~/.dsh/skills/doc-to-html/SKILL.md` | 同目录 `scripts/md2html.py` |
| Antigravity | `~/.gemini/config/skills/doc-to-html/SKILL.md` | 同目录 `scripts/md2html.py` |
| Codex 原生 skill | `~/.codex/skills/doc-to-html/SKILL.md` | 同目录 `scripts/md2html.py` |
| Codex 兼容 prompt | `~/.codex/prompts/doc-to-html.md` | 同级目录 `doc-to-html/scripts/md2html.py` |

- Claude Code、ZCode、DSH、Antigravity 与 Codex 原生入口共用**同一份** `SKILL.md`（逐字相同），仅安装位置不同。
- Codex 的兼容 prompt 是等价改写（无 frontmatter、路径写法不同），语义必须与 SKILL.md 保持一致。原生 skill 使用 `$doc-to-html`，也可通过 `/skills` 选择；Claude Code 使用 `/doc-to-html`。兼容提示词在支持该功能的 CLI 中使用 `/prompts:doc-to-html`。
- 每个安装副本附带 `PROTOCOL.md`、`style-guide.md`（手工增强指引）与 `scripts/_vendor/`（Python 依赖，安装时预热生成）。设置了自定义 `CODEX_HOME` 时，Codex 安装根随之调整。

## 2. 路径书写硬规则

**任何安装到平台目录的文件（SKILL.md / prompt / 脚本 / AGENTS.md 指针），禁止写死带用户名或机器项目根目录的绝对路径**。允许的写法只有两种：

1. **相对本文件**：「与本 SKILL.md 同目录的 `scripts/md2html.py`」；
2. **`$HOME` 相对**：`~/.zcode/skills/doc-to-html/scripts/md2html.py` 这类以 `~` 开头的用户级路径。

原因：用户名、项目位置因机器而异；硬编码路径是泄漏源，也是换机失效的根源。

## 3. 运行时脚本发现顺序

agent 在执行时按以下顺序定位脚本，**命中即停**：

1. 正在读的 SKILL.md **同目录**的 `scripts/md2html.py`；Codex 兼容 prompt 则定位其同级 `doc-to-html/scripts/md2html.py`；
2. 依次探测：`~/.gemini/config/skills/doc-to-html/scripts/md2html.py` → `~/.dsh/skills/doc-to-html/scripts/md2html.py` → `~/.zcode/skills/doc-to-html/scripts/md2html.py` → `~/.claude/skills/doc-to-html/scripts/md2html.py` → `~/.codex/skills/doc-to-html/scripts/md2html.py` → `~/.codex/prompts/doc-to-html/scripts/md2html.py`；
3. 全部未命中 → 告知用户在技能总仓库根运行 `python3 manage.py sync`，不要自行猜测其他路径。

## 4. CLI 稳定接口（v1）

`md2html.py` 的命令行参数是跨平台稳定契约，**只能向后兼容地新增**：

```
md2html.py INPUT.md [MORE.md ...] [-o OUTPUT.html] [--title T] [--subtitle S]
                   [--accent HEX] [--assets-base DIR] [--link-images]
                   [--cleanup PATH ...]
```

- 多输入按序合并（`---` 分隔）；`-o` 缺省时与首个输入同名 `.html`。
- 相对输入路径按 agent 或终端当前项目目录解析，适用于 IDEA 项目目录；默认在首个输入所在目录生成 HTML，原始输入保留。
- 图片预览由脚本统一提供：正文缩略图保持在内容列内，独立大图预览默认适应屏幕，支持缩放、拖动、原尺寸与关闭；打印只保留正文图片。带链接的图片保留原有跳转。大图查看不依赖外部脚本或网络，CLI 参数不变。
- `--cleanup` 删除指定的中间产物（文件或目录，空格分隔，目录检查后整删）；只删显式列出的路径，跳过 `.html` / `.htm` 文件（大小写不敏感）以及本次输出文件。目录中包含 HTML 或本次输出文件时，跳过整个目录并提示；单独执行清理时同样检查并保护目录中的 HTML，目录无法检查或为符号链接时也跳过。不带输入文件单独执行时仅做清理。
- 语义变更（参数删除、行为反转）必须升 `PROTOCOL` 版本号，并同步各平台的指令文件与 `skills.json` 资源清单。

## 5. 一致性维护规则

- `SKILL.md`（workflow 部分）与 `codex/doc-to-html.prompt.md` **语义同步**：改流程必须双改，再在总仓库根重跑 `python3 manage.py sync`。
- 安装由总仓库的 `manage.py` 完成：`sync` 整目录替换各平台副本（Codex 兼容目录与 prompt 文件、托管 AGENTS 块一并更新），保证安装目录里只有当前版本、无历史残留；skill 每次迭代后在总仓库根重跑 `python3 manage.py sync` 即完成部署，用 `check` 校验。
- Codex 全局 AGENTS.md 只更新带 `doc-to-html:start` / `doc-to-html:end` 标记的托管块；旧安装器生成的两行提示可迁移，其他用户内容保留。
- 依赖（markdown / pymdown-extensions）由脚本自举到各安装副本的 `scripts/_vendor`；`skills.json` 的 `warmup` 声明让 `manage.py sync` 用一次真实转换预热，保证离线首跑可用。
- 卸载：`python3 manage.py restore <BACKUP_ID>` 回滚到安装前状态（含 skill 目录、Codex 兼容入口与 AGENTS.md 托管块；**源项目** `doc2html-skill/` 和其他用户规则不受影响）。

## 6. 版本

- PROTOCOL v1（2026-09-29）：初版，确立三平台映射与零绝对路径规则。
- PROTOCOL v1.1（2026-09-30）：脚本内置可折叠侧栏目录与分节楼层配色（产物增强，CLI 不变）；CLI 向后兼容新增 `--cleanup`（清理中间产物）；工作流新增"清理中间产物"默认步骤；安装脚本改为先清理旧副本再部署（先清后装）。
- PROTOCOL v1.2（2026-10-08）：修复清理目录时可能删除最终 HTML 的问题；清理前检查目录中的 HTML 与本次输出文件，命中后跳过整目录，独立清理同样生效；目录无法检查或为符号链接时跳过。CLI 参数不变。
- PROTOCOL v1.3（2026-10-08）：增加 Codex 原生 skill，与 Claude Code / ZCode 共用 SKILL.md；修正显式调用方式，保留旧 prompt；安装副本携带协议文件；Codex 全局入口采用有边界的托管块，迁移和卸载保留其他规则；补充 IDEA 项目目录用法。
- PROTOCOL v1.4（2026-10-09）：脚本统一提供独立大图预览，替换正文框内的原尺寸滚动控件；默认适应屏幕，支持缩放、拖动、原尺寸与关闭，打印隐藏预览控件；修复图片属性顺序不同时未能内嵌的问题。CLI 参数不变。
- PROTOCOL v1.5（2026-11-20）：新增 DSH 平台映射（`~/.dsh/skills/doc-to-html/`，与其余原生入口共用同一份 SKILL.md），脚本发现顺序补入 DSH 目录。CLI 参数与产物不变。
- PROTOCOL v1.6（2026-12-02）：新增 Antigravity 平台映射（`~/.gemini/config/skills/doc-to-html/`，与其余原生入口共用同一份 SKILL.md），脚本发现顺序补入 Antigravity 目录。CLI 参数与产物不变。
- PROTOCOL v1.7（2026-12-10）：新增树外输出与零污染强约束（Out-of-Tree Output）——临时与中间产物一律隔离在系统临时目录（`mktemp -d`）并在交付后清理；最终 HTML 只写入用户明确指定的路径（未指定先确认），严禁污染当前项目、代码仓或技能目录。CLI 参数保持向后兼容不变。
- PROTOCOL v1.8（2026-12-11）：产物排版升级（CLI 参数与零外链约束不变）——脚本新增表格列宽自适应（短值列/操作列/数值列自动不换行、超宽多列表表头折行与左侧标识列智能冻结）、`h4` 楼层配色、GFM 语义提示框（`[!IMPORTANT]`/`[!WARNING]`/`[!EXAMPLE]`/`[!TIP]`/`[!NOTE]`）、`[!RAW]` 折叠逐字稿与 `def_list` 参数定义卡片，并修复 `--accent` 占位符替换顺序缺陷；同步升级 SKILL.md 与 Codex prompt 的重要规则结构化整理规范。
- PROTOCOL v1.9（2026-12-14）：补齐内容范围裁剪与禁止越界增补规范（CLI 参数与离线渲染契约向后兼容不变）——明确默认跳过标题/语义清晰的非方案背景与历史复盘板块（不回捞背景约束，生效范围严格以方案正文为准），后台/原型截图按改动锚定去噪（存量配置结构仅保留 1–2 条代表样例）；严禁新增原文不存在的评审/待确认/笔误汇总等衍生章节，`> [!WARNING]` 仅用于原文明确写明的待补充项或边界提醒，默认标题由 `注意 / 待确认` 调整为 `注意 / 边界提醒`；同步更新 SKILL.md、Codex prompt、style-guide.md 与单测。
- PROTOCOL v1.10（2026-12-14）：左侧目录有序分层编号与方案主线连贯性升级（CLI 参数与离线渲染契约向后兼容不变）——脚本新增侧栏目录与正文 `h2`/`h3` 统一有序编号（`01`/`1.1`、左侧竖向导轨线与已有前缀智能防重）、文首键值摘要卡（`.doc-summary`）、可跳转主线链路条（`> [!FLOW]`，按 `01`/`02` 自动绑定楼层色与章节锚点）及相邻 `> [!KIND]` 提示框自动切分；SKILL.md 与 Codex prompt 补充按业务主线重排章节（总控/入口 → 分支闭环含配套后台 → 下游联动）与章首一句承接规范。
- PROTOCOL v1.11（2026-12-14）：规则表达收口为纵向线性列表与紧凑表格（CLI 参数与离线渲染契约向后兼容不变）——`SKILL.md`、`codex/doc-to-html.prompt.md` 与 `style-guide.md` 明确一句话配置项与连续业务规则优先用 `####` + 粗体引导列表、多维参数与优先级判定用紧凑表格，禁止将连贯规则切碎为多列子卡片；`md2html.py` 将 `def_list` 统一降级为单列紧凑定义列表（移除 `.def-grid-2` 2×2 卡片网格）并优化普通列表行距，同步更新单测与样例。
- PROTOCOL v1.12（2026-12-15）：新增多端/多渠道/多角色同构归并与异构独立规范及表内多图并排图注（CLI 参数与离线渲染契约向后兼容不变）——`SKILL.md`、`codex/doc-to-html.prompt.md` 与 `style-guide.md` 明确高度同构端合并去重且就地保留全部局部差异（纯文本/少图默认 4 列增设「端侧差异」列，多截图交互长表默认 3 列规则与差异同列 + 双图并排），交互割裂或独立低维护旧端保持独立成节并在节首一句说明差异定位；`md2html.py` 新增表格单元格多图自动 2 列并排网格与 `alt` 端标图注（`.cell-img-grid`），并修复含图列误标 `col-nowrap`/`col-fit` 的边界问题；同步补充单测。
