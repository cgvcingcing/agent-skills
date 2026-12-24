#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""doc-to-html 核心转换器：Markdown → 美观、可离线双击打开的单文件 HTML。

特性：
  - 侧栏目录（h2/h3 有序分层编号与竖向导轨线，滚动高亮；h2 分组可折叠、整栏可收起）+ 回到顶部 + 打印样式
  - 分节楼层配色：各 h2 章节循环套用 8 色楼层色，标题带楼层号徽标，h3 同步层级编号，侧栏目录与 h4 联动标色
  - 表格自适应列宽：短值列/操作列/数值列自动防断行，超宽多列表支持长表头温和折行与左侧标识列智能冻结；含图列自动保护，单元格内相邻多图自动 2 列并排展示并附带 `alt` 图注
  - 规则与主线表达增强：支持 h4 小节标题、文首键值摘要卡、[!FLOW] 可跳转主线链路条、GFM 语义提示框（[!IMPORTANT]/[!WARNING]/[!EXAMPLE]/[!TIP]/[!NOTE]）、[!RAW] 折叠逐字稿与单列紧凑定义列表
  - SQL/JSON/JS/Python/Bash 轻量语法高亮
  - 本地图片默认 base64 内嵌（--link-images 可关闭），外链图片原样保留；大图支持独立预览、缩放与拖动
  - 文档头部的长元信息/修订记录 blockquote 自动折叠
  - Mermaid 代码块以源码形式保留（离线可用），如需图形化请由 agent 手绘 HTML/CSS 替换
  - 依赖（markdown / pymdown-extensions）首次运行自动装载到 scripts/_vendor，不污染系统环境

用法：
  python3 md2html.py INPUT.md [-o OUTPUT.html] [--title T] [--subtitle S]
                     [--accent "#4f46e5"] [--link-images] [--assets-base DIR]
                     [--cleanup PATH ...]
  支持多个输入文件，按顺序合并（以 <hr> 分隔）。
  清理中间产物：转换命令末尾加 --cleanup，或自检后单独执行
  `python3 md2html.py --cleanup assembled.md extracts/`（不转新文档）。
"""

import argparse
import base64
import datetime
import html
from html.parser import HTMLParser
import os
import pathlib
import re
import shutil
import subprocess
import sys
import unicodedata

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent
VENDOR_DIR = pathlib.Path(__file__).resolve().parent / "_vendor"
MERMAID_RE = re.compile(r'<pre><code class="language-mermaid">.*?</code></pre>', re.S)
IMG_RE = re.compile(r'''<img\b(?:"[^"]*"|'[^']*'|[^'"<>])*>''', re.I)
HEADING_RE = re.compile(r"<h([234])>(.*?)</h\1>", re.S)
TAG_STRIP_RE = re.compile(r"<[^>]+>")
BLOCKQUOTE_TOKEN_RE = re.compile(r"</?blockquote\b[^>]*>", re.I)
TABLE_TOKEN_RE = re.compile(r"</?table\b[^>]*>", re.I)
TR_RE = re.compile(r"<tr\b[^>]*>.*?</tr>", re.S | re.I)
CELL_RE = re.compile(r"<(t[hd])\b([^>]*)>(.*?)</\1>", re.S | re.I)
TD_RE = re.compile(r"(<td\b[^>]*>)([\s\S]*?)(</td>)", re.I)
LINK_OR_IMG_RE = re.compile(
    r'''(<a\b[^>]*>[\s\S]*?</a>)|(<img\b(?:"[^"]*"|'[^']*'|[^'"<>])*>)''',
    re.I,
)
BR_WS_ONLY_RE = re.compile(r"^(?:\s|<br\s*/?>)*$", re.I)
TRAILING_BR_RE = re.compile(r"(?:\s*<br\s*/?>\s*)+$", re.I)
LEADING_BR_RE = re.compile(r"^\s*<br\s*/?>\s*", re.I)
CODE_INLINE_RE = re.compile(r"<code\b([^>]*)>(.*?)</code>", re.S | re.I)
DL_RE = re.compile(r"<dl\b[^>]*>(.*?)</dl>", re.S | re.I)
DT_DD_RE = re.compile(r"<(dt|dd)\b[^>]*>(.*?)</\1>", re.S | re.I)
CLASS_ATTR_RE = re.compile(r'''\bclass\s*=\s*(?:"([^"]*)"|'([^']*)')''', re.I)
PLACEHOLDER_CELLS = {"", "-", "—", "--", "–", "N/A", "n/a", "无", "/"}
NUMERIC_CELL_RE = re.compile(
    r"^[+\-±¥$€£~≈<>≤≥]?\s*[\d,]+(?:\.\d+)?"
    r"(?:\s*(?:[%‰元次天日周月年时分秒]|mins?|ms|px|KB|MB|GB|万|亿|倍))?"
    r"(?:\s*[~\-–—/]\s*[+\-±¥$€£]?\s*[\d,]+(?:\.\d+)?"
    r"(?:\s*(?:[%‰元次天日周月年时分秒]|mins?|ms|万|亿|倍))?)?$",
    re.I,
)
CALLOUT_META = {
    "IMPORTANT": ("important", "约束", "核心约束"),
    "CAUTION": ("important", "风险", "高风险提示"),
    "WARNING": ("warning", "注意", "注意 / 边界提醒"),
    "EXAMPLE": ("example", "示例", "计算示例 / 场景试算"),
    "TIP": ("tip", "提示", "实践提示"),
    "NOTE": ("note", "说明", "补充说明"),
    "RAW": ("raw", "原文", "原图逐字转写原文"),
    "FLOW": ("flow", "主线", "方案主链路"),
}
CALLOUT_START_RE = re.compile(
    r"^\s*<p>\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION|EXAMPLE|RAW|FLOW)\]",
    re.I,
)
CALLOUT_FIRST_P_RE = re.compile(r"^\s*<p>([\s\S]*?)</p>([\s\S]*)$", re.I)
CALLOUT_HEADER_RE = re.compile(
    r"^\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION|EXAMPLE|RAW|FLOW)\](?:[ \t]+([^\n]*))?$",
    re.I,
)
MD_CALLOUT_OPEN_RE = re.compile(
    r"^\s*>\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION|EXAMPLE|RAW|FLOW)\b",
    re.I,
)
H2_PREFIX_RE = re.compile(
    r"^\s*(?:第\s*[0-9一二三四五六七八九十百]+\s*[章节部分]|"
    r"[一二三四五六七八九十]+[、.．]|"
    r"\d{1,2}\s*[、.．)]|"
    r"0\d\s+)[\s\u3000]*"
)
H3_PREFIX_RE = re.compile(
    r"^\s*(\d+(?:\.\d+)+|\d{1,2}\s*[、.．)]|[一二三四五六七八九十]+[、.．])[\s\u3000]*"
)
FLOW_ARROW_RE = re.compile(r"\s*(?:--&gt;|-&gt;|→|➜|➔)\s*")
FLOW_NODE_RE = re.compile(r'<span class="flow-node">([\s\S]*?)</span>')
FLOW_FLOOR_PREFIX_RE = re.compile(r"^\s*(\d{2})\s+([\s\S]+)$")
DOC_SUMMARY_ROW_RE = re.compile(r"^\s*<strong>([^<]{1,28})</strong>\s*[：:]\s*([\s\S]+)$")
FLOOR_COLORS = 8  # 楼层配色循环周期，与 CSS 中 --f1..--f8 一一对应


# ---------------------------------------------------------------- 依赖装载
def ensure_deps() -> list[str]:
    """返回可用的 markdown 扩展列表；缺依赖时装进 _vendor，失败则优雅降级。"""
    if str(VENDOR_DIR) not in sys.path and VENDOR_DIR.exists():
        sys.path.insert(0, str(VENDOR_DIR))
    try:
        import markdown  # noqa: F401
    except ImportError:
        VENDOR_DIR.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "--target", str(VENDOR_DIR),
                 "--quiet", "--disable-pip-version-check", "markdown", "pymdown-extensions"],
                check=True,
            )
            if str(VENDOR_DIR) not in sys.path:
                sys.path.insert(0, str(VENDOR_DIR))
        except subprocess.CalledProcessError:
            print("[doc-to-html] 警告：依赖安装失败，降级为基础渲染（表格/代码块可用，删除线不可用）", file=sys.stderr)
    exts = ["tables", "fenced_code", "def_list"]
    try:
        import markdown  # noqa: F401
        import pymdownx  # noqa: F401
        exts.append("pymdownx.tilde")
    except ImportError:
        print("[doc-to-html] 提示：未检测到 pymdownx，~~删除线~~ 将保持原样", file=sys.stderr)
    return exts


def split_adjacent_callouts(text: str) -> str:
    """在空行分隔的相邻引用块与 > [!KIND] 提示框之间插入分隔注释，避免被 Markdown 合并。"""
    lines = text.splitlines()
    out: list[str] = []
    in_fence: str | None = None
    saw_quote = False
    saw_blank_after_quote = False
    for line in lines:
        stripped = line.lstrip()
        fence_m = re.match(r"^(`{3,}|~{3,})", stripped)
        if fence_m:
            marker = fence_m.group(1)[0]
            if in_fence is None:
                in_fence = marker
            elif in_fence == marker and stripped.strip() == fence_m.group(1):
                in_fence = None
            saw_quote = False
            saw_blank_after_quote = False
            out.append(line)
            continue
        if in_fence is not None:
            out.append(line)
            continue
        if stripped == "":
            if saw_quote:
                saw_blank_after_quote = True
            out.append(line)
            continue
        if saw_blank_after_quote and MD_CALLOUT_OPEN_RE.match(line):
            out.append("<!-- split-callout -->")
            out.append("")
            saw_blank_after_quote = False
            saw_quote = True
            out.append(line)
            continue
        if stripped.startswith(">"):
            saw_quote = True
            saw_blank_after_quote = False
        else:
            saw_quote = False
            saw_blank_after_quote = False
        out.append(line)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


def md_to_body(text: str, exts: list[str]) -> str:
    import markdown
    return markdown.Markdown(extensions=exts).convert(split_adjacent_callouts(text))


# ---------------------------------------------------------------- 后处理
def _plain_text(fragment: str) -> str:
    return " ".join(html.unescape(TAG_STRIP_RE.sub("", fragment)).split())


def _display_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def _merge_classes(attrs: str, extra: list[str]) -> str:
    classes = [c for c in extra if c]
    if not classes:
        return attrs
    m = CLASS_ATTR_RE.search(attrs)
    if m:
        existing = (m.group(1) if m.group(1) is not None else m.group(2)).split()
        merged = existing + [c for c in classes if c not in existing]
        return attrs[:m.start()] + f'class="{" ".join(merged)}"' + attrs[m.end():]
    sep = "" if (not attrs or attrs.startswith(" ")) else " "
    return f' class="{" ".join(classes)}"{sep}{attrs}'


def _replace_balanced_blocks(body: str, token_re: re.Pattern, transform) -> str:
    """按标签嵌套深度定位顶层配对块并调用 transform(block_html) 替换。"""
    out: list[str] = []
    pos = 0
    depth = 0
    block_start = -1
    for m in token_re.finditer(body):
        tok = m.group(0)
        is_close = tok.startswith("</")
        if not is_close:
            if depth == 0:
                out.append(body[pos:m.start()])
                block_start = m.start()
            depth += 1
        else:
            if depth == 0:
                continue
            depth -= 1
            if depth == 0 and block_start >= 0:
                block = body[block_start:m.end()]
                out.append(transform(block))
                pos = m.end()
                block_start = -1
    out.append(body[pos:])
    return "".join(out)


def _split_outside_tags(fragment: str, seps: tuple[str, ...] = ("|", "｜")) -> tuple[str, str] | None:
    """在 HTML 标签及 <code>/<a> 内文之外查找首个分隔符并拆分为 (left, right)。"""
    in_tag = False
    quote: str | None = None
    tag_buf: list[str] = []
    skip_depth = 0
    for idx, ch in enumerate(fragment):
        if in_tag:
            tag_buf.append(ch)
            if quote:
                if ch == quote:
                    quote = None
            elif ch in ('"', "'"):
                quote = ch
            elif ch == ">":
                in_tag = False
                raw_tag = "".join(tag_buf[:-1]).strip().lower()
                tag_name = raw_tag.split(None, 1)[0].rstrip("/") if raw_tag else ""
                if tag_name in ("code", "a") and not raw_tag.endswith("/"):
                    skip_depth += 1
                elif tag_name in ("/code", "/a"):
                    skip_depth = max(0, skip_depth - 1)
                tag_buf.clear()
        else:
            if ch == "<":
                in_tag = True
                tag_buf.clear()
            elif skip_depth == 0 and ch in seps:
                left = fragment[:idx].strip()
                right = fragment[idx + 1:].strip()
                if left and right:
                    return left, right
    return None


def fold_docmeta(body: str) -> str:
    """文档紧随标题的长元信息/修订 blockquote（>600 字符）折叠进 <details>。"""
    i = body.find("<blockquote>")
    if i < 0:
        return body
    j = body.find("</blockquote>", i)
    if j < 0:
        return body
    inner = body[i + len("<blockquote>"):j]
    if CALLOUT_START_RE.match(inner):
        return body
    j += len("</blockquote>")
    if j - i < 600:
        return body
    rev = body[i:j]
    summary = "文档信息 / 修订记录（点击展开）"
    return body[:i] + (
        f'<details class="docmeta"><summary>{summary} <span>展开 / 收起</span></summary>{rev}</details>'
    ) + body[j:]


def enhance_doc_summary(body: str) -> str:
    """将文首首个短键值元信息 blockquote（位于首个 h2 之前、2~8 行 <strong>键</strong>：值）渲染为摘要卡片。"""
    h2_pos = body.find("<h2")
    search_end = h2_pos if h2_pos >= 0 else len(body)
    prefix = body[:search_end]
    i = prefix.find("<blockquote>")
    if i < 0:
        return body
    # 跳过已被 fold_docmeta 折叠的块
    if '<details class="docmeta">' in prefix[:i]:
        return body
    j = prefix.find("</blockquote>", i)
    if j < 0:
        return body
    inner = prefix[i + len("<blockquote>"):j].strip()
    if CALLOUT_START_RE.match(inner):
        return body
    if re.search(r"<(?:ul|ol|table|pre|blockquote)\b", inner, re.I):
        return body
    p_blocks = re.findall(r"<p>([\s\S]*?)</p>", inner, re.I)
    if not p_blocks:
        return body
    raw_lines: list[str] = []
    for pb in p_blocks:
        for seg in re.split(r"<br\s*/?>\s*|\r?\n", pb):
            seg = seg.strip()
            if seg:
                raw_lines.append(seg)
    if not (2 <= len(raw_lines) <= 8):
        return body
    rows: list[tuple[str, str]] = []
    for seg in raw_lines:
        rm = DOC_SUMMARY_ROW_RE.match(seg)
        if not rm:
            return body
        rows.append((rm.group(1).strip(), rm.group(2).strip()))
    rows_html = "".join(
        f'<div class="ds-row"><span class="ds-k">{k}</span><span class="ds-v">{v}</span></div>'
        for k, v in rows
    )
    end_idx = j + len("</blockquote>")
    return body[:i] + f'<div class="doc-summary">{rows_html}</div>' + body[end_idx:]


def _render_flow_callout(badge: str, title_html: str, content_html: str) -> str:
    """将 [!FLOW] 内容渲染为横向带箭头连接的紧凑主线链路条。"""
    lanes_raw: list[str] = []
    li_items = re.findall(r"<li>([\s\S]*?)</li>", content_html, re.I)
    if li_items:
        for item in li_items:
            cleaned = re.sub(r"^\s*<p>([\s\S]*?)</p>\s*$", r"\1", item.strip(), flags=re.I)
            if cleaned:
                lanes_raw.append(cleaned)
    else:
        for pb in re.findall(r"<p>([\s\S]*?)</p>", content_html, re.I):
            for seg in re.split(r"<br\s*/?>\s*|\r?\n", pb):
                seg = re.sub(r"^\s*[-*•]\s+", "", seg.strip())
                if seg:
                    lanes_raw.append(seg)
    if not lanes_raw:
        return (
            f'<div class="callout note">'
            f'<div class="callout-title"><span class="callout-badge">{badge}</span>'
            f'<span>{title_html}</span></div>'
            f'<div class="callout-body">{content_html}</div></div>'
        )
    lanes_html: list[str] = []
    for lane in lanes_raw:
        steps = [s.strip() for s in FLOW_ARROW_RE.split(lane) if s.strip()]
        if not steps:
            continue
        parts = [f'<span class="flow-node">{steps[0]}</span>']
        for step in steps[1:]:
            parts.append(
                f'<span class="flow-step"><span class="flow-arrow" aria-hidden="true">→</span>'
                f'<span class="flow-node">{step}</span></span>'
            )
        lanes_html.append(f'<div class="flow-lane">{"".join(parts)}</div>')
    return (
        f'<div class="flow-card">'
        f'<div class="flow-head"><span class="flow-badge">{badge}</span>'
        f'<span>{title_html}</span></div>'
        f'<div class="flow-lanes">{"".join(lanes_html)}</div>'
        f'</div>'
    )


def enhance_callouts(body: str) -> str:
    """识别标准 GFM 提示框标记（[!IMPORTANT]/[!WARNING]/[!EXAMPLE]/[!TIP]/[!NOTE]/[!FLOW]）与 [!RAW] 折叠原稿。"""
    def transform(block: str) -> str:
        open_end = block.find(">")
        close_start = block.rfind("</blockquote>")
        if open_end < 0 or close_start < 0:
            return block
        inner = block[open_end + 1:close_start]
        if not CALLOUT_START_RE.match(inner):
            return block
        pm = CALLOUT_FIRST_P_RE.match(inner)
        if not pm:
            return block
        first_p, rest_after_p = pm.group(1), pm.group(2)
        parts = re.split(r"(?:<br\s*/?>\s*|\r?\n)", first_p, maxsplit=1)
        head_line = parts[0].strip()
        rest_of_p = parts[1].strip() if len(parts) > 1 else ""
        hm = CALLOUT_HEADER_RE.match(head_line)
        if not hm:
            return block
        kind = hm.group(1).upper()
        custom_title = (hm.group(2) or "").strip()
        cls, badge, default_title = CALLOUT_META[kind]

        body_chunks: list[str] = []
        if rest_of_p:
            body_chunks.append(f"<p>{rest_of_p}</p>")
        if rest_after_p.strip():
            body_chunks.append(rest_after_p.strip())

        if not body_chunks and custom_title:
            title_html = html.escape(default_title)
            body_chunks.append(f"<p>{custom_title}</p>")
        else:
            title_html = custom_title or html.escape(default_title)

        content_html = "\n".join(body_chunks)
        if cls == "raw":
            return (
                f'<details class="raw-quote">'
                f'<summary><span class="raw-badge">{badge}</span>'
                f'<span class="raw-title">{title_html}</span>'
                f'<span class="raw-hint">展开 / 收起</span></summary>'
                f'<div class="raw-body">{content_html}</div>'
                f'</details>'
            )
        if cls == "flow":
            return _render_flow_callout(badge, title_html, content_html)
        return (
            f'<div class="callout {cls}">'
            f'<div class="callout-title"><span class="callout-badge">{badge}</span>'
            f'<span>{title_html}</span></div>'
            f'<div class="callout-body">{content_html}</div>'
            f'</div>'
        )

    return _replace_balanced_blocks(body, BLOCKQUOTE_TOKEN_RE, transform)


def enhance_def_lists(body: str) -> str:
    """将 Markdown def_list 统一渲染为单列紧凑定义列表（不拆 2 列碎卡片）。"""
    def repl(m: re.Match) -> str:
        inner = m.group(1)
        items = DT_DD_RE.findall(inner)
        if not items:
            return m.group(0)
        cards: list[tuple[str, list[str]]] = []
        for tag, content in items:
            if tag.lower() == "dt":
                cards.append((content.strip(), []))
            elif cards:
                cards[-1][1].append(content.strip())
        if not cards:
            return m.group(0)

        rendered_cards: list[str] = []
        for term_html, dds in cards:
            split = _split_outside_tags(term_html)
            if split:
                left, right = split
                dt_html = (
                    f'<dt class="def-head">'
                    f'<span class="def-term">{left}</span>'
                    f'<span class="def-meta">{right}</span>'
                    f'</dt>'
                )
            else:
                dt_html = f'<dt class="def-head"><span class="def-term">{term_html}</span></dt>'
            dd_html = "".join(f'<dd class="def-body">{dd}</dd>' for dd in dds)
            rendered_cards.append(f'<div class="def-card">{dt_html}{dd_html}</div>')
        return '<dl class="def-cards def-stack">' + "".join(rendered_cards) + "</dl>"

    return DL_RE.sub(repl, body)


def _is_numeric_cell(text: str) -> bool:
    return bool(NUMERIC_CELL_RE.match(text.strip()))


def _mark_long_inline_code(cell_html: str) -> str:
    """单元格内超长行内代码（如 JSON / URL）标记 code-long 允许折行，短芯片保持单行。"""
    def repl(m: re.Match) -> str:
        attrs, inner = m.group(1), m.group(2)
        if _display_width(_plain_text(inner)) > 20:
            attrs = _merge_classes(attrs, ["code-long"])
        return f"<code{attrs}>{inner}</code>"

    return CODE_INLINE_RE.sub(repl, cell_html)


def enhance_tables(body: str) -> str:
    """按列内容特征自动标注短列不换行、数值等宽、长列最小宽与超宽多列表表头折行/左侧列冻结。"""
    def transform(table_html: str) -> str:
        if "<table" in table_html[6:].lower():
            return table_html
        if re.search(r"\b(?:colspan|rowspan)\s*=", table_html, re.I):
            return table_html
        rows_raw = list(TR_RE.finditer(table_html))
        if not rows_raw:
            return table_html

        parsed_rows: list[list[tuple[str, str, str]]] = []
        for rm in rows_raw:
            cells = [(cm.group(1).lower(), cm.group(2), cm.group(3)) for cm in CELL_RE.finditer(rm.group(0))]
            if not cells:
                return table_html
            parsed_rows.append(cells)

        header_cells = parsed_rows[0] if all(t == "th" for t, _, _ in parsed_rows[0]) else None
        body_rows = parsed_rows[1:] if header_cells is not None else parsed_rows
        if not body_rows:
            return table_html

        ncols = len(header_cells) if header_cells is not None else len(body_rows[0])
        if ncols < 2 or any(len(r) != ncols for r in body_rows):
            return table_html

        is_wide_table = ncols >= 7
        col_stats: list[dict] = []
        for c in range(ncols):
            h_text = _plain_text(header_cells[c][2]) if header_cells else ""
            h_w = _display_width(h_text)
            has_img = any(IMG_RE.search(r[c][2]) for r in body_rows)
            texts = [_plain_text(r[c][2]) for r in body_rows]
            widths = [_display_width(t) for t in texts]
            max_w = max(widths, default=0)
            sorted_w = sorted(widths)
            median_w = sorted_w[len(sorted_w) // 2] if sorted_w else 0
            non_empty = [t for t in texts if t not in PLACEHOLDER_CELLS]
            is_num = (not has_img) and bool(non_empty) and all(_is_numeric_cell(t) for t in non_empty) and max_w <= 22
            is_short = (not has_img) and ((max_w <= 16 and h_w <= 20) or is_num)
            is_semi_short = (not has_img) and (not is_short) and (median_w <= 14) and (max_w <= 34)
            is_long = (max_w >= 38) or has_img
            is_mid = (not is_short) and (not is_semi_short) and (not is_long) and (max_w >= 17)
            col_stats.append({
                "h_w": h_w,
                "max_w": max_w,
                "median_w": median_w,
                "has_img": has_img,
                "num": is_num,
                "nowrap": is_short,
                "semi_short": is_semi_short,
                "long": is_long,
                "mid": is_mid,
            })

        has_flex_col = any(not st["nowrap"] for st in col_stats)
        has_long_col = any(st["long"] for st in col_stats)

        sticky_cols: list[int] = []
        if is_wide_table and not col_stats[0]["has_img"] and col_stats[0]["median_w"] <= 18:
            sticky_cols.append(0)
            if (
                ncols >= 7
                and not col_stats[1]["has_img"]
                and col_stats[1]["nowrap"]
                and not col_stats[1]["num"]
                and col_stats[1]["max_w"] <= 12
            ):
                sticky_cols.append(1)

        def build_cell(col_idx: int, tag: str, attrs: str, inner: str) -> str:
            st = col_stats[col_idx]
            classes: list[str] = []
            extra_attrs = ""
            if st["nowrap"]:
                classes.append("col-nowrap")
                if has_flex_col and not is_wide_table:
                    classes.append("col-fit")
            elif st["semi_short"]:
                classes.append("col-min-sm")
            elif st["long"] and ncols >= 4:
                classes.append("col-wide")
            elif st["mid"] and (ncols >= 4 or (ncols >= 3 and has_long_col)):
                classes.append("col-mid")

            if st["num"]:
                classes.append("col-num")

            if tag == "th":
                if is_wide_table and st["h_w"] > 14:
                    classes.append("th-wrap")
            else:
                inner = _mark_long_inline_code(inner)
                if (
                    col_idx == 0
                    and not is_wide_table
                    and st["nowrap"]
                    and not st["num"]
                    and has_flex_col
                ):
                    classes.append("col-key")

            if col_idx in sticky_cols:
                classes.append("sticky-col")
                if col_idx == sticky_cols[-1]:
                    classes.append("sticky-edge")
                extra_attrs = f' data-sticky="{sticky_cols.index(col_idx) + 1}"'

            merged = _merge_classes(attrs, classes)
            return f"<{tag}{merged}{extra_attrs}>{inner}</{tag}>"

        out_parts: list[str] = []
        last = 0
        for rm in rows_raw:
            out_parts.append(table_html[last:rm.start()])
            row_str = rm.group(0)
            c_idx = {"n": 0}

            def cell_repl(cm: re.Match) -> str:
                idx = c_idx["n"]
                c_idx["n"] += 1
                return build_cell(idx, cm.group(1).lower(), cm.group(2), cm.group(3))

            out_parts.append(CELL_RE.sub(cell_repl, row_str))
            last = rm.end()
        out_parts.append(table_html[last:])
        rebuilt = "".join(out_parts)

        if is_wide_table:
            open_m = re.match(r"<table\b([^>]*)>", rebuilt, re.I)
            if open_m:
                merged_tbl = _merge_classes(open_m.group(1), ["tbl-wide"])
                rebuilt = f"<table{merged_tbl}>" + rebuilt[open_m.end():]
        return rebuilt

    return _replace_balanced_blocks(body, TABLE_TOKEN_RE, transform)


def mark_mermaid(body: str) -> str:
    return MERMAID_RE.sub(
        lambda m: m.group(0).replace('<pre><code class="language-mermaid">',
                                     '<pre class="mermaid-src"><code class="language-mermaid">'),
        body,
    )


def _strip_heading_prefix(inner: str, pattern: re.Pattern) -> tuple[str, str]:
    """若标题首段纯文本已有显式序号，返回 (剥离后的 inner, 提取的序号)；避免双重编号。"""
    m = pattern.match(inner)
    if not m:
        return inner, ""
    rest = inner[m.end():].strip()
    if not rest:
        return inner, ""
    num = m.group(1).strip() if m.lastindex else m.group(0).strip()
    return rest, num


def assign_heading_ids(body: str) -> tuple[str, list[tuple[int, str, str, int]]]:
    """给 h2/h3 分配 sec-N 锚点、有序层级编号与楼层配色类，并让 h4 继承所属楼层配色。

    floor 是该标题所属 h2 楼层的序号（从 1 起）；h2 自身即开启新楼层。
    配色类 fl-N 按 FLOOR_COLORS 循环，h2 带 01/02 楼层徽标，h3 同步 1.1/1.2 编号（智能去重）；h4 不收录进目录。
    """
    entries: list[tuple[int, str, str, int]] = []
    counter = {"n": 0}
    floor = {"n": 0}
    sub = {"n": 0}

    def repl(m: re.Match) -> str:
        level = int(m.group(1))
        inner = m.group(2)
        if level == 2:
            floor["n"] += 1
            sub["n"] = 0
        seq = floor["n"] or 1
        f = (seq - 1) % FLOOR_COLORS + 1
        if level == 4:
            return f'<h4 class="fl-{f}">{inner}</h4>'
        sid = f"sec-{counter['n']}"
        counter["n"] += 1
        if level == 2:
            clean_inner, _ = _strip_heading_prefix(inner, H2_PREFIX_RE)
            label = html.unescape(re.sub(r"<[^>]+>", "", clean_inner)).strip()
            entries.append((level, sid, label, f))
            badge = f'<span class="fl-badge">{seq:02d}</span>'
            return f'<h2 id="{sid}" class="fl-{f}">{badge}{clean_inner}</h2>'
        sub["n"] += 1
        clean_inner, existing_num = _strip_heading_prefix(inner, H3_PREFIX_RE)
        sub_num = existing_num if "." in existing_num else f"{seq}.{sub['n']}"
        label = html.unescape(re.sub(r"<[^>]+>", "", clean_inner)).strip()
        entries.append((level, sid, label, f))
        return f'<h3 id="{sid}" class="fl-{f} has-num"><span class="sub-num">{html.escape(sub_num)}</span>{clean_inner}</h3>'

    return HEADING_RE.sub(repl, body), entries


def link_flow_nodes(body: str, entries: list[tuple[int, str, str, int]]) -> str:
    """将 [!FLOW] 中以 01/02... 开头的节点自动升级为带楼层色的章节跳转链接。"""
    if 'class="flow-card"' not in body:
        return body
    floor_map: dict[int, tuple[str, int]] = {}
    seq = 0
    for lvl, sid, _lbl, fl in entries:
        if lvl == 2:
            seq += 1
            floor_map[seq] = (sid, fl)
    if not floor_map:
        return body

    def repl(m: re.Match) -> str:
        inner = m.group(1).strip()
        if "<a " in inner.lower():
            return m.group(0)
        fm = FLOW_FLOOR_PREFIX_RE.match(inner)
        if not fm:
            return m.group(0)
        num_str, rest = fm.group(1), fm.group(2).strip()
        target = floor_map.get(int(num_str))
        if not target:
            return m.group(0)
        sid, fl = target
        return (
            f'<a class="flow-node flow-link fl-{fl}" href="#{sid}">'
            f'<span class="fn-num">{num_str}</span>'
            f'<span class="fn-txt">{rest}</span></a>'
        )

    return FLOW_NODE_RE.sub(repl, body)


def _toc_link(cls: str, sid: str, label: str, num: str = "") -> str:
    shown = label if len(label) <= 26 else label[:26] + "…"
    title_attr = f' title="{html.escape(label, quote=True)}"' if len(label) > 26 else ""
    num_html = f'<span class="tnum">{html.escape(num)}</span>' if num else ""
    return (
        f'<a class="{cls}" href="#{sid}" data-target="{sid}"{title_attr}>'
        f'{num_html}<span class="lbl">{html.escape(shown)}</span></a>'
    )


def build_toc(entries: list[tuple[int, str, str, int]]) -> tuple[str, str]:
    """生成带层级编号（01 / 1.1）的侧栏目录与底部工具条。h2 为可折叠分组，h3 收进组内。

    返回 (toc_html, sidefoot_html)；没有任何 h3 分组时工具条为空串。
    """
    groups: list[tuple[tuple[int, str, str, int] | None, list[tuple[int, str, str, int]]]] = []
    for e in entries:
        if e[0] == 2:
            groups.append((e, []))
        elif groups:
            groups[-1][1].append(e)
        else:
            groups.append((None, [e]))

    parts = ['<nav id="toc" aria-label="目录">']
    has_subs = False
    floor_idx = 0
    for head, subs in groups:
        if head is None:
            for idx, (_, sid, label, _f) in enumerate(subs, 1):
                parts.append(_toc_link("l3", sid, label, f"0.{idx}"))
            continue
        floor_idx += 1
        _, sid, label, f = head
        clean_lbl, _ = _strip_heading_prefix(label, H2_PREFIX_RE)
        shown = clean_lbl if len(clean_lbl) <= 24 else clean_lbl[:24] + "…"
        title_attr = f' title="{html.escape(clean_lbl, quote=True)}"' if len(clean_lbl) > 24 else ""
        car = '<span class="car" title="折叠 / 展开">▾</span>' if subs else ""
        parts.append('<div class="tgroup">')
        parts.append(
            f'<a class="l2 fl-{f}" href="#{sid}" data-target="{sid}"{title_attr}>'
            f'<span class="tnum">{floor_idx:02d}</span>'
            f'<span class="lbl">{html.escape(shown)}</span>{car}</a>'
        )
        if subs:
            has_subs = True
            parts.append('<div class="tsub">')
            for sub_idx, (_, s3, l3, f3) in enumerate(subs, 1):
                clean_l3, existing_num = _strip_heading_prefix(l3, H3_PREFIX_RE)
                sub_num = existing_num if "." in existing_num else f"{floor_idx}.{sub_idx}"
                parts.append(_toc_link(f"l3 fl-{f3}", s3, clean_l3, sub_num))
            parts.append("</div>")
        parts.append("</div>")
    parts.append("</nav>")
    foot = ('<div class="side-foot"><button id="texp" type="button">全部展开</button>'
            '<button id="tcol" type="button">全部收起</button></div>') if has_subs else ""
    return "".join(parts), foot


def embed_images(body: str, base_dir: pathlib.Path, embed: bool) -> str:
    """本地图片转 base64 data URI；外链保留；缺失图片打上 missing 标记。"""
    class ImageAttributes(HTMLParser):
        def handle_starttag(self, tag, attrs):
            self.attrs = dict(attrs)

    def repl(m: re.Match) -> str:
        parser = ImageAttributes()
        parser.feed(m.group(0))
        attrs = parser.attrs
        src = attrs.get("src")
        if not src:
            return m.group(0)
        if src.startswith(("http://", "https://", "data:")) or not embed:
            return m.group(0)
        p = (base_dir / src) if not pathlib.Path(src).is_absolute() else pathlib.Path(src)
        p = p.resolve()
        if not p.is_file():
            attrs["class"] = ((attrs.get("class") or "") + " img-missing").strip()
            attrs.setdefault("alt", f"[图片缺失: {src}]")
            attrs.setdefault("title", f"图片缺失: {src}")
        else:
            mime = "image/svg+xml" if p.suffix.lower() == ".svg" else (
                "image/png" if p.suffix.lower() == ".png" else
                "image/gif" if p.suffix.lower() == ".gif" else
                "image/webp" if p.suffix.lower() == ".webp" else "image/jpeg")
            attrs["src"] = "data:" + mime + ";base64," + base64.b64encode(p.read_bytes()).decode("ascii")
            attrs.setdefault("alt", "")
            attrs.setdefault("loading", "lazy")
            attrs.setdefault("decoding", "async")
        rendered = " ".join(key if value is None else f'{key}="{html.escape(value, quote=True)}"'
                            for key, value in attrs.items())
        return "<img " + rendered + ">"
    return IMG_RE.sub(repl, body)


def _extract_img_alt(img_tag: str) -> str:
    class AltParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.alt = ""

        def handle_starttag(self, tag, attrs):
            if tag.lower() == "img":
                self.alt = dict(attrs).get("alt") or ""

    parser = AltParser()
    parser.feed(img_tag)
    return parser.alt.strip()


def _group_images_in_cell(inner: str) -> str:
    """将单元格内相邻的 ≥2 张非链接图片归组为 2 列并排网格，并以 alt 作为卡片顶部图注。"""
    if "<td" in inner.lower() or not IMG_RE.search(inner):
        return inner
    matches = list(LINK_OR_IMG_RE.finditer(inner))
    if sum(1 for m in matches if m.group(2)) < 2:
        return inner

    out: list[str] = []
    cursor = 0
    run: list[re.Match] = []
    trim_next_leading_br = False

    def append_text(segment: str) -> None:
        nonlocal trim_next_leading_br
        if trim_next_leading_br:
            segment = LEADING_BR_RE.sub("", segment, count=1)
            trim_next_leading_br = False
        out.append(segment)

    def flush_run() -> None:
        nonlocal cursor, run, trim_next_leading_br
        if not run:
            return
        if len(run) == 1:
            append_text(inner[cursor:run[0].end()])
            cursor = run[0].end()
            run = []
            return
        prefix = TRAILING_BR_RE.sub("", inner[cursor:run[0].start()])
        append_text(prefix)
        cards: list[str] = []
        for im in run:
            img_html = im.group(2)
            alt = _extract_img_alt(img_html)
            cap = f"<figcaption>{html.escape(alt)}</figcaption>" if alt else ""
            cards.append(f'<figure class="cell-img">{cap}{img_html}</figure>')
        out.append(f'<div class="cell-img-grid">{"".join(cards)}</div>')
        cursor = run[-1].end()
        run = []
        trim_next_leading_br = True

    for m in matches:
        if m.group(1):
            flush_run()
            append_text(inner[cursor:m.end()])
            cursor = m.end()
            continue
        if run:
            gap = inner[run[-1].end():m.start()]
            if BR_WS_ONLY_RE.match(gap):
                run.append(m)
            else:
                flush_run()
                run = [m]
        else:
            run = [m]

    flush_run()
    if cursor < len(inner):
        append_text(inner[cursor:])
    return "".join(out)


def enhance_cell_images(body: str) -> str:
    """将表格单元格内相邻多图归组为 2 列并排对比网格，单图与带链接图片保持原样。"""
    def repl(m: re.Match) -> str:
        return f"{m.group(1)}{_group_images_in_cell(m.group(2))}{m.group(3)}"

    return TD_RE.sub(repl, body)


def build_chips(sources: list[str], raw_text: str) -> str:
    n_chars = len(re.sub(r"\s", "", raw_text))
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    chips = [f'<span class="chip hot">doc-to-html</span>',
             f'<span class="chip">生成于 {now}</span>']
    if len(sources) == 1:
        chips.append(f'<span class="chip">来源 {html.escape(pathlib.Path(sources[0]).name)}</span>')
    else:
        chips.append(f'<span class="chip">来源 {len(sources)} 个文件</span>')
    chips.append(f'<span class="chip">约 {n_chars:,} 字</span>')
    return '<div class="hero-meta">' + "".join(chips) + "</div>"


# ---------------------------------------------------------------- 模板
CSS = """
:root{--ink:#21252d;--muted:#6d7380;--accent:__ACCENT__;--accent2:#8b5cf6;--soft:#eef0fe;--line:#e7e9f2;--bg:#f6f7fa;--code:#4a44c6;--f1:#4f46e5;--f2:#0f766e;--f3:#c2410c;--f4:#be185d;--f5:#0369a1;--f6:#7c3aed;--f7:#4d7c0f;--f8:#b45309}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.85 -apple-system,BlinkMacSystemFont,"SF Pro SC","PingFang SC","Hiragino Sans GB","Microsoft YaHei","Segoe UI",sans-serif;-webkit-font-smoothing:antialiased}
::selection{background:#dfe3ff}
.sidebar{position:fixed;top:0;left:0;bottom:0;width:272px;background:#fcfcfe;border-right:1px solid var(--line);display:flex;flex-direction:column;z-index:10;transition:transform .28s ease}
.side-head{padding:22px 22px 16px;border-bottom:1px solid var(--line)}
.side-head .row{display:flex;align-items:center;gap:10px}
.logo{flex:0 0 auto;width:34px;height:34px;border-radius:10px;background:linear-gradient(135deg,var(--accent),var(--accent2));color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:15px}
.side-head b{font-size:14.5px;line-height:1.4;display:block}
.side-head small{color:var(--muted);font-size:12px;display:block;margin-top:2px}
#toc{flex:1;overflow:auto;padding:12px 10px 24px}
.tgroup{margin:3px 0}
#toc a{display:block;text-decoration:none;border:0;color:#4b5058;font-size:13px;padding:5px 10px;border-radius:8px;line-height:1.5;margin:1px 0;transition:background .15s,color .15s}
#toc a.l2{display:flex;align-items:center;gap:7px;font-weight:600}
#toc a.l2 .tnum{flex:0 0 auto;min-width:22px;height:18px;padding:0 4px;border-radius:5px;border:1px solid currentColor;font-size:11px;font-weight:700;line-height:16px;text-align:center;font-variant-numeric:tabular-nums;background:rgba(255,255,255,.78);opacity:.9}
#toc a.l2 .lbl{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.tsub{margin:2px 0 6px 20px;padding-left:9px;border-left:1.5px solid var(--line)}
#toc a.l3{display:flex;align-items:center;gap:6px;padding:4px 8px;font-size:12.6px}
#toc a.l3 .tnum{flex:0 0 auto;min-width:22px;font-size:11.5px;font-weight:600;font-variant-numeric:tabular-nums;opacity:.78}
#toc a.l3 .lbl{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#toc a.l2.fl-1{color:var(--f1)}#toc a.l2.fl-2{color:var(--f2)}#toc a.l2.fl-3{color:var(--f3)}#toc a.l2.fl-4{color:var(--f4)}#toc a.l2.fl-5{color:var(--f5)}#toc a.l2.fl-6{color:var(--f6)}#toc a.l2.fl-7{color:var(--f7)}#toc a.l2.fl-8{color:var(--f8)}
#toc a.l3.fl-1 .tnum{color:var(--f1)}#toc a.l3.fl-2 .tnum{color:var(--f2)}#toc a.l3.fl-3 .tnum{color:var(--f3)}#toc a.l3.fl-4 .tnum{color:var(--f4)}#toc a.l3.fl-5 .tnum{color:var(--f5)}#toc a.l3.fl-6 .tnum{color:var(--f6)}#toc a.l3.fl-7 .tnum{color:var(--f7)}#toc a.l3.fl-8 .tnum{color:var(--f8)}
.tgroup .car{flex:0 0 auto;width:20px;height:20px;margin:0 -5px 0 4px;display:flex;align-items:center;justify-content:center;border-radius:6px;font-size:11px;color:#737b8e;cursor:pointer;transition:transform .18s,background .18s,color .15s;user-select:none}
.tgroup .car:hover{background:#e8eaf4;color:var(--ink)}
.tgroup.closed>.tsub{display:none}
.tgroup.closed .car{transform:rotate(-90deg)}
#toc a:hover{background:#f1f2f9;color:var(--ink)}
#toc a.active{background:var(--soft);font-weight:600}
#toc a.l3.active{color:var(--ink)}
#toc a.active .tnum{opacity:1}
.side-foot{padding:10px 12px;border-top:1px solid var(--line);display:flex;gap:8px}
.side-foot button{flex:1;border:1px solid var(--line);background:#fff;color:#5a6070;font-size:12px;line-height:1;padding:7px 0 8px;border-radius:8px;cursor:pointer;transition:color .15s,border-color .15s,background .15s}
.side-foot button:hover{color:var(--accent);border-color:#c9cffb;background:#f6f7ff}
.main{margin-left:272px;transition:margin-left .28s ease}
#side-toggle{position:fixed;top:26px;left:272px;margin-left:-14px;z-index:30;width:28px;height:28px;border-radius:50%;border:1px solid var(--line);background:#fff;color:#7c8291;font-size:15px;line-height:1;cursor:pointer;display:flex;align-items:center;justify-content:center;box-shadow:0 2px 10px rgba(30,35,90,.15);transition:left .28s ease}
#side-toggle:hover{color:var(--accent);border-color:#c9cffb}
body.side-hidden .sidebar{transform:translateX(-102%)}
body.side-hidden .main{margin-left:0}
body.side-hidden #side-toggle{left:18px;margin-left:0}
.wrap{max-width:940px;margin:0 auto;padding:52px 60px 90px}
h1{font-size:29px;line-height:1.4;margin:6px 0 18px;font-weight:700;letter-spacing:.2px}
h1::after{content:'';display:block;width:64px;height:4px;border-radius:2px;margin-top:16px;background:linear-gradient(90deg,var(--accent),var(--accent2))}
.hero-meta{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0 8px}
.chip{background:#fff;border:1px solid var(--line);color:#4b5058;font-size:12.5px;padding:4px 13px;border-radius:999px}
.chip.hot{background:var(--soft);border-color:#dcdffb;color:var(--accent);font-weight:700}
h2{font-size:21.5px;margin:58px 0 18px;padding-bottom:12px;border-bottom:1px solid var(--line);position:relative;scroll-margin-top:24px;line-height:1.5}
h2::before{content:'';position:absolute;left:0;bottom:-2px;width:30px;height:3px;border-radius:2px;background:currentColor}
h3{font-size:17.5px;margin:38px 0 14px;scroll-margin-top:24px;display:flex;align-items:baseline;gap:9px}
h3::before{content:'';flex:0 0 auto;width:7px;height:7px;border-radius:2px;background:currentColor;transform:rotate(45deg) translateY(-1px)}
h3.has-num::before{display:none}
h3 .sub-num{flex:0 0 auto;font-size:13px;font-weight:700;font-variant-numeric:tabular-nums;padding:1px 7px;border-radius:6px;background:rgba(79,70,229,.08);color:currentColor;line-height:1.45}
h3.fl-2 .sub-num{background:rgba(15,118,110,.09)}h3.fl-3 .sub-num{background:rgba(194,65,12,.09)}h3.fl-4 .sub-num{background:rgba(190,24,93,.09)}h3.fl-5 .sub-num{background:rgba(3,105,161,.09)}h3.fl-6 .sub-num{background:rgba(124,58,237,.09)}h3.fl-7 .sub-num{background:rgba(77,124,15,.09)}h3.fl-8 .sub-num{background:rgba(180,83,9,.09)}
h2.fl-1{color:var(--f1)}h2.fl-2{color:var(--f2)}h2.fl-3{color:var(--f3)}h2.fl-4{color:var(--f4)}h2.fl-5{color:var(--f5)}h2.fl-6{color:var(--f6)}h2.fl-7{color:var(--f7)}h2.fl-8{color:var(--f8)}
h3.fl-1{color:var(--f1)}h3.fl-2{color:var(--f2)}h3.fl-3{color:var(--f3)}h3.fl-4{color:var(--f4)}h3.fl-5{color:var(--f5)}h3.fl-6{color:var(--f6)}h3.fl-7{color:var(--f7)}h3.fl-8{color:var(--f8)}
h4{font-size:14.8px;font-weight:700;color:#1f2430;margin:24px 0 10px;padding-left:10px;border-left:3px solid var(--accent);line-height:1.45;letter-spacing:.1px}
h4.fl-1{border-left-color:var(--f1)}h4.fl-2{border-left-color:var(--f2)}h4.fl-3{border-left-color:var(--f3)}h4.fl-4{border-left-color:var(--f4)}h4.fl-5{border-left-color:var(--f5)}h4.fl-6{border-left-color:var(--f6)}h4.fl-7{border-left-color:var(--f7)}h4.fl-8{border-left-color:var(--f8)}
.fl-badge{display:inline-block;min-width:20px;height:20px;margin-right:10px;padding:0 6px;border:1.5px solid currentColor;border-radius:6px;font-size:12px;font-weight:700;line-height:17px;text-align:center;vertical-align:3px;letter-spacing:.5px;opacity:.9}
p{margin:12px 0}
ul,ol{padding-left:22px;margin:12px 0 16px}
li{margin:8px 0;line-height:1.8}
.content li>:is(ul,ol){margin:4px 0 0}
.content li>:is(ul,ol)>li{margin:4px 0}
li::marker{color:#8c93a8;font-weight:600}
a{color:var(--accent);text-decoration:none;border-bottom:1px solid #d8dcfa}
a:hover{border-bottom-color:var(--accent)}
strong{color:#14171d}
hr{border:0;border-top:1px solid var(--line);margin:44px 0}
blockquote{margin:18px 0;padding:12px 20px;background:#f8f9ff;border-left:3px solid #bcc3f8;border-radius:0 10px 10px 0;color:#3a3f4a;font-size:14px}
blockquote p{margin:9px 0}
blockquote blockquote{background:transparent;border-left-color:#dfe2fa;margin:10px 0}
.doc-summary{margin:18px 0;padding:14px 18px;background:#fff;border:1px solid var(--line);border-left:3.5px solid var(--accent);border-radius:12px;display:grid;grid-template-columns:max-content minmax(0,1fr);gap:7px 16px;font-size:13.8px;line-height:1.7;box-shadow:0 2px 10px rgba(30,35,90,.03)}
.doc-summary .ds-row{display:contents}
.doc-summary .ds-k{font-weight:700;color:#1c212c;white-space:nowrap}
.doc-summary .ds-v{color:#3c4352;min-width:0}
.flow-card{margin:18px 0 22px;padding:14px 18px;background:#fff;border:1px solid var(--line);border-radius:12px;box-shadow:0 2px 10px rgba(30,35,90,.03)}
.flow-head{display:flex;align-items:center;gap:8px;font-weight:700;font-size:13.5px;color:#1f2430;margin:0 0 10px}
.flow-badge{display:inline-flex;align-items:center;justify-content:center;padding:1px 7px;border-radius:6px;font-size:11.5px;font-weight:700;line-height:1.5;background:var(--soft);color:var(--accent)}
.flow-lanes{display:flex;flex-direction:column;gap:8px}
.flow-lane{display:flex;flex-wrap:wrap;align-items:center;gap:6px}
.flow-step{display:inline-flex;align-items:center;gap:6px}
.flow-node{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:9px;border:1px solid var(--line);background:#f9fafd;color:#2b3147;font-size:12.6px;line-height:1.45;font-weight:500}
a.flow-node.flow-link{text-decoration:none;border-bottom:1px solid var(--line);transition:transform .14s,box-shadow .14s,border-color .14s,background .14s}
a.flow-node.flow-link:hover{transform:translateY(-1px);box-shadow:0 3px 10px rgba(30,35,90,.08);background:#fff}
.flow-node .fn-num{font-size:11px;font-weight:700;font-variant-numeric:tabular-nums;padding:1px 5px;border-radius:5px;border:1px solid currentColor;line-height:1.35}
.flow-node .fn-txt{color:#21252d;font-weight:600}
.flow-node.fl-1{color:var(--f1);border-color:#d8dcfa;background:#f7f8ff}
.flow-node.fl-2{color:var(--f2);border-color:#bfe8e2;background:#f4fbfa}
.flow-node.fl-3{color:var(--f3);border-color:#fed7aa;background:#fff8f3}
.flow-node.fl-4{color:var(--f4);border-color:#fbcfe8;background:#fff5f9}
.flow-node.fl-5{color:var(--f5);border-color:#bae6fd;background:#f3faff}
.flow-node.fl-6{color:var(--f6);border-color:#ddd6fe;background:#f8f5ff}
.flow-node.fl-7{color:var(--f7);border-color:#d9f99d;background:#f7fee7}
.flow-node.fl-8{color:var(--f8);border-color:#fde68a;background:#fffbeb}
.flow-arrow{color:#9aa1b2;font-weight:700;font-size:13px;user-select:none}
.callout{margin:18px 0;padding:13px 18px;border-radius:11px;border:1px solid var(--line);border-left-width:4px;background:#fff;font-size:14px;line-height:1.75}
.callout-title{display:flex;align-items:center;gap:8px;font-weight:700;font-size:13.5px;margin:0 0 7px}
.callout-badge{display:inline-flex;align-items:center;justify-content:center;padding:1px 7px;border-radius:6px;font-size:11.5px;font-weight:700;line-height:1.5;flex:0 0 auto}
.callout-body p{margin:6px 0}
.callout-body p:first-child{margin-top:0}
.callout-body p:last-child,.callout-body ul:last-child,.callout-body ol:last-child,.callout-body pre:last-child{margin-bottom:0}
.callout-body ul,.callout-body ol{margin:6px 0;padding-left:20px}
.callout.important{background:#fff6f7;border-color:#fecdd3;border-left-color:#e11d48;color:#3b1822}
.callout.important .callout-title{color:#be123c}
.callout.important .callout-badge{background:#ffe4e6;color:#be123c}
.callout.warning{background:#fffbeb;border-color:#fde68a;border-left-color:#d97706;color:#452c07}
.callout.warning .callout-title{color:#b45309}
.callout.warning .callout-badge{background:#fef3c7;color:#b45309}
.callout.example,.callout.tip{background:#f4fbfa;border-color:#bfe8e2;border-left-color:#0f766e;color:#173835}
.callout.example .callout-title,.callout.tip .callout-title{color:#0f766e}
.callout.example .callout-badge,.callout.tip .callout-badge{background:#ccfbf1;color:#0f766e}
.callout.note{background:#f6f8ff;border-color:#dce2fc;border-left-color:var(--accent);color:#2b3147}
.callout.note .callout-title{color:var(--accent)}
.callout.note .callout-badge{background:var(--soft);color:var(--accent)}
details.raw-quote{margin:18px 0;border:1px solid var(--line);border-radius:12px;background:#fff;overflow:hidden}
details.raw-quote summary{cursor:pointer;list-style:none;padding:11px 16px;font-weight:600;font-size:13.5px;color:#4b5563;background:#f9fafc;display:flex;align-items:center;gap:8px;user-select:none}
details.raw-quote summary::-webkit-details-marker{display:none}
details.raw-quote summary::before{content:'▸';transition:.18s;display:inline-block;color:#64748b}
details.raw-quote[open] summary::before{transform:rotate(90deg)}
details.raw-quote .raw-badge{font-size:11.5px;font-weight:700;padding:1px 7px;border-radius:6px;background:#eef2f7;color:#475569}
details.raw-quote .raw-hint{margin-left:auto;font-size:12px;color:#94a3b8;font-weight:400}
details.raw-quote .raw-body{padding:12px 18px 16px;border-top:1px solid var(--line);font-size:13.5px;color:#475569}
details.raw-quote .raw-body p{margin:8px 0}
.def-cards{display:flex;flex-direction:column;margin:14px 0 18px;padding:0;background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden}
.def-card{padding:11px 16px;display:flex;flex-direction:column;gap:5px;border-bottom:1px solid var(--line);transition:background .14s}
.def-card:last-child{border-bottom:0}
.def-card:hover{background:#fafbff}
.def-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:0;font-weight:700;font-size:14px;color:#14171d}
.def-term{display:inline-flex;align-items:center;gap:7px;flex-wrap:wrap}
.def-term>code:first-child{display:inline-flex;align-items:center;justify-content:center;min-width:24px;padding:1px 7px;border-radius:6px;background:var(--soft);color:var(--code);border:1px solid #d5dafc;font-size:12.5px;font-weight:700}
.def-meta{font-size:12px;font-weight:600;color:#0f766e;background:#ecfbf7;border:1px solid #bfece0;padding:1px 8px;border-radius:999px;white-space:nowrap}
.def-meta code{background:transparent;color:inherit;padding:0;font-size:1em;font-weight:700}
.def-body{margin:0;font-size:13.8px;line-height:1.72;color:#3c4352}
.def-body p{margin:4px 0}
.def-body p:first-child{margin-top:0}
.def-body p:last-child{margin-bottom:0}
details.docmeta{margin:24px 0;border:1px solid var(--line);border-radius:14px;background:#fff;overflow:hidden}
details.docmeta summary{cursor:pointer;list-style:none;padding:14px 20px;font-weight:600;font-size:14.5px;color:var(--accent);background:#fbfbff;display:flex;align-items:center;gap:8px}
details.docmeta summary::-webkit-details-marker{display:none}
details.docmeta summary::before{content:'▸';transition:.2s;display:inline-block}
details.docmeta[open] summary::before{transform:rotate(90deg)}
details.docmeta summary span{margin-left:auto;font-size:12px;color:#9aa0b5;font-weight:400}
details.docmeta blockquote{margin:14px 16px;background:transparent;border-left:2px solid #e2e5f9;padding:4px 16px}
code{font-family:ui-monospace,"SF Mono",Menlo,Consolas,monospace;font-size:.86em;background:#f2f3f9;color:var(--code);padding:2px 6px;border-radius:5px;overflow-wrap:anywhere}
pre{background:#fafbfe;border:1px solid var(--line);border-radius:12px;padding:15px 18px;overflow:auto;line-height:1.7}
pre code{background:none;padding:0;color:#333a45;font-size:12.5px}
pre code .tok-kw{color:#7c3aed;font-weight:600}
pre code .tok-str{color:#0e7a4e}
pre code .tok-com{color:#9aa1af;font-style:italic}
pre.mermaid-src{border-style:dashed;background:#fcfcff}
pre.mermaid-src code{color:#5a5f8a}
.tw{position:relative;overflow-x:auto;border:1px solid var(--line);border-radius:12px;background:#fff;margin:18px 0}
.tw.is-scrollable{box-shadow:inset -12px 0 12px -12px rgba(24,33,77,.18)}
.tw.is-scrollable.is-scroll-end{box-shadow:none}
.tw-hint{font-size:12px;color:#6d7380;margin:-10px 0 16px;text-align:right}
table{border-collapse:collapse;width:100%;font-size:13.5px;line-height:1.7}
th{background:#f4f5fa;font-weight:600;color:#333a45;text-align:left;font-size:13px;white-space:nowrap}
th,td{padding:9px 14px;border-bottom:1px solid var(--line);vertical-align:top}
tr:last-child td{border-bottom:0}
tbody tr:hover td{background:#fafbff}
td code,th code{font-size:.88em}
td code:not(.code-long){white-space:nowrap}
th.col-nowrap,td.col-nowrap{white-space:nowrap}
th.col-fit,td.col-fit{width:1%}
td.col-key{font-weight:600;color:#1c212c;background:#fafbfe}
th.col-num,td.col-num{white-space:nowrap;font-variant-numeric:tabular-nums}
th.col-min-sm,td.col-min-sm{min-width:132px}
th.col-mid,td.col-mid{min-width:156px}
th.col-wide,td.col-wide{min-width:210px}
table.tbl-wide{font-size:13px}
table.tbl-wide th,table.tbl-wide td{padding:8px 12px}
table.tbl-wide th.th-wrap{white-space:normal;min-width:112px;max-width:156px;line-height:1.4;vertical-align:bottom}
table.tbl-wide.sticky-active th.sticky-col,table.tbl-wide.sticky-active td.sticky-col{position:sticky;z-index:2}
table.tbl-wide.sticky-active th.sticky-col{z-index:4;background:#f4f5fa}
table.tbl-wide.sticky-active td.sticky-col{background:#fff}
table.tbl-wide.sticky-active tbody tr:hover td.sticky-col{background:#fafbff}
table.tbl-wide.sticky-active .sticky-edge{box-shadow:6px 0 10px -6px rgba(24,33,77,.16);border-right:1px solid #e2e6f3}
img{max-width:100%;border-radius:10px;border:1px solid var(--line)}
img.img-missing{opacity:.55;border-style:dashed;padding:14px}
figure{margin:22px 0}
figcaption{color:#9aa0b5;font-size:12.5px;text-align:center;margin-top:8px}
#totop{position:fixed;right:26px;bottom:26px;width:42px;height:42px;border-radius:50%;border:1px solid var(--line);background:#fff;color:var(--accent);font-size:18px;cursor:pointer;box-shadow:0 4px 14px rgba(30,35,90,.12);opacity:0;pointer-events:none;transition:.25s;z-index:20}
#totop.show{opacity:1;pointer-events:auto}
.foot{margin-top:70px;padding-top:18px;border-top:1px solid var(--line);color:#9aa0b5;font-size:12.5px;text-align:center}
@media print{.sidebar,#side-toggle,#totop,.tw-hint{display:none}.main{margin-left:0}.wrap{max-width:100%;padding:0}.tw,pre{overflow:visible;box-shadow:none}body{background:#fff}h2,h4{break-after:avoid}tr,pre,.callout,.def-card,.flow-card,.doc-summary{break-inside:avoid}table.tbl-wide.sticky-active th.sticky-col,table.tbl-wide.sticky-active td.sticky-col{position:static!important;left:auto!important;box-shadow:none!important}details.docmeta{display:block}details.docmeta[open] summary{display:none}}
@media (max-width:1020px){.sidebar{position:static;width:auto;height:auto;border-right:0;border-bottom:1px solid var(--line);transform:none}#side-toggle{display:none}#toc{display:none}.main{margin-left:0;transition:none}.wrap{padding:34px 22px 60px}body.side-hidden .sidebar{transform:none}body.side-hidden .main{margin-left:0}}
@media (max-width:740px){.doc-summary{grid-template-columns:1fr;gap:3px}.doc-summary .ds-k{margin-top:6px}.doc-summary .ds-k:first-child{margin-top:0}}
"""

CSS += """
.source-panel{padding:12px;border:1px solid var(--line);border-radius:14px;background:#fff}
.content .source-panel.viewer-ready .source-viewport{max-height:none;overflow:visible;border:0}
.image-preview{display:block;position:relative;max-width:100%;border-radius:10px;background:#fff}
.content .image-preview img{display:block;max-width:100%;max-height:70vh;width:auto;height:auto;object-fit:contain;margin:0 auto;cursor:zoom-in}
.image-open{display:block;margin:10px 0 0 auto;border:1px solid var(--line);border-radius:8px;padding:6px 12px;background:#fff;color:var(--accent);font:inherit;font-size:13px;cursor:pointer}
.image-open:hover{background:var(--soft)}
.cell-img-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:10px 0 2px}
.cell-img{margin:0;padding:8px;border:1px solid var(--line);border-radius:10px;background:#fafbfe;display:flex;flex-direction:column;gap:6px;break-inside:avoid}
.cell-img figcaption{margin:0;padding:0 2px 5px;border-bottom:1px solid var(--line);color:#3c4352;font-size:12px;font-weight:600;text-align:left;line-height:1.4;overflow-wrap:anywhere}
.cell-img .image-preview{flex:1;display:flex;flex-direction:column;justify-content:space-between;background:transparent;border-radius:8px}
.content td .image-preview img{max-height:260px}
.content .cell-img .image-preview img{max-height:220px;border-radius:8px}
.content td .image-open{margin-top:6px;padding:4px 10px;font-size:12px}
.image-open:focus-visible,.image-viewer button:focus-visible{outline:3px solid #a5b4fc;outline-offset:3px}
body.image-preview-open{overflow:hidden}
.image-viewer{position:fixed;inset:0;width:100%;max-width:none;height:100vh;height:100dvh;max-height:none;margin:0;padding:16px;border:0;background:#111827;color:#f8fafc;gap:12px}
.image-viewer[open]{display:flex;flex-direction:column}
.image-viewer::backdrop{background:#111827}
.iv-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.iv-title{min-width:0;flex:1;font-size:15px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.iv-controls{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.image-viewer button{border:1px solid #475569;border-radius:8px;padding:7px 12px;background:#1e293b;color:#f8fafc;font:inherit;font-size:13px;line-height:1.5;cursor:pointer}
.image-viewer button:hover{background:#334155}
.iv-scale{min-width:48px;text-align:center;font-size:13px;font-variant-numeric:tabular-nums}
.iv-stage{position:relative;flex:1;min-height:0;overflow:hidden;border-radius:12px;background:#edf0f5;touch-action:none;cursor:grab;user-select:none}
.iv-stage.dragging{cursor:grabbing}
.image-viewer .iv-image{position:absolute;top:50%;left:50%;max-width:none;max-height:none;margin:0;border:0;border-radius:0;pointer-events:none;user-select:none}
.iv-loading{position:absolute;inset:0;display:grid;place-items:center;color:#64748b}
.iv-loading[hidden]{display:none}
.iv-help{margin:0;text-align:center;color:#cbd5e1;font-size:12px;line-height:1.5}
@media(max-width:740px){.cell-img-grid{grid-template-columns:1fr}}
@media(max-width:600px){.image-viewer{padding:10px;gap:10px}.iv-toolbar{gap:8px}.iv-title{flex-basis:100%;font-size:14px}.iv-controls{width:100%;gap:6px}.image-viewer button{padding:7px 9px}.iv-controls .iv-close{margin-left:auto}}
@media print{.image-viewer,.image-open{display:none!important}body.image-preview-open{overflow:visible}.content .image-preview img,.content td .image-preview img,.content .cell-img .image-preview img{max-height:none;cursor:auto}.source-panel{border:0;padding:0}}
"""

JS = r"""
(function(){
 var heads=[].slice.call(document.querySelectorAll('.content h2,.content h3'));
 var links=[].slice.call(document.querySelectorAll('#toc a'));
 var totop=document.getElementById('totop');
 var toc=document.getElementById('toc');
 var sideToggle=document.getElementById('side-toggle');
 var groups=[].slice.call(document.querySelectorAll('#toc .tgroup'));
 function setSide(hidden){
  document.body.classList.toggle('side-hidden',hidden);
  if(sideToggle){var h=document.body.classList.contains('side-hidden');
   sideToggle.textContent=h?'›':'‹';
   sideToggle.title=h?'展开侧栏':'收起侧栏';}}
 if(sideToggle)sideToggle.addEventListener('click',function(){
  setSide(!document.body.classList.contains('side-hidden'));
  setTimeout(syncTables,300);});
 groups.forEach(function(g){
  var car=g.querySelector('.car');if(!car)return;
  car.addEventListener('click',function(e){e.preventDefault();e.stopPropagation();g.classList.toggle('closed');});});
 var bE=document.getElementById('texp'),bC=document.getElementById('tcol');
 if(bE)bE.addEventListener('click',function(){groups.forEach(function(g){g.classList.remove('closed');});});
 if(bC)bC.addEventListener('click',function(){groups.forEach(function(g){g.classList.add('closed');});});
 function spy(){var y=window.scrollY+150,cur=links.length?0:-1,act=null;
  heads.forEach(function(h,i){if(h.offsetTop<=y)cur=i;});
  links.forEach(function(a){
   var on=!!(heads[cur]&&a.getAttribute('data-target')===heads[cur].id);
   a.classList.toggle('active',on);if(on)act=a;});
  totop.classList.toggle('show',window.scrollY>600);
  if(act&&toc){var g=act.closest?act.closest('.tgroup'):null;
   if(g)g.classList.remove('closed');
   var tb=toc.getBoundingClientRect(),ab=act.getBoundingClientRect(),rel=ab.top-tb.top;
   if(rel<0||rel>tb.height-46)toc.scrollTop+=rel-tb.height/2+20;}}
 addEventListener('scroll',spy,{passive:true});spy();
 var tableWraps=[];
 document.querySelectorAll('.content table').forEach(function(t){
  var w=document.createElement('div');w.className='tw';
  t.parentNode.insertBefore(w,t);w.appendChild(t);
  var hint=null;
  if(t.classList.contains('tbl-wide')){
   hint=document.createElement('div');hint.className='tw-hint';
   hint.textContent='↔ 宽表支持左右滑动查看全部列';hint.hidden=true;
   w.parentNode.insertBefore(hint,w.nextSibling);
  }
  w.addEventListener('scroll',function(){
   w.classList.toggle('is-scroll-end',w.scrollLeft+w.clientWidth>=w.scrollWidth-2);
  },{passive:true});
  tableWraps.push({w:w,t:t,hint:hint});
 });
 function syncTables(){
  tableWraps.forEach(function(item){
   var w=item.w,t=item.t,hint=item.hint;
   var overflow=t.scrollWidth>w.clientWidth+2;
   w.classList.toggle('is-scrollable',overflow);
   w.classList.toggle('is-scroll-end',!overflow||w.scrollLeft+w.clientWidth>=w.scrollWidth-2);
   if(hint)hint.hidden=!overflow;
   if(!t.classList.contains('tbl-wide'))return;
   var c1=t.querySelectorAll('[data-sticky="1"]'),c2=t.querySelectorAll('[data-sticky="2"]');
   var h1=t.querySelector('th[data-sticky="1"]'),h2=t.querySelector('th[data-sticky="2"]');
   var w1=h1?Math.round(h1.getBoundingClientRect().width):0;
   var w2=h2?Math.round(h2.getBoundingClientRect().width):0;
   var allowSticky=overflow&&w1>0&&(w1+w2)<=w.clientWidth*0.48;
   t.classList.toggle('sticky-active',allowSticky);
   c1.forEach(function(el){el.style.left=allowSticky?'0px':'';});
   c2.forEach(function(el){el.style.left=allowSticky?(w1+'px'):'';});
  });
 }
 syncTables();
 addEventListener('resize',syncTables);
 document.querySelectorAll('.content details').forEach(function(d){
  d.addEventListener('toggle',syncTables);
 });
 var LANG_COMMENTS={sql:'--',python:'#',bash:'#',sh:'#',yaml:'#',yml:'#',toml:'#',
  js:'//',javascript:'//',ts:'//',typescript:'//',java:'//',c:'//',cpp:'//',go:'//',rust:'//',json:null,mermaid:null};
 var LANG_KW={
  sql:'CREATE|TABLE|PRIMARY|KEY|UNIQUE|NOT|NULL|DEFAULT|CURRENT_TIMESTAMP|ENGINE|CHARSET|COMMENT|AUTO_INCREMENT|BIGINT|INT|TINYINT|VARCHAR|DATETIME|TIMESTAMP|SELECT|FROM|WHERE|LEFT|RIGHT|INNER|OUTER|JOIN|AND|OR|IS|GROUP|BY|ORDER|INSERT|INTO|VALUES|SET|EXISTS|CASE|WHEN|THEN|ELSE|END|AS|COUNT|SUM|MAX|MIN|DELETE|UPDATE|IFNULL|DISTINCT|LIMIT|ON|IN|DESC|ASC|LIKE|BETWEEN|HAVING|ALTER|DROP|REPLACE|VIEW|INDEX',
  python:'def|class|return|if|elif|else|for|while|import|from|as|with|try|except|finally|raise|lambda|None|True|False|and|or|not|in|is|pass|break|continue|global|yield|async|await',
  bash:'if|then|else|fi|for|while|do|done|case|esac|function|echo|export|local|return|cd|ls|grep|awk|sed|curl|set|source|sudo|npm|pip|git',
  js:'function|return|if|else|for|while|var|let|const|class|extends|new|this|typeof|instanceof|null|undefined|true|false|try|catch|finally|throw|switch|case|break|continue|import|export|from|default|async|await|yield',
  java:'public|private|protected|static|final|void|int|long|boolean|String|class|interface|extends|implements|new|return|if|else|for|while|try|catch|finally|throw|throws|this|super|null|true|false|import|package'};
 LANG_KW.ts=LANG_KW.js;LANG_KW.typescript=LANG_KW.js;LANG_KW.javascript=LANG_KW.js;
 function esc(s){return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
 document.querySelectorAll('pre code').forEach(function(el){
  var cls=el.className||'';var m=cls.match(/language-([a-zA-Z0-9_+-]+)/);
  var lang=m?m[1].toLowerCase():'';
  if(lang==='mermaid')return;
  var t=el.textContent,out='',last=0,mm;
  var parts=[];
  var com=LANG_COMMENTS[lang];
  if(com==='--')parts.push('(-{2,}[^\\n]*)');
  else if(com==='#')parts.push('(#[^\\n]*)');
  else if(com==='//')parts.push('(//[^\\n]*)','(/\\*[\\s\\S]*?\\*/)');
  else if(com===null&&lang==='json')parts.push('("(?:[^"\\\\]|\\\\.)*")(\\s*:)?');
  var str="('(?:[^'\\\\\\n]|\\\\.)*'|\"(?:[^\"\\\\\\n]|\\\\.)*\"|`(?:[^`\\\\]|\\\\.)*`)";
  parts.push(str);
  var kws=LANG_KW[lang];
  if(kws)parts.push('\\b('+kws+')\\b');
  if(!parts.length)return;
  var re=new RegExp(parts.join('|'),'g');
  while((mm=re.exec(t))){
   out+=esc(t.slice(last,mm.index));
   var seg=esc(mm[0]);
   if(mm[1]||mm[2]&&lang==='json')out+='<span class="tok-com">'+seg+'</span>';
   else if(mm[0][0]==="'"||mm[0][0]==='"'||mm[0][0]==='`')out+='<span class="tok-str">'+seg+'</span>';
   else out+='<span class="tok-kw">'+seg+'</span>';
   last=mm.index+mm[0].length;}
  out+=esc(t.slice(last));el.innerHTML=out;});
 totop.addEventListener('click',function(){scrollTo({top:0,behavior:'smooth'});});
})();
"""

JS += r"""
(function(){
 var sources=[].slice.call(document.querySelectorAll('.content img')).filter(function(img){
  return !img.classList.contains('img-missing')&&!img.closest('a,button,[data-no-preview]');
 });
 if(!sources.length)return;
 var viewer=document.createElement('dialog');
 if(typeof viewer.showModal!=='function')return;
 viewer.className='image-viewer';
 viewer.setAttribute('aria-labelledby','iv-title');
 viewer.innerHTML='<div class="iv-toolbar"><div class="iv-title" id="iv-title"></div><div class="iv-controls">'+
  '<button type="button" data-action="out" aria-label="缩小">−</button><output class="iv-scale" aria-label="缩放比例"></output>'+
  '<button type="button" data-action="in" aria-label="放大">＋</button><button type="button" data-action="fit">适应屏幕</button>'+
  '<button type="button" data-action="original">原尺寸</button><button type="button" class="iv-close" data-action="close" autofocus>关闭 ×</button>'+
  '</div></div><div class="iv-stage" aria-label="图片预览，可缩放和拖动"><img class="iv-image" alt="" draggable="false">'+
  '<span class="iv-loading">正在加载图片…</span></div><p class="iv-help">滚轮 / 捏合缩放 · 拖动移动 · Esc 关闭</p>';
 document.body.appendChild(viewer);
 var stage=viewer.querySelector('.iv-stage'),image=viewer.querySelector('.iv-image');
 var title=viewer.querySelector('.iv-title'),scaleLabel=viewer.querySelector('.iv-scale');
 var loading=viewer.querySelector('.iv-loading'),closeButton=viewer.querySelector('.iv-close');
 var scale=1,panX=0,panY=0,mode='fit',origin=null,pointers=new Map();
 function fitScale(){return Math.min(1,Math.max(1,stage.clientWidth-32)/image.naturalWidth,Math.max(1,stage.clientHeight-32)/image.naturalHeight);}
 function render(){
  if(!image.naturalWidth)return;
  var w=image.naturalWidth*scale,h=image.naturalHeight*scale;
  var limitX=Math.max(0,(w-stage.clientWidth)/2+16),limitY=Math.max(0,(h-stage.clientHeight)/2+16);
  panX=Math.max(-limitX,Math.min(limitX,panX));panY=Math.max(-limitY,Math.min(limitY,panY));
  image.style.width=w+'px';image.style.height=h+'px';
  image.style.transform='translate(-50%,-50%) translate('+panX+'px,'+panY+'px)';
  scaleLabel.textContent=Math.round(scale*100)+'%';
 }
 function fit(){if(!image.naturalWidth)return;mode='fit';scale=fitScale();panX=panY=0;render();}
 function zoom(next,x,y){
  if(!image.naturalWidth)return;
  next=Math.max(Math.min(fitScale(),.1),Math.min(4,next));
  var r=stage.getBoundingClientRect();
  var pointX=x===undefined?0:x-r.left-r.width/2,pointY=y===undefined?0:y-r.top-r.height/2;
  var ratio=next/scale;
  panX=pointX-(pointX-panX)*ratio;panY=pointY-(pointY-panY)*ratio;
  scale=next;mode='zoom';render();
 }
 function open(source,button){
  origin=button;mode='fit';panX=panY=0;pointers.clear();loading.hidden=false;
  loading.textContent='正在加载图片…';image.style.visibility='hidden';
  title.textContent=source.alt||'图片预览';image.alt=source.alt;
  document.body.classList.add('image-preview-open');viewer.showModal();closeButton.focus();
  image.src=source.currentSrc||source.src;
  if(image.complete&&image.naturalWidth)ready();
 }
 function ready(){if(!viewer.open)return;loading.hidden=true;image.style.visibility='visible';fit();}
 image.addEventListener('load',ready);
 image.addEventListener('error',function(){loading.textContent='图片加载失败，请关闭后重试';});
 viewer.addEventListener('close',function(){
  document.body.classList.remove('image-preview-open');pointers.clear();stage.classList.remove('dragging');
  if(origin)origin.focus({preventScroll:true});
 });
 viewer.addEventListener('click',function(e){
  if(e.target===viewer){viewer.close();return;}
  var button=e.target.closest('button[data-action]');if(!button)return;
  var action=button.getAttribute('data-action');
  if(action==='close')viewer.close();
  else if(action==='fit')fit();
  else if(action==='original'){scale=1;panX=panY=0;mode='zoom';render();}
  else zoom(scale*(action==='in'?1.25:.8));
 });
 stage.addEventListener('wheel',function(e){
  e.preventDefault();var delta=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?stage.clientHeight:1);
  zoom(scale*Math.exp(-delta*.002),e.clientX,e.clientY);
 },{passive:false});
 stage.addEventListener('pointerdown',function(e){
  if(e.button!==0||!image.naturalWidth)return;
  pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});stage.setPointerCapture(e.pointerId);
  stage.classList.add('dragging');e.preventDefault();
 });
 stage.addEventListener('pointermove',function(e){
  if(!pointers.has(e.pointerId))return;
  var before=Array.from(pointers.values());
  pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});var after=Array.from(pointers.values());
  if(after.length===1){panX+=after[0].x-before[0].x;panY+=after[0].y-before[0].y;mode='zoom';}
  else{
   var oldX=(before[0].x+before[1].x)/2,oldY=(before[0].y+before[1].y)/2;
   var newX=(after[0].x+after[1].x)/2,newY=(after[0].y+after[1].y)/2;
   var oldDistance=Math.hypot(before[0].x-before[1].x,before[0].y-before[1].y);
   var distance=Math.hypot(after[0].x-after[1].x,after[0].y-after[1].y);
   if(oldDistance)zoom(scale*distance/oldDistance,oldX,oldY);
   panX+=newX-oldX;panY+=newY-oldY;
  }
  render();
 });
 function endPointer(e){pointers.delete(e.pointerId);if(!pointers.size)stage.classList.remove('dragging');}
 stage.addEventListener('pointerup',endPointer);stage.addEventListener('pointercancel',endPointer);
 stage.addEventListener('lostpointercapture',endPointer);
 stage.addEventListener('dblclick',function(e){if(scale>fitScale()*1.05)fit();else zoom(1,e.clientX,e.clientY);});
 viewer.addEventListener('keydown',function(e){
  if(e.key==='Tab'){
   var buttons=viewer.querySelectorAll('button'),first=buttons[0],last=buttons[buttons.length-1];
   if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus();}
   else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus();}
  }
  else if(e.key==='+'||e.key==='='){e.preventDefault();zoom(scale*1.25);}
  else if(e.key==='-'){e.preventDefault();zoom(scale*.8);}
  else if(/^Arrow(Left|Right|Up|Down)$/.test(e.key)){
   e.preventDefault();mode='zoom';
   if(e.key==='ArrowLeft')panX+=80;else if(e.key==='ArrowRight')panX-=80;
   else if(e.key==='ArrowUp')panY+=80;else panY-=80;render();
  }
 });
 addEventListener('resize',function(){if(viewer.open){if(mode==='fit')fit();else render();}});
 sources.forEach(function(source){
  var panel=source.closest('.source-panel');
  if(panel){panel.classList.add('viewer-ready');panel.querySelectorAll('.source-controls').forEach(function(control){control.remove();});}
  var wrap=document.createElement('span');wrap.className='image-preview';
  source.parentNode.insertBefore(wrap,source);wrap.appendChild(source);
  var button=document.createElement('button');button.type='button';button.className='image-open';
  button.textContent='查看大图';button.setAttribute('aria-haspopup','dialog');
  button.setAttribute('aria-label','查看大图：'+(source.alt||'图片'));wrap.appendChild(button);
  button.addEventListener('click',function(){open(source,button);});
  source.addEventListener('click',function(){open(source,button);});
 });
})();
"""

HTML_SHELL = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>__CSS__</style>
</head>
<body>
<nav class="sidebar">
  <div class="side-head">
    <div class="row">
      <span class="logo">文</span>
      <span><b>__TITLE__</b><small>__SUBTITLE__</small></span>
    </div>
  </div>
  __TOC__
  __SIDEFOOT__
</nav>
<button id="side-toggle" title="收起侧栏" aria-label="收起 / 展开侧栏">‹</button>
<main class="main"><div class="wrap"><article class="content">
__CHIPS__
__BODY__
<div class="foot">__FOOTER__</div>
</article></div></main>
<button id="totop" title="回到顶部">↑</button>
<script>__JS__</script>
</body>
</html>
"""


def cleanup_paths(paths: list[str], protected: set[pathlib.Path]) -> tuple[list[str], list[tuple[str, str]]]:
    """删除中间产物；HTML、包含 HTML 或受保护输出的目录一律跳过。"""
    protected_paths = {p.resolve() for p in protected} | {
        pathlib.Path(os.path.abspath(p)) for p in protected
    }

    def raise_scan_error(error: OSError) -> None:
        raise error

    removed, skipped = [], []
    for raw in paths:
        p = pathlib.Path(raw).expanduser()
        if not p.exists():
            skipped.append((str(p), "不存在"))
            continue
        resolved = p.resolve()
        absolute = pathlib.Path(os.path.abspath(p))
        if (
            p.suffix.lower() in {".html", ".htm"}
            or resolved in protected_paths
            or absolute in protected_paths
        ):
            skipped.append((str(p), "HTML 产物受保护"))
            continue
        if p.is_dir():
            if any(
                parent in target.parents
                for target in protected_paths
                for parent in (absolute, resolved)
            ):
                skipped.append((str(p), "目录包含受保护的输出文件，未清理"))
                continue
            if p.is_symlink():
                skipped.append((str(p), "符号链接目录，未清理"))
                continue
            try:
                contains_html = any(
                    pathlib.Path(name).suffix.lower() in {".html", ".htm"}
                    for _, _, filenames in os.walk(p, onerror=raise_scan_error)
                    for name in filenames
                )
            except OSError as error:
                skipped.append((str(p), f"目录检查失败，未清理：{error}"))
                continue
            if contains_html:
                skipped.append((str(p), "目录包含 HTML 产物，未清理"))
                continue
            shutil.rmtree(p)
        else:
            p.unlink()
        removed.append(str(p))
    return removed, skipped


def convert(inputs: list[str], args) -> pathlib.Path:
    exts = ensure_deps()
    parts, sources = [], []
    for f in inputs:
        p = pathlib.Path(f).expanduser()
        if not p.is_file():
            sys.exit(f"[doc-to-html] 输入文件不存在: {p}")
        text = p.read_text(encoding="utf-8-sig")
        parts.append(text)
        sources.append(str(p))
    raw = "\n\n---\n\n".join(parts)

    body = md_to_body(raw, exts)
    body = fold_docmeta(body)
    body = enhance_doc_summary(body)
    body = enhance_callouts(body)
    body = enhance_def_lists(body)
    body = enhance_tables(body)
    body = mark_mermaid(body)
    body, toc_entries = assign_heading_ids(body)
    body = link_flow_nodes(body, toc_entries)

    assets_base = pathlib.Path(args.assets_base).expanduser() if args.assets_base else pathlib.Path(inputs[0]).expanduser().resolve().parent
    body = embed_images(body, assets_base, embed=not args.link_images)
    body = enhance_cell_images(body)

    m1 = re.search(r"<h1>(.*?)</h1>", body)
    default_title = html.unescape(re.sub(r"<[^>]+>", "", m1.group(1))).strip() if m1 else pathlib.Path(inputs[0]).stem
    title = args.title or default_title
    subtitle = args.subtitle or "本地文档 · 离线可读"
    toc, sidefoot = build_toc(toc_entries)
    chips = build_chips(sources, raw)
    footer = f"由 doc-to-html · md2html.py 生成 · {datetime.date.today().isoformat()}"
    css = CSS.replace("__ACCENT__", args.accent)

    replacements = {
        "__TITLE__": html.escape(title),
        "__SUBTITLE__": html.escape(subtitle),
        "__CSS__": css,
        "__TOC__": toc,
        "__SIDEFOOT__": sidefoot,
        "__CHIPS__": chips,
        "__BODY__": body,
        "__FOOTER__": html.escape(footer),
        "__JS__": JS,
    }
    page = re.sub(
        r"__(?:TITLE|SUBTITLE|CSS|TOC|SIDEFOOT|CHIPS|BODY|FOOTER|JS)__",
        lambda m: replacements[m.group(0)],
        HTML_SHELL,
    )

    out = pathlib.Path(args.output).expanduser() if args.output else pathlib.Path(inputs[0]).with_suffix(".html")
    out.write_text(page, encoding="utf-8")
    print(f"[doc-to-html] 已生成: {out}  ({out.stat().st_size/1024:.0f} KB, 目录条目 {len(toc_entries)})")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Markdown → 美观的单文件离线 HTML")
    ap.add_argument("inputs", nargs="*", help="输入 .md 文件（可多个，按顺序合并；仅清理中间产物时可省略）")
    ap.add_argument("-o", "--output", help="输出 HTML 路径（默认与输入同名的 .html）")
    ap.add_argument("--title", help="页面标题（默认取第一个 h1 或文件名）")
    ap.add_argument("--subtitle", help="侧栏副标题")
    ap.add_argument("--accent", default="#4f46e5", help="主题色（默认靛蓝 #4f46e5）")
    ap.add_argument("--assets-base", help="相对图片路径的基准目录（默认第一个输入文件所在目录）")
    ap.add_argument("--link-images", action="store_true", help="不内嵌图片，保留相对链接")
    ap.add_argument("--cleanup", nargs="+", metavar="PATH",
                    help="删除指定的中间产物（文件或目录，空格分隔），跳过 HTML 及包含 HTML 的目录；可附在转换命令末尾，或单独执行只做清理")
    args = ap.parse_args()
    if not args.inputs and not args.cleanup:
        ap.error("至少提供输入文件，或用 --cleanup 指定要清理的中间产物")
    out = convert(args.inputs, args) if args.inputs else None
    if args.cleanup:
        protected = {out.absolute(), out.resolve()} if out else set()
        removed, skipped = cleanup_paths(args.cleanup, protected)
        for p in removed:
            print(f"[doc-to-html] 已删除中间产物: {p}")
        for p, why in skipped:
            print(f"[doc-to-html] 跳过: {p}（{why}）")
        print(f"[doc-to-html] 清理完成：删除 {len(removed)} 项，跳过 {len(skipped)} 项")


if __name__ == "__main__":
    main()
