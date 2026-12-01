"""Parse policy frontmatter and preserve complete numbered sections."""

from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
import re
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError


@dataclass(frozen=True)
class PolicyChunk:
    chunk_id: str
    doc_id: str
    title: str
    version: str
    effective_date: str
    owner: str
    section: str
    content: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def citation_label(self) -> str:
        return f"{self.doc_id} (v{self.version}) — {self.section}"


_FRONTMATTER = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)
_SECTION = re.compile(r"^#[ \t]+(§[ \t]*(\d+)(?:\.\d+)*\b[^\r\n]*)", re.MULTILINE)
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_REQUIRED = ("doc_id", "title", "version", "effective_date", "owner")


def chunk_policy_document(file_path: str | Path) -> list[PolicyChunk]:
    """Parse one policy file, rejecting incomplete or ambiguous source data."""
    path = Path(file_path)
    text = path.read_text(encoding="utf-8-sig")
    frontmatter = _FRONTMATTER.match(text)
    if not frontmatter:
        raise ValueError(f"{path}: missing YAML frontmatter")
    try:
        metadata = YAML(typ="safe", pure=True).load(frontmatter.group(1))
    except YAMLError as exc:
        raise ValueError(f"{path}: invalid YAML frontmatter: {exc}") from exc
    if not isinstance(metadata, dict):
        raise ValueError(f"{path}: frontmatter must be a mapping")
    fields: dict[str, str] = {}
    for key in _REQUIRED:
        value = metadata.get(key)
        if key == "effective_date" and isinstance(value, date):
            value = value.isoformat()
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{path}: {key} must be a non-empty string")
        fields[key] = value.strip()

    body = text[frontmatter.end():]
    fenced_ranges: list[tuple[int, int]] = []
    fence_start: int | None = None
    fence_marker = ""
    offset = 0
    for line in body.splitlines(keepends=True):
        fence = _FENCE.match(line)
        if fence_start is None and fence:
            fence_start = offset
            fence_marker = fence.group(1)
        elif fence_start is not None and fence:
            marker = fence.group(1)
            if marker[0] == fence_marker[0] and len(marker) >= len(fence_marker) and not line[fence.end():].strip():
                fenced_ranges.append((fence_start, offset + len(line)))
                fence_start = None
        offset += len(line)
    if fence_start is not None:
        raise ValueError(f"{path}: unclosed Markdown code fence")
    matches = [
        match for match in _SECTION.finditer(body)
        if not any(start <= match.start() < end for start, end in fenced_ranges)
    ]
    if not matches or body[:matches[0].start()].strip():
        raise ValueError(f"{path}: expected numbered sections with no preceding content")

    chunks = []
    seen: set[str] = set()
    for index, match in enumerate(matches):
        section = match.group(1).strip()
        section_number = re.match(r"§\s*(\d+(?:\.\d+)*)", section)
        assert section_number is not None
        chunk_id = f"{fields['doc_id']}::§{section_number.group(1)}"
        if chunk_id in seen:
            raise ValueError(f"{path}: duplicate section {section_number.group(1)}")
        seen.add(chunk_id)
        end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
        content = body[match.end():end].strip()
        if not content:
            raise ValueError(f"{path}: section {section} has no content")
        chunks.append(PolicyChunk(chunk_id=chunk_id, section=section, content=content, **fields))
    return chunks


def load_policy_corpus(policies_dir: str | Path = "docs/policies") -> list[PolicyChunk]:
    """Load policy Markdown files, excluding the directory's README."""
    base = Path(policies_dir)
    if not base.is_dir():
        raise FileNotFoundError(f"Policy directory not found: {base}")
    chunks: list[PolicyChunk] = []
    doc_ids: set[str] = set()
    for path in sorted(base.glob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        document = chunk_policy_document(path)
        doc_id = document[0].doc_id
        if doc_id in doc_ids:
            raise ValueError(f"{path}: duplicate document ID {doc_id}")
        doc_ids.add(doc_id)
        chunks.extend(document)
    if not chunks:
        raise ValueError(f"No policy documents found in {base}")
    return chunks
