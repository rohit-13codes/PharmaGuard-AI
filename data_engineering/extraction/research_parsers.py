"""PubMed XML parser extracting bibliographic metadata and abstracts."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import date
from typing import Any

from pydantic import BaseModel, Field

_MONTH_MAP = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}


class ParsedPublication(BaseModel):
    """Typed staging model for a PubMed article."""

    pmid: str
    pmcid: str | None = None
    doi: str | None = None
    title: str
    abstract: str | None = None
    journal: str | None = None
    pub_date: date | None = None
    authors: list[str] = Field(default_factory=list)
    source_url: str
    is_open_access: bool = False


def _parse_pub_date(article_el: ET.Element) -> date | None:
    pub_date_el = article_el.find(".//Journal/JournalIssue/PubDate")
    if pub_date_el is None:
        return None
    year_txt = (pub_date_el.findtext("Year") or "").strip()
    if not year_txt.isdigit():
        return None
    month_txt = (pub_date_el.findtext("Month") or "1").strip().lower()
    day_txt = (pub_date_el.findtext("Day") or "1").strip()

    month = int(month_txt) if month_txt.isdigit() else _MONTH_MAP.get(month_txt[:3], 1)
    day = int(day_txt) if day_txt.isdigit() else 1
    try:
        return date(int(year_txt), month, day)
    except ValueError:
        return date(int(year_txt), 1, 1)


def parse_pubmed_xml(xml_bytes: bytes) -> list[ParsedPublication]:
    """Parse PubMed EFetch XML bytes into a list of ParsedPublication records."""
    root = ET.fromstring(xml_bytes)
    publications: list[ParsedPublication] = []

    for article_el in root.findall(".//PubmedArticle"):
        pmid = (article_el.findtext(".//MedlineCitation/PMID") or "").strip()
        title_el = article_el.find(".//Article/ArticleTitle")
        title = "".join(title_el.itertext()).strip() if title_el is not None else ""
        if not pmid or not title:
            continue

        abstract_parts = [
            "".join(ab.itertext()).strip()
            for ab in article_el.findall(".//Article/Abstract/AbstractText")
        ]
        abstract = "\n\n".join(p for p in abstract_parts if p) or None
        journal = (article_el.findtext(".//Article/Journal/Title") or "").strip() or None

        pmcid: str | None = None
        doi: str | None = None
        for aid in article_el.findall(".//PubmedData/ArticleIdList/ArticleId"):
            id_type = aid.attrib.get("IdType")
            val = (aid.text or "").strip()
            if id_type == "pmc" and val:
                pmcid = val
            elif id_type == "doi" and val:
                doi = val

        authors: list[str] = []
        for author_el in article_el.findall(".//Article/AuthorList/Author"):
            last = (author_el.findtext("LastName") or "").strip()
            fore = (author_el.findtext("ForeName") or "").strip()
            collective = (author_el.findtext("CollectiveName") or "").strip()
            if last:
                authors.append(f"{fore} {last}".strip())
            elif collective:
                authors.append(collective)

        publications.append(
            ParsedPublication(
                pmid=pmid,
                pmcid=pmcid,
                doi=doi,
                title=title,
                abstract=abstract,
                journal=journal,
                pub_date=_parse_pub_date(article_el),
                authors=authors,
                source_url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                is_open_access=pmcid is not None,
            )
        )
    return publications


def parse_clinicaltrials_studies_payload(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract normalized study metadata dicts from ClinicalTrials.gov API v2 JSON."""
    extracted: list[dict[str, Any]] = []
    for study in payload.get("studies") or []:
        proto = study.get("protocolSection") or {}
        ident = proto.get("identificationModule") or {}
        nct_id = str(ident.get("nctId") or "").strip()
        title = str(ident.get("officialTitle") or ident.get("briefTitle") or "").strip()
        if not nct_id or not title:
            continue

        status_mod = proto.get("statusModule") or {}
        design_mod = proto.get("designModule") or {}
        cond_mod = proto.get("conditionsModule") or {}
        interv_mod = proto.get("armsInterventionsModule") or {}

        phases = design_mod.get("phases") or []
        interventions = [
            str(iv.get("name") or "").strip()
            for iv in (interv_mod.get("interventions") or [])
            if str(iv.get("name") or "").strip()
        ]
        extracted.append(
            {
                "nct_id": nct_id,
                "title": title,
                "status": str(status_mod.get("overallStatus") or "UNKNOWN"),
                "phase": ", ".join(phases) if phases else None,
                "conditions": list(cond_mod.get("conditions") or []),
                "interventions": interventions,
                "has_posted_results": bool(study.get("hasResults", False)),
                "start_date": _parse_ct_date((status_mod.get("startDateStruct") or {}).get("date")),
                "completion_date": _parse_ct_date(
                    (status_mod.get("completionDateStruct") or {}).get("date")
                ),
                "source_url": f"https://clinicaltrials.gov/study/{nct_id}",
            }
        )
    return extracted


def _parse_ct_date(raw: str | None) -> date | None:
    if not raw:
        return None
    parts = str(raw).strip().split("-")
    try:
        if len(parts) == 3:
            return date(int(parts[0]), int(parts[1]), int(parts[2]))
        if len(parts) == 2:
            return date(int(parts[0]), int(parts[1]), 1)
        if len(parts) == 1 and parts[0].isdigit():
            return date(int(parts[0]), 1, 1)
    except ValueError:
        return None
    return None
