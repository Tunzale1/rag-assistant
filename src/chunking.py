"""Structure-aware chunking.

Strategy:
1. Split each Markdown file into sections at '## ' headings, so a policy
   (e.g. "Annual Leave") stays together instead of being cut arbitrarily.
2. If a section's body is longer than CHUNK_SIZE characters, split it at
   paragraph boundaries (blank lines) so independent items such as FAQ
   entries stay separate. Only a paragraph that is itself longer than
   CHUNK_SIZE is split further at sentence boundaries into pieces
   <= CHUNK_SIZE, carrying roughly CHUNK_OVERLAP characters of trailing
   sentences into the next piece.
3. Prefix every chunk with "<doc title> > <section>" so the embedding
   (and the citation) knows where the text came from.
"""
import re
from dataclasses import dataclass, asdict
from pathlib import Path

from . import config


@dataclass
class Chunk:
    chunk_id: str     # e.g. "01_employee_handbook.md#2.2"
    source: str       # file name
    section: str      # section heading
    text: str         # header + body: this is what gets embedded and shown to the LLM

    def to_dict(self):
        return asdict(self)


def _split_sections(markdown: str):
    """Return (doc_title, [(section_heading, body), ...])."""
    title = "Untitled"
    sections, current_head, current_lines = [], None, []
    for line in markdown.splitlines():
        if line.startswith("# ") and not line.startswith("## "):
            title = line[2:].strip()
        elif line.startswith("## "):
            if current_head is not None:
                sections.append((current_head, "\n".join(current_lines).strip()))
            current_head, current_lines = line[3:].strip(), []
        else:
            current_lines.append(line)
    if current_head is not None:
        sections.append((current_head, "\n".join(current_lines).strip()))
    return title, [(h, b) for h, b in sections if b]


def _split_long(body: str, size: int, overlap: int):
    """Pack sentences/lines into pieces <= size chars, with sentence-level overlap."""
    units = [u.strip() for u in re.split(r"(?<=[.!?])\s+|\n+", body) if u.strip()]
    pieces, current = [], []
    for unit in units:
        candidate = " ".join(current + [unit])
        if current and len(candidate) > size:
            pieces.append(" ".join(current))
            # carry trailing units totalling <= overlap chars into the next piece
            carry, total = [], 0
            for u in reversed(current):
                if total + len(u) > overlap:
                    break
                carry.insert(0, u)
                total += len(u) + 1
            current = carry + [unit]
        else:
            current.append(unit)
    if current:
        pieces.append(" ".join(current))
    return pieces


def chunk_document(path: Path, size=config.CHUNK_SIZE, overlap=config.CHUNK_OVERLAP):
    title, sections = _split_sections(path.read_text(encoding="utf-8"))
    chunks = []
    for s_idx, (heading, body) in enumerate(sections, start=1):
        if len(body) <= size:
            pieces = [body]
        else:
            pieces = []
            for para in re.split(r"\n\s*\n", body):
                para = para.strip()
                if not para:
                    continue
                pieces.extend([para] if len(para) <= size else _split_long(para, size, overlap))
        for p_idx, piece in enumerate(pieces, start=1):
            suffix = f".{p_idx}" if len(pieces) > 1 else ""
            chunks.append(Chunk(
                chunk_id=f"{path.name}#{s_idx}{suffix}",
                source=path.name,
                section=heading,
                text=f"{title} > {heading}\n{piece}",
            ))
    return chunks


def chunk_corpus(docs_dir=config.DOCS_DIR, size=config.CHUNK_SIZE, overlap=config.CHUNK_OVERLAP):
    chunks = []
    for path in sorted(Path(docs_dir).glob("*.md")):
        chunks.extend(chunk_document(path, size, overlap))
    return chunks


if __name__ == "__main__":
    chunks = chunk_corpus()
    lengths = [len(c.text) for c in chunks]
    print(f"{len(chunks)} chunks | min {min(lengths)} | max {max(lengths)} | "
          f"mean {sum(lengths)/len(lengths):.0f} chars\n")
    for c in chunks:
        print(f"[{c.chunk_id}] ({len(c.text)} chars)")
    print("\n--- example of a split section (overlap visible) ---")
    for c in chunks:
        if c.chunk_id.startswith("04_company_history_faq.md#5"):
            print(f"\n[{c.chunk_id}]\n{c.text}")