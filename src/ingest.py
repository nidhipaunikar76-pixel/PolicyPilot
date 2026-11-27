"""Parse, chunk, and persist policy Markdown documents in local ChromaDB."""

from __future__ import annotations

import argparse
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Literal

import chromadb
import yaml

from src.models import Chunk, DocumentMetadata


ChunkingConfig = Literal["config_a", "config_b"]
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50
COLLECTION_NAME = "policy_chunks"
CHROMA_DIRECTORY = Path(__file__).resolve().parents[1] / "data" / "chroma"
CORPUS_DIRECTORY = Path(__file__).resolve().parents[1] / "data" / "corpus"
FRONTMATTER_PATTERN = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", re.DOTALL)
SECTION_HEADING_PATTERN = re.compile(r"^## .+$")


def parse_document(path: Path) -> tuple[DocumentMetadata, str]:
    """Read and validate a Markdown policy's YAML frontmatter and body."""
    content = path.read_text(encoding="utf-8")
    match = FRONTMATTER_PATTERN.match(content)
    if match is None:
        raise ValueError(f"{path} does not start with YAML frontmatter")

    raw_metadata = yaml.safe_load(match.group(1))
    if not isinstance(raw_metadata, dict):
        raise ValueError(f"{path} frontmatter must be a YAML mapping")

    metadata = DocumentMetadata.model_validate(raw_metadata)
    body = content[match.end():].strip()
    if not body:
        raise ValueError(f"{path} has no Markdown body")
    return metadata, body


def _fixed_size_chunks(text: str) -> list[str]:
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        chunks.append(text[start:end])
        if end == len(text):
            break
        start = end - CHUNK_OVERLAP
    return chunks


def _markdown_sections(body: str) -> list[tuple[str | None, str]]:
    sections: list[tuple[str | None, str]] = []
    current_lines: list[str] = []
    current_heading: str | None = None

    for line in body.splitlines():
        if SECTION_HEADING_PATTERN.match(line):
            current_text = "\n".join(current_lines).strip()
            if current_text:
                if current_heading is None:
                    current_lines = [current_text, line]
                else:
                    sections.append((current_heading, current_text))
                    current_lines = [line]
            else:
                current_lines = [line]
            current_heading = line.removeprefix("## ").strip()
        else:
            current_lines.append(line)

    current_text = "\n".join(current_lines).strip()
    if current_text:
        sections.append((current_heading, current_text))
    return sections


def chunk_document(
    metadata: DocumentMetadata,
    body: str,
    config: ChunkingConfig,
) -> list[Chunk]:
    """Create stable chunks using the selected fixed-size or section mode."""
    if config == "config_a":
        pieces = [(None, part) for part in _fixed_size_chunks(body)]
    elif config == "config_b":
        prefix = (
            f"[{metadata.doc_id} | {metadata.title} | {metadata.version} | "
            f"{metadata.effective_date.isoformat()}]"
        )
        pieces = [
            (section_header, f"{prefix}\n{section_text}")
            for section_header, section_text in _markdown_sections(body)
        ]
    else:
        raise ValueError(f"Unsupported chunking config: {config}")

    return [
        Chunk(
            chunk_id=f"{metadata.doc_id}:{metadata.version}:{index}",
            text=text,
            metadata=metadata,
            chunk_index=index,
            section_header=section_header,
        )
        for index, (section_header, text) in enumerate(pieces)
    ]


def _chroma_metadata(chunk: Chunk) -> dict[str, str | int | float | bool]:
    values = chunk.metadata.model_dump(mode="json")
    chroma_values: dict[str, str | int | float | bool] = {
        key: (value if value is not None else "")
        for key, value in values.items()
    }
    chroma_values["chunk_index"] = chunk.chunk_index
    if chunk.section_header is not None:
        chroma_values["section_header"] = chunk.section_header
    return chroma_values


def load_chunks(
    corpus_dir: Path,
    config: ChunkingConfig,
) -> list[Chunk]:
    """Parse and chunk every Markdown file in a corpus directory."""
    chunks: list[Chunk] = []
    documents = sorted(corpus_dir.glob("*.md"))
    if not documents:
        raise FileNotFoundError(f"No Markdown policy documents found in {corpus_dir}")

    seen_versions: set[tuple[str, str]] = set()
    for path in documents:
        metadata, body = parse_document(path)
        identity = (metadata.doc_id, metadata.version)
        if identity in seen_versions:
            raise ValueError(
                f"Duplicate policy identity {metadata.doc_id}:{metadata.version}"
            )
        seen_versions.add(identity)
        chunks.extend(chunk_document(metadata, body, config))
    return chunks


def ingest_corpus(
    corpus_dir: Path = CORPUS_DIRECTORY,
    persist_directory: Path = CHROMA_DIRECTORY,
    config: ChunkingConfig = "config_b",
    collection_name: str = COLLECTION_NAME,
) -> int:
    """Rebuild the local policy collection and return the stored chunk count."""
    chunks = load_chunks(corpus_dir, config)
    persist_directory.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(persist_directory))
    collection = client.get_or_create_collection(name=collection_name)
    existing_ids = collection.get()["ids"]
    if existing_ids:
        collection.delete(ids=existing_ids)
    for batch in _batches(chunks, 100):
        collection.add(
            ids=[chunk.chunk_id for chunk in batch],
            documents=[chunk.text for chunk in batch],
            metadatas=[_chroma_metadata(chunk) for chunk in batch],
        )
    return collection.count()


def _batches(items: list[Chunk], batch_size: int) -> Iterable[list[Chunk]]:
    for start in range(0, len(items), batch_size):
        yield items[start:start + batch_size]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        choices=("config_a", "config_b"),
        default="config_b",
        help="Chunking mode (default: config_b)",
    )
    parser.add_argument("--corpus-dir", type=Path, default=CORPUS_DIRECTORY)
    parser.add_argument("--persist-dir", type=Path, default=CHROMA_DIRECTORY)
    parser.add_argument("--collection", default=COLLECTION_NAME)
    args = parser.parse_args()

    count = ingest_corpus(
        corpus_dir=args.corpus_dir,
        persist_directory=args.persist_dir,
        config=args.config,
        collection_name=args.collection,
    )
    print(
        f"Stored {count} chunks in collection '{args.collection}' "
        f"using {args.config} at {args.persist_dir}"
    )


if __name__ == "__main__":
    main()
