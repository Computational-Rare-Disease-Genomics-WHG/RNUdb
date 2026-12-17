"""ClinVar citations (#376): fetch ``var_citations.txt`` for our variants and
look up paper titles.

ClinVar keeps only the current citation file ("Generated weekly, Not archived"),
so citations are dated by the file's Last-Modified date, not by release.
"""

import csv
import hashlib
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

CITATIONS_URL = (
    "https://ftp.ncbi.nlm.nih.gov/pub/clinvar/tab_delimited/var_citations.txt"
)
ESUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
CITATION_COLUMNS = ["variation_id", "source", "citation_id", "title", "year", "fetched"]

# Classification-method papers, labelled at display time (PubMed IDs)
CLINVAR_METHOD_PAPERS = {
    "25741868",  # ACMG-AMP 2015 standards and guidelines
    "28492532",  # Sherloc (2017)
    "35850704",  # Non-coding variant recommendations (2022)
    "31690835",  # ACMG copy-number variant standards (2020)
}

_ESUMMARY_BATCH = 100
_ESUMMARY_PAUSE = 0.34  # NCBI allows 3 requests a second without an API key


class LookupFailed(Exception):
    """An NCBI title lookup could not be completed."""


def _fetched_date(last_modified: str | None) -> str:
    if last_modified:
        return parsedate_to_datetime(last_modified).date().isoformat()
    return datetime.now(UTC).date().isoformat()


def _stream_citations(
    variation_ids: set[str],
) -> tuple[list[tuple[str, str, str]], str]:
    """Return ``(variation_id, source, citation_id)`` rows for ``variation_ids``
    and the file's date. Raises ValueError if the MD5 does not match."""
    md5 = requests.get(f"{CITATIONS_URL}.md5", timeout=30)
    md5.raise_for_status()
    expected = md5.text.split()[0]

    digest = hashlib.md5(usedforsecurity=False)
    rows: list[tuple[str, str, str]] = []
    buffer = b""
    with requests.get(CITATIONS_URL, stream=True, timeout=60) as response:
        response.raise_for_status()
        fetched = _fetched_date(response.headers.get("Last-Modified"))
        for chunk in response.iter_content(chunk_size=1024 * 1024):
            digest.update(chunk)
            buffer += chunk
            *lines, buffer = buffer.split(b"\n")
            rows.extend(_matching(lines, variation_ids))
    rows.extend(_matching([buffer], variation_ids))

    if digest.hexdigest() != expected:
        raise ValueError("md5 mismatch for var_citations.txt")
    return rows, fetched


def _matching(lines: list[bytes], variation_ids: set[str]):
    for line in lines:
        if not line or line.startswith(b"#"):
            continue
        fields = line.decode().split("\t")
        if len(fields) >= 6 and fields[1] in variation_ids:
            yield fields[1], fields[4], fields[5]


def _esummary(db: str, ids: set[str]) -> dict[str, dict]:
    """esummary records by ID; raises LookupFailed on any request failure."""
    records: dict[str, dict] = {}
    ordered = sorted(ids)
    for start in range(0, len(ordered), _ESUMMARY_BATCH):
        params = {
            "db": db,
            "retmode": "json",
            "tool": "rnudb",
            "id": ",".join(ordered[start : start + _ESUMMARY_BATCH]),
        }
        try:
            response = requests.get(ESUMMARY_URL, params=params, timeout=60)
            response.raise_for_status()
            result = response.json()["result"]
        except Exception as exc:  # network, HTTP or JSON error
            raise LookupFailed(str(exc)) from exc
        for uid in result.get("uids", []):
            records[uid] = result[uid]
        time.sleep(_ESUMMARY_PAUSE)
    return records


def _year(pubdate: str | None) -> str:
    year = (pubdate or "")[:4]
    return year if year.isdigit() else ""


def fetch_citations(variation_ids: set[str], out_path: Path) -> Path | None:
    """Write ClinVar's citations for ``variation_ids`` to ``out_path``.

    PubMed Central citations of a paper with a PubMed ID are stored as that
    PubMed citation. Returns the path, or None (nothing written) if a title
    lookup fails, so stored citations stay as they were.
    """
    raw, fetched = _stream_citations(variation_ids)

    try:
        pmc = _esummary("pmc", {cid for _, src, cid in raw if src == "PubMedCentral"})
        pmc_to_pmid = {
            uid: ids["pmid"]
            for uid, rec in pmc.items()
            if (
                ids := {a["idtype"]: a["value"] for a in rec.get("articleids", [])}
            ).get("pmid")
        }
        citations = sorted(
            {
                (vid, "PubMed", pmc_to_pmid[cid])
                if src == "PubMedCentral" and cid in pmc_to_pmid
                else (vid, src, cid)
                for vid, src, cid in raw
            }
        )
        pubmed = _esummary(
            "pubmed", {cid for _, src, cid in citations if src == "PubMed"}
        )
    except LookupFailed as exc:
        print(f"Warning: paper title lookup failed ({exc}); citations not updated.")
        return None

    def details(src: str, cid: str) -> dict:
        record = (
            pubmed if src == "PubMed" else pmc if src == "PubMedCentral" else {}
        ).get(cid, {})
        return {"title": record.get("title", ""), "year": _year(record.get("pubdate"))}

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CITATION_COLUMNS)
        writer.writeheader()
        for vid, src, cid in citations:
            writer.writerow(
                {
                    "variation_id": vid,
                    "source": src,
                    "citation_id": cid,
                    **details(src, cid),
                    "fetched": fetched,
                }
            )
    return out_path


def citations_csv_for(variants_csv: Path) -> Path | None:
    """The citations CSV written beside ``<release>_variants.csv``, if any."""
    if not variants_csv.name.endswith("_variants.csv"):
        return None
    path = variants_csv.with_name(
        variants_csv.name.removesuffix("_variants.csv") + "_citations.csv"
    )
    return path if path.exists() else None


def import_citations_csv(session, csv_path: Path, variant_ids: dict[str, str], summary):
    """Replace the stored citations of the variants in ``variant_ids``
    (ClinVar variation ID -> RNUdb variant ID) with those in ``csv_path``.

    A variant is skipped when its stored ``citations_fetched`` date is newer
    than the file's. Queues changes and audit entries; the caller commits.
    """
    from sqlalchemy import select

    from api.models import (
        AuditLog,
        ClinvarCitation,
        ClinvarClassification,
        ClinvarPaper,
    )

    with csv_path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return  # no date to compare against; leave stored citations alone
    fetched = rows[0]["fetched"]

    by_variation: dict[str, set[tuple[str, str]]] = {}
    papers: dict[tuple[str, str], dict] = {}
    for row in rows:
        key = (row["source"], row["citation_id"])
        by_variation.setdefault(row["variation_id"], set()).add(key)
        papers[key] = row

    for (source, cid), row in papers.items():
        year = int(row["year"]) if row["year"] else None
        paper = session.get(ClinvarPaper, (source, cid))
        if paper is None:
            session.add(
                ClinvarPaper(
                    source=source,
                    citation_id=cid,
                    title=row["title"] or None,
                    year=year,
                )
            )
        elif row["title"] and (paper.title, paper.year) != (row["title"], year):
            paper.title, paper.year = row["title"], year

    for variation_id, variant_id in variant_ids.items():
        clinvar_row = session.get(ClinvarClassification, variant_id)
        if clinvar_row is None:
            continue
        if clinvar_row.citations_fetched and clinvar_row.citations_fetched > fetched:
            continue
        stored = (
            session.execute(
                select(ClinvarCitation).where(ClinvarCitation.variant_id == variant_id)
            )
            .scalars()
            .all()
        )
        old = {(c.source, c.citation_id) for c in stored}
        new = by_variation.get(variation_id, set())
        clinvar_row.citations_fetched = fetched
        if old == new:
            continue
        for citation in stored:
            if (citation.source, citation.citation_id) not in new:
                session.delete(citation)
        for source, cid in new - old:
            session.add(
                ClinvarCitation(variant_id=variant_id, source=source, citation_id=cid)
            )
        summary.citations_added += len(new - old)
        summary.citations_removed += len(old - new)
        session.add(
            AuditLog(
                table_name="clinvar_citations",
                record_id=variant_id,
                action="UPDATE",
                old_values={"citations": sorted(f"{s}:{c}" for s, c in old)},
                new_values={"citations": sorted(f"{s}:{c}" for s, c in new)},
                user_login="clinvar-import",
            )
        )


_CITATION_URLS = {
    "PubMed": "https://pubmed.ncbi.nlm.nih.gov/{id}/",
    "PubMedCentral": "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC{id}/",
    "NCBIBookShelf": "https://www.ncbi.nlm.nih.gov/books/{id}/",
}


def citation_url(source: str, citation_id: str) -> str:
    template = _CITATION_URLS.get(source)
    return template.format(id=citation_id) if template else ""


def citations_for_display(
    rows: list[dict], literature_pmids: set[str], curated_pmids: set[str]
) -> list[dict]:
    """A variant's ClinVar papers for the API: evidence first (newest first),
    method papers last. Papers already curated for this variant are left out."""
    entries = []
    for row in rows:
        is_pubmed = row["source"] == "PubMed"
        if is_pubmed and row["citation_id"] in curated_pmids:
            continue
        entries.append(
            {
                "source": row["source"],
                "citation_id": row["citation_id"],
                "title": row["title"],
                "year": row["year"],
                "url": citation_url(row["source"], row["citation_id"]),
                "is_method": is_pubmed and row["citation_id"] in CLINVAR_METHOD_PAPERS,
                "in_rnudb_literature": is_pubmed
                and row["citation_id"] in literature_pmids,
            }
        )
    return sorted(
        entries,
        key=lambda e: (
            e["is_method"],
            e["year"] is None,
            -(e["year"] or 0),
            e["citation_id"],
        ),
    )
