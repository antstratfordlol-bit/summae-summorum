"""
build_site.py
Static site generator for 'Summae Summorum', uniting:
  1. Summa Summorum contra Iudaeos
  2. Summa Summorum contra Mahometismum
  3. Summa Summorum contra Schismaticos, Haereticos, et Pseudo-Christianos
into a single classical, searchable, offline-capable web library.
"""

import os
import re
import json
import html
import shutil
import markdown

BASE_APOLOGETICS = r"C:\Users\antst\Documents\40. My Works\02 Apologetics & Theology"
SITE_DIR = os.path.join(BASE_APOLOGETICS, "Summae Summorum")
ASSETS_DIR = os.path.join(SITE_DIR, "assets")
COVERS_DIR = os.path.join(ASSETS_DIR, "covers")
JS_DIR = os.path.join(ASSETS_DIR, "js")
DOWNLOADS_DIR = os.path.join(SITE_DIR, "downloads")


def convert_mermaid_diagram(mermaid_code):
    """Converts a mermaid flowchart into a clean ASCII diagram box."""
    lines = mermaid_code.strip().split("\n")
    nodes = {}
    edges = []
    subgraph_title = None

    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith(("flowchart", "graph", "classDef", "style ", "linkStyle")):
            continue
        if line.startswith("subgraph"):
            subgraph_title = line.replace("subgraph", "").strip()
            continue
        if line == "end":
            continue

        for match in re.finditer(r'([A-Za-z0-9_]+)\[\"(.*?)\"\]', line):
            nodes[match.group(1)] = match.group(2)
        for match in re.finditer(r'([A-Za-z0-9_]+)\(\"(.*?)\"\)', line):
            nodes[match.group(1)] = match.group(2)
        for match in re.finditer(r'([A-Za-z0-9_]+)\[([^\"\]]+)\]', line):
            if match.group(1) not in nodes:
                nodes[match.group(1)] = match.group(2)

        edge_match = re.match(r'([A-Za-z0-9_]+).*?--+>(?:\|\"?(.*?)\"?\|)?\s*([A-Za-z0-9_]+)', line)
        if edge_match:
            src = edge_match.group(1)
            lbl = edge_match.group(2) or ""
            dst = edge_match.group(3)
            edges.append((src, lbl, dst))

    out = []
    if subgraph_title:
        out.append(f"[ {subgraph_title} ]")
    if edges:
        for src, lbl, dst in edges:
            src_txt = nodes.get(src, src).replace("<br/>", " / ").replace("<br>", " / ")
            dst_txt = nodes.get(dst, dst).replace("<br/>", " / ").replace("<br>", " / ")
            if lbl:
                out.append(f"  {src_txt}  --({lbl})-->  {dst_txt}")
            else:
                out.append(f"  {src_txt}  -->  {dst_txt}")
    else:
        for nid, ntxt in nodes.items():
            clean_txt = ntxt.replace("<br/>", " / ").replace("<br>", " / ")
            out.append(f"  * {clean_txt}")

    if not out:
        return f'<pre class="diagram-box">{html.escape(mermaid_code.strip())}</pre>'
    return '<pre class="diagram-box">' + html.escape("\n".join(out)) + "</pre>"


def smart_title_case(s):
    """Converts ALL-CAPS headings into clean Title Case, preserving Roman numerals I-IV and Latin."""
    minor = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "versus", "et"}
    roman_suffixes = {"I", "II", "III", "IV", "V", "VI"}
    words = s.split(" ")
    out = []
    for idx, w in enumerate(words):
        # Preserve Roman numerals like I, II, III, IV (with optional colon/comma)
        stripped = w.strip(":,;")
        if stripped in roman_suffixes:
            out.append(w)
            continue
        # Handle words with asterisks or quotes
        def cap_word(token):
            m = re.match(r"^([*\"'(\[]*)(.*?)([*\"'\).,;:!?]*)$", token)
            if not m:
                return token
            pre, core, post = m.groups()
            low = core.lower()
            if idx > 0 and not out[-1].endswith(":") and low in minor:
                return pre + low + post
            if "-" in low:
                parts = [p.capitalize() for p in low.split("-")]
                return pre + "-".join(parts) + post
            if "'" in low or "’" in low:
                # Handle possessive or contractions like JEHOVAH'S -> Jehovah's
                sep = "'" if "'" in low else "’"
                parts = low.split(sep)
                return pre + parts[0].capitalize() + sep + sep.join(parts[1:]) + post
            return pre + low.capitalize() + post

        out.append(cap_word(w))
    return " ".join(out)


def normalise_chapter_headings(md_text):
    """Unifies Roman-numeral and ALL-CAPS chapter headings into 'Chapter N' Title Case."""
    def repl_h(match):
        hashes = match.group(1)
        rom = match.group(2)
        rest = match.group(3) or ""
        num = roman_to_int(rom)
        if rest:
            # Strip leading ': ' and title-case if mostly uppercase
            colon_part = rest
            if colon_part.startswith(":"):
                body = colon_part[1:].strip()
                if body.isupper() or sum(1 for c in body if c.isupper()) > sum(1 for c in body if c.islower()):
                    body = smart_title_case(body)
                return f"{hashes} Chapter {num}: {body}"
        return f"{hashes} Chapter {num}{rest}"

    return re.sub(
        r"^(#{1,2})\s+CHAPTER\s+([IVXLCDM]+)(:.*)?$",
        repl_h,
        md_text,
        flags=re.MULTILINE,
    )


def preprocess_markdown(md_text):
    """Cleans headings, Mermaid blocks, and local file:/// links before HTML conversion."""
    text = normalise_chapter_headings(md_text)

    def repl_mermaid(match):
        return "\n\n" + convert_mermaid_diagram(match.group(1)) + "\n\n"

    text = re.sub(r"```mermaid\s*\n(.*?)\n```", repl_mermaid, text, flags=re.DOTALL)
    # Replace local file:/// links with bold labels
    text = re.sub(r"\[([^\]]+)\]\(file:///[^\)]+\)", r"**\1**", text)
    return text


def roman_to_int(s):
    vals = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    total = 0
    prev = 0
    for ch in reversed(s.upper()):
        v = vals.get(ch, 0)
        if v < prev:
            total -= v
        else:
            total += v
            prev = v
    return total


def extract_title(md_text, fallback):
    """Extracts a clean human-readable title from a chapter markdown file."""
    md_text = normalise_chapter_headings(md_text)
    lines = [ln.strip() for ln in md_text.splitlines() if ln.strip()]

    # Find '# Chapter N' and take the '## ' heading that immediately follows it
    for idx, ln in enumerate(lines):
        if ln.startswith("# ") and not ln.startswith("##"):
            h = ln.lstrip("#").strip()
            m = re.match(r"^Chapter\s+(\d+)$", h, re.IGNORECASE)
            if m:
                chap_num = m.group(1)
                for nxt in lines[idx + 1:]:
                    if nxt.startswith("## ") and not nxt.startswith("###"):
                        sub = nxt.lstrip("#").strip().replace("*", "")
                        return f"Chapter {chap_num}: {sub}"
                return f"Chapter {chap_num}"

    h1s = [ln.lstrip("#").strip() for ln in lines if ln.startswith("# ") and not ln.startswith("##")]
    h2s = [ln.lstrip("#").strip() for ln in lines if ln.startswith("## ") and not ln.startswith("###")]

    # Handle '# PROLEGOMENA' or '# EPILOGUE' paired with a secondary heading
    for h in h1s:
        if h.upper() in ("PROLEGOMENA", "EPILOGUE"):
            label = h.capitalize()
            other_h1 = [x for x in h1s if x != h and not x.upper().startswith(("PART ", "PARS "))]
            if other_h1:
                return f"{label}: {other_h1[0].replace('*', '')}"
            if h2s:
                sub = re.sub(r"^[IVXLCDM]+\.\s*", "", h2s[0]).replace("*", "")
                return f"{label}: {sub}"
            return label

    for h in h1s:
        if not h.upper().startswith(("PART ", "PARS ")):
            clean = h.replace("*", "")
            m_cap = re.match(r"^Caput\s+([IVXLCDM]+):\s*(.*)$", clean, re.IGNORECASE)
            if m_cap:
                num = roman_to_int(m_cap.group(1))
                return f"Chapter {num}: {m_cap.group(2)}"
            return clean

    if h2s:
        return h2s[0].replace("*", "")
    return fallback


def strip_markdown_to_plain(md_text):
    """Creates plain-text excerpt for search indexing."""
    txt = re.sub(r"```.*?```", " ", md_text, flags=re.DOTALL)
    txt = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", txt)
    txt = re.sub(r"[#*_`>|]", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def get_iudaeos_chapters(src_dir):
    ordered = [
        ("Frontmatter", "Frontmatter", "00_Title_Page.md"),
        ("Frontmatter", "Frontmatter", "01_Dedication.md"),
        ("Frontmatter", "Frontmatter", "02_Preface.md"),
        ("Part I: Propositio", "Part I - Propositio", "Ch01_Methodological_Rule.md"),
        ("Part I: Propositio", "Part I - Propositio", "Ch02_Nature_Purpose_Old_Law.md"),
        ("Part I: Propositio", "Part I - Propositio", "Ch03_Cessation_Ceremonial_Precepts.md"),
        ("Part I: Propositio", "Part I - Propositio", "Ch04_Moral_Law_Preserved_Perfected.md"),
        ("Part I: Propositio", "Part I - Propositio", "Ch05_Tanakh_Foundations_Trinity.md"),
        ("Part I: Propositio", "Part I - Propositio", "Ch06_Prophetic_Necessity_Incarnation.md"),
        ("Part I: Propositio", "Part I - Propositio", "Ch07_Suffering_Servant_Isaiah_53.md"),
        ("Part I: Propositio", "Part I - Propositio", "Ch08_Danielic_Timeline.md"),
        ("Part I: Propositio", "Part I - Propositio", "Ch09_Promise_New_Covenant.md"),
        ("Part I: Propositio", "Part I - Propositio", "Ch10_Royal_Priesthood_Melchizedek.md"),
        ("Part II: Objectio", "Part II - Objectio", "Ch11_Maimonides_Rambam.md"),
        ("Part II: Objectio", "Part II - Objectio", "Ch12_Nahmanides_Barcelona.md"),
        ("Part II: Objectio", "Part II - Objectio", "Ch13_Isaac_of_Troki.md"),
        ("Part II: Objectio", "Part II - Objectio", "Ch14_Modern_Anti_Missionary.md"),
        ("Part II: Objectio", "Part II - Objectio", "Ch15_Aryeh_Kaplan_Torah_Immutability.md"),
        ("Part II: Objectio", "Part II - Objectio", "Ch16_Trinitarian_Godhead_Problem.md"),
        ("Part II: Objectio", "Part II - Objectio", "Ch17_Missing_Messianic_Peace.md"),
        ("Part II: Objectio", "Part II - Objectio", "Ch18_Genealogical_Dilemmas.md"),
        ("Part III: Responsio", "Part III - Responsio", "Ch19_Justin_Martyr_Dialogue.md"),
        ("Part III: Responsio", "Part III - Responsio", "Ch20_Michael_Brown.md"),
        ("Part III: Responsio", "Part III - Responsio", "Ch21_Brant_Pitre.md"),
        ("Part III: Responsio", "Part III - Responsio", "Ch22_Roy_Schoeman.md"),
        ("Part III: Responsio", "Part III - Responsio", "Ch23_David_Moss_Hebrew_Catholics.md"),
        ("Part III: Responsio", "Part III - Responsio", "Ch24_Resolution_Isaiah_53.md"),
        ("Part III: Responsio", "Part III - Responsio", "Ch25_Dual_Messiah_Tradition.md"),
        ("Part III: Responsio", "Part III - Responsio", "Ch26_Two_Powers_in_Heaven.md"),
        ("Part III: Responsio", "Part III - Responsio", "Ch27_Master_Thomistic_Synthesis.md"),
        ("Part IV: Fidelitas et Destructio", "Part IV - Fidelitas et Destructio", "Ch28_Yom_Kippur_Miracle.md"),
        ("Part IV: Fidelitas et Destructio", "Part IV - Fidelitas et Destructio", "Ch29_Missing_Atonement.md"),
        ("Part IV: Fidelitas et Destructio", "Part IV - Fidelitas et Destructio", "Ch30_Talmudic_Acknowledgement_Jesus.md"),
        ("Part IV: Fidelitas et Destructio", "Part IV - Fidelitas et Destructio", "Ch31_Bar_Kokhba_Disaster.md"),
        ("Part IV: Fidelitas et Destructio", "Part IV - Fidelitas et Destructio", "Ch32_Rabbinic_Admission_Isaiah_53.md"),
        ("Part IV: Fidelitas et Destructio", "Part IV - Fidelitas et Destructio", "Ch33_Chronological_Breakdown.md"),
        ("Part IV: Fidelitas et Destructio", "Part IV - Fidelitas et Destructio", "Ch34_Oral_Torah_Dilemma.md"),
        ("Part IV: Fidelitas et Destructio", "Part IV - Fidelitas et Destructio", "Ch35_Epilogue_Nostra_Aetate.md"),
        ("Backmatter", "Backmatter", "Bibliography.md"),
        ("Backmatter", "Backmatter", "Index_Locorum.md"),
    ]
    res = []
    for idx, (part, folder, fname) in enumerate(ordered):
        fpath = os.path.join(src_dir, folder, fname)
        slug = f"{idx+1:02d}_{os.path.splitext(fname)[0].lower()}.html"
        res.append((part, fpath, slug))
    return res


def get_mahomet_chapters(src_dir):
    files = [f for f in os.listdir(src_dir) if f.startswith("SCG_CI_") and f.endswith(".md")]

    def sort_key(f):
        if f == "SCG_CI_0_Prolegomena.md":
            return (0, 0)
        if f == "SCG_CI_Epilogue_Intellectual_Charity.md":
            return (5, 999)
        m = re.search(r"_P(\d+)_Ch(\d+)_", f)
        if m:
            return (int(m.group(1)), int(m.group(2)))
        return (9, 999)

    files.sort(key=sort_key)
    part_names = {
        0: "Prolegomena",
        1: "Part I: Propositio",
        2: "Part II: Objectio",
        3: "Part III: Responsio",
        4: "Part IV: Destructio",
        5: "Epilogue",
    }
    res = []
    for idx, fname in enumerate(files):
        pk = sort_key(fname)[0]
        part = part_names.get(pk, "Appendix")
        slug = f"{idx+1:02d}_{os.path.splitext(fname)[0].lower()}.html"
        res.append((part, os.path.join(src_dir, fname), slug))
    return res


def get_schismaticos_chapters(src_dir):
    files = [f for f in os.listdir(src_dir) if f.startswith("SCSH_") and f.endswith(".md")]

    def sort_key(f):
        if f == "SCSH_0_Prolegomena.md":
            return (0, 0)
        if "Epilogue" in f:
            return (5, 999)
        m = re.search(r"_P(\d+)_Ch(\d+)_", f)
        if m:
            return (int(m.group(1)), int(m.group(2)))
        return (9, 999)

    files.sort(key=sort_key)
    part_names = {
        0: "Prolegomena",
        1: "Part I: Propositio",
        2: "Part II: Objectio",
        3: "Part III: Responsio",
        4: "Part IV: Destructio",
        5: "Epilogue",
    }
    res = []
    for idx, fname in enumerate(files):
        pk = sort_key(fname)[0]
        part = part_names.get(pk, "Appendix")
        slug = f"{idx+1:02d}_{os.path.splitext(fname)[0].lower()}.html"
        res.append((part, os.path.join(src_dir, fname), slug))
    return res


VOLUMES = [
    {
        "slug": "contra-iudaeos",
        "title": "Summa Summorum contra Iudaeos",
        "short_title": "Contra Iudaeos",
        "subtitle": "A Modern Thomistic Apologetic and Exegetical Dialogue with Rabbinic Judaism",
        "tag": "Treatise I · Dialogue with Israel",
        "description": "Rooted in Saint Thomas Aquinas's Treatise on the Old Law (ST I-II, qq. 98–105), St Justin Martyr, and the Dominican tradition, this 35-chapter work examines the Tanakh, classical and modern Jewish objections, Catholic fulfillment, and internal Talmudic admissions.",
        "src_dir": os.path.join(BASE_APOLOGETICS, "Summa Summorum contra Iudaeos"),
        "cover_src": os.path.join(BASE_APOLOGETICS, "Summa Summorum contra Iudaeos", "cover.jpg"),
        "cover_out": "contra-iudaeos.jpg",
        "epub_src": os.path.join(BASE_APOLOGETICS, "Summa Summorum contra Iudaeos", "Summa_Summorum_contra_Iudaeos.epub"),
        "epub_out": "Summa_Summorum_contra_Iudaeos.epub",
        "collector": get_iudaeos_chapters,
    },
    {
        "slug": "contra-mahometismum",
        "title": "Summa Summorum contra Mahometismum",
        "short_title": "Contra Mahometismum",
        "subtitle": "A Modern Thomistic Apologetic and Philosophical Dialogue with Islam",
        "tag": "Treatise II · Dialogue with Islam",
        "description": "Following the Summa contra Gentiles, this 44-chapter treatise engages classical Islamic philosophy (Al-Ghazali, Ibn Rushd, Ibn Taymiyyah) and contemporary apologetics through natural theology, divine simplicity, historical criticism, and the internal coherence of Islamic sources.",
        "src_dir": os.path.join(BASE_APOLOGETICS, "Summa Summorum contra Mahometismum"),
        "cover_src": os.path.join(BASE_APOLOGETICS, "Summa Summorum contra Mahometismum", "cover.jpg"),
        "cover_out": "contra-mahometismum.jpg",
        "epub_src": os.path.join(BASE_APOLOGETICS, "Summa Summorum contra Mahometismum", "Summa_Summorum_contra_Mahometismum.epub"),
        "epub_out": "Summa_Summorum_contra_Mahometismum.epub",
        "collector": get_mahomet_chapters,
    },
    {
        "slug": "contra-schismaticos",
        "title": "Summa Summorum contra Schismaticos, Haereticos, et Pseudo-Christianos",
        "short_title": "Contra Schismaticos",
        "subtitle": "A Modern Thomistic Apologetic for Catholic Unity Against Schism, Heresy, and Pseudo-Christianity",
        "tag": "Treatise III · Christian Unity",
        "description": "A 45-chapter defence of the One, Holy, Catholic, and Apostolic Church, addressing Eastern Orthodoxy (Filioque, Papal Primacy, Palamism), Oriental Orthodoxy, Protestantism (Sola Scriptura, Sola Fide, Eucharist), Traditionalist schisms, and non-Trinitarian sects.",
        "src_dir": os.path.join(BASE_APOLOGETICS, "Summa Summorum contra Schismaticos, Haereticos, et Pseudo-Christianos"),
        "cover_src": os.path.join(BASE_APOLOGETICS, "Summa Summorum contra Schismaticos, Haereticos, et Pseudo-Christianos", "cover.jpg"),
        "cover_out": "contra-schismaticos.jpg",
        "epub_src": os.path.join(BASE_APOLOGETICS, "Summa Summorum contra Schismaticos, Haereticos, et Pseudo-Christianos", "Summa_Summorum_contra_Schismaticos.epub"),
        "epub_out": "Summa_Summorum_contra_Schismaticos.epub",
        "collector": get_schismaticos_chapters,
    },
]


def render_topbar(root_rel, active_slug="", show_reader_controls=False):
    menu_btn = '<button id="mobileMenuBtn" class="icon-btn mobile-menu-btn" type="button">Chapters</button>' if show_reader_controls else ""
    font_btns = (
        '<button id="fontDec" class="icon-btn" type="button" title="Decrease font size">A-</button>'
        '<button id="fontInc" class="icon-btn" type="button" title="Increase font size">A+</button>'
    ) if show_reader_controls else ""

    nav_links = [
        ("Home", f"{root_rel}index.html", active_slug == "home"),
        ("Contra Iudaeos", f"{root_rel}contra-iudaeos/index.html", active_slug == "contra-iudaeos"),
        ("Contra Mahometismum", f"{root_rel}contra-mahometismum/index.html", active_slug == "contra-mahometismum"),
        ("Contra Schismaticos", f"{root_rel}contra-schismaticos/index.html", active_slug == "contra-schismaticos"),
    ]
    nav_html = "\n".join(
        f'<a href="{href}" class="{"active" if is_act else ""}">{label}</a>'
        for label, href, is_act in nav_links
    )

    return f"""<header class="topbar">
  <a class="topbar-brand" href="{root_rel}index.html">
    <span class="topbar-cross">+</span>
    <span>Summae Summorum</span>
  </a>
  <nav class="topbar-nav">
    {nav_html}
  </nav>
  <div class="topbar-controls">
    {menu_btn}
    {font_btns}
    <button id="themeToggle" class="icon-btn" type="button" title="Toggle reading theme">Nocturne</button>
  </div>
</header>"""


def render_footer():
    return """<footer class="site-footer">
  <div class="motto">Ad Maiorem Dei Gloriam</div>
  <div>Summae Summorum &middot; By a Sinner &middot; Romae, Anno Domini MMXXVI</div>
</footer>"""


def wrap_page(title, root_rel, body_html, active_slug="", show_reader_controls=False, extra_scripts=""):
    topbar = render_topbar(root_rel, active_slug=active_slug, show_reader_controls=show_reader_controls)
    footer = render_footer()
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(title)} | Summae Summorum</title>
  <link rel="stylesheet" href="{root_rel}assets/css/style.css" />
</head>
<body>
  {topbar}
  {body_html}
  {footer}
  {extra_scripts}
  <script src="{root_rel}assets/js/app.js"></script>
</body>
</html>
"""


def main():
    os.makedirs(COVERS_DIR, exist_ok=True)
    os.makedirs(JS_DIR, exist_ok=True)
    os.makedirs(DOWNLOADS_DIR, exist_ok=True)

    md_converter = markdown.Markdown(
        extensions=["tables", "fenced_code", "footnotes", "toc"]
    )

    search_index = []
    volume_summaries = []

    for vol in VOLUMES:
        slug = vol["slug"]
        vol_out_dir = os.path.join(SITE_DIR, slug)
        os.makedirs(vol_out_dir, exist_ok=True)

        # Copy cover and EPUB
        if os.path.exists(vol["cover_src"]):
            shutil.copy2(vol["cover_src"], os.path.join(COVERS_DIR, vol["cover_out"]))
        if os.path.exists(vol["epub_src"]):
            shutil.copy2(vol["epub_src"], os.path.join(DOWNLOADS_DIR, vol["epub_out"]))

        raw_chapters = vol["collector"](vol["src_dir"])
        chapters = []

        for part, fpath, out_name in raw_chapters:
            with open(fpath, "r", encoding="utf-8") as fh:
                raw_md = fh.read()
            title = extract_title(raw_md, os.path.splitext(os.path.basename(fpath))[0])
            clean_md = preprocess_markdown(raw_md)
            md_converter.reset()
            body_html = md_converter.convert(clean_md)
            plain_text = strip_markdown_to_plain(raw_md)

            chapters.append({
                "part": part,
                "title": title,
                "slug": out_name,
                "body_html": body_html,
            })

            search_index.append({
                "book": vol["short_title"],
                "part": part,
                "title": title,
                "url": f"{slug}/{out_name}",
                "text": plain_text[:12000],
            })

        # Group chapters by part for sidebar and volume TOC
        parts_ordered = []
        parts_map = {}
        for ch in chapters:
            if ch["part"] not in parts_map:
                parts_map[ch["part"]] = []
                parts_ordered.append(ch["part"])
            parts_map[ch["part"]].append(ch)

        # Build chapter pages
        for i, ch in enumerate(chapters):
            sidebar_parts_html = []
            for p_name in parts_ordered:
                items_html = []
                for item in parts_map[p_name]:
                    act_cls = ' class="active"' if item["slug"] == ch["slug"] else ""
                    items_html.append(f'<li><a href="{item["slug"]}"{act_cls}>{html.escape(item["title"])}</a></li>')
                sidebar_parts_html.append(
                    f'<div class="sidebar-part">'
                    f'<div class="sidebar-part-title">{html.escape(p_name)}</div>'
                    f'<ul class="sidebar-list">{"".join(items_html)}</ul>'
                    f'</div>'
                )

            sidebar_html = f"""<aside id="readerSidebar" class="sidebar">
  <div class="sidebar-header">
    <div class="sidebar-book-title">{html.escape(vol["short_title"])}</div>
    <a class="sidebar-back" href="index.html">&larr; Volume Table of Contents</a>
  </div>
  {"".join(sidebar_parts_html)}
</aside>"""

            prev_link = ""
            if i > 0:
                p_ch = chapters[i - 1]
                prev_link = (
                    f'<a class="prev-link" href="{p_ch["slug"]}">'
                    f'<span class="nav-label">&larr; Previous</span>'
                    f'<span class="nav-title">{html.escape(p_ch["title"])}</span>'
                    f'</a>'
                )
            else:
                prev_link = '<div></div>'

            next_link = ""
            if i < len(chapters) - 1:
                n_ch = chapters[i + 1]
                next_link = (
                    f'<a class="next-link" href="{n_ch["slug"]}">'
                    f'<span class="nav-label">Next &rarr;</span>'
                    f'<span class="nav-title">{html.escape(n_ch["title"])}</span>'
                    f'</a>'
                )
            else:
                next_link = '<div></div>'

            reader_body = f"""<div class="reader-layout">
  {sidebar_html}
  <main class="reader-main">
    <article class="article-container">
      <div class="article-breadcrumb">
        <a href="../index.html">Summae Summorum</a> &rsaquo;
        <a href="index.html">{html.escape(vol["short_title"])}</a> &rsaquo;
        <span>{html.escape(ch["part"])}</span>
      </div>
      <div class="article-content">
        {ch["body_html"]}
      </div>
    </article>
    <nav class="chapter-nav">
      {prev_link}
      {next_link}
    </nav>
  </main>
</div>"""

            page_html = wrap_page(
                f"{ch['title']} · {vol['short_title']}",
                "../",
                reader_body,
                active_slug=slug,
                show_reader_controls=True,
            )
            with open(os.path.join(vol_out_dir, ch["slug"]), "w", encoding="utf-8") as fh:
                fh.write(page_html)

        # Build Volume Landing Page (<slug>/index.html)
        toc_cards = []
        for p_name in parts_ordered:
            lis = "".join(
                f'<li><a href="{item["slug"]}">{html.escape(item["title"])}</a></li>'
                for item in parts_map[p_name]
            )
            toc_cards.append(
                f'<section class="toc-part-card">'
                f'<h3>{html.escape(p_name)}</h3>'
                f'<ul class="toc-grid">{lis}</ul>'
                f'</section>'
            )

        first_ch_slug = chapters[0]["slug"] if chapters else "#"
        vol_body = f"""<div class="container">
  <section class="volume-hero">
    <img src="../assets/covers/{vol['cover_out']}" alt="{html.escape(vol['title'])}" />
    <div>
      <div class="volume-tag">{html.escape(vol['tag'])}</div>
      <h1 class="volume-title" style="font-size: 2rem;">{html.escape(vol['title'])}</h1>
      <p class="volume-subtitle">{html.escape(vol['subtitle'])}</p>
      <p>{html.escape(vol['description'])}</p>
      <div class="volume-actions" style="margin-top: 1.25rem;">
        <a class="btn btn-primary" href="{first_ch_slug}">Begin Reading</a>
        <a class="btn btn-secondary" href="../downloads/{vol['epub_out']}" download>Download EPUB</a>
      </div>
    </div>
  </section>
  {"".join(toc_cards)}
</div>"""

        vol_index_html = wrap_page(vol["title"], "../", vol_body, active_slug=slug)
        with open(os.path.join(vol_out_dir, "index.html"), "w", encoding="utf-8") as fh:
            fh.write(vol_index_html)

        volume_summaries.append({
            "slug": slug,
            "title": vol["title"],
            "subtitle": vol["subtitle"],
            "tag": vol["tag"],
            "description": vol["description"],
            "cover_out": vol["cover_out"],
            "epub_out": vol["epub_out"],
            "doc_count": len(chapters),
            "first_slug": first_ch_slug,
        })
        print(f"Built {slug}: {len(chapters)} documents.")

    # Write search_index.js
    with open(os.path.join(JS_DIR, "search_index.js"), "w", encoding="utf-8") as fh:
        fh.write("window.SUMMAE_SEARCH_INDEX = ")
        json.dump(search_index, fh, ensure_ascii=False)
        fh.write(";\n")
    print(f"Generated search_index.js with {len(search_index)} indexed documents.")

    # Build Main Trilogy Landing Page (index.html)
    cards_html = []
    for vs in volume_summaries:
        cards_html.append(f"""<article class="volume-card">
  <div class="volume-cover-wrap">
    <img src="assets/covers/{vs['cover_out']}" alt="{html.escape(vs['title'])}" />
  </div>
  <div class="volume-body">
    <div class="volume-tag">{html.escape(vs['tag'])}</div>
    <h3 class="volume-title">{html.escape(vs['title'])}</h3>
    <p class="volume-subtitle">{html.escape(vs['subtitle'])}</p>
    <p class="volume-desc">{html.escape(vs['description'])}</p>
    <div class="volume-meta">
      <span>{vs['doc_count']} Sections &amp; Chapters</span>
      <span>EPUB3 &amp; Web Edition</span>
    </div>
    <div class="volume-actions">
      <a class="btn btn-primary" href="{vs['slug']}/index.html">Read Treatise</a>
      <a class="btn btn-secondary" href="downloads/{vs['epub_out']}" download>EPUB</a>
    </div>
  </div>
</article>""")

    home_body = f"""<section class="hero">
  <div class="hero-inner">
    <div class="hero-monogram">+ I H S +</div>
    <h1>Summae Summorum</h1>
    <p class="hero-subtitle">A Modern Thomistic Apologetic Trilogy by a Sinner</p>
    <p class="hero-desc">
      Modelled upon Saint Thomas Aquinas&rsquo;s <em>Summa contra Gentiles</em> and <em>Summa Theologiae</em>,
      these three companion treatises conduct an exhaustive, charitable, and intellectually rigorous
      dialogue with Rabbinic Judaism, Islam, and separated Christian communions.
    </p>
    <div class="search-box-wrap">
      <input id="summaeSearch" class="search-input" type="search" placeholder="Search all three Summae (e.g., Isaiah 53, Filioque, Avicenna, Aquinas, Sola Fide)..." autocomplete="off" />
      <div id="searchResults" class="search-results"></div>
    </div>
  </div>
</section>

<main class="container">
  <div class="section-heading">
    <h2>The Three Treatises</h2>
    <p>Select a volume to read online or download the complete EPUB3 edition</p>
  </div>
  <div class="trilogy-grid">
    {"".join(cards_html)}
  </div>
</main>

<section class="arch-strip">
  <div class="section-heading" style="margin-bottom: 1.75rem;">
    <h2>Four-Part Scholastic Architecture</h2>
    <p>Every volume follows the classical disputational method of intellectual charity</p>
  </div>
  <div class="arch-grid">
    <div class="arch-card">
      <h3>I. Propositio</h3>
      <p>The positive Catholic, Scriptural, and Thomistic case established upon shared principles of natural reason and revelation.</p>
    </div>
    <div class="arch-card">
      <h3>II. Objectio</h3>
      <p>The strongest classical and contemporary objections presented in their full force without caricature or evasion.</p>
    </div>
    <div class="arch-card">
      <h3>III. Responsio</h3>
      <p>The Patristic, exegetical, and scholastic synthesis resolving every objection in the light of the divine Logos.</p>
    </div>
    <div class="arch-card">
      <h3>IV. Fidelitas et Destructio</h3>
      <p>A respectful internal coherence critique demonstrating that the fullness of truth subsists in the Catholic Church.</p>
    </div>
  </div>
</section>

<section class="guide-section">
  <div class="section-heading">
    <h2>How to Read These Treatises</h2>
    <p>A brief guide to the scholastic method and what is helpful before beginning</p>
  </div>
  <div class="guide-grid">
    <article class="guide-card">
      <h3>1. A Cumulative, Sequential Method</h3>
      <p>
        Although these volumes are fully searchable for quick reference, they are written in the classical
        <strong>scholastic</strong> tradition and are designed to be <strong>read sequentially</strong>. Each
        treatise is an organic, linear argument: definitions, philosophical distinctions, and scriptural
        principles established in earlier chapters form the necessary foundation for the proofs that follow.
      </p>
      <p>
        Begin with the <em>Prolegomena</em> (or Preface) and <strong>Part I (<em>Propositio</em>)</strong>
        before moving into the objections and replies. When read in order, even complex metaphysical
        and exegetical questions remain clear, intelligible, and self-contained.
      </p>
    </article>
    <article class="guide-card">
      <h3>2. What Is Needed Before Reading?</h3>
      <ul>
        <li><strong>No Specialist Degree Required:</strong> You do not need formal training in Thomistic philosophy, Latin, Hebrew, Greek, or Arabic. Every technical term and foreign phrase is translated and explained as it appears.</li>
        <li><strong>An Unhurried Pace:</strong> Scholastic prose rewards slow, attentive reading. Keep a notebook nearby to trace the step-by-step syllogisms and scriptural cross-references.</li>
        <li><strong>Basic Scriptural Familiarity:</strong> A general acquaintance with the Old and New Testaments is helpful, though key passages are quoted and analysed in full within the text.</li>
        <li><strong>Intellectual Charity:</strong> Approach each chapter in the spirit of Saint Thomas Aquinas: seeking truth rather than mere polemical victory, and giving every objection its strongest hearing.</li>
      </ul>
    </article>
  </div>
</section>"""

    home_html = wrap_page(
        "Home",
        "",
        home_body,
        active_slug="home",
        extra_scripts='<script src="assets/js/search_index.js"></script>',
    )
    with open(os.path.join(SITE_DIR, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(home_html)

    print("Successfully built Summae Summorum website at:", SITE_DIR)


if __name__ == "__main__":
    main()
