"""Static, offline extraction of user-selected specifications."""

import hashlib
import io
import os
import re
import struct
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET


class SpecError(ValueError):
    pass


TEXT_SUFFIXES = {".md", ".markdown", ".html", ".htm", ".txt"}
DOCX_SUFFIXES = {".docx"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
SUPPORTED_SUFFIXES = TEXT_SUFFIXES | DOCX_SUFFIXES | IMAGE_SUFFIXES
MAX_DOCX_XML_BYTES = 50 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def line_locator(start, end):
    return f"L{start}" if start == end else f"L{start}-L{end}"


class Blocks:
    def __init__(self, source_id):
        self.source_id = source_id
        self.items = []
        self.headings = []
        self.warnings = []

    def add(self, kind, text, start, end, level=None, locator=None, **extras):
        text = text.strip()
        if not text:
            return
        if level is not None:
            self.headings = self.headings[:level - 1]
            while len(self.headings) < level - 1:
                self.headings.append("")
            self.headings.append(text)
        block = {
            "id": f"{self.source_id}-B{len(self.items) + 1:04d}",
            "kind": kind,
            "locator": locator if locator is not None else line_locator(start, end),
            "heading": [h for h in self.headings if h],
            "text": text,
        }
        block.update({k: v for k, v in extras.items() if v})
        self.items.append(block)

    def warn(self, message, locator):
        loc = f"L{locator}" if isinstance(locator, int) else str(locator)
        self.warnings.append({"source_id": self.source_id, "locator": loc, "message": message})


def is_table_separator(line):
    if "|" not in line:
        return False
    cells = line.strip().strip("|").split("|")
    return bool(cells) and all(re.fullmatch(r"\s*:?-{3,}:?\s*", cell) for cell in cells)


def markdown_blocks(text, source_id):
    result = Blocks(source_id)
    lines = text.splitlines()
    i = 0
    heading_re = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*$")
    fence_re = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        start = i
        heading = heading_re.match(lines[i])
        fence = fence_re.match(lines[i])
        if heading:
            title = re.sub(r"[ \t]+#+[ \t]*$", "", heading[2])
            result.add("heading", title, i + 1, i + 1, level=len(heading[1]))
            i += 1
            continue
        if fence:
            i += 1
            closing = re.compile(r"^ {0,3}" + re.escape(fence[1][0]) + "{" + str(len(fence[1])) + r",}\s*$")
            while i < len(lines) and not closing.match(lines[i]):
                i += 1
            if i < len(lines):
                i += 1
            else:
                result.warn("Unclosed fenced code block; inspect the source.", start + 1)
            result.add("code", "\n".join(lines[start:i]), start + 1, i)
            continue
        if i + 1 < len(lines) and re.fullmatch(r" {0,3}(=+|-+)\s*", lines[i + 1]):
            level = 1 if lines[i + 1].lstrip().startswith("=") else 2
            result.add("heading", lines[i], i + 1, i + 2, level=level)
            i += 2
            continue
        table = i + 1 < len(lines) and is_table_separator(lines[i + 1])
        kind = "table" if table else ("list" if re.match(r"\s*(?:[-+*]|\d+[.)])\s+", lines[i]) else "paragraph")
        i += 1
        while i < len(lines) and lines[i].strip():
            if heading_re.match(lines[i]) or fence_re.match(lines[i]):
                break
            if not table and i + 1 < len(lines) and is_table_separator(lines[i + 1]):
                break
            i += 1
        block_text = "\n".join(lines[start:i])
        result.add(kind, block_text, start + 1, i)
        if re.search(r"!\[|<\s*(?:img|svg|canvas)\b", block_text, re.I):
            result.warn("Visual material is referenced; inspect it before claiming coverage.", start + 1)
        if re.search(r"<\s*(?:script|iframe)\b", block_text, re.I):
            result.warn("Embedded active content is retained as text and was not executed.", start + 1)
    return result


def text_blocks(text, source_id):
    result = Blocks(source_id)
    lines = text.splitlines()
    i = 0
    list_re = re.compile(r"^\s*(?:[-+*•·]|\d+[.)、])\s+")
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        start = i
        kind = "list" if list_re.match(lines[i]) else "paragraph"
        i += 1
        while i < len(lines) and lines[i].strip():
            i += 1
        result.add(kind, "\n".join(lines[start:i]), start + 1, i)
    return result


VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
IGNORED_TAGS = {"script", "style", "nav", "noscript", "template", "head"}
BLOCK_TAGS = {"p": "paragraph", "pre": "code", "table": "table", "ul": "list", "ol": "list", "blockquote": "quote", "svg": "diagram", "canvas": "diagram"}
BLOCK_TAGS.update({f"h{i}": "heading" for i in range(1, 7)})
BOUNDARIES = {"div", "section", "article", "main", "body", "header", "footer", "figure", "hr"}


def hidden(tag, attrs):
    attrs = dict(attrs)
    return (
        tag in IGNORED_TAGS or "hidden" in attrs
        or (attrs.get("aria-hidden") or "").lower() == "true"
        or bool(re.search(r"(?:display\s*:\s*none|visibility\s*:\s*hidden)", attrs.get("style") or "", re.I))
        or "fl-badge" in (attrs.get("class") or "").split()
    )


class RootProbe(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.roots = set()

    def handle_starttag(self, tag, attrs):
        skip = (self.stack[-1][1] if self.stack else False) or hidden(tag, attrs)
        if not skip and tag in {"article", "main", "body"}:
            self.roots.add(tag)
        if tag not in VOID_TAGS:
            self.stack.append((tag, skip))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break


class HTMLBlocks(HTMLParser):
    def __init__(self, source_id, root):
        super().__init__(convert_charrefs=True)
        self.result = Blocks(source_id)
        self.root = root
        self.stack = []
        self.capture = None
        self.fallback = None

    def active(self):
        return (not self.stack or not self.stack[-1]["skip"]) and (
            self.root is None or any(frame["tag"] == self.root for frame in self.stack)
        )

    def current(self):
        if self.capture is not None:
            return self.capture
        if self.fallback is None:
            self.fallback = {"kind": "paragraph", "start": self.getpos()[0], "parts": [], "images": [], "links": []}
        return self.fallback

    def finish(self, which):
        block = getattr(self, which)
        if block is None:
            return
        text = "".join(block["parts"])
        if block["kind"] != "code":
            normalized = []
            for line in text.splitlines():
                if not line.strip():
                    continue
                indent = len(line) - len(line.lstrip())
                value = " ".join(line.split())
                if block["kind"] == "list" and re.match(r"(?:-|\d+\.)\s", value):
                    value = " " * indent + value
                normalized.append(value)
            text = "\n".join(normalized)
        self.result.add(
            block["kind"], text, block["start"], self.getpos()[0],
            level=block.get("level"), images=block["images"], links=block["links"],
        )
        setattr(self, which, None)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        skip = (self.stack[-1]["skip"] if self.stack else False) or hidden(tag, attrs.items())
        if tag not in VOID_TAGS:
            self.stack.append({"tag": tag, "skip": skip, "items": 0})
        if skip or not self.active():
            return
        if tag in BLOCK_TAGS and self.capture is None:
            self.finish("fallback")
            self.capture = {
                "kind": BLOCK_TAGS[tag], "start": self.getpos()[0], "depth": len(self.stack),
                "parts": [], "images": [], "links": [],
            }
            if tag.startswith("h") and len(tag) == 2 and tag[1].isdigit():
                self.capture["level"] = int(tag[1])
        elif tag in BOUNDARIES and self.capture is None:
            self.finish("fallback")
        if tag == "img":
            block = self.current()
            src = attrs.get("src") or ""
            alt = attrs.get("alt") or "无替代文字"
            block["parts"].append(f"[图片：{alt}]")
            block["images"].append({"src": "(embedded)" if src.startswith("data:") else src, "alt": alt})
            self.result.warn("Image text was not transcribed; inspect the original visual.", self.getpos()[0])
        elif tag in {"svg", "canvas"}:
            self.current()["parts"].append(f"[{tag}：需查看原文视觉内容]\n")
            self.result.warn("Diagram needs visual review; extracted text may be incomplete.", self.getpos()[0])
        elif tag in {"iframe", "object", "embed"}:
            self.current()["parts"].append(f"[{tag}：嵌入内容未加载]\n")
            reference = attrs.get("src") or attrs.get("data")
            if reference and not reference.startswith("data:"):
                self.current()["links"].append(reference)
            self.result.warn("Embedded content was not loaded; review a static local export.", self.getpos()[0])
        elif tag == "a" and attrs.get("href"):
            self.current()["links"].append(attrs["href"])
        elif tag == "br":
            self.current()["parts"].append("\n")
        elif tag == "li":
            parents = [frame for frame in self.stack if frame["tag"] in {"ul", "ol"}]
            if parents:
                parents[-1]["items"] += 1
                prefix = f"{parents[-1]['items']}." if parents[-1]["tag"] == "ol" else "-"
                self.current()["parts"].append("\n" + "  " * (len(parents) - 1) + prefix + " ")
        elif tag == "tr":
            self.current()["parts"].append("\n|")
        elif tag in {"td", "th"}:
            spans = [f"{key}={attrs[key]}" for key in ("rowspan", "colspan") if attrs.get(key, "1") != "1"]
            if spans:
                self.current()["parts"].append(" [" + ", ".join(spans) + "] ")
                self.result.warn("Merged table cells retain span markers; verify row and column relationships.", self.getpos()[0])
        elif tag == "p" and self.capture is not None and self.capture["depth"] < len(self.stack):
            parts = self.current()["parts"]
            if not parts or not re.search(r"(?:-|\d+\.)\s*$", parts[-1]):
                parts.append("\n")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        index = next((i for i in range(len(self.stack) - 1, -1, -1) if self.stack[i]["tag"] == tag), None)
        if index is None:
            return
        if self.active():
            if tag in {"td", "th"}:
                self.current()["parts"].append(" |")
            if self.capture is not None and self.capture["depth"] >= index + 1:
                self.finish("capture")
            if self.capture is None and tag in BOUNDARIES:
                self.finish("fallback")
        del self.stack[index:]

    def handle_data(self, data):
        if self.active() and (data.strip() or self.capture is not None):
            self.current()["parts"].append(data)

    def complete(self):
        self.finish("capture")
        self.finish("fallback")
        return self.result


def html_blocks(text, source_id):
    probe = RootProbe()
    probe.feed(text)
    root = next((tag for tag in ("article", "main", "body") if tag in probe.roots), None)
    parser = HTMLBlocks(source_id, root)
    parser.feed(text)
    parser.close()
    return parser.complete()


def _local_name(tag):
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _attr_value(element, name):
    for key, value in element.attrib.items():
        if _local_name(key) == name:
            return value
    return None


def _read_zip_xml(archive, member):
    info = archive.getinfo(member)
    if info.file_size > MAX_DOCX_XML_BYTES:
        raise SpecError(f"DOCX entry exceeds safety limit: {member}")
    raw = archive.read(info)
    if len(raw) > MAX_DOCX_XML_BYTES:
        raise SpecError(f"DOCX entry exceeds safety limit: {member}")
    return ET.fromstring(raw)


def _heading_level_from_name(name):
    if not name:
        return None
    cleaned = name.strip().lower()
    if cleaned in {"title", "标题"}:
        return 1
    match = re.match(r"^(?:heading|标题)\s*([1-6])$", cleaned)
    return int(match.group(1)) if match else None


def _docx_style_levels(archive):
    levels = {}
    if "word/styles.xml" not in archive.namelist():
        return levels
    root = _read_zip_xml(archive, "word/styles.xml")
    for style in root.iter():
        if _local_name(style.tag) != "style":
            continue
        style_id = _attr_value(style, "styleId")
        if not style_id:
            continue
        level = _heading_level_from_name(style_id)
        for child in style:
            local = _local_name(child.tag)
            if local == "name" and level is None:
                level = _heading_level_from_name(_attr_value(child, "val"))
            elif local == "pPr":
                for prop in child:
                    if _local_name(prop.tag) == "outlineLvl":
                        val = _attr_value(prop, "val")
                        if val is not None and val.isdigit():
                            parsed = int(val) + 1
                            if 1 <= parsed <= 6:
                                level = parsed
        if level is not None:
            levels[style_id] = level
    return levels


def _docx_paragraph_text(paragraph):
    parts = []
    images = []
    for elem in paragraph.iter():
        local = _local_name(elem.tag)
        if local == "t" and elem.text:
            parts.append(elem.text)
        elif local == "tab":
            parts.append("\t")
        elif local in {"br", "cr"}:
            parts.append("\n")
        elif local in {"drawing", "pict"}:
            alt = None
            for sub in elem.iter():
                if _local_name(sub.tag) == "docPr":
                    alt = (_attr_value(sub, "descr") or _attr_value(sub, "title") or _attr_value(sub, "name") or "").strip()
                    if alt:
                        break
            label = alt or "Word内嵌图片"
            parts.append(f"[图片：{label}]")
            images.append({"src": "(embedded)", "alt": label})
    text = "".join(parts)
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    return "\n".join(lines), images


def _docx_paragraph_meta(paragraph, style_levels):
    level = None
    is_list = False
    for child in paragraph:
        if _local_name(child.tag) != "pPr":
            continue
        for prop in child:
            local = _local_name(prop.tag)
            if local == "pStyle":
                style_id = _attr_value(prop, "val")
                level = style_levels.get(style_id) or _heading_level_from_name(style_id)
            elif local == "outlineLvl":
                val = _attr_value(prop, "val")
                if val is not None and val.isdigit():
                    parsed = int(val) + 1
                    if 1 <= parsed <= 6:
                        level = parsed
            elif local == "numPr":
                is_list = True
    return level, is_list


def docx_blocks(raw_bytes, source_id):
    result = Blocks(source_id)
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as archive:
            if "word/document.xml" not in archive.namelist():
                raise SpecError("Invalid DOCX file: missing word/document.xml")
            style_levels = _docx_style_levels(archive)
            document = _read_zip_xml(archive, "word/document.xml")
    except (zipfile.BadZipFile, ET.ParseError, KeyError) as error:
        raise SpecError(f"Failed to parse DOCX file: {error}") from error

    body = next((elem for elem in document.iter() if _local_name(elem.tag) == "body"), None)
    if body is None:
        return result

    element_index = 0
    pending_list = None

    def flush_list():
        nonlocal pending_list
        if pending_list is None:
            return
        start, end, items, images = pending_list
        loc = f"P{start}" if start == end else f"P{start}-P{end}"
        result.add("list", "\n".join(items), start, end, locator=loc, images=images)
        pending_list = None

    for child in body:
        local = _local_name(child.tag)
        if local == "p":
            element_index += 1
            text, images = _docx_paragraph_text(child)
            if not text:
                continue
            level, is_list = _docx_paragraph_meta(child, style_levels)
            if images:
                result.warn("Embedded image in Word document was not transcribed; inspect the original visual.", f"P{element_index}")
            if level is not None:
                flush_list()
                result.add("heading", text, element_index, element_index, level=level, locator=f"P{element_index}", images=images)
            elif is_list:
                item_line = "- " + text.replace("\n", "\n  ")
                if pending_list is None:
                    pending_list = [element_index, element_index, [item_line], list(images)]
                else:
                    pending_list[1] = element_index
                    pending_list[2].append(item_line)
                    pending_list[3].extend(images)
            else:
                flush_list()
                result.add("paragraph", text, element_index, element_index, locator=f"P{element_index}", images=images)
        elif local == "tbl":
            flush_list()
            element_index += 1
            loc = f"T{element_index}"
            rows = []
            merged = False
            table_images = []
            for row in child:
                if _local_name(row.tag) != "tr":
                    continue
                cells = []
                for cell in row:
                    if _local_name(cell.tag) != "tc":
                        continue
                    spans = []
                    for tc_child in cell:
                        if _local_name(tc_child.tag) == "tcPr":
                            for prop in tc_child:
                                prop_name = _local_name(prop.tag)
                                if prop_name == "gridSpan":
                                    val = _attr_value(prop, "val")
                                    if val and val != "1":
                                        spans.append(f"colspan={val}")
                                elif prop_name == "vMerge":
                                    val = _attr_value(prop, "val") or "continue"
                                    spans.append(f"vMerge={val}")
                    cell_parts = []
                    for tc_child in cell:
                        if _local_name(tc_child.tag) == "p":
                            p_text, p_images = _docx_paragraph_text(tc_child)
                            if p_text:
                                cell_parts.append(p_text)
                            table_images.extend(p_images)
                    prefix = ("[" + ", ".join(spans) + "] ") if spans else ""
                    if spans:
                        merged = True
                    cells.append((prefix + " ".join(cell_parts)).strip().replace("|", "\\|"))
                if cells:
                    rows.append("| " + " | ".join(cells) + " |")
            if merged:
                result.warn("Merged table cells in Word document retain span markers; verify row and column relationships.", loc)
            if table_images:
                result.warn("Embedded image in Word table was not transcribed; inspect the original visual.", loc)
            if rows:
                result.add("table", "\n".join(rows), element_index, element_index, locator=loc, images=table_images)
    flush_list()
    return result


def image_dimensions(raw_bytes, suffix):
    try:
        if suffix == ".png" and len(raw_bytes) >= 24 and raw_bytes[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", raw_bytes[16:24])
        if suffix in {".jpg", ".jpeg"} and raw_bytes[:2] == b"\xff\xd8":
            i = 2
            while i + 9 < len(raw_bytes):
                if raw_bytes[i] != 0xFF:
                    i += 1
                    continue
                while i < len(raw_bytes) and raw_bytes[i] == 0xFF:
                    i += 1
                if i >= len(raw_bytes):
                    break
                marker = raw_bytes[i]
                i += 1
                if marker in {0xD8, 0xD9, 0x01} or 0xD0 <= marker <= 0xD7:
                    continue
                if i + 2 > len(raw_bytes):
                    break
                seg_len = struct.unpack(">H", raw_bytes[i:i + 2])[0]
                if seg_len < 2 or i + seg_len > len(raw_bytes):
                    break
                if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF} and seg_len >= 7:
                    height, width = struct.unpack(">HH", raw_bytes[i + 3:i + 7])
                    return (width, height)
                i += seg_len
        if suffix == ".webp" and len(raw_bytes) >= 30 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP":
            chunk = raw_bytes[12:16]
            if chunk == b"VP8X" and len(raw_bytes) >= 30:
                width = 1 + int.from_bytes(raw_bytes[24:27], "little")
                height = 1 + int.from_bytes(raw_bytes[27:30], "little")
                return (width, height)
            if chunk == b"VP8 " and len(raw_bytes) >= 30 and raw_bytes[23:26] == b"\x9d\x01\x2a":
                width, height = struct.unpack("<HH", raw_bytes[26:30])
                return (width & 0x3FFF, height & 0x3FFF)
            if chunk == b"VP8L" and len(raw_bytes) >= 25 and raw_bytes[20] == 0x2F:
                bits = struct.unpack("<I", raw_bytes[21:25])[0]
                return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
    except (struct.error, IndexError, ValueError):
        return None
    return None


def image_blocks(raw_bytes, filename, suffix, source_id):
    if not raw_bytes:
        raise SpecError(f"Empty image file: {filename}")
    result = Blocks(source_id)
    dims = image_dimensions(raw_bytes, suffix)
    size_note = f"（{dims[0]}x{dims[1]}）" if dims else ""
    result.add(
        "visual",
        f"[图片需求：{filename}{size_note}，需结合原图视觉内容分析]",
        1, 1, locator="IMG", images=[{"src": filename, "alt": filename}],
    )
    result.warn("Visual specification image was not transcribed automatically; inspect the original image directly.", "IMG")
    return result


def extract_sources(paths, evidence_dir):
    result = {"schema_version": 1, "sources": [], "warnings": []}
    seen = set()
    for index, value in enumerate(paths, 1):
        path = Path(value).expanduser().resolve()
        if path in seen:
            raise SpecError(f"Duplicate input file: {path}")
        seen.add(path)
        suffix = path.suffix.lower()
        if suffix not in SUPPORTED_SUFFIXES:
            raise SpecError(f"Unsupported input extension: {path.name}")
        raw = path.read_bytes()
        source_id = f"SRC-{index:03d}"
        if suffix in DOCX_SUFFIXES:
            fmt = "docx"
            blocks = docx_blocks(raw, source_id)
        elif suffix in IMAGE_SUFFIXES:
            fmt = "image"
            blocks = image_blocks(raw, path.name, suffix, source_id)
        else:
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError as error:
                raise SpecError(f"Input must be UTF-8: {path.name}") from error
            if suffix in {".html", ".htm"}:
                fmt = "html"
                blocks = html_blocks(text, source_id)
            elif suffix == ".txt":
                fmt = "text"
                blocks = text_blocks(text, source_id)
            else:
                fmt = "markdown"
                blocks = markdown_blocks(text, source_id)
        if not blocks.items:
            raise SpecError(f"No readable content in {path.name}; provide a static text export if the page requires JavaScript.")
        result["sources"].append({
            "id": source_id, "path": os.path.relpath(path, Path(evidence_dir).resolve()),
            "sha256": digest(raw), "format": fmt, "blocks": blocks.items,
        })
        result["warnings"].extend(blocks.warnings)
    if not result["sources"]:
        raise SpecError("At least one source document is required.")
    return result
