"""Turn Markdown documents into chunks: one per heading section, with where it came from.

Each chunk starts with its document title and section ("Refunds and cancellation > Refunds"), so
a chunk still makes sense on its own when it is retrieved without its neighbours.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path

import yaml

MAX_WORDS = 250


@dataclass
class Chunk:
    """A piece of a document small enough to retrieve and quote."""

    id: str
    source: str  # file path, relative to the corpus root
    section: str
    text: str

    def to_dict(self) -> dict:
        """For JSON."""
        return asdict(self)


def corpus_files(scenarios_dir: Path, scenario: str) -> tuple[Path, list[Path]]:
    """Read the scenario's `rag:` block and return (root, files)."""
    folder = scenarios_dir / scenario
    spec = yaml.safe_load((folder / "scenario.yaml").read_text(encoding="utf-8"))["rag"]
    root = (folder / spec.get("root", ".")).resolve()
    files = sorted({f for pattern in spec["corpus"] for f in root.glob(pattern)})
    if not files:
        raise FileNotFoundError(f"no documents for scenario {scenario!r} under {root}")
    return root, files


def split_markdown(text: str, source: str) -> list[Chunk]:
    """Split by headings (#, ##, ###); split long sections by paragraphs. Code blocks are dropped."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    title, section, buf, chunks = Path(source).stem, "", [], []

    def flush() -> None:
        body = "\n".join(buf).strip()
        if not body:
            return
        heading = f"{title} > {section}" if section and section != title else title
        parts, current = [], []
        for para in body.split("\n\n"):
            if current and len(" ".join([*current, para]).split()) > MAX_WORDS:
                parts.append("\n\n".join(current))
                current = []
            current.append(para)
        parts.append("\n\n".join(current))
        for part in parts:
            chunks.append(Chunk(f"{source}#{len(chunks)}", source, heading, f"{heading}\n{part}"))

    for line in text.splitlines():
        if m := re.match(r"^(#{1,3})\s+(.*)", line):
            flush()
            buf = []
            if m.group(1) == "#":
                title = section = m.group(2).strip()
            else:
                section = m.group(2).strip()
        else:
            buf.append(line)
    flush()
    return chunks


def build_chunks(scenarios_dir: Path, scenario: str) -> list[Chunk]:
    """All chunks of a scenario's corpus."""
    root, files = corpus_files(scenarios_dir, scenario)
    return [c for f in files for c in split_markdown(f.read_text(encoding="utf-8"), str(f.relative_to(root)))]
