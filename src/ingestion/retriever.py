"""In-memory BM25 retrieval with policy citation metadata."""

from collections import Counter
import math
from pathlib import Path
import re
from typing import TypedDict

from .parser import PolicyChunk, load_policy_corpus

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "does", "for",
    "from", "how", "in", "is", "it", "of", "on", "or", "the", "to", "what",
    "when", "with", "bank", "customer", "customers",
    "i", "w", "na", "z", "do", "od", "po", "za", "o", "lub", "oraz",
    "czy", "dla", "jest", "są", "sie", "się", "to", "jak", "co", "przy",
    "przez", "tym", "tej", "ten", "tego",
}
_POLISH_SUFFIXES = (
    "ami", "ach", "owi", "ego", "emu", "ych", "ymi", "iej", "ość",
    "nie", "niu", "nia", "em", "om", "ów", "ie", "ej", "ym", "ą", "ę",
    "y", "i", "a", "u", "o",
)
_SECTION_REFERENCE = re.compile(r"§\s*(\d+(?:\.\d+)*)")


class RetrievalResult(TypedDict):
    score: float
    citation: str
    chunk_id: str
    doc_id: str
    title: str
    version: str
    effective_date: str
    owner: str
    section: str
    content: str


def _normalize_token(token: str) -> str:
    if len(token) <= 4 or any(char.isdigit() for char in token) or "-" in token:
        return token
    if token.endswith("s") and len(token) > 4:
        return token[:-1]
    for suffix in _POLISH_SUFFIXES:
        if token.endswith(suffix) and len(token) - len(suffix) >= 4:
            return token[:-len(suffix)]
    return token


def tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[^\W_]+(?:[-_][^\W_]+)*", text.lower(), re.UNICODE)
    return [_normalize_token(token) for token in tokens if len(token) > 1 and token not in _STOPWORDS]


class PolicyRetriever:
    """Rank complete policy sections and return their citation metadata."""

    def __init__(self, chunks: list[PolicyChunk], k1: float = 1.5, b: float = 0.75) -> None:
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("k1 must be positive and b must be between 0 and 1")
        self.chunks = list(chunks)
        self.k1 = k1
        self.b = b
        self._tokens = [
            tokenize(f"{c.doc_id} {c.title} {c.section} {c.content}") for c in self.chunks
        ]
        self._frequencies = [Counter(tokens) for tokens in self._tokens]
        self._df: Counter[str] = Counter()
        for frequencies in self._frequencies:
            self._df.update(frequencies.keys())
        self._avgdl = sum(map(len, self._tokens)) / len(self._tokens) if self._tokens else 0.0

    @classmethod
    def from_directory(cls, policies_dir: str | Path = "docs/policies") -> "PolicyRetriever":
        return cls(load_policy_corpus(policies_dir))

    def _bm25_score(self, query_tokens: list[str], index: int) -> float:
        if not self._avgdl:
            return 0.0
        score = 0.0
        for term in set(query_tokens):
            frequency = self._frequencies[index][term]
            if frequency:
                idf = math.log(1 + (len(self.chunks) - self._df[term] + 0.5) / (self._df[term] + 0.5))
                denominator = frequency + self.k1 * (
                    1 - self.b + self.b * len(self._tokens[index]) / self._avgdl
                )
                score += idf * frequency * (self.k1 + 1) / denominator
        return score

    def search(self, query: str, top_k: int = 3, min_score: float = 0.25) -> list[RetrievalResult]:
        if top_k < 1 or not math.isfinite(min_score) or min_score < 0:
            raise ValueError("top_k must be positive and min_score must be finite and non-negative")
        query_tokens = tokenize(_SECTION_REFERENCE.sub(" ", query))
        section_refs = set(_SECTION_REFERENCE.findall(query))
        scored: list[tuple[float, PolicyChunk]] = []
        for index, chunk in enumerate(self.chunks):
            score = self._bm25_score(query_tokens, index)
            if re.search(rf"(?<![\w-]){re.escape(chunk.doc_id)}(?![\w-])", query, re.IGNORECASE):
                score += 2.0
            number = re.match(r"§\s*(\d+(?:\.\d+)*)", chunk.section)
            if number and any(ref == number.group(1) or ref.startswith(number.group(1) + ".") for ref in section_refs):
                score += 1.0
            if score > 0 and score >= min_score:
                scored.append((score, chunk))
        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                "score": round(score, 4), "citation": chunk.citation_label(),
                "chunk_id": chunk.chunk_id, "doc_id": chunk.doc_id, "title": chunk.title,
                "version": chunk.version, "effective_date": chunk.effective_date,
                "owner": chunk.owner, "section": chunk.section, "content": chunk.content,
            }
            for score, chunk in scored[:top_k]
        ]
