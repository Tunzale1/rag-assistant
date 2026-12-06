"""Loaders: turn any supported source into (title, [(section_heading, body), ...]).

One normalised shape lets a single chunker serve every format:
  .md / .txt   Markdown '## ' headings become sections (plain text = one section)
  .pdf         each page is a section ("Page N")
  .html / URL  <h1> = title, <h2>/<h3> = section headings; nav/script/style/footer ignored
"""
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

SUPPORTED = {".md", ".txt", ".pdf", ".html", ".htm"}


# ---------------------------------------------------------------- Markdown / text
def parse_markdown(markdown: str):
    title = "Untitled"
    sections, head, lines = [], None, []
    for line in markdown.splitlines():
        if line.startswith("# ") and not line.startswith("## "):
            title = line[2:].strip()
        elif line.startswith("## "):
            if head is not None:
                sections.append((head, "\n".join(lines).strip()))
            head, lines = line[3:].strip(), []
        else:
            lines.append(line)
    if head is not None:
        sections.append((head, "\n".join(lines).strip()))
    return title, [(h, b) for h, b in sections if b]


def parse_text(text: str, title: str):
    body = text.strip()
    return title, ([("Text", body)] if body else [])


# ---------------------------------------------------------------- PDF
def _clean_pdf_text(text: str) -> str:
    """Re-join wrapped lines; a new line starts only at a bullet/number marker."""
    out = []
    for line in (l.strip() for l in text.splitlines()):
        if not line:
            continue
        if out and not re.match(r"^([-*\u2022]|\d+[.)])\s", line):
            out[-1] += " " + line
        else:
            out.append(line)
    return "\n".join(out)


def parse_pdf(path):
    from pypdf import PdfReader  # imported lazily: only needed when a PDF is indexed
    reader = PdfReader(str(path))
    title = (reader.metadata.title if reader.metadata and reader.metadata.title else Path(path).stem)
    sections = []
    for n, page in enumerate(reader.pages, start=1):
        text = _clean_pdf_text(page.extract_text() or "")
        if text:
            sections.append((f"Page {n}", text))
    return title, sections


# ---------------------------------------------------------------- HTML / web
class _HTMLSections(HTMLParser):
    SKIP = {"script", "style", "nav", "footer", "noscript", "head", "svg"}
    BLOCKS = {"p", "li", "h1", "h2", "h3", "h4", "td", "th", "blockquote", "pre", "div"}

    def __init__(self):
        super().__init__()
        self.skip, self.in_title = 0, False
        self.page_title, self.h1 = "", ""
        self.buf, self.sections = [], []  # sections: [heading, [paragraphs]]

    def _flush(self, kind="p"):
        text = " ".join("".join(self.buf).split())
        self.buf = []
        if not text:
            return
        if kind == "h1":
            self.h1 = self.h1 or text
        elif kind in ("h2", "h3", "h4"):
            self.sections.append([text, []])
        else:
            if not self.sections:
                self.sections.append(["Overview", []])
            self.sections[-1][1].append(f"- {text}" if kind == "li" else text)

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
            return
        if tag in self.SKIP:
            self.skip += 1
            return
        if not self.skip and tag in self.BLOCKS:
            self._flush()

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
            return
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if not self.skip and tag in self.BLOCKS:
            self._flush(tag)

    def handle_data(self, data):
        if self.in_title:
            self.page_title += data
        elif not self.skip:
            self.buf.append(data)


def parse_html(html: str):
    p = _HTMLSections()
    p.feed(html)
    p._flush()
    title = p.h1 or " ".join(p.page_title.split()) or "Untitled"
    return title, [(h, "\n\n".join(paras)) for h, paras in p.sections if paras]


def load_url(url: str):
    req = Request(url, headers={"User-Agent": "rag-assistant/1.0"})
    html = urlopen(req, timeout=20).read().decode("utf-8", errors="replace")
    title, sections = parse_html(html)
    return (title if title != "Untitled" else url), sections


# ---------------------------------------------------------------- dispatch
def load_file(path):
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".md":
        return parse_markdown(path.read_text(encoding="utf-8"))
    if ext == ".txt":
        return parse_text(path.read_text(encoding="utf-8"), path.stem)
    if ext == ".pdf":
        return parse_pdf(path)
    if ext in (".html", ".htm"):
        return parse_html(path.read_text(encoding="utf-8"))
    raise ValueError(f"Unsupported file type: {path.name}")