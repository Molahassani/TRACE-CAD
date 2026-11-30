"""Crawler pipeline with a fake transport (no network)."""

import json
from urllib.error import HTTPError

from trace_cad.crawler.http import HttpClient, redact
from trace_cad.crawler.pipeline import CrawlConfig, plan_queries, run
from trace_cad.crawler.quality import evidence_level
from trace_cad.crawler.records import Record, deduplicate, norm_doi

PUBMED_XML = """<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>15893248</PMID><Article>
<Journal><ISOAbbreviation>Sleep Med Rev</ISOAbbreviation><JournalIssue><PubDate><Year>2005</Year></PubDate></JournalIssue></Journal>
<ArticleTitle>Assessment and treatment of nocturnal panic attacks.</ArticleTitle>
<Abstract><AbstractText>Nocturnal panic is a non-REM event distinct from sleep terrors, sleep apnea, nightmares or dream-induced arousals.</AbstractText></Abstract>
<PublicationTypeList><PublicationType>Review</PublicationType></PublicationTypeList></Article></MedlineCitation>
<PubmedData><ArticleIdList><ArticleId IdType="doi">10.1016/j.smrv.2004.11.003</ArticleId></ArticleIdList></PubmedData>
</PubmedArticle></PubmedArticleSet>"""


def fake_fetch(url, headers, params):
    if "esearch" in url:
        return json.dumps({"esearchresult": {"idlist": ["15893248"]}}).encode()
    if "efetch" in url:
        return PUBMED_XML.encode()
    if "europepmc" in url:
        return json.dumps(
            {
                "resultList": {
                    "result": [
                        {
                            "title": "Assessment and treatment of nocturnal panic attacks",
                            "pmid": "15893248",
                            "doi": "10.1016/J.SMRV.2004.11.003",
                            "pubYear": "2005",
                            "citedByCount": 80,
                            "abstractText": "Longer abstract. Nocturnal panic is a non-REM event distinct from sleep apnoea and nightmares.",
                            "pubTypeList": {"pubType": ["review-article"]},
                        },
                        {
                            "title": "RETRACTED: A fabricated trial of panic",
                            "doi": "10.9999/bad.1",
                            "pubYear": "2019",
                            "isRetracted": "Y",
                            "pubTypeList": {"pubType": ["Retracted Publication"]},
                        },
                    ]
                }
            }
        ).encode()
    if "crossref" in url:
        return json.dumps(
            {
                "message": {
                    "items": [
                        {
                            "DOI": "10.5664/jcsm.6506",
                            "title": [
                                "Clinical Practice Guideline for Diagnostic Testing for Adult Obstructive Sleep Apnea"
                            ],
                            "issued": {"date-parts": [[2017]]},
                            "type": "journal-article",
                            "is-referenced-by-count": 900,
                        },
                    ]
                }
            }
        ).encode()
    if "openalex" in url:
        return json.dumps(
            {
                "results": [
                    {
                        "id": "https://openalex.org/W1",
                        "title": "Clinical practice guideline for diagnostic testing for adult obstructive sleep apnea",
                        "publication_year": 2017,
                        "doi": "https://doi.org/10.5664/jcsm.6506",
                        "type": "article",
                        "cited_by_count": 950,
                        "ids": {"pmid": "https://pubmed.ncbi.nlm.nih.gov/28162150"},
                        "referenced_works": ["https://openalex.org/W9"],
                        "abstract_inverted_index": {"Polysomnography": [0], "diagnoses": [1], "OSA": [2]},
                    },
                ]
            }
        ).encode()
    if "semanticscholar" in url:
        raise HTTPError(url, 429, "Too Many Requests", {"Retry-After": "1"}, None)
    raise AssertionError(url)


def test_dedupe_by_identifiers():
    a = Record(title="Same paper about panic attacks at night", year=2005, pmid="1", sources={"pubmed"})
    b = Record(
        title="Same paper about panic attacks at night",
        year=2005,
        doi=norm_doi("https://doi.org/10.1234/X"),
        sources={"crossref"},
    )
    c = Record(title="Other", doi="10.1234/x", sources={"openalex"})
    merged = deduplicate([a, b, c])
    assert len(merged) == 1
    assert merged[0].sources == {"pubmed", "crossref", "openalex"}


def test_redaction():
    assert "secret" not in redact("https://x.org/a?api_key=secret&q=1&mailto=me@x.org")


def test_evidence_levels():
    assert evidence_level(Record(title="X", pub_types={"Practice Guideline"}))[0] == 1
    assert evidence_level(Record(title="A systematic review of Y"))[0] == 2
    assert evidence_level(Record(title="Case report: Z"))[0] == 6


def test_query_plan_covers_every_hypothesis(kb):
    queries = plan_queries(kb, CrawlConfig())
    assert {q.hypothesis for q in queries} == set(kb.hypothesis_ids)
    assert all("[mh]" in q.pubmed or "[tiab]" in q.pubmed for q in queries)


def test_pipeline_end_to_end(tmp_path, kb, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda *_: None)
    http = HttpClient(cache_dir=tmp_path / "cache", fetch=fake_fetch, retries=1)
    config = CrawlConfig(
        sources=("pubmed", "europepmc", "crossref", "openalex", "semanticscholar", "guideline_web"),
        per_query=5,
        facets=("guideline",),
        snowball=False,
    )
    manifest = run(config, tmp_path / "out", http=http, kb=kb)
    rows = manifest["records"]
    titles = [r["title"] for r in rows]
    assert sum("nocturnal panic" in t.lower() for t in titles) == 1  # PubMed + Europe PMC merged
    osa = [r for r in rows if "obstructive sleep apnea" in r["title"].lower()]
    assert len(osa) == 1 and osa[0]["pmid"] == "28162150" and set(osa[0]["sources"]) == {"crossref", "openalex"}
    bad = next(r for r in rows if r["title"].startswith("RETRACTED"))
    assert "retracted_or_withdrawn" in bad["appraisal"]["integrity_flags"] and bad["appraisal"]["score"] == 0
    assert rows[-1]["title"].startswith("RETRACTED")
    status = manifest["summary"]["sources"]
    assert status["semanticscholar"]["errors"] > 0
    assert status["guideline_web"]["available"] is False
    assert manifest["support_candidates"]["CRASKE-2005.s2"]  # abstract sentence maps to the statement
    assert (tmp_path / "out" / "records.jsonl").exists()
    cached = http.stats["cache_hits"]
    run(config, tmp_path / "out2", http=http, kb=kb)
    assert http.stats["cache_hits"] > cached
