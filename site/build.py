#!/usr/bin/env python3
"""Build the static CV site into _site/ using only the Python standard library.

Edit content/cv.md (profile sections), content/talks.md (talks by year) and
data/publications.json (one record per paper), then push: the GitHub Actions
workflow runs this script and deploys _site/ to GitHub Pages.
"""
import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "_site"


def inline(text):
    """Markdown inline syntax -> HTML. Raw HTML in the text is kept as is."""
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*([^*]+)\*(?![\w*])", r"<em>\1</em>", text)
    return text


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def markdown(src):
    """Minimal Markdown: ## / ### headings, '- ' lists, paragraphs."""
    out, para, in_list = [], [], False

    def flush():
        nonlocal para
        if para:
            out.append("<p>%s</p>" % inline(" ".join(para)))
            para = []

    for line in src.splitlines():
        s = line.strip()
        if s.startswith("- "):
            flush()
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append("<li>%s</li>" % inline(s[2:]))
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if not s:
            flush()
        elif s.startswith("### "):
            flush()
            out.append("<h3>%s</h3>" % inline(s[4:]))
        elif s.startswith("## "):
            flush()
            title = s[3:]
            out.append('</section><section id="%s"><h2>%s</h2>' % (slug(title), inline(title)))
        else:
            para.append(s)
    flush()
    if in_list:
        out.append("</ul>")
    body = "\n".join(out)
    return body.replace("</section>", "", 1) + "</section>"


def publications(pubs):
    years = sorted({p["year"] for p in pubs}, reverse=True)
    total = len(pubs)
    n = total
    parts = [
        '<section id="publications"><h2>Publications</h2>',
        '<p class="note"><b>K. Choudhary</b> in bold; <u>underlined</u> authors are '
        "students in my group († Ph.D. student, ‡ undergraduate researcher).</p>",
        '<input id="q" type="search" placeholder="Filter %d publications by title, author, or journal">' % total,
    ]
    for y in years:
        items = [p for p in pubs if p["year"] == y]
        parts.append('<h3 class="year">%d</h3><ol reversed start="%d">' % (y, n))
        for p in items:
            links = []
            for key, label in (("doi", "Journal"), ("arxiv", "arXiv"), ("chemrxiv", "ChemRxiv")):
                if p.get(key):
                    links.append('<a class="tag" href="%s">%s</a>' % (html.escape(p[key]), label))
            parts.append(
                '<li class="pub">%s, <span class="title">%s</span>, %s %s</li>'
                % (", ".join(p["authors"]), p["title"], p["venue"], " ".join(links))
            )
            n -= 1
        parts.append("</ol>")
    parts.append("</section>")
    return "\n".join(parts)


def talks(src):
    """Talks grouped by '### YEAR' headings, numbered continuously (newest first)."""
    groups, cur = [], None
    for line in src.splitlines():
        s = line.strip()
        if s.startswith("### "):
            cur = (s[4:], [])
            groups.append(cur)
        elif s.startswith("- ") and cur:
            cur[1].append(inline(s[2:]))
    n = sum(len(items) for _, items in groups)
    parts = ['<section id="talks"><h2>Invited Talks and Presentations</h2>']
    for year, items in groups:
        parts.append('<h3 class="year">%s</h3><ol reversed start="%d">' % (year, n))
        parts.extend("<li>%s</li>" % it for it in items)
        parts.append("</ol>")
        n -= len(items)
    parts.append("</section>")
    return "\n".join(parts)


def main():
    cv = (ROOT / "content" / "cv.md").read_text(encoding="utf-8")
    pubs = json.loads((ROOT / "data" / "publications.json").read_text(encoding="utf-8"))
    tk = (ROOT / "content" / "talks.md").read_text(encoding="utf-8")
    sections = markdown(cv) + publications(pubs) + talks(tk)
    nav = re.findall(r'<section id="([^"]+)"><h2>(.*?)</h2>', sections)
    nav_html = " ".join('<a href="#%s">%s</a>' % (i, re.sub("<[^>]+>", "", t)) for i, t in nav)
    page = (ROOT / "template.html").read_text(encoding="utf-8")
    page = page.replace("{{NAV}}", nav_html).replace("{{BODY}}", sections)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    (OUT / "index.html").write_text(page, encoding="utf-8")
    shutil.copy(ROOT / "style.css", OUT / "style.css")
    (OUT / ".nojekyll").write_text("")
    print("Built %s (%d publications)" % (OUT / "index.html", len(pubs)))


if __name__ == "__main__":
    main()
