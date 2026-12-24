import argparse
import os
import pathlib
import re
import tempfile
import unittest

from scripts.md2html import (
    assign_heading_ids,
    build_toc,
    convert,
    enhance_callouts,
    enhance_cell_images,
    enhance_def_lists,
    enhance_doc_summary,
    enhance_tables,
    fold_docmeta,
    link_flow_nodes,
    split_adjacent_callouts,
)

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class TableEnhancementTests(unittest.TestCase):
    def test_comparison_table_keeps_short_key_column_nowrap(self):
        md = """# 对比表

| 维度 | 线上对照（默认组） | 实验组 A | 实验组 B |
| --- | --- | --- | --- |
| **参数值** | `线上对照` | `流程引导+隐私保护` | `挽留弹窗优化（新客）` |
| **发力点** | 维持现有线上逻辑 | 明确问诊步骤预期、消除隐私顾虑 | 首次退出强化信任；二次退出发放限时立减 `× 0.98`，单笔 `0.1 ~ 10.00 元` |
| **配置项** | — | OMS 后台控制展示与文案 | 支持自定义 `X`、`Y`、`A~B`、单日与近 7 天频控 |
"""
        with tempfile.TemporaryDirectory(prefix="doc2html-table-") as tmp:
            src = pathlib.Path(tmp) / "in.md"
            out = pathlib.Path(tmp) / "out.html"
            src.write_text(md, encoding="utf-8")
            convert([str(src)], argparse.Namespace(
                output=str(out), title=None, subtitle=None, accent="#4f46e5",
                assets_base=None, link_images=False,
            ))
            page = out.read_text(encoding="utf-8")

        self.assertRegex(page, r'<th[^>]*class="[^"]*\bcol-nowrap\b[^"]*\bcol-fit\b[^"]*"[^>]*>维度</th>')
        self.assertRegex(page, r'<td[^>]*class="[^"]*\bcol-nowrap\b[^"]*\bcol-fit\b[^"]*\bcol-key\b[^"]*"[^>]*><strong>参数值</strong></td>')
        self.assertIn("<code>× 0.98</code>", page)
        self.assertNotIn('<code class="code-long">× 0.98</code>', page)

    def test_config_table_keeps_id_and_action_nowrap_and_marks_long_json(self):
        md = """# 配置表

| ID | Key | Value | 备注 | 操作 |
| --- | --- | --- | --- | --- |
| 20243 | `lowValueUserPopupConfig` | `{"enable":true,"dailyCap":1000,"urlHostArray":["a.example","b.example"]}` | enable: 功能开关，true=开启弹窗+Banner+PUSH全链路；false=关闭全链路 | 编辑 / 删除 |
| 20242 | `AIFunctionConfig` | `{"reportEstimateTip":"预计2分钟左右"}` | — | 编辑 / 删除 |
"""
        with tempfile.TemporaryDirectory(prefix="doc2html-cfg-") as tmp:
            src = pathlib.Path(tmp) / "in.md"
            out = pathlib.Path(tmp) / "out.html"
            src.write_text(md, encoding="utf-8")
            convert([str(src)], argparse.Namespace(
                output=str(out), title=None, subtitle=None, accent="#4f46e5",
                assets_base=None, link_images=False,
            ))
            page = out.read_text(encoding="utf-8")

        self.assertRegex(page, r'<td[^>]*class="[^"]*\bcol-nowrap\b[^"]*\bcol-num\b[^"]*"[^>]*>20243</td>')
        self.assertRegex(page, r'<td[^>]*class="[^"]*\bcol-nowrap\b[^"]*\bcol-fit\b[^"]*"[^>]*>编辑 / 删除</td>')
        self.assertIn('<code class="code-long">{"enable":true,"dailyCap":1000', page)
        self.assertRegex(page, r'<td[^>]*class="[^"]*\bcol-wide\b[^"]*"[^>]*><code class="code-long">')

    def test_wide_funnel_table_sets_sticky_cols_nowrap_labels_and_header_wrap(self):
        md = """# 漏斗表

| 观测时间 | 组别 | 新老客 | 进入/曝光问诊（用药人信息）页面uv | 完成疾病选择uv | 转化率（埋点缺失不准） | 点击“提交并开药/去问诊” | 转化率 | 开方成功uv | 转化率 |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 250214-250221 | 对照组 | 老客 | 71 | 40 | 56.34% | 52 | 73.24% | 51 | 71.83% |
| 250214-250221 | 实验组 | 老客 | 65 | 41 | 63.08% | 42 | 64.62% | 42 | 64.62% |
| 250407-250421（重点实验·红字） | 实验组 | 新客 | 63,950 | 26,077 | 40.78% | 38,344 | 59.96% | 38,128 | 59.62% |
"""
        with tempfile.TemporaryDirectory(prefix="doc2html-wide-") as tmp:
            src = pathlib.Path(tmp) / "in.md"
            out = pathlib.Path(tmp) / "out.html"
            src.write_text(md, encoding="utf-8")
            convert([str(src)], argparse.Namespace(
                output=str(out), title=None, subtitle=None, accent="#4f46e5",
                assets_base=None, link_images=False,
            ))
            page = out.read_text(encoding="utf-8")

        self.assertIn('<table class="tbl-wide">', page)
        self.assertRegex(page, r'<th[^>]*class="[^"]*\bcol-min-sm\b[^"]*\bsticky-col\b[^"]*"[^>]*data-sticky="1">观测时间</th>')
        self.assertRegex(page, r'<th[^>]*class="[^"]*\bcol-nowrap\b[^"]*\bsticky-col\b[^"]*\bsticky-edge\b[^"]*"[^>]*data-sticky="2">组别</th>')
        self.assertRegex(page, r'<td[^>]*class="[^"]*\bcol-nowrap\b[^"]*\bsticky-col\b[^"]*\bsticky-edge\b[^"]*"[^>]*data-sticky="2">对照组</td>')
        self.assertRegex(page, r'<th[^>]*class="[^"]*\bth-wrap\b[^"]*"[^>]*>进入/曝光问诊（用药人信息）页面uv</th>')
        self.assertRegex(page, r'<td[^>]*class="[^"]*\bcol-num\b[^"]*"[^>]*>56\.34%</td>')

    def test_all_short_table_avoids_col_fit_and_merged_tables_stay_untouched(self):
        all_short = "<table><tr><th>次数</th><th>人数</th><th>占比</th></tr><tr><td>1次</td><td>100</td><td>50%</td></tr></table>"
        enhanced = enhance_tables(all_short)
        self.assertIn("col-nowrap", enhanced)
        self.assertNotIn("col-fit", enhanced)

        merged = '<table><tr><th colspan="2">合并</th></tr><tr><td>A</td><td>B</td></tr></table>'
        self.assertEqual(enhance_tables(merged), merged)

    def test_table_image_column_protection_and_cell_img_grid_grouping(self):
        svg_a = '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="480"><rect width="320" height="480" fill="#eef2ff"/></svg>'
        svg_b = '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="480"><rect width="320" height="480" fill="#ecfdf5"/></svg>'
        md = """# 多端对比表

| 页面 | 参考截图 |
| --- | --- |
| 商详页 | ![APP · 商详](a.svg) ![小程序 · 商详](b.svg) |
| 购物车 | ![单图示例](a.svg) |
| 链接图 | <a href="https://example.com"><img src="a.svg" alt="链接A"></a> <a href="https://example.com"><img src="b.svg" alt="链接B"></a> |

| 页面 | 操作行为 | 统一规则与端侧差异 |
| --- | --- | --- |
| 商详页 | 点击加入购物车 | 规则文本<br><br>![APP · 无该品](a.svg)<br>![小程序 · 无该品](b.svg) |
"""
        with tempfile.TemporaryDirectory(prefix="doc2html-cellimg-") as tmp:
            root = pathlib.Path(tmp)
            (root / "a.svg").write_text(svg_a, encoding="utf-8")
            (root / "b.svg").write_text(svg_b, encoding="utf-8")
            src = root / "in.md"
            out = root / "out.html"
            src.write_text(md, encoding="utf-8")
            convert([str(src)], argparse.Namespace(
                output=str(out), title=None, subtitle=None, accent="#4f46e5",
                assets_base=str(root), link_images=False,
            ))
            page = out.read_text(encoding="utf-8")

        # 含图列不能被误判为短值列 col-nowrap / col-fit
        self.assertRegex(page, r'<th(?![^>]*col-nowrap)[^>]*>参考截图</th>')
        self.assertNotRegex(page, r'<th[^>]*\bcol-fit\b[^>]*>参考截图</th>')
        # 双图自动归组为 2 列并排网格并带 alt 图注
        self.assertEqual(page.count('<div class="cell-img-grid">'), 2)
        self.assertIn("<figcaption>APP · 商详</figcaption>", page)
        self.assertIn("<figcaption>小程序 · 商详</figcaption>", page)
        self.assertIn("<figcaption>APP · 无该品</figcaption>", page)
        self.assertIn("<figcaption>小程序 · 无该品</figcaption>", page)
        # 紧邻网格前的多余 <br> 被清理
        self.assertIn('规则文本<div class="cell-img-grid">', page)
        # 单图与带链接图片不归组
        self.assertNotIn("<figcaption>单图示例</figcaption>", page)
        self.assertNotIn("<figcaption>链接A</figcaption>", page)
        # 无 alt 图片不渲染空 figcaption
        no_alt = enhance_cell_images('<table><tr><td><img src="x.png" alt=""> <img src="y.png"></td></tr></table>')
        self.assertIn('<div class="cell-img-grid">', no_alt)
        self.assertNotIn("<figcaption>", no_alt)


class RuleComponentsAndAccentTests(unittest.TestCase):
    def test_function_details_render_as_nested_list(self):
        md = """## 功能规则

- **结果提示**
    - 提交成功后展示「已提交」。
    - 提示文案读取 `通知配置 / 提交结果`。
- **关闭方式**：支持手动关闭提示。
"""
        with tempfile.TemporaryDirectory(prefix="doc2html-rules-") as tmp:
            src = pathlib.Path(tmp) / "in.md"
            out = pathlib.Path(tmp) / "out.html"
            src.write_text(md, encoding="utf-8")
            convert([str(src)], argparse.Namespace(
                output=str(out), title=None, subtitle=None, accent="#4f46e5",
                assets_base=None, link_images=False,
            ))
            page = out.read_text(encoding="utf-8")

        self.assertIn(
            '<li><strong>结果提示</strong><ul>\n'
            '<li>提交成功后展示「已提交」。</li>\n'
            '<li>提示文案读取 <code>通知配置 / 提交结果</code>。</li>\n'
            '</ul>\n</li>\n'
            '<li><strong>关闭方式</strong>：支持手动关闭提示。</li>',
            page,
        )

    def test_callouts_and_raw_quote_rendering(self):
        body = (
            "<blockquote><p>[!IMPORTANT] 核心强约束\n仅新客生效，首笔提交锁定让利。</p></blockquote>\n"
            "<blockquote><p>[!WARNING] 挽留弹窗样式及字段待补充</p></blockquote>\n"
            "<blockquote><p>[!EXAMPLE] 计价算例</p><pre><code>86.97 * 0.98 = 85.23</code></pre></blockquote>\n"
            "<blockquote><p>[!RAW] 原图逐字转写</p><p>原文内容</p></blockquote>\n"
            "<blockquote><p>普通引用保持原样</p></blockquote>"
        )
        out = enhance_callouts(body)
        self.assertIn('<div class="callout important">', out)
        self.assertIn("<span>核心强约束</span>", out)
        self.assertIn('<div class="callout warning">', out)
        self.assertIn("<span>注意 / 边界提醒</span>", out)
        self.assertIn("<p>挽留弹窗样式及字段待补充</p>", out)
        self.assertIn('<div class="callout example">', out)
        self.assertIn('<details class="raw-quote">', out)
        self.assertNotIn("<details class=\"raw-quote\" open", out)
        self.assertIn("<blockquote><p>普通引用保持原样</p></blockquote>", out)

    def test_fold_docmeta_does_not_swallow_leading_callout(self):
        long_callout = "<blockquote><p>[!IMPORTANT] 核心约束\n" + ("重要规则说明" * 150) + "</p></blockquote>"
        self.assertEqual(fold_docmeta(long_callout), long_callout)

        long_meta = "<blockquote><p>版本 v1：" + ("修订记录说明" * 150) + "</p></blockquote>"
        self.assertIn('<details class="docmeta">', fold_docmeta(long_meta))

    def test_def_list_cards_and_pipe_inside_code(self):
        dl_html = (
            "<dl>"
            "<dt><code>X</code> 优惠时效 | 默认 <code>60 mins</code></dt>"
            "<dd>有效期内任意订单可叠加让利。</dd>"
            "<dt><code>a | b</code> 逻辑条件 ｜ 默认 <code>true</code></dt>"
            "<dd>代码内管道符不应被错误拆分。</dd>"
            "</dl>"
        )
        out = enhance_def_lists(dl_html)
        self.assertIn('<dl class="def-cards def-stack">', out)
        self.assertNotIn("def-grid-2", out)
        self.assertIn('<span class="def-term"><code>X</code> 优惠时效</span><span class="def-meta">默认 <code>60 mins</code></span>', out)
        self.assertIn('<span class="def-term"><code>a | b</code> 逻辑条件</span><span class="def-meta">默认 <code>true</code></span>', out)

    def test_h4_inherits_floor_color_without_entering_toc(self):
        body = "<h2>楼层一</h2><h3>子节</h3><h4>微层级</h4><h2>楼层二</h2><h4>第二层小节</h4>"
        out, entries = assign_heading_ids(body)
        self.assertIn('<h4 class="fl-1">微层级</h4>', out)
        self.assertIn('<h4 class="fl-2">第二层小节</h4>', out)
        self.assertEqual([(lvl, sid, lbl) for lvl, sid, lbl, _ in entries], [
            (2, "sec-0", "楼层一"),
            (3, "sec-1", "子节"),
            (2, "sec-2", "楼层二"),
        ])

    def test_accent_is_applied_and_body_tokens_are_not_corrupted(self):
        md = """# 主题色与占位符安全测试

正文包含字面量 `__ACCENT__`、`__FOOTER__` 与 `__JS__` 应原样保留。

## 规则区块

#### 1. 参数定义

`X` 优惠时效 | 默认 `60 mins`
: 设定时效内的任一订单可叠加让利。

`Y` 让利额度 | 默认 `0.98`
: 仅针对商品叠加，不叠加运费。

> [!IMPORTANT] 核心约束
> 仅新客生效。
"""
        with tempfile.TemporaryDirectory(prefix="doc2html-accent-") as tmp:
            src = pathlib.Path(tmp) / "in.md"
            out = pathlib.Path(tmp) / "out.html"
            src.write_text(md, encoding="utf-8")
            convert([str(src)], argparse.Namespace(
                output=str(out), title=None, subtitle=None, accent="#0e7a4e",
                assets_base=None, link_images=False,
            ))
            page = out.read_text(encoding="utf-8")

        self.assertIn("--accent:#0e7a4e;", page)
        self.assertNotIn("--accent:__ACCENT__;", page)
        self.assertIn("<code>__ACCENT__</code>", page)
        self.assertIn("<code>__FOOTER__</code>", page)
        self.assertIn("<code>__JS__</code>", page)
        self.assertIn('<dl class="def-cards def-stack">', page)
        self.assertNotIn("def-grid-2", page)
        self.assertIn('<div class="callout important">', page)
        self.assertIn('<h4 class="fl-1">1. 参数定义</h4>', page)

    def test_toc_ordered_numbering_and_prefix_deduplication(self):
        body = (
            "<h2>1. 需求简述</h2>"
            "<h3>功能概述</h3>"
            "<h2>方案设计</h2>"
            "<h3>2.1 数据库变更</h3>"
            "<h3>接口约定</h3>"
            "<h2>12 月灰度节奏</h2>"
        )
        out, entries = assign_heading_ids(body)
        toc, _ = build_toc(entries)

        self.assertIn('<span class="fl-badge">01</span>需求简述</h2>', out)
        self.assertNotIn("01</span>1.", out)
        self.assertIn('<h3 id="sec-1" class="fl-1 has-num"><span class="sub-num">1.1</span>功能概述</h3>', out)
        self.assertIn('<h3 id="sec-3" class="fl-2 has-num"><span class="sub-num">2.1</span>数据库变更</h3>', out)
        self.assertNotIn("2.1</span>2.1", out)
        self.assertIn('<h3 id="sec-4" class="fl-2 has-num"><span class="sub-num">2.2</span>接口约定</h3>', out)
        self.assertIn('<span class="fl-badge">03</span>12 月灰度节奏</h2>', out)

        self.assertIn('<span class="tnum">01</span><span class="lbl">需求简述</span>', toc)
        self.assertIn('<span class="tnum">1.1</span><span class="lbl">功能概述</span>', toc)
        self.assertIn('<span class="tnum">02</span><span class="lbl">方案设计</span>', toc)
        self.assertIn('<span class="tnum">2.1</span><span class="lbl">数据库变更</span>', toc)
        self.assertIn('<span class="tnum">2.2</span><span class="lbl">接口约定</span>', toc)
        self.assertIn('<span class="tnum">03</span><span class="lbl">12 月灰度节奏</span>', toc)

    def test_adjacent_callouts_split_flow_links_and_doc_summary(self):
        md = """# 问诊转化方案

> **原始素材**：`demo.png`  
> **核心目标**：验证 AB 分流对转化率的影响

> [!FLOW] 方案主链路
> - 01 AB 分流 -> 02 实验组 A
> - 01 AB 分流 -> 03 实验组 B

## AB 分流

> [!IMPORTANT] 约束
> 仅新客生效。

> [!EXAMPLE] 算例
> 86.97 × 0.98 = 85.23

> [!RAW] 原图备查
> 原文内容

## 实验组 A

## 实验组 B
"""
        with tempfile.TemporaryDirectory(prefix="doc2html-flow-") as tmp:
            src = pathlib.Path(tmp) / "in.md"
            out = pathlib.Path(tmp) / "out.html"
            src.write_text(md, encoding="utf-8")
            convert([str(src)], argparse.Namespace(
                output=str(out), title=None, subtitle=None, accent="#4f46e5",
                assets_base=None, link_images=False,
            ))
            page = out.read_text(encoding="utf-8")

        self.assertIn('<div class="doc-summary">', page)
        self.assertIn('<span class="ds-k">原始素材</span>', page)
        self.assertIn('<div class="flow-card">', page)
        self.assertIn('<a class="flow-node flow-link fl-1" href="#sec-0"><span class="fn-num">01</span><span class="fn-txt">AB 分流</span></a>', page)
        self.assertIn('<a class="flow-node flow-link fl-2" href="#sec-1"><span class="fn-num">02</span><span class="fn-txt">实验组 A</span></a>', page)
        self.assertIn('<a class="flow-node flow-link fl-3" href="#sec-2"><span class="fn-num">03</span><span class="fn-txt">实验组 B</span></a>', page)
        self.assertIn('<div class="callout important">', page)
        self.assertIn('<div class="callout example">', page)
        self.assertIn('<details class="raw-quote">', page)
        self.assertNotIn("[!EXAMPLE]", page)
        self.assertNotIn("[!RAW]", page)

    def test_split_adjacent_callouts_ignores_fenced_code(self):
        src = "```md\n> a\n\n> [!NOTE] keep\n```\n"
        self.assertEqual(split_adjacent_callouts(src), src)
        self.assertNotIn("doc-summary", enhance_doc_summary("<blockquote><p>普通引用</p></blockquote>"))
        self.assertEqual(link_flow_nodes("<p>plain</p>", []), "<p>plain</p>")


@unittest.skipIf(sync_playwright is None, "Browser layout checks require Playwright")
class BrowserTableLayoutTests(unittest.TestCase):
    def test_short_columns_render_on_a_single_line(self):
        md = """# 浏览器表格布局校验

## 对比表

| 维度 | 线上对照（默认组） | 实验组 A：流程引导 + 隐私保护 | 实验组 B：挽留弹窗优化（仅新客） |
| --- | --- | --- | --- |
| **参数值** | `线上对照` | `流程引导+隐私保护` | `挽留弹窗优化（新客）` |
| **发力点** | 维持现有线上逻辑 | 明确问诊步骤预期、消除填写真实身份与疾病信息的隐私顾虑 | 对高流失新客分层挽留：首次退出强化利益与专业信任；二次退出发放限时立减现金让利 |

## 宽表

| 观测时间 | 组别 | 新老客 | 进入/曝光问诊（用药人信息）页面uv | 完成疾病选择uv | 转化率（埋点缺失不准） | 点击“提交并开药/去问诊” | 转化率 | 开方成功uv | 转化率 |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 250214-250221 | 对照组 | 老客 | 71 | 40 | 56.34% | 52 | 73.24% | 51 | 71.83% |
| 250214-250221 | 实验组 | 新客 | 28,548 | 15,410 | 53.98% | 15,033 | 52.66% | 14,918 | 52.26% |
"""
        with tempfile.TemporaryDirectory(prefix="doc2html-pw-layout-") as tmp:
            src = pathlib.Path(tmp) / "in.md"
            out = pathlib.Path(tmp) / "out.html"
            src.write_text(md, encoding="utf-8")
            convert([str(src)], argparse.Namespace(
                output=str(out), title=None, subtitle=None, accent="#0e7a4e",
                assets_base=None, link_images=False,
            ))
            with sync_playwright() as p:
                executable = os.environ.get("DOC2HTML_TEST_BROWSER")
                try:
                    browser = p.chromium.launch(
                        headless=True, **({"executable_path": executable} if executable else {})
                    )
                except Exception as error:
                    raise unittest.SkipTest(f"Chromium unavailable: {error}")
                try:
                    page = browser.new_page(viewport={"width": 1440, "height": 900})
                    page.goto(out.as_uri(), wait_until="load")
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                    heights = page.evaluate("""() => {
                        const cells = Array.from(document.querySelectorAll('td.col-nowrap'));
                        return cells.map(el => ({
                            text: el.textContent.trim(),
                            height: el.getBoundingClientRect().height,
                            lineHeight: parseFloat(getComputedStyle(el).lineHeight)
                        }));
                    }""")
                    self.assertTrue(len(heights) >= 4)
                    for item in heights:
                        # Single line + top/bottom padding (~16-18px) stays well under 2 lines + padding
                        self.assertLess(item["height"], item["lineHeight"] * 1.9 + 18, item)
                finally:
                    browser.close()

    def test_cell_image_grid_renders_side_by_side_and_opens_viewer(self):
        svg_a = '<svg xmlns="http://www.w3.org/2000/svg" width="360" height="600"><rect width="360" height="600" fill="#dbeafe"/></svg>'
        svg_b = '<svg xmlns="http://www.w3.org/2000/svg" width="360" height="600"><rect width="360" height="600" fill="#dcfce7"/></svg>'
        md = """# 表格并排图浏览器校验

| 页面 | 操作行为 | 统一规则与端侧差异 |
| --- | --- | --- |
| 商详页 | 点击加入购物车 | 规则文本<br><br>![APP · 商详页](a.svg) ![小程序 · 商详页](b.svg) |
"""
        with tempfile.TemporaryDirectory(prefix="doc2html-pw-cellimg-") as tmp:
            root = pathlib.Path(tmp)
            (root / "a.svg").write_text(svg_a, encoding="utf-8")
            (root / "b.svg").write_text(svg_b, encoding="utf-8")
            src = root / "in.md"
            out = root / "out.html"
            src.write_text(md, encoding="utf-8")
            convert([str(src)], argparse.Namespace(
                output=str(out), title=None, subtitle=None, accent="#4f46e5",
                assets_base=str(root), link_images=False,
            ))
            with sync_playwright() as p:
                executable = os.environ.get("DOC2HTML_TEST_BROWSER")
                try:
                    browser = p.chromium.launch(
                        headless=True, **({"executable_path": executable} if executable else {})
                    )
                except Exception as error:
                    raise unittest.SkipTest(f"Chromium unavailable: {error}")
                try:
                    page = browser.new_page(viewport={"width": 1440, "height": 900})
                    page.goto(out.as_uri(), wait_until="load")
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                    boxes = page.evaluate("""() => {
                        return Array.from(document.querySelectorAll('.cell-img')).map(el => {
                            const r = el.getBoundingClientRect();
                            return {x: r.x, y: r.y, w: r.width, h: r.height};
                        });
                    }""")
                    self.assertEqual(len(boxes), 2)
                    # 两张图同一行并排呈现
                    self.assertAlmostEqual(boxes[0]["y"], boxes[1]["y"], delta=2)
                    self.assertGreater(boxes[1]["x"], boxes[0]["x"] + boxes[0]["w"] - 1)
                    # 点击查看大图可正常打开独立预览并显示端标标题
                    page.locator(".cell-img .image-open").first.click()
                    page.wait_for_function("document.querySelector('.image-viewer').open")
                    self.assertEqual(page.locator("#iv-title").text_content(), "APP · 商详页")
                    page.keyboard.press("Escape")
                    # 窄屏下自动折为单列且无横向溢出
                    page.set_viewport_size({"width": 390, "height": 844})
                    mobile_boxes = page.evaluate("""() => {
                        return Array.from(document.querySelectorAll('.cell-img')).map(el => {
                            const r = el.getBoundingClientRect();
                            return {x: r.x, y: r.y, w: r.width, h: r.height};
                        });
                    }""")
                    self.assertGreater(mobile_boxes[1]["y"], mobile_boxes[0]["y"] + mobile_boxes[0]["h"] - 1)
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                    # 打印模式下取消表内缩略图 max-height 限制
                    page.emulate_media(media="print")
                    self.assertEqual(
                        page.locator(".cell-img img").first.evaluate("el => getComputedStyle(el).maxHeight"),
                        "none",
                    )
                finally:
                    browser.close()


if __name__ == "__main__":
    unittest.main()
