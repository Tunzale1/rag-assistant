from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "data" / "docs"
INDEX_DIR = ROOT / "index"

# Chunking (justified in README)
CHUNK_SIZE = 500        # max characters per chunk (body text, header excluded)
CHUNK_OVERLAP = 100     # characters carried over when a section must be split

# Models
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
LLM_MODEL = "llama3.2:3b"

# Retrieval
TOP_K = 4
MIN_SCORE = 0.25     # cosine-similarity cutoff: weaker chunks are never shown to the LLM