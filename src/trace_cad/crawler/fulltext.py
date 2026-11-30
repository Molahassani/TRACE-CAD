"""Bounded open-access JATS discovery; never fetch arbitrary record URLs.

Store pointers and short excerpts for human review, not entire articles in
exports. The HTTP cache is local; respect the article's individual licence.
"""

from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime

from .http import FetchError, HttpClient


def retrieve(http: HttpClient, pmcid: str) -> dict:
    if not re.fullmatch(r"PMC[1-9]\d{2,9}", pmcid):
        raise ValueError("Invalid PMCID")
    url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
    raw = http.get(url, {"Accept": "application/xml"})
    if len(raw) > 8_000_000 or re.search(rb"<!ENTITY|<!DOCTYPE", raw, re.I):
        raise FetchError("Unsupported XML size or declaration")
    root = ET.fromstring(raw)
    for node in root.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
    body = root.find(".//body")
    if body is None:
        raise FetchError("No article body")
    license_node = root.find(".//license")
    license_text = (
        " ".join(" ".join(license_node.itertext()).split())[:600] if license_node is not None else "not reported"
    )
    paragraphs = []
    for sec in body.iter("sec"):
        title = sec.find("title")
        section = " ".join(title.itertext()).strip() if title is not None else "Body"
        for index, paragraph in enumerate(sec.findall("p"), 1):
            value = " ".join(" ".join(paragraph.itertext()).split())
            if value:
                paragraphs.append({"section": section, "paragraph": index, "text": value})
    if not paragraphs:
        paragraphs = [
            {"section": "Body", "paragraph": i, "text": " ".join(" ".join(node.itertext()).split())}
            for i, node in enumerate(body.findall("p"), 1)
        ]
    return {
        "pmcid": pmcid,
        "url": url,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "retrieved_at": datetime.now(UTC).isoformat(),
        "license": license_text,
        "paragraphs": paragraphs[:1000],
        "status": "pending_human_review",
    }
