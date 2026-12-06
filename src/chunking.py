import hashlib
import re
from dataclasses import dataclass, asdict
from pathlib import Path

from . import config
from .loaders import SUPPORTED, load_file, load_url

# Bump when the chunking algorithm changes: it is part of the index fingerprint,
# so a stale index is rebuilt automatically.
CHUNKER_VERSION = "3-paragraph-aware-multiformat"


@dataclass
class Chunk:
    chunk_id: str     # e.g. "01_employee_handbook.md#2" or "05_quickstart.pdf#1"
    source: str       # file name or URL
    section: str      # section heading / page label
    text: str         # header + body: this is what gets embedded and shown to the LLM

    def to_dict(self):
        return asdict(self)


def _split_long(body: str, size: int, overlap: int):
    """Pack sentences/lines into pieces <= size chars, with sentence-level overlap."""
    units = [u.strip() for u in re.split(r"(?<=[.!?])\s+|\n+", body) if u.strip()]
    pieces, current = [], []
    for unit in units:
        candidate = " ".join(current + [unit])
        if current and len(candidate) > size:
            pieces.append(" ".join(current))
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


def chunk_sections(source, title, sections, size=config.CHUNK_SIZE, overlap=config.CHUNK_OVERLAP):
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
                chunk_id=f"{source}#{s_idx}{suffix}",
                source=source,
                section=heading,
                text=f"{title} > {heading}\n{piece}",
            ))
    return chunks


def chunk_document(path, size=config.CHUNK_SIZE, overlap=config.CHUNK_OVERLAP):
    path = Path(path)
    title, sections = load_file(path)
    return chunk_sections(path.name, title, sections, size, overlap)


def chunk_url(url, size=config.CHUNK_SIZE, overlap=config.CHUNK_OVERLAP):
    title, sections = load_url(url)
    return chunk_sections(url, title, sections, size, overlap)


def corpus_files(docs_dir=config.DOCS_DIR):
    return sorted(p for p in Path(docs_dir).iterdir()
                  if p.is_file() and p.suffix.lower() in SUPPORTED)


def corpus_fingerprint():
    """Hash of chunker version + every document's bytes + configured URLs.

    Stored with the index; any change to the documents or the algorithm
    invalidates it. (Live web pages are fingerprinted by URL only, so use
    --rebuild after a page changes.)
    """
    h = hashlib.sha256(CHUNKER_VERSION.encode())
    for p in corpus_files():
        h.update(p.name.encode())
        h.update(p.read_bytes())
    for url in config.WEB_URLS:
        h.update(url.encode())
    return h.hexdigest()[:16]


def chunk_corpus(docs_dir=config.DOCS_DIR, size=config.CHUNK_SIZE, overlap=config.CHUNK_OVERLAP):
    files = corpus_files(docs_dir)
    if not files and not config.WEB_URLS:
        raise FileNotFoundError(f"No supported documents found in {docs_dir}. Check the project layout.")
    chunks = []
    for path in files:
        chunks.extend(chunk_document(path, size, overlap))
    for url in config.WEB_URLS:
        chunks.extend(chunk_url(url, size, overlap))
    return chunks


if __name__ == "__main__":
    chunks = chunk_corpus()
    lengths = [len(c.text) for c in chunks]
    print(f"{len(chunks)} chunks | min {min(lengths)} | max {max(lengths)} | "
          f"mean {sum(lengths)/len(lengths):.0f} chars\n")
    for c in chunks:
        print(f"[{c.chunk_id}] ({len(c.text)} chars) {c.section}")