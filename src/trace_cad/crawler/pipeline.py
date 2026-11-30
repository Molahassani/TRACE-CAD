"""Evidence discovery pipeline for the fixed case.

plan -> search (all sources x all queries, in parallel, bounded)
     -> deduplicate (DOI / PMID / PMCID / OpenAlex / title+year)
     -> optional one-hop snowball (OpenAlex references of the best seeds)
     -> appraise (level, relevance, recency, impact, integrity flags)
     -> map candidate support sentences to every curated evidence statement
     -> write manifest + records + human review queue

Nothing here changes the clinical rules: discoveries go to a review queue and
must be curated into knowledge/evidence.yaml by a person.
"""

from __future__ import annotations

import json
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from ..engine.kb import KnowledgeBase, default_kb
from .fulltext import retrieve
from .http import FetchError, HttpClient
from .quality import appraise, tokens
from .records import Record, deduplicate
from .sources import SOURCES, OpenAlex, Query

FACETS = {
    "guideline": "(guideline[pt] OR practice guideline[pt] OR consensus[ti] OR guideline[ti])",
    "review": "(systematic review[pt] OR meta-analysis[pt] OR review[pt])",
    "primary": "(diagnosis[sh] OR differential diagnosis[mh])",
}
FACET_WORDS = {"guideline": "guideline", "review": "systematic review", "primary": "diagnosis"}


@dataclass
class CrawlConfig:
    sources: tuple[str, ...] = ("pubmed", "europepmc", "crossref", "openalex", "semanticscholar", "guideline_web")
    per_query: int = 20
    since_year: int = 2005
    snowball: bool = False
    snowball_seeds: int = 10
    max_records: int = 3000
    cache_dir: Path | None = None
    workers: int = 6
    fulltext_limit: int = 0
    facets: tuple[str, ...] = ("guideline", "review", "primary")
    extra_queries: list[str] = field(default_factory=list)


def plan_queries(kb: KnowledgeBase, config: CrawlConfig) -> list[Query]:
    """hypothesis x search term x facet; PubMed gets MeSH plus a type filter."""
    queries = []
    for h in kb.hypotheses:
        mesh = " OR ".join(f'"{m}"[mh]' for m in h.search.mesh)
        for term in h.search.terms:
            topic = f'({mesh} OR "{term}"[tiab])' if mesh else f'"{term}"[tiab]'
            for facet in config.facets:
                queries.append(
                    Query(
                        text=f"{term} {FACET_WORDS[facet]}",
                        pubmed=f"{topic} AND {FACETS[facet]}",
                        hypothesis=h.id,
                        facet=facet,
                    )
                )
    for text in config.extra_queries:
        queries.append(Query(text=text, pubmed=text, hypothesis="npa", facet="review"))
    # Interleave hypotheses and facets so a finite job budget does not exhaust
    # the panic queries before reaching cardiac or sleep differentials.
    groups = {h.id: [q for q in queries if q.hypothesis == h.id] for h in kb.hypotheses}
    return [
        group[i]
        for i in range(max(map(len, groups.values()), default=0))
        for group in groups.values()
        if i < len(group)
    ]


def _statement_terms(text: str) -> list[str]:
    return [t for t in tokens(text) if len(t) > 3]


def support_candidates(kb: KnowledgeBase, records: list[Record], limit: int = 5) -> dict[str, list[dict]]:
    """For each curated statement, abstract sentences that share its key terms.

    Overlap is a pointer for a reviewer, not proof of support.
    """
    out: dict[str, list[dict]] = {}
    sentences = []
    for idx, record in enumerate(records):
        if (
            record.retracted
            or record.identifier_conflict
            or record.notices
            or re.match(r"^\s*(retracted|withdrawn)\b", record.title, re.I)
        ):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", record.abstract):
            if 40 <= len(sentence) <= 600:
                sentences.append((idx, sentence, set(tokens(sentence))))
    for source in kb.sources:
        for st in source.statements:
            terms = set(_statement_terms(st.text))
            if not terms:
                continue
            scored = []
            for idx, sentence, toks in sentences:
                overlap = len(terms & toks) / len(terms)
                if overlap >= 0.3:
                    scored.append((overlap, idx, sentence))
            scored.sort(key=lambda x: -x[0])
            out[f"{source.id}.{st.id}"] = [
                {"record": records[i].link, "title": records[i].title, "sentence": s, "term_overlap": round(o, 2)}
                for o, i, s in scored[:limit]
            ]
    return out


def run(config: CrawlConfig, out_dir: Path, http: HttpClient | None = None, kb: KnowledgeBase | None = None) -> dict:
    kb = kb or default_kb()
    http = http or HttpClient(cache_dir=config.cache_dir or out_dir / "cache")
    out_dir.mkdir(parents=True, exist_ok=True)
    started = time.time()
    queries = plan_queries(kb, config)
    status = {}
    active = []
    for name in config.sources:
        source = SOURCES.get(name)
        if source is None:
            status[name] = {"available": False, "reason": "unknown source"}
            continue
        ok, why = source.available()
        status[name] = {"available": ok, "reason": why, "retrieved": 0, "errors": 0}
        if ok:
            active.append(source)

    jobs = [(s, q) for q in queries for s in active]
    errors: list[dict] = []

    def work(job):
        source, query = job
        try:
            found = list(source.search(http, query, config.per_query, config.since_year))
        except (FetchError, ValueError, KeyError, TypeError, AttributeError, ET.ParseError) as exc:
            return source.name, query, [], f"{type(exc).__name__}: {str(exc)[:160]}"
        for r in found:
            r.queries.add(query.text)
            r.hypotheses.add(query.hypothesis)
        return source.name, query, found, None

    records: list[Record] = []
    completed_jobs = 0
    if config.workers < 1 or config.max_records < 1 or config.per_query < 1:
        raise ValueError("Positive crawl limits required")
    with ThreadPoolExecutor(max_workers=config.workers) as pool:
        for offset in range(0, len(jobs), config.workers):
            if len(records) >= config.max_records:
                break
            for name, query, found, error in pool.map(work, jobs[offset : offset + config.workers]):
                completed_jobs += 1
                status[name]["retrieved"] += len(found)
                if error:
                    status[name]["errors"] += 1
                    errors.append({"source": name, "query": query.text, "error": error})
                records.extend(found)
            records = deduplicate(records)[: config.max_records]
    records = [r for r in deduplicate(records) if r.title]

    if config.snowball and "openalex" in {s.name for s in active}:
        seeds = sorted((r for r in records if r.references), key=lambda r: -(r.cited_by or 0))[: config.snowball_seeds]
        wanted = sorted({ref for r in seeds for ref in r.references})[:500]
        try:
            extra = list(OpenAlex().works(http, wanted))
            for r in extra:
                r.sources.add("snowball:openalex_references")
                r.hypotheses |= {h for s in seeds if r.openalex in s.references for h in s.hypotheses}
            records = deduplicate(records + extra)[: config.max_records]
        except FetchError as exc:
            errors.append({"source": "snowball", "error": str(exc)})

    terms = {h.id: tokens(" ".join([*h.search.terms, *h.search.mesh, h.name_en])) for h in kb.hypotheses}
    now_year = datetime.now(UTC).year
    appraisals = appraise(records, terms, now_year)
    rows = []
    for record, appraisal in sorted(zip(records, appraisals, strict=True), key=lambda x: -x[1].score):
        rows.append(
            {
                "title": record.title,
                "year": record.year,
                "link": record.link,
                "doi": record.doi,
                "pmid": record.pmid,
                "pmcid": record.pmcid,
                "venue": record.venue,
                "kind": record.kind,
                "pub_types": sorted(t for t in record.pub_types if t),
                "cited_by": record.cited_by,
                "open_access_url": record.oa_url,
                "sources": sorted(record.sources),
                "hypotheses": sorted(record.hypotheses),
                "queries": sorted(record.queries)[:5],
                "appraisal": appraisal.as_dict(),
                "abstract": record.abstract[:4000],
                "review_status": "pending_human_review",
            }
        )
    support = support_candidates(kb, records)
    fulltext_manifest = []
    if not 0 <= config.fulltext_limit <= 100:
        raise ValueError("fulltext_limit must be between 0 and 100")
    eligible = [row for row in rows if row["pmcid"] and not row["appraisal"]["integrity_flags"]]
    for row in eligible[: config.fulltext_limit]:
        try:
            doc = retrieve(http, row["pmcid"])
            paragraphs = doc.pop("paragraphs")
            fulltext_manifest.append({**doc, "paragraph_count": len(paragraphs)})
            for source in kb.sources:
                for statement in source.statements:
                    terms = set(_statement_terms(statement.text))
                    if not terms:
                        continue
                    scored = [(len(terms & set(tokens(par["text"]))) / len(terms), par) for par in paragraphs]
                    best = sorted(scored, key=lambda pair: -pair[0])[:1]
                    for overlap, par in best:
                        if overlap >= 0.3:
                            # Export pointer, not full article text; no automated entailment claim.
                            support.setdefault(f"{source.id}.{statement.id}", []).append(
                                {
                                    "record": row["link"],
                                    "title": row["title"],
                                    "fulltext_url": doc["url"],
                                    "section": par["section"],
                                    "paragraph": par["paragraph"],
                                    "content_sha256": doc["sha256"],
                                    "term_overlap": round(overlap, 2),
                                    "status": "unverified_pointer",
                                }
                            )
        except (FetchError, ValueError, ET.ParseError) as exc:
            errors.append({"source": "europepmc_fulltext", "pmcid": row["pmcid"], "error": str(exc)[:160]})
    for ref, candidates in support.items():
        # Keep complementary candidates, not unlimited copies from one record.
        seen = set()
        unique = []
        for candidate in sorted(candidates, key=lambda c: (-c["term_overlap"], c["record"])):
            key = (candidate["record"], candidate.get("section"), candidate.get("paragraph"))
            if key not in seen:
                seen.add(key)
                unique.append(candidate)
        support[ref] = unique[:10]
    usable = [
        r
        for r in rows
        if not any(
            f in ("retracted_or_withdrawn", "identifier_conflict") or f.startswith("notice:")
            for f in r["appraisal"]["integrity_flags"]
        )
    ]
    by_hypothesis = {h.id: [r["link"] for r in usable if h.id in r["hypotheses"]][:15] for h in kb.hypotheses}
    summary = {
        "queries": len(queries),
        "planned_search_jobs": len(jobs),
        "completed_search_jobs": completed_jobs,
        "sources": status,
        "unique_records": len(rows),
        "guideline_or_consensus": sum(r["appraisal"]["level"] == 1 for r in rows),
        "systematic_reviews": sum(r["appraisal"]["level"] == 2 for r in rows),
        "flagged_retracted": sum("retracted_or_withdrawn" in r["appraisal"]["integrity_flags"] for r in rows),
        "errors": len(errors),
        "http": http.stats,
        "seconds": round(time.time() - started, 1),
    }
    manifest = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "knowledge_base": kb.version,
        "config": {k: (str(v) if isinstance(v, Path) else v) for k, v in config.__dict__.items()},
        "summary": summary,
        "errors": errors,
        "evidence_map": by_hypothesis,
        "clinical_integration": "disabled: curate into knowledge/evidence.yaml after human review",
        "coverage_note": "Bounded search with optional open-access JATS discovery; no automatic clinical appraisal.",
        "fulltext": fulltext_manifest,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    with (out_dir / "records.jsonl").open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    (out_dir / "review_queue.json").write_text(json.dumps(support, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest["records"] = rows
    manifest["support_candidates"] = support
    return manifest
