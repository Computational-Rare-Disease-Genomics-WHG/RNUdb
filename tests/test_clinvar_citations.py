"""Tests for ClinVar citations (#376): storage, fetch and import."""

import pytest
from sqlalchemy import text

from rnudb_utils.database import delete_gene_cascade, delete_variant_cascade

VARIANT_ID = "chr12-120291800-G-A"


@pytest.fixture
def cited_variant(test_db, seed_gene):
    """An RNU4-2 variant with a ClinVar row and one citation."""
    from api.models import ClinvarCitation, ClinvarClassification, Variant

    test_db.add(
        Variant(id=VARIANT_ID, geneId="RNU4-2", position=120291800, ref="G", alt="A")
    )
    test_db.commit()
    test_db.add(
        ClinvarClassification(
            variant_id=VARIANT_ID, release="clinvar_20261122", clinvar_variation_id="3"
        )
    )
    test_db.add(
        ClinvarCitation(variant_id=VARIANT_ID, source="PubMed", citation_id="32628740")
    )
    test_db.commit()
    return VARIANT_ID


def _citation_count(db) -> int:
    return db.execute(text("SELECT COUNT(*) FROM clinvar_citations")).scalar()


class TestCascades:
    def test_variant_delete_removes_citations(self, test_db, cited_variant):
        delete_variant_cascade(test_db, cited_variant)
        test_db.commit()
        assert _citation_count(test_db) == 0

    def test_gene_delete_removes_citations(self, test_db, cited_variant):
        delete_gene_cascade(test_db, "RNU4-2")
        test_db.commit()
        assert _citation_count(test_db) == 0


# ---------------------------------------------------------------------------
# Fetch: stream var_citations.txt, look up titles, write the citations CSV
# ---------------------------------------------------------------------------

import csv  # noqa: E402
import hashlib  # noqa: E402

from rnudb_utils import clinvar, clinvar_citations  # noqa: E402

CITATIONS_TXT = (
    b"#AlleleID\tVariationID\trs\tnsv\tcitation_source\tcitation_id\torganization_ids\n"
    b"1\t3\t.\t\tPubMed\t32628740\t1\n"
    b"1\t3\t.\t\tPubMedCentral\t4544753\t1\n"
    b"1\t3\t.\t\tPubMed\t25741868\t1\n"
    b"1\t3\t.\t\tNCBIBookShelf\tNBK589232\t1\n"
    b"2\t5\t.\t\tPubMed\t99999999\t1\n"
    b"9\t777\t.\t\tPubMed\t11111111\t1\n"
)

PUBMED = {
    "32628740": {
        "title": "Clinical interpretation of RNU4ATAC variants.",
        "pubdate": "2020 Jul",
    },
    "25741868": {"title": "Standards and guidelines.", "pubdate": "2015 May"},
}
PMC = {"4544753": {"articleids": [{"idtype": "pmid", "value": "25741868"}]}}


class _Resp:
    def __init__(self, body=b"", status=200, headers=None, json_data=None):
        self.status_code = status
        self._body = body
        self.headers = headers or {}
        self._json = json_data

    @property
    def text(self):
        return self._body.decode()

    def json(self):
        return self._json

    def raise_for_status(self):
        if self.status_code != 200:
            raise RuntimeError(f"HTTP {self.status_code}")

    def iter_content(self, chunk_size):
        # Split mid-line to exercise line buffering
        yield self._body[:50]
        yield self._body[50:]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def fake_ncbi(monkeypatch):
    """Fake NCBI: the citation file, its .md5, and esummary for PubMed and PMC."""
    state = {"body": CITATIONS_TXT, "md5": None, "esummary_fails": False, "calls": []}

    def fake_get(url, params=None, **kwargs):
        state["calls"].append((url, dict(params or {})))
        if url == clinvar_citations.CITATIONS_URL:
            return _Resp(
                state["body"],
                headers={"Last-Modified": "Tue, 08 Dec 2026 17:32:33 GMT"},
            )
        if url == f"{clinvar_citations.CITATIONS_URL}.md5":
            md5 = (
                state["md5"]
                or hashlib.md5(state["body"], usedforsecurity=False).hexdigest()
            )
            return _Resp(f"{md5}  var_citations.txt\n".encode())
        if url == clinvar_citations.ESUMMARY_URL:
            if state["esummary_fails"]:
                return _Resp(status=503)
            records = PUBMED if params["db"] == "pubmed" else PMC
            ids = params["id"].split(",")
            found = [i for i in ids if i in records]
            return _Resp(
                json_data={"result": {"uids": found, **{i: records[i] for i in found}}}
            )
        raise AssertionError(f"unexpected URL {url}")

    monkeypatch.setattr(clinvar_citations.requests, "get", fake_get)
    monkeypatch.setattr(clinvar_citations.time, "sleep", lambda s: None)
    return state


def _read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


class TestFetchCitations:
    def test_keeps_only_our_variants_and_writes_columns(self, tmp_path, fake_ncbi):
        out = clinvar_citations.fetch_citations({"3", "5"}, tmp_path / "c.csv")
        rows = _read(out)
        assert list(rows[0].keys()) == clinvar_citations.CITATION_COLUMNS
        assert {r["variation_id"] for r in rows} == {"3", "5"}
        assert {r["fetched"] for r in rows} == {"2026-12-08"}

    def test_md5_mismatch_raises(self, tmp_path, fake_ncbi):
        fake_ncbi["md5"] = "0" * 32
        with pytest.raises(ValueError, match="md5"):
            clinvar_citations.fetch_citations({"3"}, tmp_path / "c.csv")
        assert not (tmp_path / "c.csv").exists()

    def test_pmc_citation_merged_into_its_pubmed_id(self, tmp_path, fake_ncbi):
        rows = _read(clinvar_citations.fetch_citations({"3"}, tmp_path / "c.csv"))
        keys = [(r["source"], r["citation_id"]) for r in rows]
        assert keys.count(("PubMed", "25741868")) == 1
        assert ("PubMedCentral", "4544753") not in keys

    def test_titles_and_years_from_esummary(self, tmp_path, fake_ncbi):
        rows = _read(clinvar_citations.fetch_citations({"3"}, tmp_path / "c.csv"))
        paper = next(r for r in rows if r["citation_id"] == "32628740")
        assert paper["title"] == "Clinical interpretation of RNU4ATAC variants."
        assert paper["year"] == "2020"

    def test_missing_esummary_record_gives_empty_title(self, tmp_path, fake_ncbi):
        rows = _read(clinvar_citations.fetch_citations({"5"}, tmp_path / "c.csv"))
        assert rows == [
            {
                "variation_id": "5",
                "source": "PubMed",
                "citation_id": "99999999",
                "title": "",
                "year": "",
                "fetched": "2026-12-08",
            }
        ]

    def test_bookshelf_gets_no_lookup(self, tmp_path, fake_ncbi):
        rows = _read(clinvar_citations.fetch_citations({"3"}, tmp_path / "c.csv"))
        book = next(r for r in rows if r["source"] == "NCBIBookShelf")
        assert book["title"] == ""
        looked_up = ",".join(p.get("id", "") for _, p in fake_ncbi["calls"])
        assert "NBK589232" not in looked_up

    def test_esummary_failure_writes_nothing(self, tmp_path, fake_ncbi, capsys):
        fake_ncbi["esummary_fails"] = True
        assert clinvar_citations.fetch_citations({"3"}, tmp_path / "c.csv") is None
        assert not (tmp_path / "c.csv").exists()
        assert "citations" in capsys.readouterr().out.lower()


class TestSyncReleaseCitations:
    def test_older_release_writes_no_citations(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(clinvar, "latest_release", lambda: "clinvar_20261206")
        called = []
        monkeypatch.setattr(
            clinvar_citations, "fetch_citations", lambda ids, path: called.append(ids)
        )
        clinvar.fetch_release_citations("clinvar_20261122", [], tmp_path)
        assert called == []
        assert "only available for the latest" in capsys.readouterr().out

    def test_latest_release_fetches_for_its_variants(self, tmp_path, monkeypatch):
        monkeypatch.setattr(clinvar, "latest_release", lambda: "clinvar_20261206")
        called = []
        monkeypatch.setattr(
            clinvar_citations,
            "fetch_citations",
            lambda ids, path: called.append((ids, path)),
        )
        rows = [{"clinvar_variation_id": "3"}, {"clinvar_variation_id": ""}]
        clinvar.fetch_release_citations("clinvar_20261206", rows, tmp_path)
        assert called == [({"3"}, tmp_path / "clinvar_20261206_citations.csv")]


# ---------------------------------------------------------------------------
# Import: replace each variant's citations from the citations CSV
# ---------------------------------------------------------------------------

from tests.test_clinvar import _clinvar_row  # noqa: E402

VID = "chr12-120291764-C-T"  # _clinvar_row's variant, ClinVar variation 4795829


def _write_release(tmp_path, citations, fetched="2026-12-08", variant_rows=None):
    """Write <release>_variants.csv and, unless citations is None, the citations CSV."""
    variants = tmp_path / "clinvar_20261108_variants.csv"
    clinvar.write_csv(variant_rows or [_clinvar_row()], variants)
    if citations is not None:
        path = tmp_path / "clinvar_20261108_citations.csv"
        with path.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=clinvar_citations.CITATION_COLUMNS)
            w.writeheader()
            for src, cid, title in citations:
                w.writerow(
                    {
                        "variation_id": "4795829",
                        "source": src,
                        "citation_id": cid,
                        "title": title,
                        "year": "2020" if title else "",
                        "fetched": fetched,
                    }
                )
    return variants


def _stored(db):
    return set(
        db.execute(
            text(
                "SELECT source, citation_id FROM clinvar_citations "
                "WHERE variant_id = :v"
            ),
            {"v": VID},
        ).fetchall()
    )


def _citation_audits(db):
    from sqlmodel import select

    from api.models import AuditLog

    return db.exec(
        select(AuditLog).where(AuditLog.table_name == "clinvar_citations")
    ).all()


TWO = [("PubMed", "32628740", "RNU4ATAC paper"), ("PubMed", "25741868", "ACMG")]


class TestImportCitations:
    def test_first_import_adds_citations_and_papers(self, test_db, seed_gene, tmp_path):
        from api.models import ClinvarClassification, ClinvarPaper

        summary = clinvar.import_clinvar_csv(test_db, _write_release(tmp_path, TWO))

        assert _stored(test_db) == {("PubMed", "32628740"), ("PubMed", "25741868")}
        assert summary.citations_added == 2
        assert summary.citations_removed == 0
        paper = test_db.get(ClinvarPaper, ("PubMed", "32628740"))
        assert (paper.title, paper.year) == ("RNU4ATAC paper", 2020)
        assert test_db.get(ClinvarClassification, VID).citations_fetched == "2026-12-08"

    def test_reimport_changes_nothing(self, test_db, seed_gene, tmp_path):
        path = _write_release(tmp_path, TWO)
        clinvar.import_clinvar_csv(test_db, path)
        audits = len(_citation_audits(test_db))

        summary = clinvar.import_clinvar_csv(test_db, path)

        assert (summary.citations_added, summary.citations_removed) == (0, 0)
        assert len(_citation_audits(test_db)) == audits

    def test_dropped_citation_is_removed(self, test_db, seed_gene, tmp_path):
        clinvar.import_clinvar_csv(test_db, _write_release(tmp_path, TWO))

        summary = clinvar.import_clinvar_csv(
            test_db, _write_release(tmp_path, TWO[:1], fetched="2026-12-15")
        )

        assert _stored(test_db) == {("PubMed", "32628740")}
        assert summary.citations_removed == 1

    def test_variant_without_rows_loses_all_citations(
        self, test_db, seed_gene, tmp_path
    ):
        clinvar.import_clinvar_csv(test_db, _write_release(tmp_path, TWO))
        # Newer file: another variant is cited, ours no longer is
        other = _clinvar_row(
            variant_id="chr12-120291765-C-T",
            position="120291765",
            clinvar_variation_id="1234",
        )
        path = _write_release(
            tmp_path, [], fetched="2026-12-15", variant_rows=[_clinvar_row(), other]
        )
        with (tmp_path / "clinvar_20261108_citations.csv").open("a", newline="") as f:
            csv.writer(f).writerow(["1234", "PubMed", "11111111", "", "", "2026-12-15"])

        clinvar.import_clinvar_csv(test_db, path)

        assert _stored(test_db) == set()

    def test_older_citations_file_changes_nothing(self, test_db, seed_gene, tmp_path):
        clinvar.import_clinvar_csv(
            test_db, _write_release(tmp_path, TWO, fetched="2026-12-15")
        )

        summary = clinvar.import_clinvar_csv(
            test_db, _write_release(tmp_path, TWO[:1], fetched="2026-12-08")
        )

        assert len(_stored(test_db)) == 2
        assert summary.citations_removed == 0

    def test_empty_title_never_replaces_a_stored_one(
        self, test_db, seed_gene, tmp_path
    ):
        from api.models import ClinvarPaper

        clinvar.import_clinvar_csv(test_db, _write_release(tmp_path, TWO))
        clinvar.import_clinvar_csv(
            test_db,
            _write_release(
                tmp_path, [("PubMed", "32628740", "")], fetched="2026-12-15"
            ),
        )

        assert (
            test_db.get(ClinvarPaper, ("PubMed", "32628740")).title == "RNU4ATAC paper"
        )

    def test_audit_entry_per_changed_variant(self, test_db, seed_gene, tmp_path):
        clinvar.import_clinvar_csv(test_db, _write_release(tmp_path, TWO))
        clinvar.import_clinvar_csv(
            test_db, _write_release(tmp_path, TWO[:1], fetched="2026-12-15")
        )

        audits = _citation_audits(test_db)
        assert [(a.record_id, a.action, a.user_login) for a in audits] == [
            (VID, "UPDATE", "clinvar-import"),
            (VID, "UPDATE", "clinvar-import"),
        ]
        assert audits[-1].old_values == {
            "citations": ["PubMed:25741868", "PubMed:32628740"]
        }
        assert audits[-1].new_values == {"citations": ["PubMed:32628740"]}

    def test_no_citations_csv_leaves_citations_alone(
        self, test_db, seed_gene, tmp_path
    ):
        clinvar.import_clinvar_csv(test_db, _write_release(tmp_path, TWO))
        (tmp_path / "clinvar_20261108_citations.csv").unlink()

        clinvar.import_clinvar_csv(test_db, _write_release(tmp_path, None))

        assert len(_stored(test_db)) == 2


class TestCitationFailuresDoNotStopTheSync:
    @pytest.mark.parametrize(
        "error",
        [
            ValueError("md5 mismatch for var_citations.txt"),
            ConnectionError("broken pipe"),
        ],
    )
    def test_download_failure_warns_and_continues(
        self, tmp_path, monkeypatch, capsys, error
    ):
        monkeypatch.setattr(clinvar, "latest_release", lambda: "clinvar_20261206")

        def fail(ids, path):
            raise error

        monkeypatch.setattr(clinvar_citations, "fetch_citations", fail)

        clinvar.fetch_release_citations(
            "clinvar_20261206", [{"clinvar_variation_id": "3"}], tmp_path
        )

        assert "citations not updated" in capsys.readouterr().out.lower()
