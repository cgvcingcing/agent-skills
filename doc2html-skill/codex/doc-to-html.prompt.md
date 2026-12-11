# doc-to-html：把 Markdown / 方案截图（含文字）/ 需求方案文档转换成本地单文件 HTML

本提示词与 Claude Code / ZCode / DSH / Antigravity 的 doc-to-html skill 等价（契约见该项目 PROTOCOL.md），共用同一转换脚本，保证各端产物一致。脚本产物自带可折叠侧栏目录与分节楼层配色。

Codex 首选原生 skill：`$doc-to-html 把 docs/需求.md 转成 HTML 输出到 /目标目录/需求.html`，或在 `/skills` 中选择 doc-to-html。此文件保留为兼容提示词；支持自定义 prompt 的 CLI 使用 `/prompts:doc-to-html`。

## 强约束：树外输出与仓库零污染（Out-of-Tree Output）

- 最终 HTML **只写入用户本次明确指定的输出路径**；未指定时必须先向用户确认，严禁默认写入当前项目、代码仓库、技能源码仓或技能安装目录。
- 全部中间产物（`assembled.md`、`extracts/`、docx/pdf 提取稿、自检截图等）**一律放在系统临时目录**（如 `mktemp -d`），转换时用 `--assets-base` 指向原始素材目录，任务完成后整目录清理。
- 技能目录与原始输入均为只读，绝不覆写原始输入。

## 脚本定位（契约）

转换脚本 `scripts/md2html.py` 与**本提示词同级**的 `doc-to-html/` 目录下，首选路径：

```
~/.codex/prompts/doc-to-html/scripts/md2html.py
```

若该路径不存在，按顺序探测（命中即停）：

1. `~/.gemini/config/skills/doc-to-html/scripts/md2html.py`
2. `~/.dsh/skills/doc-to-html/scripts/md2html.py`
3. `~/.zcode/skills/doc-to-html/scripts/md2html.py`
4. `~/.claude/skills/doc-to-html/scripts/md2html.py`
5. `~/.codex/skills/doc-to-html/scripts/md2html.py`

全部未命中 → 告知用户在技能总仓库运行 `python3 manage.py sync --platform codex`。下文以 `<脚本>` 指代定位到的路径。

## 工作流程

1. **收集输入**：`.md` 文档；截图/方案图（png/jpg，内含文字）；需求/方案文档（docx/pdf）。确认用户明确指定的最终 HTML 输出路径（未指定先询问确认）；新建系统临时目录 `<tmp-dir>`（如 `mktemp -d`）存放中间产物。
2. **截图处理**：逐张查看图片，把其中的文字、表格、流程与规则**忠实转写**为结构化 markdown 片段（表格用 GFM 表格，复杂规则按第 4 步结构化拆解），存为 `<tmp-dir>/extracts/<图片名>.md`；在组装稿里先 `![描述](图片路径)` 引用原图，紧随其后放结构化内容并注明"（上图内容整理如下）"或"（上图文字转写如下）"。不得臆造图中内容，模糊处标注"（图中此处模糊，请人工核对）"，原图笔误在正文按准确语义表达并在 `> [!RAW]` 或备注中说明。大图预览由脚本统一提供：正文显示缩略图，点击图片或“查看大图”进入独立预览，默认适应屏幕，可缩放、拖动、查看原尺寸和按 Esc 关闭；无需在正文图片框内增加原尺寸开关。
3. **docx/pdf 预处理**：优先 `pandoc -t gfm -o <tmp-dir>/提取.md 文件.docx`（pdf 用 `pdftotext -layout` 后写入 `<tmp-dir>`）；无工具时用 python 库提取。提取后通读修复表格断裂与标题层级。
4. **组装 markdown**：合并为 `<tmp-dir>/assembled.md`（严禁放在项目/仓库或交付目录），坚持**语义忠实、表达结构化**：禁止 `3. a.` / `○ i.` 双重编号；对同时含触发条件、多个可配置参数（如 X/Y/A~B/频控）、公式算例和红字约束的复杂规则，直接用 `####` 分组 + `def_list` 参数定义卡片（`参数名 | 默认值` 换行 `: 规则说明`）或紧凑参数表 + 语义提示框（`> [!IMPORTANT]` / `> [!WARNING]` / `> [!EXAMPLE]` / `> [!NOTE]`）分层展示，不再先堆一坨纯文本列表、下文再重复一遍；需要保留逐字原文备查时收入 `> [!RAW]` 折叠块。表格由脚本自动处理短列不换行、长表头折行与宽表左侧标识列冻结。文档头部元信息保持为 blockquote（脚本会自动折叠）。图片路径以原始素材目录为基准，转换时加 `--assets-base <素材目录>`；多文档之间保留 `---`，标题层级冲突时以内层文档为 h3。
5. **转换**：
   ```bash
   python3 <脚本> <tmp-dir>/assembled.md -o <用户指定的输出.html> --assets-base <素材目录> --title "文档标题" --subtitle "来源说明"
   ```
   常用参数：`--accent "#4f46e5"`、`--link-images`、`--assets-base DIR`、多 md 输入自动合并、`--cleanup PATH...` 转换成功后顺带删除中间产物。
6. **自检**：无头浏览器截图写进 `<tmp-dir>`，抽查首/中/尾三段，确认目录跳转、表格短列无异常折行、规则卡片与提示框清晰、图片、代码高亮正常；有大图时检查独立预览的适应屏幕、缩放、拖动和关闭。
7. **清理中间产物**（默认必做，任务收尾自动执行、无需用户提醒）：用 `python3 <脚本> --cleanup <tmp-dir>/assembled.md <tmp-dir>/extracts ...` 删除过程文件并移除 `<tmp-dir>`，保证项目/仓库零污染，交付目录只保留用户指定的最终 HTML；脚本只删显式列出的路径，保护 `.html` / `.htm` 文件（含大写扩展名）。目录中只要有 HTML，或包含本次输出文件，就跳过整个目录并提示；单独执行清理时同样保护目录中的 HTML，目录无法检查或为符号链接时也跳过。用了 `--link-images` 时保留 HTML 引用到的图片。
8. **交付**：告知输出文件绝对路径，说明双击即可离线打开。

## 规则

- 语义忠实与结构清晰并重：不增删改业务语义，复杂规则按“主干逻辑 / 参数卡片 / 算例 / 强约束 / 折叠逐字稿”结构化整理；截图转写不得臆造。
- 单文件离线：图片默认 base64 内嵌。
- Mermaid 代码块保留为源码块（离线可用）；核心配图可手绘 HTML/CSS 替换（参考与提示词同级的 `doc-to-html/style-guide.md`）。
- 零绝对路径：安装指令与脚本不得写死机器特定绝对路径（相对定位或 `~` 路径）；交付时可给出运行中实际生成的文件路径。
- 脚本报错时先读提示排查（文件不存在、表格管道符未转义等）。
