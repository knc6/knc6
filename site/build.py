#!/usr/bin/env python3
"""Build the static website into _site/ using only the Python standard library.

Pages:
  content/index.md, bio_and_cv.md, teaching.md, code.md  -> Markdown pages
  data/publications.json                                 -> publications.html
  content/talks.md                                       -> talks.html

Edit those files and push; the GitHub Actions workflow runs this script and
deploys _site/ to GitHub Pages.
"""
import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "_site"

NAV = [
    ("index.html", "Home"),
    ("bio_and_cv.html", "Bio and CV"),
    ("publications.html", "Publications"),
    ("talks.html", "Talks"),
    ("teaching.html", "Teaching"),
    ("code.html", "Code"),
]


def inline(text):
    """Markdown inline syntax -> HTML. Raw HTML in the text is kept as is."""
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*([^*]+)\*(?![\w*])", r"<em>\1</em>", text)
    return text


def front_matter(src):
    meta = {}
    if src.startswith("---"):
        head, src = src[3:].split("\n---", 1)
        for line in head.strip().splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
    return meta, src


def markdown(src):
    """Minimal Markdown: #/##/### headings, '- ' lists, paragraphs.

    Consecutive non-blank lines form one paragraph joined with line breaks.
    Lines starting with '<' are passed through as raw HTML.
    """
    out, para, in_list = [], [], False

    def flush():
        nonlocal para
        if para:
            out.append("<p>%s</p>" % "<br>\n".join(inline(p) for p in para))
            para = []

    block = None
    for line in src.splitlines():
        s = line.strip()
        if s.startswith(":::"):
            flush()
            if block is None:
                block = s[3:].strip()
                out.append('<div class="%s">' % block)
            else:
                block = None
                out.append("</div>")
            continue
        if block == "timeline":
            date, title, *rest = [x.strip() for x in s.split("|")] + [""]
            out.append(
                '<div class="tl-item"><div class="tl-date">%s</div><div class="tl-body">'
                "<strong>%s</strong><br><span>%s</span></div></div>" % (date, inline(title), inline(rest[0]))
            )
            continue
        if block == "course":
            title, _, meta = s.partition("|")
            out.append('<h3 class="course-title">%s</h3><p class="course-meta">%s</p>' % (inline(title.strip()), inline(meta.strip())))
            continue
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
        m = re.match(r"(#{1,3}) (.*)", s)
        if not s:
            flush()
        elif m:
            flush()
            level = len(m.group(1))
            out.append("<h%d>%s</h%d>" % (level, inline(m.group(2)), level))
        elif s.startswith("<"):
            flush()
            out.append(s)
        else:
            para.append(s)
    flush()
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def publications(pubs):
    years = sorted({p["year"] for p in pubs}, reverse=True)
    n = len(pubs)
    parts = [
        '<p>Full list on <a href="https://scholar.google.com/citations?user=klhV2BIAAAAJ&amp;hl=en">Google Scholar</a>.</p>',
        '<input id="q" type="search" placeholder="Filter %d publications">' % n,
    ]
    for y in years:
        items = [p for p in pubs if p["year"] == y]
        parts.append('<div class="yearblock"><div class="yearlabel">%d <small>[%d]</small></div><ol reversed start="%d">' % (y, len(items), n))
        for p in items:
            links = []
            for key, label in (("doi", "Journal"), ("arxiv", "arXiv"), ("chemrxiv", "ChemRxiv"), ("pdf", "PDF")):
                if p.get(key):
                    links.append('<a class="tag" href="%s">%s</a>' % (html.escape(p[key]), label))
            parts.append(
                '<li class="pub">%s, <strong class="title">%s</strong>, %s %s</li>'
                % (", ".join(p["authors"]), p["title"], p["venue"], " ".join(links))
            )
            n -= 1
        parts.append("</ol></div>")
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
    parts = [
        "<p>Invited talks and presentations. A few recordings are on "
        '<a href="https://www.youtube.com/watch?v=oOVcCC-t3Mg&amp;list=PLjf6vHVv7AoIInHvTF2PPe7F6h5r71l0g">YouTube</a>.</p>',
    ]
    for year, items in groups:
        parts.append('<div class="yearblock"><div class="yearlabel">%s <small>[%d]</small></div><ol reversed start="%d">' % (year, len(items), n))
        parts.extend("<li>%s</li>" % it for it in items)
        parts.append("</ol></div>")
        n -= len(items)
    return "\n".join(parts)


def render(template, filename, title, body):
    nav = "\n".join(
        '<a href="%s"%s>%s</a>' % (f, ' class="current"' if f == filename else "", t)
        for f, t in NAV
    )
    full_title = "Kamal Choudhary" if filename == "index.html" else "%s | Kamal Choudhary" % title
    if filename != "index.html":
        body = '<h1 class="page-title">%s</h1>\n' % title + re.sub(r"^<h1>[^<]*</h1>\n?", "", body)
    page = template.replace("{{NAV}}", nav).replace("{{BODY}}", body).replace("{{TITLE}}", full_title)
    (OUT / filename).write_text(page, encoding="utf-8")


PDF_NAME = "KamalChoudhary-CV.pdf"


def print_cv(pubs):
    """One long print-friendly page with the whole CV; CI converts it to PDF."""
    parts = []
    for name in ("bio_and_cv", "teaching"):
        _, src = front_matter((ROOT / "content" / ("%s.md" % name)).read_text(encoding="utf-8"))
        body = markdown(src)
        body = re.sub(r"<h1>([^<]*)</h1>", lambda m: "" if m.group(1) == "Bio and CV" else "<h2>%s</h2>" % m.group(1), body)
        parts.append(body)
    pub = publications(pubs)
    pub = re.sub(r"<p>Full list on.*?</p>\n|<input[^>]*>\n?", "", pub)
    parts.append("<h2>Publications</h2>" + pub)
    parts.append("<h2>Invited Talks and Presentations</h2>" + talks((ROOT / "content" / "talks.md").read_text(encoding="utf-8")).split("</p>", 1)[1])
    page = (ROOT / "print.html").read_text(encoding="utf-8").replace("{{BODY}}", "\n".join(parts))
    (OUT / "cv_print.html").write_text(page, encoding="utf-8")


def main():
    template = (ROOT / "template.html").read_text(encoding="utf-8")
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for name in ("index", "bio_and_cv", "teaching", "code"):
        meta, src = front_matter((ROOT / "content" / ("%s.md" % name)).read_text(encoding="utf-8"))
        render(template, name + ".html", meta.get("title", name), markdown(src))
    pubs = json.loads((ROOT / "data" / "publications.json").read_text(encoding="utf-8"))
    render(template, "publications.html", "Publications", publications(pubs))
    render(template, "talks.html", "Talks", talks((ROOT / "content" / "talks.md").read_text(encoding="utf-8")))
    print_cv(pubs)
    shutil.copy(ROOT / "style.css", OUT / "style.css")
    shutil.copy(ROOT / "print.css", OUT / "print.css")
    shutil.copytree(ROOT / "assets", OUT / "assets")
    shutil.copytree(ROOT / "papers", OUT / "papers")
    (OUT / ".nojekyll").write_text("")
    print("Built %d pages into %s (%d publications)" % (len(NAV), OUT, len(pubs)))


if __name__ == "__main__":
    main()
