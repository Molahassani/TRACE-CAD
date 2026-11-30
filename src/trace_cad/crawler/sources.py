"""Source adapters. Each yields normalised Records and never raises past
`search` (errors are reported per source in the run manifest).

Keyless by default: PubMed, Europe PMC, Crossref, OpenAlex, Semantic Scholar.
Optional keys raise rate limits (NCBI_API_KEY, S2_API_KEY, OPENALEX_API_KEY).
Guideline web discovery uses a search API (BRAVE_API_KEY or TAVILY_API_KEY)
restricted to an allow-list of guideline publishers, because unrestricted web
results are not a reliable evidence base.
"""

from __future__ import annotations

import json
import os
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass
from urllib.request import Request, urlopen

from .http import HttpClient
from .records import Record, clean_text, norm_doi, norm_pmcid, norm_pmid

CONTACT = os.environ.get("TRACE_CONTACT_EMAIL", "")

TRUSTED_DOMAINS = (
    "nice.org.uk",
    "escardio.org",
    "academic.oup.com",
    "ahajournals.org",
    "aasm.org",
    "jcsm.aasm.org",
    "aafp.org",
    "nhs.uk",
    "merckmanuals.com",
    "ncbi.nlm.nih.gov",
    "who.int",
    "sign.ac.uk",
    "psychiatry.org",
    "aan.com",
    "diabetesjournals.org",
    "rcpsych.ac.uk",
    "ranzcp.org",
    "cochranelibrary.com",
    "epilepsy.org.uk",
    "ilae.org",
)


@dataclass(frozen=True)
class Query:
    text: str  # free-text query
    pubmed: str  # PubMed syntax (MeSH + filters)
    hypothesis: str
    facet: str  # guideline | review | primary


class Source:
    name = "base"
    requires: tuple[str, ...] = ()

    def available(self) -> tuple[bool, str]:
        missing = [k for k in self.requires if not os.environ.get(k)]
        return (not missing, f"missing {', '.join(missing)}" if missing else "ok")

    def search(self, http: HttpClient, query: Query, limit: int, since: int) -> Iterator[Record]:
        raise NotImplementedError


class PubMed(Source):
    name = "pubmed"
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"

    def search(self, http, query, limit, since):
        common = {"tool": "trace_cad", "email": CONTACT or None, "api_key": os.environ.get("NCBI_API_KEY")}
        term = f"({query.pubmed}) AND ({since}:3000[dp]) AND english[la]"
        ids = http.get_json(
            self.base + "esearch.fcgi", db="pubmed", term=term, retmode="json", sort="relevance", retmax=limit, **common
        )["esearchresult"]["idlist"]
        if not ids:
            return
        xml = http.get_text(
            self.base + "efetch.fcgi", db="pubmed", id=",".join(ids), retmode="xml", rettype="abstract", **common
        )
        root = ET.fromstring(xml)
        for art in root.iter("PubmedArticle"):
            pmid = norm_pmid(art.findtext(".//MedlineCitation/PMID"))
            node = art.find(".//ArticleTitle")
            title = clean_text("".join(node.itertext())) if node is not None else ""
            abstract = " ".join(
                (f"{a.get('Label')}: " if a.get("Label") else "") + clean_text("".join(a.itertext()))
                for a in art.iter("AbstractText")
            )
            year = (
                art.findtext(".//JournalIssue/PubDate/Year")
                or (art.findtext(".//JournalIssue/PubDate/MedlineDate") or "")[:4]
            )
            types = {clean_text(t.text) for t in art.iter("PublicationType") if t.text}
            ids_ = {i.get("IdType"): i.text for i in art.iter("ArticleId")}
            notices = {
                c.get("RefType")
                for c in art.iter("CommentsCorrections")
                if c.get("RefType") in ("RetractionIn", "ExpressionOfConcernIn", "ErratumIn")
            }
            yield Record(
                title=title,
                year=int(year) if str(year).isdigit() else None,
                doi=norm_doi(ids_.get("doi")),
                pmid=pmid,
                pmcid=norm_pmcid(ids_.get("pmc")),
                venue=clean_text(art.findtext(".//Journal/ISOAbbreviation")),
                abstract=abstract,
                pub_types=types,
                retracted="Retracted Publication" in types or "RetractionIn" in notices,
                notices=notices,
                sources={self.name},
            )


class EuropePMC(Source):
    name = "europepmc"
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

    def search(self, http, query, limit, since):
        data = http.get_json(
            self.url,
            query=f"({query.text}) AND PUB_YEAR:[{since} TO 3000]",
            resultType="core",
            format="json",
            pageSize=limit,
        )
        for row in data.get("resultList", {}).get("result", []):
            types = set(row.get("pubTypeList", {}).get("pubType", []))
            urls = row.get("fullTextUrlList", {}).get("fullTextUrl", [])
            oa = next((u.get("url") for u in urls if u.get("availabilityCode") == "OA"), "")
            yield Record(
                title=clean_text(row.get("title")),
                year=_int(row.get("pubYear")),
                doi=norm_doi(row.get("doi")),
                pmid=norm_pmid(row.get("pmid")),
                pmcid=norm_pmcid(row.get("pmcid")),
                venue=clean_text(row.get("journalTitle")),
                abstract=clean_text(row.get("abstractText")),
                pub_types=types,
                cited_by=_int(row.get("citedByCount")),
                oa_url=oa,
                retracted="Retracted Publication" in types or row.get("isRetracted") == "Y",
                sources={self.name},
            )


class Crossref(Source):
    name = "crossref"
    url = "https://api.crossref.org/works"

    def search(self, http, query, limit, since):
        data = http.get_json(
            self.url,
            **{
                "query.bibliographic": query.text,
                "rows": limit,
                "mailto": CONTACT or None,
                "filter": f"from-pub-date:{since},type:journal-article",
                "select": "DOI,title,issued,container-title,type,update-to,is-referenced-by-count,abstract",
            },
        )
        for row in data.get("message", {}).get("items", []):
            updates = row.get("update-to") or []
            kinds = {u.get("type", "") for u in updates}
            yield Record(
                title=clean_text(next(iter(row.get("title") or []), "")),
                year=_int((row.get("issued", {}).get("date-parts") or [[None]])[0][0]),
                doi=norm_doi(row.get("DOI")),
                venue=clean_text(next(iter(row.get("container-title") or []), "")),
                abstract=clean_text(row.get("abstract")),
                pub_types={row.get("type", "")},
                cited_by=_int(row.get("is-referenced-by-count")),
                retracted="retraction" in kinds,
                notices={k for k in kinds if k},
                sources={self.name},
            )


class OpenAlex(Source):
    name = "openalex"
    url = "https://api.openalex.org/works"

    def search(self, http, query, limit, since):
        data = http.get_json(
            self.url,
            search=query.text,
            per_page=limit,
            filter=f"from_publication_date:{since}-01-01,type:article|review",
            mailto=CONTACT or None,
            api_key=os.environ.get("OPENALEX_API_KEY"),
        )
        for row in data.get("results", []):
            yield openalex_record(row)

    def works(self, http: HttpClient, ids: list[str]) -> Iterator[Record]:
        for chunk in range(0, len(ids), 50):
            part = "|".join(ids[chunk : chunk + 50])
            data = http.get_json(
                self.url,
                filter=f"openalex:{part}",
                per_page=50,
                mailto=CONTACT or None,
                api_key=os.environ.get("OPENALEX_API_KEY"),
            )
            for row in data.get("results", []):
                yield openalex_record(row)


def openalex_record(row: dict) -> Record:
    ids = row.get("ids") or {}
    inverted = row.get("abstract_inverted_index") or {}
    words = sorted((pos, word) for word, positions in inverted.items() for pos in positions)
    oa = (row.get("best_oa_location") or {}).get("pdf_url") or (row.get("open_access") or {}).get("oa_url") or ""
    return Record(
        title=clean_text(row.get("title") or row.get("display_name")),
        year=_int(row.get("publication_year")),
        doi=norm_doi(row.get("doi")),
        pmid=norm_pmid(ids.get("pmid")),
        pmcid=norm_pmcid(ids.get("pmcid")),
        openalex=str(row.get("id", "")).rsplit("/", 1)[-1],
        venue=clean_text(((row.get("primary_location") or {}).get("source") or {}).get("display_name")),
        abstract=" ".join(w for _, w in words),
        pub_types={row.get("type") or ""},
        cited_by=_int(row.get("cited_by_count")),
        oa_url=oa or "",
        retracted=bool(row.get("is_retracted")),
        references={str(r).rsplit("/", 1)[-1] for r in row.get("referenced_works") or []},
        sources={"openalex"},
    )


class SemanticScholar(Source):
    name = "semanticscholar"
    url = "https://api.semanticscholar.org/graph/v1/paper/search"

    def search(self, http, query, limit, since):
        key = os.environ.get("S2_API_KEY")
        data = http.get_json(
            self.url,
            headers={"x-api-key": key} if key else None,
            query=query.text,
            limit=limit,
            year=f"{since}-",
            fields="title,year,externalIds,publicationTypes,abstract,citationCount,openAccessPdf,venue",
        )
        for row in data.get("data", []):
            ext = row.get("externalIds") or {}
            yield Record(
                title=clean_text(row.get("title")),
                year=_int(row.get("year")),
                doi=norm_doi(ext.get("DOI")),
                pmid=norm_pmid(ext.get("PubMed")),
                pmcid=norm_pmcid(ext.get("PubMedCentral")),
                venue=clean_text(row.get("venue")),
                abstract=clean_text(row.get("abstract")),
                pub_types=set(row.get("publicationTypes") or []),
                cited_by=_int(row.get("citationCount")),
                oa_url=(row.get("openAccessPdf") or {}).get("url") or "",
                sources={self.name},
            )


class GuidelineWeb(Source):
    """Web search restricted to guideline publishers (Brave or Tavily API)."""

    name = "guideline_web"

    def available(self):
        if os.environ.get("BRAVE_API_KEY") or os.environ.get("TAVILY_API_KEY"):
            return True, "ok"
        return False, "missing BRAVE_API_KEY or TAVILY_API_KEY"

    def search(self, http, query, limit, since):
        if query.facet != "guideline":
            return
        sites = " OR ".join(f"site:{d}" for d in TRUSTED_DOMAINS[:10])
        text = f"{query.text} guideline ({sites})"
        if os.environ.get("BRAVE_API_KEY"):
            data = http.get_json(
                "https://api.search.brave.com/res/v1/web/search",
                headers={"X-Subscription-Token": os.environ["BRAVE_API_KEY"]},
                q=text,
                count=min(limit, 20),
            )
            rows = [
                (r.get("url"), r.get("title"), r.get("description")) for r in data.get("web", {}).get("results", [])
            ]
        else:
            data = _tavily(http, text, limit)
            rows = [(r.get("url"), r.get("title"), r.get("content")) for r in data.get("results", [])]
        for url, title, snippet in rows:
            if url and any(re.search(rf"(^|\.){re.escape(d)}$", _host(url)) for d in TRUSTED_DOMAINS):
                yield Record(
                    title=clean_text(title),
                    url=url,
                    abstract=clean_text(snippet),
                    pub_types={"web_guideline_page"},
                    kind="web",
                    sources={self.name},
                )


def _tavily(_http: HttpClient, text: str, limit: int) -> dict:
    """Tavily needs POST with the key in the body; called directly, never cached."""
    body = json.dumps(
        {
            "api_key": os.environ["TAVILY_API_KEY"],
            "query": text,
            "max_results": min(limit, 20),
            "include_domains": list(TRUSTED_DOMAINS),
        }
    ).encode()
    request = Request("https://api.tavily.com/search", data=body, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=20) as response:
        return json.loads(response.read(4_000_000))


def _host(url: str) -> str:
    return re.sub(r"^https?://", "", url).split("/", 1)[0].lower()


def _int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


SOURCES: dict[str, Source] = {
    s.name: s for s in (PubMed(), EuropePMC(), Crossref(), OpenAlex(), SemanticScholar(), GuidelineWeb())
}
