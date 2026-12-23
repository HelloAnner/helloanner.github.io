#!/usr/bin/env python3
"""
Static site builder for helloanner.github.io (Warm-Stone Editorial Edition).

Architecture:
  - src/site.json                 Global identity, philosophy, currently, experience, WeChat colophon
  - src/collections/<slug>/       Unified Projects (type="project") & Topics (type="topic")
      collection.json             Metadata, homepage editorial grid slot, cover illustration
  - src/posts/<dir>/              Articles & deep monographs
      index.md                    Enhanced Markdown (:::lead, :::split, :::figure, :::table, code title, KaTeX)
      figures/*                   Warm-Stone native SVGs & original paper visuals
  - src/styles/                   tokens.css, site.css, monograph.css
  - src/scripts/                  site.js
  - src/assets/                   avatar.png, wechat-qr.(png|jpg|webp|svg), illustrations/*.svg

Outputs into dist/:
  - index.html                    Homepage (Hero/Philosophy + Asymmetric 3-Col Grid + Chronological Stream)
  - projects/<slug>/index.html    Project Hub (Anthropic Research Editorial Grid of project articles)
  - topics/<slug>/index.html      Topic Hub (Anthropic Research Editorial Grid of topic articles)
  - posts/<slug>/index.html       Monograph Reading Page (1:1 Native HTML+SVG twin of print-study-pdf + WeChat QR)
  - feed.xml                      RSS 2.0 feed

Requires: python3 -m pip install markdown pygments
"""

from __future__ import annotations

import hashlib
import html as html_lib
import json
import re
import shlex
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import markdown
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name
from pygments.util import ClassNotFound

ROOT = Path(__file__).parent
SRC = ROOT / "src"
ASSETS = SRC / "assets"
STYLES = SRC / "styles"
SCRIPTS = SRC / "scripts"
COLLECTIONS_DIR = SRC / "collections"
POSTS_DIR = SRC / "posts"
OUTPUT = ROOT / "dist"

KATEX_CSS = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css"
KATEX_JS = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"
KATEX_AUTO = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"

GOOGLE_FONTS = (
    "https://fonts.googleapis.com/css2?"
    "family=Inter:wght@400;500;600;700&"
    "family=JetBrains+Mono:wght@400;500&"
    "family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;0,8..60,700;1,8..60,400&"
    "display=swap"
)

THEME_INIT_SCRIPT = """  <script>
    (function() {
      try {
        if (localStorage.getItem("anner-theme") === "dark") {
          document.documentElement.setAttribute("data-theme", "dark");
        }
      } catch (e) {}
    })();
  </script>"""

THEME_BTN = """<button id="theme-toggle" class="theme-btn" type="button" aria-label="切换明暗主题" title="切换明暗主题">
          <svg class="icon-moon" viewBox="0 0 24 24"><path d="M21 12.79A9 9 0 1 1 11.21 3a7 7 0 0 0 9.79 9.79z"/></svg>
          <svg class="icon-sun" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/></svg>
        </button>"""


def esc(text: Any) -> str:
    return html_lib.escape(str(text or ""), quote=True)


def asset_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:8]


def detect_wechat_qr() -> str:
    for ext in ("png", "jpg", "jpeg", "webp", "svg"):
        if (ASSETS / f"wechat-qr.{ext}").exists():
            return f"assets/wechat-qr.{ext}"
    return "assets/wechat-qr.svg"


# ---------------------------------------------------------------- front matter


def parse_front_matter(raw: str) -> tuple[dict[str, Any], str]:
    meta: dict[str, Any] = {}
    if not raw.startswith("---"):
        return meta, raw
    end = raw.find("\n---", 3)
    if end == -1:
        return meta, raw
    header = raw[3:end].strip()
    body = raw[end + 4 :].lstrip("\n")
    for line in header.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, _, val = line.partition(":")
        key = key.strip()
        val = val.strip()
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            meta[key] = [x.strip().strip('"').strip("'") for x in inner.split(",") if x.strip()]
        elif val.lower() in ("true", "false"):
            meta[key] = val.lower() == "true"
        elif re.fullmatch(r"-?\d+", val):
            meta[key] = int(val)
        else:
            meta[key] = val.strip('"').strip("'")
    return meta, body


def parse_attrs(attr_str: str) -> dict[str, str]:
    attrs: dict[str, str] = {}
    for m in re.finditer(r'([a-zA-Z0-9_-]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s]+))', attr_str):
        attrs[m.group(1)] = m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else m.group(4))
    return attrs


# ---------------------------------------------------------------- enhanced monograph markdown


def highlight_code(code: str, lang: str, title: str = "") -> str:
    lang_clean = (lang or "text").strip().lower()
    try:
        lexer = get_lexer_by_name(lang_clean) if lang_clean else TextLexer()
    except ClassNotFound:
        lexer = TextLexer()
    formatter = HtmlFormatter(cssclass="codehilite")
    highlighted = highlight(code, lexer, formatter)
    label = title.strip() if title.strip() else lang_clean.upper()
    return (
        f'<div class="code-figure">'
        f'<div class="code-head"><span>{esc(label)}</span>'
        f'<button type="button" class="code-copy-btn">复制</button></div>'
        f"{highlighted}</div>"
    )


def render_inline_md(text: str) -> str:
    """Render inline markdown paragraph(s) while protecting math."""
    html_out, _, _ = render_monograph_markdown(text, numbered=False, collect_toc=False)
    return html_out


def render_monograph_markdown(
    text: str,
    numbered: bool = True,
    collect_toc: bool = True,
) -> tuple[str, list[dict[str, Any]], bool]:
    """
    Transform enhanced Monograph Markdown into semantic HTML.
    Returns (html_content, toc_items, has_math).
    """
    placeholders: dict[str, str] = {}
    math_flag = False

    def stash(html_fragment: str, prefix: str = "BLOCK") -> str:
        key = f"@@MONO_{prefix}_{len(placeholders)}@@"
        placeholders[key] = html_fragment
        return f"\n\n{key}\n\n" if prefix == "BLOCK" else key

    # 1. Extract fenced code blocks first (so ::: and $ inside code are untouched)
    code_re = re.compile(r"^```([^\n]*)\n([\s\S]*?)^```\s*$", re.MULTILINE)

    def repl_code(m: re.Match) -> str:
        info = m.group(1).strip()
        code = m.group(2)
        lang = ""
        title = ""
        if info:
            attrs = parse_attrs(info)
            title = attrs.get("title", "")
            first_tok = info.split()[0]
            if "=" not in first_tok:
                lang = first_tok
        return stash(highlight_code(code, lang, title), "BLOCK")

    text = code_re.sub(repl_code, text)

    # 2. Custom :::figure (single-line directive)
    fig_single_re = re.compile(r"^:::figure\s+([^\n]+?)\s*:::\s*$", re.MULTILINE)

    def build_figure_html(attrs: dict[str, str]) -> str:
        src = attrs.get("src", "")
        label = attrs.get("label", "")
        caption = attrs.get("caption", "")
        alt = attrs.get("alt", caption or label)
        zoom_cap = f"{label} {caption}".strip() if label else caption
        cap_inner = ""
        if label or caption:
            # Bold the first sentence (up to first Chinese/English period) just like Anthropic figure captions
            cap_formatted = esc(caption)
            m_first = re.match(r"^([^。\.]+[。\.])([\s\S]*)$", caption.strip())
            if m_first:
                cap_formatted = f"<strong>{esc(m_first.group(1))}</strong>{esc(m_first.group(2))}"
            elif caption.strip():
                cap_formatted = f"<strong>{esc(caption.strip())}</strong>"
            if label:
                cap_inner = (
                    f'<figcaption><span class="fig-label">{esc(label)}</span>'
                    f'<span class="fig-caption-text">{cap_formatted}</span></figcaption>'
                )
            else:
                cap_inner = f'<figcaption class="no-label"><span class="fig-caption-text">{cap_formatted}</span></figcaption>'
        return (
            f'<figure class="mono-figure">'
            f'<div class="mono-figure-media" data-zoom-src="{esc(src)}" data-zoom-caption="{esc(zoom_cap)}">'
            f'<img src="{esc(src)}" alt="{esc(alt)}" loading="lazy">'
            f"</div>{cap_inner}</figure>"
        )

    text = fig_single_re.sub(lambda m: stash(build_figure_html(parse_attrs(m.group(1))), "BLOCK"), text)

    # 3. Custom :::lead ... :::
    lead_re = re.compile(r"^:::lead\s*\n([\s\S]*?)^:::\s*$", re.MULTILINE)

    def repl_lead(m: re.Match) -> str:
        nonlocal math_flag
        inner_html, _, inner_math = render_monograph_markdown(m.group(1).strip(), numbered=False, collect_toc=False)
        if inner_math:
            math_flag = True
        return stash(f'<div class="mono-lead">{inner_html}</div>', "BLOCK")

    text = lead_re.sub(repl_lead, text)

    # 4. Custom :::split image="..." caption="..." ... :::
    split_re = re.compile(r"^:::split([^\n]*)\n([\s\S]*?)^:::\s*$", re.MULTILINE)

    def repl_split(m: re.Match) -> str:
        nonlocal math_flag
        attrs = parse_attrs(m.group(1))
        img = attrs.get("image", "")
        cap = attrs.get("caption", "")
        label = attrs.get("label", "")
        inner_html, _, inner_math = render_monograph_markdown(m.group(2).strip(), numbered=False, collect_toc=False)
        if inner_math:
            math_flag = True
        zoom_cap = f"{label} {cap}".strip() if label else cap
        lbl_html = f'<span class="fig-label">{esc(label)}</span>' if label else ""
        cap_html = f"<figcaption>{lbl_html}{esc(cap)}</figcaption>" if (label or cap) else ""
        html_out = (
            f'<div class="mono-split">'
            f'<div class="mono-split-media"><figure>'
            f'<div class="mono-figure-media" data-zoom-src="{esc(img)}" data-zoom-caption="{esc(zoom_cap)}">'
            f'<img src="{esc(img)}" alt="{esc(zoom_cap)}" loading="lazy">'
            f"</div>{cap_html}</figure></div>"
            f'<div class="mono-split-body">{inner_html}</div>'
            f"</div>"
        )
        return stash(html_out, "BLOCK")

    text = split_re.sub(repl_split, text)

    # 5. Custom :::table label="..." caption="..." ... :::
    table_block_re = re.compile(r"^:::table([^\n]*)\n([\s\S]*?)^:::\s*$", re.MULTILINE)

    def repl_table_block(m: re.Match) -> str:
        nonlocal math_flag
        attrs = parse_attrs(m.group(1))
        label = attrs.get("label", "")
        cap = attrs.get("caption", "")
        inner_html, _, inner_math = render_monograph_markdown(m.group(2).strip(), numbered=False, collect_toc=False)
        if inner_math:
            math_flag = True
        lbl_html = f'<span class="fig-label">{esc(label)}</span>' if label else ""
        cap_html = f'<p class="mono-table-caption">{lbl_html}{esc(cap)}</p>' if (label or cap) else ""
        # inner_html already wraps <table> in table-scroll; avoid double wrapper
        return stash(f'<div class="mono-table-wrap">{cap_html}{inner_html}</div>', "BLOCK")

    text = table_block_re.sub(repl_table_block, text)

    # 6. Protect display math $$...$$ and inline math $...$ before Markdown parsing
    math_block_re = re.compile(r"\$\$([\s\S]+?)\$\$")

    def repl_math_block(m: re.Match) -> str:
        nonlocal math_flag
        math_flag = True
        return stash(f'<div class="math-block">$${m.group(1).strip()}$$</div>', "BLOCK")

    text = math_block_re.sub(repl_math_block, text)

    # Inline math: avoid currency like $5/$25 or $3--$15
    math_inline_re = re.compile(r"(?<!\\)\$(?!\s)([^\$\n]+?)(?<!\s)\$")

    def repl_math_inline(m: re.Match) -> str:
        nonlocal math_flag
        expr = m.group(1)
        # Heuristic: skip plain currency numbers like $3 or $12.94
        if re.fullmatch(r"[\d,.\s]+(?:[KMBkmb]|--|\+)?", expr):
            return m.group(0)
        math_flag = True
        return stash(f'<span class="math-inline">${expr}$</span>', "INLINE")

    text = math_inline_re.sub(repl_math_inline, text)

    # 7. Render remaining Markdown
    md = markdown.Markdown(extensions=["tables", "md_in_html", "sane_lists"])
    rendered = md.convert(text)

    # Wrap standalone tables in scrollable container (if not already wrapped)
    rendered = re.sub(
        r"<table>([\s\S]*?)</table>",
        r'<div class="table-scroll"><table>\1</table></div>',
        rendered,
    )

    # Standalone image paragraphs -> zoomable mono-figure
    def repl_img_p(m: re.Match) -> str:
        alt, src = m.group(1), m.group(2)
        cap = f"<figcaption>{alt}</figcaption>" if alt else ""
        return (
            f'<figure class="mono-figure">'
            f'<div class="mono-figure-media" data-zoom-src="{src}" data-zoom-caption="{esc(alt)}">'
            f'<img src="{src}" alt="{esc(alt)}" loading="lazy">'
            f"</div>{cap}</figure>"
        )

    rendered = re.sub(r'<p><img alt="([^"]*)" src="([^"]+)"\s*/?></p>', repl_img_p, rendered)

    # Restore placeholders (unwrap <p>@@MONO_BLOCK_N@@</p>)
    for key, val in placeholders.items():
        rendered = rendered.replace(f"<p>{key}</p>", val)
        rendered = rendered.replace(key, val)

    # 8. Number H2/H3 & extract TOC
    toc: list[dict[str, Any]] = []
    if collect_toc:
        h2_idx = 0
        h3_idx = 0

        def repl_heading(m: re.Match) -> str:
            nonlocal h2_idx, h3_idx
            level = int(m.group(1))
            inner = m.group(2).strip()
            plain = re.sub(r"<[^>]+>", "", inner).strip()
            if level == 2:
                h2_idx += 1
                h3_idx = 0
                hid = f"sec-{h2_idx:02d}"
                already_num = re.match(r"^(\d{1,2})\s+(.+)$", plain)
                if numbered and not already_num:
                    num_str = f"{h2_idx:02d}"
                    display = f'<span class="sec-num">{num_str}</span>{inner}'
                    toc_title = f"{num_str} {plain}"
                elif already_num:
                    num_str = already_num.group(1).zfill(2)
                    rest_html = re.sub(r"^\d{1,2}\s+", "", inner, count=1)
                    display = f'<span class="sec-num">{num_str}</span>{rest_html}'
                    toc_title = f"{num_str} {already_num.group(2)}"
                else:
                    display = inner
                    toc_title = plain
                toc.append({"level": 2, "id": hid, "title": toc_title})
                return f'<h2 id="{hid}">{display}<a class="heading-anchor" href="#{hid}" aria-label="章节链接">#</a></h2>'
            else:
                h3_idx += 1
                hid = f"sec-{h2_idx:02d}-{h3_idx}"
                toc.append({"level": 3, "id": hid, "title": plain})
                return f'<h3 id="{hid}">{inner}<a class="heading-anchor" href="#{hid}" aria-label="小节链接">#</a></h3>'

        rendered = re.sub(r"<h([23])>([\s\S]*?)</h\1>", repl_heading, rendered)

    return rendered, toc, math_flag


# ---------------------------------------------------------------- data loading


def load_site() -> dict[str, Any]:
    return json.loads((SRC / "site.json").read_text(encoding="utf-8"))


def load_collections() -> dict[str, dict[str, Any]]:
    colls: dict[str, dict[str, Any]] = {}
    if not COLLECTIONS_DIR.exists():
        return colls
    for cdir in sorted(p for p in COLLECTIONS_DIR.iterdir() if p.is_dir()):
        meta_path = cdir / "collection.json"
        if not meta_path.exists():
            continue
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        slug = data.get("slug", cdir.name)
        data["slug"] = slug
        ctype = data.get("type", "project")
        data["type"] = ctype
        data["url_prefix"] = "projects" if ctype == "project" else "topics"
        data["href"] = f"{data['url_prefix']}/{slug}/"
        data["posts"] = []
        colls[slug] = data
    return colls


def estimate_reading_minutes(raw_text: str) -> int:
    cjk = len(re.findall(r"[\u4e00-\u9fff]", raw_text))
    words = len(re.findall(r"[A-Za-z0-9_]+", raw_text))
    mins = round(cjk / 380 + words / 220)
    return max(3, mins)


def load_posts(collections: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    posts: list[dict[str, Any]] = []
    if not POSTS_DIR.exists():
        return posts
    for pdir in sorted(p for p in POSTS_DIR.iterdir() if p.is_dir()):
        md_path = pdir / "index.md"
        if not md_path.exists():
            continue
        raw = md_path.read_text(encoding="utf-8")
        meta, body = parse_front_matter(raw)
        slug = meta.get("slug", pdir.name)
        numbered = meta.get("numbered", True)
        rendered, toc, has_math = render_monograph_markdown(body, numbered=numbered, collect_toc=True)
        fig_count = len(re.findall(r'class="mono-figure"', rendered)) + len(re.findall(r'class="mono-split"', rendered))
        read_min = meta.get("reading_time") or estimate_reading_minutes(body)
        coll_slug = meta.get("collection", "")
        post = {
            "slug": slug,
            "dir": pdir,
            "title": meta.get("title", slug),
            "subtitle": meta.get("subtitle", ""),
            "eyebrow": meta.get("eyebrow", ""),
            "summary": meta.get("summary", meta.get("subtitle", "")),
            "date": str(meta.get("date", "2026-01-01")),
            "collection": coll_slug,
            "kind": meta.get("kind", "深度文章"),
            "order": meta.get("order", 999),
            "chapter_label": meta.get("chapter_label", ""),
            "featured": bool(meta.get("featured", False)),
            "cover_figure": meta.get("cover_figure", ""),
            "hero_image": meta.get("hero_image", meta.get("image_url", "")),
            "hero_caption": meta.get("hero_caption", ""),
            "scope_meta": meta.get("scope_meta", ""),
            "spec_badge": meta.get("spec_badge", f"{fig_count} 图 · {read_min} min" if fig_count else f"{read_min} min"),
            "tags": meta.get("tags", []),
            "legacy_redirects": meta.get("legacy_redirects", []),
            "html": rendered,
            "toc": toc,
            "has_math": has_math,
            "reading_minutes": read_min,
            "fig_count": fig_count,
            "href": f"posts/{slug}/",
        }
        posts.append(post)
        if coll_slug in collections:
            collections[coll_slug]["posts"].append(post)

    # Sort global posts newest first
    posts.sort(key=lambda p: (p["date"], -int(p["order"])), reverse=True)

    # Sort each collection's posts
    for c in collections.values():
        if c.get("order_mode") == "chapters":
            c["posts"].sort(key=lambda p: (int(p["order"]), p["date"]))
        else:
            c["posts"].sort(key=lambda p: p["date"], reverse=True)
        if c["posts"] and not c.get("latest_date"):
            c["latest_date"] = max(p["date"] for p in c["posts"])
    return posts


# ---------------------------------------------------------------- shared chrome


def build_head(
    page_title: str,
    description: str,
    rel: str,
    versions: dict[str, str],
    extra_css: list[str] | None = None,
    with_katex: bool = False,
) -> str:
    css_links = [
        f'  <link rel="stylesheet" href="{rel}assets/tokens.css?v={versions["tokens.css"]}">',
    ]
    for name in (extra_css or []):
        css_links.append(f'  <link rel="stylesheet" href="{rel}assets/{name}?v={versions[name]}">')
    katex_tags = ""
    if with_katex:
        katex_tags = (
            f'\n  <link rel="stylesheet" href="{KATEX_CSS}" crossorigin="anonymous">'
            f'\n  <script defer src="{KATEX_JS}" crossorigin="anonymous"></script>'
            f'\n  <script defer src="{KATEX_AUTO}" crossorigin="anonymous" '
            f'onload="renderMathInElement(document.body,{{delimiters:[{{left:\'$$\',right:\'$$\',display:true}},{{left:\'$\',right:\'$\',display:false}}],throwOnError:false}});"></script>'
        )
    return f"""<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{esc(page_title)}</title>
  <meta name="description" content="{esc(description[:160])}">
  <link rel="icon" href="{rel}assets/avatar.png" type="image/png">
  <link rel="alternate" type="application/rss+xml" title="Anner RSS" href="{rel}feed.xml">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="stylesheet" href="{GOOGLE_FONTS}">
{THEME_INIT_SCRIPT}
{chr(10).join(css_links)}{katex_tags}
</head>"""


def build_header(site: dict[str, Any], rel: str, active: str = "") -> str:
    author = site["author"]
    nav_items = [
        ("philosophy", "理念", f"{rel}index.html#philosophy"),
        ("collections", "项目", f"{rel}index.html#collections"),
        ("writing", "文章", f"{rel}index.html#writing"),
        ("connect", "联系", "#connect" if active == "home" else "#wechat-card"),
    ]
    links = "".join(
        f'<a href="{href}"' + (' aria-current="page"' if active == key else "") + f">{label}</a>"
        for key, label, href in nav_items
    )
    return f"""<header class="site-header">
  <div class="site-header-inner">
    <a class="site-brand" href="{rel}index.html">
      <img src="{rel}{author['avatar']}" alt="{esc(author['name'])}" width="26" height="26">
      <span>{esc(author['name'])}</span>
    </a>
    <nav class="site-nav" aria-label="主导航">
      {links}
      {THEME_BTN}
    </nav>
  </div>
</header>"""


def build_wechat_colophon(site: dict[str, Any], rel: str, qr_path: str, card_id: str = "wechat-card") -> str:
    author = site["author"]
    qr_url = f"{rel}{qr_path}"
    wechat_extra = f"<span>微信号：{esc(author['wechat_id'])}</span>" if author.get("wechat_id") else ""
    return f"""<section class="wechat-colophon" id="{card_id}" aria-label="作者与微信交流">
  <div class="wechat-colophon-info">
    <div class="wechat-colophon-head">
      <img src="{rel}{author['avatar']}" alt="{esc(author['name'])}" width="40" height="40">
      <div>
        <div class="wechat-colophon-name">{esc(author['name'])}</div>
        <div class="wechat-colophon-role">{esc(author['role'])} · {esc(author['org'])}</div>
      </div>
    </div>
    <p class="wechat-colophon-desc">{esc(author['wechat_note'])}</p>
    <div class="wechat-colophon-links">
      <a href="{esc(author['github'])}" target="_blank" rel="noopener noreferrer">GitHub ↗</a>
      <a href="mailto:{esc(author['email'])}">{esc(author['email'])}</a>
      <a href="{rel}feed.xml">RSS ↗</a>
      {wechat_extra}
    </div>
  </div>
  <div class="wechat-qr-box" data-zoom-src="{esc(qr_url)}" data-zoom-caption="{esc(author['wechat_caption'])}">
    <img src="{esc(qr_url)}" alt="Anner 微信二维码" width="112" height="112" loading="lazy">
    <span class="wechat-qr-caption">{esc(author['wechat_caption'])}</span>
  </div>
</section>"""


def build_footer(site: dict[str, Any], rel: str) -> str:
    author = site["author"]
    return f"""<footer class="site-footer">
  <span>© 2026 {esc(author['name'])} · Built with pure HTML, SVG &amp; Python.</span>
  <div class="site-footer-links">
    <a href="{rel}index.html#collections">项目与主题</a>
    <a href="{rel}index.html#writing">全部文章</a>
    <a href="{esc(author['github'])}" target="_blank" rel="noopener noreferrer">GitHub</a>
    <a href="mailto:{esc(author['email'])}">Email</a>
    <a href="{rel}feed.xml">RSS</a>
  </div>
</footer>"""


# ---------------------------------------------------------------- editorial card helper


def render_editorial_card(
    href: str,
    category: str,
    date_text: str,
    title: str,
    summary: str,
    art_src: str = "",
    art_alt: str = "",
    featured: bool = False,
    foot_meta: str = "",
    filter_tags: str = "",
) -> str:
    cls = "editorial-card editorial-card-featured" if featured else "editorial-card"
    art_html = ""
    if art_src:
        art_html = f'<div class="editorial-art"><img src="{esc(art_src)}" alt="{esc(art_alt or title)}" loading="lazy"></div>'
    foot_html = ""
    if foot_meta:
        foot_html = f'<div class="editorial-card-foot"><span>{esc(foot_meta)}</span><span class="arrow">→</span></div>'
    tags_attr = f' data-tags="{esc(filter_tags)}"' if filter_tags else ""
    return f"""<a class="{cls}" href="{esc(href)}"{tags_attr}>
  <div class="editorial-card-meta">
    <span class="editorial-pill-dot" aria-hidden="true">•••</span>
    <span class="editorial-cat">{esc(category)}</span>
    <span class="editorial-date">{esc(date_text)}</span>
  </div>
  {art_html}
  <h3 class="editorial-card-title">{esc(title)}</h3>
  <p class="editorial-card-summary">{esc(summary)}</p>
  {foot_html}
</a>"""


# ---------------------------------------------------------------- homepage


def build_homepage(
    site: dict[str, Any],
    collections: dict[str, dict[str, Any]],
    posts: list[dict[str, Any]],
    versions: dict[str, str],
    qr_path: str,
) -> str:
    hero = site["hero"]
    author = site["author"]

    postures_html = '<span class="dot" aria-hidden="true">·</span>'.join(
        f"<span>{esc(item)}</span>" for item in hero.get("postures", [])
    )
    currently_html = (
        f'<p class="hero-currently">{esc(hero["currently_line"])}</p>'
        if hero.get("currently_line")
        else ""
    )
    hero_img = hero.get("hero_image", "")
    hero_art_html = (
        f'<figure class="hero-artwork" data-zoom-src="{esc(hero_img)}" data-zoom-caption="{esc(hero.get("hero_alt", ""))}">'
        f'<img src="{esc(hero_img)}" alt="{esc(hero.get("hero_alt", "AI × Product"))}">'
        f"</figure>"
        if hero_img
        else ""
    )

    # Decoupled Projects (2x2 Uniform Batched Carousel, 4 per batch) & Topics Strip
    all_projects = sorted(
        (c for c in collections.values() if c["type"] == "project"),
        key=lambda x: (0 if x.get("featured", True) else 1, x.get("home_order", 99)),
    )
    all_topics = sorted(
        (c for c in collections.values() if c["type"] == "topic"),
        key=lambda x: x.get("home_order", 99),
    )

    def project_card_html(c: dict[str, Any], rel_prefix: str = "") -> str:
        n_posts = len(c["posts"])
        count_html = f'<span class="project-card-count">{n_posts} 篇</span>' if n_posts else ""
        raw_art = c.get("cover_art", "")
        if raw_art.startswith(("http://", "https://", "/")):
            art = raw_art
        elif raw_art:
            art = f"{rel_prefix}assets/illustrations/{raw_art}"
        else:
            art = ""
        art_block = (
            f'<div class="project-art"><img src="{esc(art)}" alt="{esc(c["title"])}"></div>'
            if art
            else ""
        )
        return (
            f'<a class="project-card" href="{rel_prefix}{esc(c["href"])}">'
            f"{art_block}"
            f'<div class="project-card-head">'
            f'<h3 class="project-card-title">{esc(c["title"])}</h3>'
            f"{count_html}"
            f"</div>"
            f'<p class="project-card-summary">{esc(c["summary"])}</p>'
            f"</a>"
        )

    batch_size = 4
    project_batches = [
        all_projects[i : i + batch_size] for i in range(0, len(all_projects), batch_size)
    ] or [[]]
    total_batches = len(project_batches)
    slides_html = "".join(
        f'<div class="projects-slide"><div class="projects-grid">'
        f'{"".join(project_card_html(c, "") for c in batch)}'
        f"</div></div>"
        for batch in project_batches
    )
    carousel_controls_prev = ""
    carousel_controls_next = ""
    carousel_dots_html = ""
    carousel_counter_html = ""
    if total_batches > 1:
        carousel_controls_prev = (
            '<button type="button" class="carousel-btn carousel-prev" aria-label="上一批项目" title="上一批项目">'
            '<svg viewBox="0 0 24 24" aria-hidden="true"><polyline points="15 18 9 12 15 6"/></svg>'
            "</button>"
        )
        carousel_controls_next = (
            '<button type="button" class="carousel-btn carousel-next" aria-label="下一批项目" title="下一批项目">'
            '<svg viewBox="0 0 24 24" aria-hidden="true"><polyline points="9 18 15 12 9 6"/></svg>'
            "</button>"
        )
        dots = "".join(
            f'<button type="button" class="carousel-dot'
            + (" is-active" if i == 0 else "")
            + f'" data-page="{i}" aria-label="第 {i + 1} 批项目" aria-selected="'
            + ("true" if i == 0 else "false")
            + '"></button>'
            for i in range(total_batches)
        )
        carousel_dots_html = f'<div class="carousel-dots" role="tablist" aria-label="项目批次">{dots}</div>'
        carousel_counter_html = (
            f'<span class="carousel-counter" id="projects-counter" aria-live="polite">'
            f'01 / {total_batches:02d}</span>'
        )

    topics_strip_items = []
    for t in all_topics:
        n_posts = len(t["posts"])
        meta_txt = f'<span class="topic-chip-meta">{n_posts} 篇</span>' if n_posts else ""
        topics_strip_items.append(
            f'<a class="topic-chip" href="{esc(t["href"])}">'
            f'<span>{esc(t["title"])}</span>'
            f"{meta_txt}"
            f'<span class="topic-chip-arrow" aria-hidden="true">↗</span>'
            f"</a>"
        )
    topics_strip_html = (
        f'<div class="topics-strip" aria-label="研究主题">{"".join(topics_strip_items)}</div>'
        if topics_strip_items
        else ""
    )

    # Writing filter tabs (All + each collection that has posts)
    writing_filter_btns = ['<button class="filter-tab is-active" type="button" data-filter="all">全部</button>']
    for c in sorted(collections.values(), key=lambda x: x.get("filter_order", 99)):
        if c["posts"]:
            writing_filter_btns.append(
                f'<button class="filter-tab" type="button" data-filter="{esc(c["slug"])}">{esc(c.get("short_title", c["title"]))}</button>'
            )

    writing_rows = []
    for p in posts:
        coll = collections.get(p["collection"])
        coll_label = coll.get("short_title", coll["title"]) if coll else p["kind"]
        tags_str = f"{p['collection']} {p['kind']}"
        writing_rows.append(
            f'<a class="writing-row" href="{esc(p["href"])}" data-tags="{esc(tags_str)}">'
            f'<time class="writing-date" datetime="{esc(p["date"])}">{esc(p["date"])}</time>'
            f'<div class="writing-main">'
            f'<h3 class="writing-title">{esc(p["title"])}</h3>'
            f'<p class="writing-summary">{esc(p["summary"])}</p>'
            f"</div>"
            f'<div class="writing-tags">'
            f'<span class="tag-collection">{esc(coll_label)}</span>'
            f'<span class="tag-spec">{esc(p["spec_badge"])}</span>'
            f"</div></a>"
        )

    exp_items = "".join(
        f'<article class="archive-item"><time>{esc(e["period"])}</time>'
        f'<h3>{esc(e["title"])}</h3><p>{esc(e["summary"])}</p></article>'
        for e in site.get("experience", [])
    )

    body = f"""<main>
  <section class="hero" id="philosophy">
    <div class="container">
      <div class="hero-grid">
        <div class="hero-copy">
          <p class="eyebrow">{esc(hero['eyebrow'])}</p>
          <h1 class="hero-title">{esc(hero['headline']).replace(chr(10), '<br>')}</h1>
          <p class="hero-lead">{esc(hero['subheadline'])}</p>
          <div class="hero-postures">{postures_html}</div>
          {currently_html}
          <div class="hero-actions">
            <a class="hero-action-primary" href="#collections">项目与探索 ↓</a>
            <a class="hero-action-link" href="#connect">一起聊聊 ↓</a>
            <a class="hero-action-link" href="{esc(author['github'])}" target="_blank" rel="noopener noreferrer">GitHub ↗</a>
          </div>
        </div>
        {hero_art_html}
      </div>
    </div>
  </section>

  <section class="section-block projects-section" id="collections" aria-labelledby="collections-title">
    <div class="container">
      <div class="section-head">
        <div>
          <h2 class="section-title" id="collections-title">精选项目</h2>
        </div>
        <div class="section-head-right">
          {carousel_counter_html}
          <a class="section-action" href="projects/">全部项目（{len(all_projects)}） →</a>
        </div>
      </div>

      <div class="projects-carousel" id="projects-carousel" data-pages="{total_batches}">
        {carousel_controls_prev}
        <div class="projects-viewport" id="projects-viewport">
          <div class="projects-track" id="projects-track">
            {slides_html}
          </div>
        </div>
        {carousel_controls_next}
        {carousel_dots_html}
      </div>
    </div>
  </section>

  <section class="section-block" id="writing" aria-labelledby="writing-title">
    <div class="container">
      <div class="section-head">
        <div>
          <h2 class="section-title" id="writing-title">文章与研究主题</h2>
        </div>
        <div class="filter-tabs" data-filter-group="writing-stream" role="tablist" aria-label="按主题筛选文章">
          {"".join(writing_filter_btns)}
        </div>
      </div>

      {topics_strip_html}

      <div class="writing-list" id="writing-stream">
        {"".join(writing_rows)}
      </div>
    </div>
  </section>

  <section class="section-block no-border">
    <div class="container">
      <details class="archive-details" id="archive">
        <summary>
          <span>03 / 完整工程履历索引（2020 — 2026）</span>
          <span class="archive-plus" aria-hidden="true">+</span>
        </summary>
        <div class="archive-grid">
          {exp_items}
        </div>
      </details>

      <div class="connect-section" id="connect">
        {build_wechat_colophon(site, "", qr_path, card_id="home-wechat")}
      </div>
    </div>
  </section>
</main>"""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
{build_head(site["site_title"], hero["subheadline"], "", versions, extra_css=["site.css"])}
<body class="page-home">
{build_header(site, "", active="home")}
{body}
{build_footer(site, "")}
<script src="assets/site.js?v={versions['site.js']}"></script>
</body>
</html>
"""


# ---------------------------------------------------------------- all projects index


def build_all_projects_page(
    site: dict[str, Any],
    collections: dict[str, dict[str, Any]],
    versions: dict[str, str],
    qr_path: str,
) -> str:
    rel = "../"
    all_projects = sorted(
        (c for c in collections.values() if c["type"] == "project"),
        key=lambda x: (0 if x.get("featured", True) else 1, x.get("home_order", 99)),
    )
    cards = []
    for c in all_projects:
        n_posts = len(c["posts"])
        count_html = f'<span class="project-card-count">{n_posts} 篇</span>' if n_posts else ""
        raw_art = c.get("cover_art", "")
        if raw_art.startswith(("http://", "https://", "/")):
            art = raw_art
        elif raw_art:
            art = f"{rel}assets/illustrations/{raw_art}"
        else:
            art = ""
        art_block = (
            f'<div class="project-art"><img src="{esc(art)}" alt="{esc(c["title"])}"></div>'
            if art
            else ""
        )
        cards.append(
            f'<a class="project-card" href="{rel}{esc(c["href"])}">'
            f"{art_block}"
            f'<div class="project-card-head">'
            f'<h3 class="project-card-title">{esc(c["title"])}</h3>'
            f"{count_html}"
            f"</div>"
            f'<p class="project-card-summary">{esc(c["summary"])}</p>'
            f"</a>"
        )

    body = f"""<main>
  <section class="collection-header">
    <div class="container">
      <nav class="breadcrumb" aria-label="面包屑">
        <a href="{rel}index.html">首页</a>
        <span class="sep">/</span>
        <span>全部项目</span>
      </nav>
      <div class="collection-head-grid">
        <div>
          <p class="eyebrow">PROJECTS ARCHIVE</p>
          <h1 class="collection-title">全部项目</h1>
          <p class="collection-intro">从真实业务场景出发，持续沉淀 AI 与产品、产业深度融合的落地探索与系统实践。</p>
        </div>
        <aside class="collection-stats" aria-label="项目统计">
          <div class="stat-row"><span class="stat-key">收录项目</span><span class="stat-val">{len(all_projects)} 个</span></div>
          <div class="stat-row"><span class="stat-key">持续方向</span><span class="stat-val">AI × 产业落地</span></div>
        </aside>
      </div>
    </div>
  </section>

  <section class="section-block no-border">
    <div class="container">
      <div class="projects-grid">
        {"".join(cards)}
      </div>
      <div class="connect-section">
        {build_wechat_colophon(site, rel, qr_path, card_id="wechat-card")}
      </div>
    </div>
  </section>
</main>"""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
{build_head(f"全部项目 · {site['author']['name']}", "Anner 探索与落地的全部 AI 与产业项目索引", rel, versions, extra_css=["site.css"])}
<body class="page-collection">
{build_header(site, rel, active="collections")}
{body}
{build_footer(site, rel)}
<script src="{rel}assets/site.js?v={versions['site.js']}"></script>
</body>
</html>
"""


# ---------------------------------------------------------------- collection hub


def build_collection_page(
    site: dict[str, Any],
    coll: dict[str, Any],
    versions: dict[str, str],
    qr_path: str,
) -> str:
    rel = "../../"
    ctype_cn = "工程项目" if coll["type"] == "project" else "研究主题"
    posts = coll["posts"]

    stats = list(coll.get("stats", []))
    stats.insert(0, ["收录篇数", f"{len(posts)} 篇"])
    if coll.get("latest_date"):
        stats.append(["最近更新", coll["latest_date"]])

    stats_html = "".join(
        f'<div class="stat-row"><span class="stat-key">{esc(k)}</span><span class="stat-val">{esc(v)}</span></div>'
        for k, v in stats
    )

    def post_art(p: dict[str, Any]) -> str:
        img = p.get("hero_image") or p.get("cover_figure") or ""
        if not img:
            return ""
        if img.startswith(("http://", "https://", "/")):
            return img
        return f"{rel}posts/{p['slug']}/{img}"

    # Render articles in Anthropic Research Editorial Grid format!
    if len(posts) >= 3:
        # Pick featured article for center column (default first featured or first post)
        feat = next((p for p in posts if p["featured"]), posts[0])
        others = [p for p in posts if p is not feat]
        left_posts = others[0::2]
        right_posts = others[1::2]

        def p_card(p: dict[str, Any], is_center: bool = False) -> str:
            cat = p["chapter_label"] or p["kind"]
            return render_editorial_card(
                href=f"{rel}{p['href']}",
                category=cat,
                date_text=p["date"],
                title=p["title"],
                summary=p["summary"],
                art_src=post_art(p) if (is_center or p.get("cover_figure")) else "",
                art_alt=p["title"],
                featured=is_center,
                foot_meta=p["spec_badge"],
            )

        articles_grid_html = f"""<div class="editorial-grid">
          <div class="editorial-col col-left">{"".join(p_card(p, False) for p in left_posts)}</div>
          <div class="editorial-col col-center">{p_card(feat, True)}</div>
          <div class="editorial-col col-right">{"".join(p_card(p, False) for p in right_posts)}</div>
        </div>"""
    elif len(posts) == 2:
        cards = "".join(
            render_editorial_card(
                href=f"{rel}{p['href']}",
                category=p["chapter_label"] or p["kind"],
                date_text=p["date"],
                title=p["title"],
                summary=p["summary"],
                art_src=post_art(p),
                featured=False,
                foot_meta=p["spec_badge"],
            )
            for p in posts
        )
        articles_grid_html = f'<div class="collection-feature-pair">{cards}</div>'
    elif len(posts) == 1:
        p = posts[0]
        art = post_art(p) or (f"{rel}assets/illustrations/{coll['cover_art']}" if coll.get("cover_art") else "")
        art_block = (
            f'<div class="editorial-art"><img src="{esc(art)}" alt="{esc(p["title"])}"></div>' if art else ""
        )
        articles_grid_html = f"""<a class="editorial-card editorial-card-featured collection-feature-single" href="{rel}{esc(p['href'])}">
          {art_block}
          <div>
            <div class="editorial-card-meta">
              <span class="editorial-pill-dot" aria-hidden="true">•••</span>
              <span class="editorial-cat">{esc(p['chapter_label'] or p['kind'])}</span>
              <span class="editorial-date">{esc(p['date'])}</span>
            </div>
            <h3 class="editorial-card-title">{esc(p['title'])}</h3>
            <p class="editorial-card-summary">{esc(p['summary'])}</p>
            <div class="editorial-card-foot"><span>阅读全文 · {esc(p['spec_badge'])}</span><span class="arrow">→</span></div>
          </div>
        </a>"""
    else:
        articles_grid_html = '<p class="section-desc">该专题文章正在整理撰写中。</p>'

    # Sequential chapter / section outline below the editorial grid
    outline_html = ""
    if posts:
        outline_items = []
        for idx, p in enumerate(posts, 1):
            h2s = [t for t in p["toc"] if t["level"] == 2][:6]
            subs = "".join(
                f'<li><a href="{rel}{esc(p["href"])}#{esc(t["id"])}">{esc(t["title"])}</a></li>'
                for t in h2s
            )
            prefix = p["chapter_label"] or f"0{idx}" if idx < 10 else str(idx)
            outline_items.append(
                f'<li class="chapter-outline-item">'
                f'<h3><a href="{rel}{esc(p["href"])}">{esc(prefix)} · {esc(p["title"])}</a></h3>'
                f'<ul class="chapter-outline-subs">{subs}</ul></li>'
            )
        outline_html = f"""<div class="chapter-outline">
          <span class="section-kicker">INDEX / 专题章节与核心目录</span>
          <ol class="chapter-outline-list">{"".join(outline_items)}</ol>
        </div>"""

    body = f"""<main>
  <section class="collection-header">
    <div class="container">
      <nav class="breadcrumb" aria-label="面包屑">
        <a href="{rel}index.html">首页</a>
        <span class="sep">/</span>
        <a href="{rel}index.html#collections">{ctype_cn}</a>
        <span class="sep">/</span>
        <span>{esc(coll['title'])}</span>
      </nav>
      <div class="collection-head-grid">
        <div>
          <p class="eyebrow">{esc(coll.get('eyebrow', ctype_cn))}</p>
          <h1 class="collection-title">{esc(coll['title'])}</h1>
          <p class="collection-intro">{esc(coll.get('intro', coll['summary']))}</p>
        </div>
        <aside class="collection-stats" aria-label="专题信息">
          {stats_html}
        </aside>
      </div>
    </div>
  </section>

  <section class="section-block no-border">
    <div class="container">
      {articles_grid_html}
      {outline_html}
      <div class="connect-section">
        {build_wechat_colophon(site, rel, qr_path, card_id="wechat-card")}
      </div>
    </div>
  </section>
</main>"""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
{build_head(f"{coll['title']} · {site['author']['name']}", coll["summary"], rel, versions, extra_css=["site.css"])}
<body class="page-collection">
{build_header(site, rel, active="collections")}
{body}
{build_footer(site, rel)}
<script src="{rel}assets/site.js?v={versions['site.js']}"></script>
</body>
</html>
"""


# ---------------------------------------------------------------- monograph article page


def build_post_page(
    site: dict[str, Any],
    post: dict[str, Any],
    all_posts: list[dict[str, Any]],
    collections: dict[str, dict[str, Any]],
    versions: dict[str, str],
    qr_path: str,
) -> str:
    rel = "../../"
    coll = collections.get(post["collection"])
    coll_link = ""
    breadcrumb_mid = ""
    series_html = ""
    prev_p: dict[str, Any] | None = None
    next_p: dict[str, Any] | None = None

    if coll:
        coll_type_cn = "项目" if coll["type"] == "project" else "主题"
        coll_link = f'<a href="{rel}{esc(coll["href"])}">{esc(coll["title"])}</a>'
        breadcrumb_mid = (
            f'<span class="sep">/</span><a href="{rel}{esc(coll["href"])}">{esc(coll["title"])}</a>'
        )
        siblings = coll["posts"]
        if len(siblings) > 1:
            s_links = []
            cur_idx = 0
            for idx, sp in enumerate(siblings):
                ch_tag = sp["chapter_label"] or f"0{idx + 1}"
                if sp is post:
                    cur_idx = idx
                    s_links.append(f'<a class="is-current" href="{rel}{esc(sp["href"])}">{esc(ch_tag)} · {esc(sp["title"])}</a>')
                else:
                    s_links.append(f'<a href="{rel}{esc(sp["href"])}">{esc(ch_tag)} · {esc(sp["title"])}</a>')
            series_html = (
                f'<div class="chapter-dropdown-series">'
                f'<strong>所属{coll_type_cn} · <a href="{rel}{esc(coll["href"])}">{esc(coll["title"])}</a>：</strong>'
                f'{"".join(s_links)}</div>'
            )
            prev_p = siblings[cur_idx - 1] if cur_idx > 0 else None
            next_p = siblings[cur_idx + 1] if cur_idx + 1 < len(siblings) else None

    # Ensure EVERY article gets rich Prev / Next article navigation (fallback to global chronological list)
    if (prev_p is None or next_p is None) and len(all_posts) > 1:
        g_idx = next((i for i, p in enumerate(all_posts) if p is post), -1)
        if g_idx != -1:
            if prev_p is None and g_idx > 0 and all_posts[g_idx - 1] is not next_p:
                prev_p = all_posts[g_idx - 1]
            if next_p is None and g_idx + 1 < len(all_posts) and all_posts[g_idx + 1] is not prev_p:
                next_p = all_posts[g_idx + 1]

    def pager_card(target: dict[str, Any] | None, direction: str, label: str) -> str:
        if not target:
            return '<div class="pager-empty"></div>'
        t_coll = collections.get(target["collection"])
        sub = t_coll.get("short_title", t_coll["title"]) if t_coll else target["kind"]
        return (
            f'<a class="pager-link {direction}" href="{rel}{esc(target["href"])}">'
            f'<span class="pager-dir">{label} · {esc(sub)}</span>'
            f'<span class="pager-title">{esc(target["title"])}</span></a>'
        )

    pager_html = ""
    if prev_p or next_p:
        pager_html = (
            f'<nav class="mono-pager" aria-label="上一篇与下一篇文章">'
            f'{pager_card(prev_p, "prev", "← 上一篇")}'
            f'{pager_card(next_p, "next", "下一篇 →")}'
            f"</nav>"
        )

    # Single-row continuous horizontal projects marquee above WeChat contact card
    all_projects = sorted(
        (c for c in collections.values() if c["type"] == "project"),
        key=lambda x: (1 if x["slug"] == post["collection"] else 0, x.get("home_order", 99)),
    )
    other_projects = [c for c in all_projects if c["slug"] != post["collection"]] or all_projects
    marquee_cards = []
    for c in other_projects:
        raw_art = c.get("cover_art", "")
        if raw_art.startswith(("http://", "https://", "/")):
            art = raw_art
        elif raw_art:
            art = f"{rel}assets/illustrations/{raw_art}"
        else:
            art = ""
        art_html = (
            f'<div class="marquee-art"><img src="{esc(art)}" alt="{esc(c["title"])}"></div>'
            if art
            else ""
        )
        n_posts = len(c["posts"])
        cnt = f'<span class="marquee-count">{n_posts} 篇</span>' if n_posts else ""
        marquee_cards.append(
            f'<a class="marquee-card" href="{rel}{esc(c["href"])}">'
            f"{art_html}"
            f'<div class="marquee-card-body">'
            f'<div class="marquee-card-head"><strong>{esc(c["title"])}</strong>{cnt}</div>'
            f'<p>{esc(c["summary"])}</p>'
            f"</div></a>"
        )
    # Duplicate sequence once for seamless infinite horizontal loop
    cards_once = "".join(marquee_cards)
    projects_marquee_html = ""
    if marquee_cards:
        projects_marquee_html = f"""<section class="mono-more-projects" aria-label="探索更多项目">
  <div class="mono-more-head">
    <span class="mono-more-title">探索更多项目</span>
    <div class="mono-more-controls">
      <button type="button" class="marquee-step" data-dir="-1" aria-label="向左浏览项目">
        <svg viewBox="0 0 24 24" aria-hidden="true"><polyline points="15 18 9 12 15 6"/></svg>
      </button>
      <button type="button" class="marquee-step" data-dir="1" aria-label="向右浏览项目">
        <svg viewBox="0 0 24 24" aria-hidden="true"><polyline points="9 18 15 12 9 6"/></svg>
      </button>
      <a class="mono-more-all" href="{rel}projects/">全部项目 →</a>
    </div>
  </div>
  <div class="marquee-viewport" data-marquee>
    <div class="marquee-track">
      <div class="marquee-group">{cards_once}</div>
      <div class="marquee-group" aria-hidden="true">{cards_once}</div>
    </div>
  </div>
</section>"""

    # Sticky Full-Width Top Chapter Bar (auto-reveals after scrolling past hero) + Opening Hero TOC
    h2_sections = [t for t in post["toc"] if t["level"] == 2]
    chapter_nav_html = ""
    hero_toc_html = ""
    if h2_sections:
        dd_items = []
        hero_toc_items = []
        first_num, first_title = "01", post["title"]
        for idx, t in enumerate(h2_sections, 1):
            m_num = re.match(r"^(\d{2})\s+(.+)$", t["title"])
            num_str = m_num.group(1) if m_num else f"{idx:02d}"
            clean_title = m_num.group(2) if m_num else t["title"]
            if idx == 1:
                first_num, first_title = num_str, clean_title
            active_cls = ' class="is-active"' if idx == 1 else ""
            dd_items.append(
                f'<li><a{active_cls} href="#{esc(t["id"])}" data-num="{esc(num_str)}" data-title="{esc(clean_title)}">'
                f'<span class="chapter-num">{esc(num_str)}</span>'
                f'<span>{esc(clean_title)}</span></a></li>'
            )
            hero_toc_items.append(
                f'<li><a href="#{esc(t["id"])}">'
                f'<span class="hero-toc-num">{esc(num_str)}</span>'
                f'<span>{esc(clean_title)}</span></a></li>'
            )
        chapter_nav_html = f"""<nav class="chapter-nav" id="chapter-nav" aria-label="文章章节目录">
  <button type="button" class="chapter-bar-btn" id="chapter-bar-toggle" aria-expanded="false" aria-controls="chapter-dropdown">
    <span class="chapter-bar-current">
      <span class="chapter-num" id="chapter-current-num">{esc(first_num)}</span>
      <span class="chapter-bar-title" id="chapter-current-title">{esc(first_title)}</span>
    </span>
    <svg class="chapter-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>
  </button>
  <div class="chapter-dropdown" id="chapter-dropdown">
    <ol class="chapter-dropdown-list">
      {"".join(dd_items)}
    </ol>
    {series_html}
  </div>
</nav>"""
        hero_toc_html = f'<ol class="hero-toc-list">{"".join(hero_toc_items)}</ol>'

    # Hero cover image (supports external image URL https://... OR local figures/...)
    hero_img_raw = post.get("hero_image") or post.get("cover_figure") or ""
    hero_cover_html = ""
    if hero_img_raw:
        img_cap = post.get("hero_caption", "")
        cap_html = f"<figcaption>{esc(img_cap)}</figcaption>" if img_cap else ""
        hero_cover_html = (
            f'<figure class="hero-cover">'
            f'<div class="mono-figure-media" data-zoom-src="{esc(hero_img_raw)}" data-zoom-caption="{esc(img_cap or post["title"])}">'
            f'<img src="{esc(hero_img_raw)}" alt="{esc(post["title"])}">'
            f"</div>{cap_html}</figure>"
        )

    # Pull opening :::lead block into hero-center right beneath the cover image
    body_html = post["html"]
    hero_lead_html = ""
    m_lead = re.match(r"^\s*(<div class=\"mono-lead\">[\s\S]*?</div>)\s*", body_html)
    if m_lead:
        hero_lead_html = m_lead.group(1)
        body_html = body_html[m_lead.end():]

    # Right-column metadata table (Published / Collection / Topics / Reading / Series)
    meta_rows = [
        f'<div class="hero-meta-row"><dt>发布日期</dt><dd>{esc(post["date"])}</dd></div>'
    ]
    if coll:
        coll_label = "所属项目" if coll["type"] == "project" else "所属主题"
        meta_rows.append(
            f'<div class="hero-meta-row"><dt>{coll_label}</dt><dd>{coll_link}</dd></div>'
        )
    if post.get("tags"):
        tag_items = "".join(f"<span>{esc(tg)}</span>" for tg in post["tags"])
        meta_rows.append(
            f'<div class="hero-meta-row"><dt>关键词</dt><dd class="hero-meta-stack">{tag_items}</dd></div>'
        )
    meta_rows.append(
        f'<div class="hero-meta-row"><dt>阅读规格</dt><dd class="hero-meta-stack">'
        f'<span>约 {post["reading_minutes"]} 分钟</span>'
        f'<span>{esc(post["spec_badge"])}</span></dd></div>'
    )
    if coll and len(coll["posts"]) > 1:
        sib_links = "".join(
            ('<a class="is-current" ' if sp is post else "<a ")
            + f'href="{rel}{esc(sp["href"])}">{esc(sp["chapter_label"] or "")} {esc(sp["title"].split("：")[0])}</a>'
            for sp in coll["posts"]
        )
        meta_rows.append(
            f'<div class="hero-meta-row"><dt>系列章节</dt><dd class="hero-meta-stack">{sib_links}</dd></div>'
        )

    subtitle_html = f'<p class="mono-subtitle">{esc(post["subtitle"])}</p>' if post["subtitle"] else ""

    body = f"""<div class="read-progress" aria-hidden="true"></div>
{chapter_nav_html}
<article>
  <header class="mono-hero-header">
    <nav class="mono-breadcrumb" aria-label="面包屑">
      <a href="{rel}index.html">首页</a>
      {breadcrumb_mid}
      <span class="sep">/</span>
      <span>{esc(post['kind'])}</span>
    </nav>
    <h1 class="mono-title">{esc(post['title'])}</h1>
    {subtitle_html}
  </header>

  <section class="mono-hero-stage" id="mono-hero-stage">
    <aside class="hero-toc" aria-label="章节速览">
      {hero_toc_html}
    </aside>

    <div class="hero-center">
      {hero_cover_html}
      {hero_lead_html}
    </div>

    <aside class="hero-meta" aria-label="文章基础信息">
      <dl class="hero-meta-list">
        {"".join(meta_rows)}
      </dl>
    </aside>
  </section>

  <div class="mono-shell">
    <div class="mono-main">
      <div class="mono-prose">
        {body_html}
      </div>

      <div class="mono-after">
        {pager_html}
        {projects_marquee_html}
        {build_wechat_colophon(site, rel, qr_path, card_id="wechat-card")}
      </div>
    </div>
  </div>
</article>"""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
{build_head(f"{post['title']} · {site['author']['name']}", post["summary"], rel, versions, extra_css=["monograph.css"], with_katex=post["has_math"])}
<body class="page-article">
{build_header(site, rel, active="writing")}
{body}
{build_footer(site, rel)}
<script src="{rel}assets/site.js?v={versions['site.js']}"></script>
</body>
</html>
"""


# ---------------------------------------------------------------- RSS feed


def build_rss(site: dict[str, Any], posts: list[dict[str, Any]]) -> str:
    base = site["site_url"].rstrip("/")
    items = []
    for p in posts[:30]:
        url = f"{base}/{p['href']}"
        items.append(
            f"""    <item>
      <title>{esc(p['title'])}</title>
      <link>{esc(url)}</link>
      <guid>{esc(url)}</guid>
      <pubDate>{esc(p['date'])}</pubDate>
      <description>{esc(p['summary'])}</description>
    </item>"""
        )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{esc(site['site_title'])}</title>
    <link>{esc(base)}/</link>
    <description>{esc(site['hero']['subheadline'])}</description>
    <language>zh-CN</language>
{chr(10).join(items)}
  </channel>
</rss>
"""


# ---------------------------------------------------------------- build pipeline


def build() -> None:
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir(parents=True, exist_ok=True)

    # Copy static assets & compute cache-bust hashes
    out_assets = OUTPUT / "assets"
    out_assets.mkdir(parents=True, exist_ok=True)

    versions: dict[str, str] = {}
    for css_name in ("tokens.css", "site.css", "monograph.css"):
        src_p = STYLES / css_name
        shutil.copy2(src_p, out_assets / css_name)
        versions[css_name] = asset_hash(src_p)

    js_p = SCRIPTS / "site.js"
    shutil.copy2(js_p, out_assets / "site.js")
    versions["site.js"] = asset_hash(js_p)

    if ASSETS.exists():
        for item in ASSETS.iterdir():
            dest = out_assets / item.name
            if item.is_dir():
                shutil.copytree(item, dest, dirs_exist_ok=True)
            elif item.is_file():
                shutil.copy2(item, dest)

    qr_path = detect_wechat_qr()
    site = load_site()
    collections = load_collections()
    posts = load_posts(collections)

    # 1. Homepage
    home_html = build_homepage(site, collections, posts, versions, qr_path)
    (OUTPUT / "index.html").write_text(home_html, encoding="utf-8")
    print(f"Built: {OUTPUT / 'index.html'}")

    # 2. All Projects Archive + Individual Collection Hubs
    proj_index_dir = OUTPUT / "projects"
    proj_index_dir.mkdir(parents=True, exist_ok=True)
    (proj_index_dir / "index.html").write_text(
        build_all_projects_page(site, collections, versions, qr_path), encoding="utf-8"
    )
    print(f"Built: {proj_index_dir / 'index.html'}")

    for coll in collections.values():
        c_out = OUTPUT / coll["url_prefix"] / coll["slug"]
        c_out.mkdir(parents=True, exist_ok=True)
        html_out = build_collection_page(site, coll, versions, qr_path)
        (c_out / "index.html").write_text(html_out, encoding="utf-8")
        print(f"Built: {c_out / 'index.html'}")

    # 3. Monograph Posts + figures + legacy redirects
    for p in posts:
        p_out = OUTPUT / "posts" / p["slug"]
        p_out.mkdir(parents=True, exist_ok=True)
        fig_dir = p["dir"] / "figures"
        if fig_dir.exists():
            shutil.copytree(fig_dir, p_out / "figures", dirs_exist_ok=True)
        html_out = build_post_page(site, p, posts, collections, versions, qr_path)
        (p_out / "index.html").write_text(html_out, encoding="utf-8")
        print(f"Built: {p_out / 'index.html'}")

        # Optional legacy redirects (e.g. old projects/moss/overview.html -> ../../posts/moss-01-overview/)
        for old_rel in p.get("legacy_redirects", []):
            old_path = OUTPUT / old_rel
            old_path.parent.mkdir(parents=True, exist_ok=True)
            depth = len(Path(old_rel).parent.parts)
            target = ("../" * depth) + p["href"]
            redirect_html = (
                f'<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
                f'<meta http-equiv="refresh" content="0; url={esc(target)}">'
                f'<link rel="canonical" href="{esc(target)}">'
                f'<title>{esc(p["title"])}</title></head>'
                f'<body><p>正在跳转到 <a href="{esc(target)}">{esc(p["title"])}</a>…</p></body></html>'
            )
            old_path.write_text(redirect_html, encoding="utf-8")

    # 4. RSS Feed
    (OUTPUT / "feed.xml").write_text(build_rss(site, posts), encoding="utf-8")
    print(f"Built: {OUTPUT / 'feed.xml'} ({len(posts)} posts, {len(collections)} collections)")


if __name__ == "__main__":
    build()
