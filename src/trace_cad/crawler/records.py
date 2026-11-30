"""Normalised literature record and identifier-based de-duplication."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from html import unescape


def clean_text(value) -> str:
    text = unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    return re.sub(r"\s+", " ", text).strip()


def norm_doi(value) -> str:
    doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", str(value or "").strip(), flags=re.I)
    doi = doi.lower()
    return doi if re.fullmatch(r"10\.\d{4,9}/\S+", doi) else ""


def norm_pmid(value) -> str:
    pmid = str(value or "").rsplit("/", 1)[-1].strip()
    return pmid if re.fullmatch(r"[1-9]\d{0,8}", pmid) else ""


def norm_pmcid(value) -> str:
    pmcid = str(value or "").rsplit("/", 1)[-1].strip().upper()
    if pmcid and not pmcid.startswith("PMC"):
        pmcid = "PMC" + pmcid
    return pmcid if re.fullmatch(r"PMC\d{3,9}", pmcid) else ""


def title_key(title: str, year: str | int | None) -> str:
    text = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    words = [w for w in text.split() if w not in {"the", "a", "an", "of", "and", "in", "for", "with"}]
    return " ".join(words[:14]) + f"|{year or ''}" if len(words) >= 4 else ""


@dataclass
class Record:
    title: str
    year: int | None = None
    doi: str = ""
    pmid: str = ""
    pmcid: str = ""
    openalex: str = ""
    url: str = ""
    venue: str = ""
    abstract: str = ""
    pub_types: set[str] = field(default_factory=set)
    cited_by: int | None = None
    oa_url: str = ""
    retracted: bool = False
    notices: set[str] = field(default_factory=set)
    sources: set[str] = field(default_factory=set)
    queries: set[str] = field(default_factory=set)
    hypotheses: set[str] = field(default_factory=set)
    references: set[str] = field(default_factory=set)  # OpenAlex work IDs
    kind: str = "article"  # article | web
    identifier_conflict: bool = False

    def keys(self) -> set[str]:
        keys = {f"doi:{self.doi}"} if self.doi else set()
        if self.pmid:
            keys.add(f"pmid:{self.pmid}")
        if self.pmcid:
            keys.add(f"pmcid:{self.pmcid}")
        if self.openalex:
            keys.add(f"oa:{self.openalex}")
        if self.kind == "web" and self.url:
            keys.add("url:" + re.sub(r"^https?://(www\.)?", "", self.url).rstrip("/").lower())
        tk = title_key(self.title, self.year)
        if tk and self.kind == "article":
            keys.add(f"title:{tk}")
        return keys

    @property
    def link(self) -> str:
        if self.pmid:
            return f"https://pubmed.ncbi.nlm.nih.gov/{self.pmid}/"
        if self.doi:
            return f"https://doi.org/{self.doi}"
        return self.url

    def merge(self, other: Record) -> None:
        for name in ("doi", "pmid", "pmcid", "openalex", "url", "venue", "oa_url"):
            if not getattr(self, name) and getattr(other, name):
                setattr(self, name, getattr(other, name))
        if len(other.abstract) > len(self.abstract):
            self.abstract = other.abstract
        self.year = self.year or other.year
        if other.cited_by is not None:
            self.cited_by = max(self.cited_by or 0, other.cited_by)
        self.retracted |= other.retracted
        for name in ("pub_types", "notices", "sources", "queries", "hypotheses", "references"):
            getattr(self, name).update(getattr(other, name))
        self.identifier_conflict = (
            self.identifier_conflict
            or other.identifier_conflict
            or (
                bool(self.doi and other.doi and self.doi != other.doi)
                or bool(self.pmid and other.pmid and self.pmid != other.pmid)
            )
        )


def deduplicate(records: list[Record]) -> list[Record]:
    """Union-find over identifiers (DOI, PMID, PMCID, OpenAlex, title+year)."""
    parent = list(range(len(records)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    owner: dict[str, int] = {}
    for i, record in enumerate(records):
        for key in record.keys():  # noqa: SIM118 - Record.keys() is a method, not a dict
            if key in owner:
                parent[find(i)] = find(owner[key])
            else:
                owner[key] = i
    groups: dict[int, list[Record]] = {}
    for i, record in enumerate(records):
        groups.setdefault(find(i), []).append(record)
    merged = []
    for members in groups.values():
        base = next((m for m in members if m.pmid), members[0])
        for other in members:
            if other is not base:
                base.merge(other)
        merged.append(base)
    return merged
