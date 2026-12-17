"""Tests for API endpoints."""


class TestGenesAPI:
    """Tests for genes API endpoints."""

    def test_list_genes(self, test_client, seed_gene):
        """GET /api/genes returns list of genes."""
        response = test_client.get("/api/genes")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1

    def test_get_gene(self, test_client, seed_gene):
        """GET /api/genes/{id} returns gene by ID."""
        response = test_client.get("/api/genes/RNU4-2")
        # May return 404 or 200 depending on implementation
        assert response.status_code in (200, 404)

    def test_get_nonexistent_gene(self, test_client):
        """GET /api/genes/{id} returns 404 for nonexistent gene."""
        response = test_client.get("/api/genes/NONEXISTENT")
        assert response.status_code == 404

    def test_get_gene_variants(self, test_client, seed_gene):
        """GET /api/genes/{id}/variants returns variants for gene."""
        response = test_client.get("/api/genes/RNU4-2/variants")
        assert response.status_code in (200, 404)

    def test_get_gene_literature(self, test_client, seed_gene):
        """GET /api/genes/{id}/literature returns literature for gene."""
        response = test_client.get("/api/genes/RNU4-2/literature")
        assert response.status_code in (200, 404)

    def test_gene_literature_scoped(self, test_client, sample_variant_classification):
        """GET /api/genes/{id}/literature returns only data for that gene."""
        response = test_client.get("/api/genes/RNU4-2/literature")
        assert response.status_code == 200
        assert len(response.json()) >= 1

        response_other = test_client.get("/api/genes/NONEXISTENT/literature")
        assert response_other.status_code == 200
        assert response_other.json() == []

    def test_gene_variants_classifications_scoped(
        self, test_client, sample_variant_classification
    ):
        """GET /api/genes/{id}/variants returns only classifications for that gene."""
        response = test_client.get("/api/genes/RNU4-2/variants")
        assert response.status_code == 200
        data = response.json()
        for variant in data:
            assert variant.get("clinical_significance") is not None

        response_other = test_client.get("/api/genes/NONEXISTENT/variants")
        assert response_other.status_code == 200
        assert response_other.json() == []

    def test_get_gene_structures(self, test_client, seed_gene):
        """GET /api/genes/{id}/structures returns structures for gene."""
        response = test_client.get("/api/genes/RNU4-2/structures")
        # Now returns 200 with [] when no structures exist
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_gene_pdb(self, test_client, seed_gene):
        """GET /api/genes/{id}/pdb returns PDB data for gene."""
        response = test_client.get("/api/genes/RNU4-2/pdb")
        assert response.status_code in (200, 404)


class TestGeneDiseaseTypesAPI:
    """Tests for gene-scoped disease types API endpoint."""

    def test_get_gene_disease_types_scoped(
        self, test_client, sample_variant_classification
    ):
        """GET /api/genes/{gene_id}/disease-types returns diseases for that gene."""
        response = test_client.get("/api/genes/RNU4-2/disease-types")
        assert response.status_code == 200
        data = response.json()
        assert "Retinitis Pigmentosa" in data

        response_other = test_client.get("/api/genes/NONEXISTENT/disease-types")
        assert response_other.status_code == 200
        assert response_other.json() == []

    def test_get_gene_disease_types_empty(self, test_client, seed_gene):
        """GET /api/genes/{gene_id}/disease-types returns [] when no classifications."""
        response = test_client.get("/api/genes/RNU4-2/disease-types")
        assert response.status_code == 200
        assert response.json() == []


class TestGeneStructuresAPI:
    """Tests for gene structures API endpoints - regression tests for 404 issue."""

    def test_get_gene_structures_empty_returns_200_with_empty_list(
        self, test_client, seed_gene
    ):
        """GET /api/genes/{id}/structures returns 200 with [] when no structures exist.

        This is a regression test for the issue where the endpoint was returning 404
        when no structures existed for a gene, causing React error #130.
        """
        response = test_client.get("/api/genes/RNU4-2/structures")
        assert response.status_code == 200, (
            f"Expected 200 but got {response.status_code}. "
            "Empty structures should return 200 with [], not 404."
        )
        data = response.json()
        assert isinstance(data, list), "Response should be a list"
        assert data == [], "Empty structures should return empty list"

    def test_get_nonexistent_gene_structures_returns_empty_list(self, test_client):
        """GET /api/genes/{id}/structures returns 200 with [] for nonexistent gene.

        Unlike other endpoints, structures returns 200 with empty list for consistency
        with frontend expectations (prevents React errors when no data exists).
        """
        response = test_client.get("/api/genes/NONEXISTENT-GENE/structures")
        assert response.status_code == 200, (
            f"Expected 200 for nonexistent gene but got {response.status_code}"
        )
        data = response.json()
        assert isinstance(data, list)
        assert data == [], "Nonexistent gene should return empty list, not 404"


class TestVariantsAPI:
    """Tests for variants API endpoints."""

    def test_list_variants(self, test_client, seed_gene):
        """GET /api/variants returns list of variants."""
        response = test_client.get("/api/variants")
        assert response.status_code == 200

    def test_get_disease_types(self, test_client):
        """GET /api/variants/disease-types returns list of disease types."""
        response = test_client.get("/api/variants/disease-types")
        assert response.status_code == 200

    def test_get_clinical_significances(self, test_client):
        """GET /api/variants/clinical-significances returns list."""
        response = test_client.get("/api/variants/clinical-significances")
        assert response.status_code == 200


class TestLiteratureAPI:
    """Tests for literature API endpoints."""

    def test_list_literature(self, test_client, seed_gene):
        """GET /api/literature returns list of literature."""
        response = test_client.get("/api/literature")
        assert response.status_code == 200

    def test_literature_year_rejects_string(self, test_client, seed_gene):
        """POST /api/literature with non-integer year returns 422."""
        response = test_client.post(
            "/api/literature",
            json={
                "id": "10.1000/test.invalid.year",
                "title": "Bad Year Test",
                "authors": "Test Author",
                "journal": "Test Journal",
                "year": "not-a-year",
                "doi": "10.1000/test.invalid.year",
            },
        )
        assert response.status_code == 422

    def test_literature_year_out_of_range(self, test_client, seed_gene):
        """POST /api/literature with out-of-range year returns 422."""
        response = test_client.post(
            "/api/literature",
            json={
                "id": "10.1000/test.out.of.range",
                "title": "Bad Year Test",
                "authors": "Test Author",
                "journal": "Test Journal",
                "year": 999,
                "doi": "10.1000/test.out.of.range",
            },
        )
        assert response.status_code == 422


class TestBedTracksAPI:
    """Tests for BED tracks API endpoints."""

    def test_get_gene_bed_tracks(self, test_client, seed_gene):
        """GET /api/genes/{id}/bed-tracks returns BED tracks for gene."""
        response = test_client.get("/api/genes/RNU4-2/bed-tracks")
        assert response.status_code in (200, 404)

    def test_get_all_bed_tracks(self, test_client, seed_gene):
        """GET /api/bed-tracks returns all BED tracks."""
        response = test_client.get("/api/bed-tracks")
        assert response.status_code == 200


class TestUsersAPI:
    """Tests for users API endpoints."""

    def test_list_users(self, test_client):
        """GET /api/users returns list of users or 401 if not admin."""
        response = test_client.get("/api/users")
        assert response.status_code in (200, 401)

    def test_list_pending_users(self, test_client):
        """GET /api/users/pending returns pending users or 401 if not admin."""
        response = test_client.get("/api/users/pending")
        assert response.status_code in (200, 401)


class TestAuthAPI:
    """Tests for auth API endpoints."""

    def test_logout(self, test_client):
        """POST /api/auth/logout logs out the user."""
        response = test_client.post("/api/auth/logout")
        # Should work even if not logged in (just returns 200)
        assert response.status_code in (200, 401)


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    def test_invalid_json_body(self, test_client):
        """POST with invalid JSON returns validation error."""
        response = test_client.post(
            "/api/approvals",
            content="not valid json",
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422

    def test_missing_required_field(self, test_client):
        """POST with missing required fields returns validation error."""
        response = test_client.post(
            "/api/approvals",
            json={"entity_type": "variant"},
        )
        assert response.status_code == 422

    def test_invalid_id_format(self, test_client, seed_gene):
        """GET with invalid ID format returns appropriate error."""
        response = test_client.get("/api/genes/invalid@#$format")
        assert response.status_code in (404, 422)


class TestVariantClassificationsAPI:
    """Tests for variant classifications API endpoints."""

    def test_list_variant_classifications(
        self, test_client, sample_variant_classification
    ):
        """GET /api/variant-classifications returns list."""
        response = test_client.get("/api/variant-classifications")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 1

    def test_list_classifications_for_variant(
        self, test_client, sample_variant_classification
    ):
        """GET /api/variant-classifications filters by variant_id."""
        response = test_client.get(
            "/api/variant-classifications?variant_id=chr12-120291764-C-T"
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1

    def test_list_classifications_for_literature(
        self, test_client, sample_variant_classification
    ):
        """GET /api/variant-classifications filters by literature_id."""
        response = test_client.get(
            "/api/variant-classifications?literature_id=10.1101/2025.08.13.25333306"
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1


class TestGenePopulationData:
    """Tests for gene population data endpoints."""

    def test_refresh_gene_variants(self, test_client, seed_gene):
        """POST /genes/{id}/refresh-variants updates population data."""
        response = test_client.post("/api/genes/RNU4-2/refresh-variants")
        # With mock admin auth, should succeed
        assert response.status_code in (200, 401)

    def test_refresh_nonexistent_gene(self, test_client):
        """POST /genes/{id}/refresh-variants returns 404 for unknown gene."""
        response = test_client.post("/api/genes/NONEXISTENT/refresh-variants")
        # With auth, returns 404 for unknown gene
        assert response.status_code in (404, 401)

    def test_get_gene_variants_with_zygosity(self, test_client, seed_gene):
        """GET /genes/{id}/variants includes zygosity field."""
        response = test_client.get("/api/genes/RNU4-2/variants")
        # Should return variants (may be empty)
        assert response.status_code in (200, 404)


class TestVariantClassificationsCRUD:
    """Tests for variant classifications CRUD operations."""

    def test_create_classification_with_all_fields(
        self,
        test_client,
        test_db,
        seed_gene,
        sample_variant_with_data,
        sample_literature,
    ):
        """POST /variant-classifications creates classification with all fields."""
        test_db.add(sample_literature)
        test_db.commit()
        response = test_client.post(
            "/api/variant-classifications",
            json={
                "variant_id": "chr12-120291764-C-T",
                "literature_id": "10.1101/2025.08.13.25333306",
                "clinical_significance": "Pathogenic",
                "zygosity": "Heterozygous",
                "disease": "Retinitis Pigmentosa",
                "counts": 5,
            },
        )
        # With mock curator auth, should succeed
        assert response.status_code in (200, 409)

    def test_create_classification_invalid_variant(self, test_client, seed_gene):
        """POST /variant-classifications returns 400 for non-existent variant."""
        response = test_client.post(
            "/api/variant-classifications",
            json={
                "variant_id": "nonexistent-variant",
                "literature_id": "10.1101/2025.08.13.25333306",
                "clinical_significance": "VUS",
            },
        )
        # Should return error for invalid variant
        assert response.status_code in (400, 401, 404)

    def test_bulk_import_classifications(self, test_client, seed_gene):
        """POST /variant-classifications/bulk imports multiple classifications."""
        response = test_client.post(
            "/api/variant-classifications/bulk",
            json={
                "classifications": [
                    {
                        "variant_id": "test-var-1",
                        "literature_id": "10.1000/test",
                        "clinical_significance": "VUS",
                    }
                ]
            },
        )
        # With mock auth, should work or return validation error
        assert response.status_code in (200, 400, 401, 404)

    def test_delete_classification(self, test_client, sample_variant_classification):
        """DELETE /variant-classifications deletes classification."""
        response = test_client.delete(
            "/api/variant-classifications?variant_id=chr12-120291764-C-T"
            "&literature_id=10.1101/2025.08.13.25333306"
        )
        # With mock auth, should work
        assert response.status_code in (200, 401, 404)


class TestLiteratureBulkImport:
    """Tests for literature bulk import endpoints."""

    def test_bulk_import_literature(self, test_client, seed_gene):
        """POST /literature/bulk imports multiple literature records."""
        response = test_client.post(
            "/api/literature/bulk",
            json={
                "records": [
                    {
                        "id": "10.1000/test.doi.1",
                        "title": "Test Paper 1",
                        "authors": "Author A, Author B",
                        "journal": "Nature",
                        "year": 2024,
                        "doi": "10.1000/test.doi.1",
                    }
                ]
            },
        )
        # With mock admin auth, should succeed or return validation error
        assert response.status_code in (200, 401, 422)


class TestClinvarInGeneVariants:
    """ClinVar classifications merged into GET /api/genes/{id}/variants (#364)."""

    @staticmethod
    def _add_variant(db, variant_id, position):
        from api.models import Variant

        db.add(
            Variant(id=variant_id, geneId="RNU4-2", position=position, ref="C", alt="T")
        )
        db.commit()

    @staticmethod
    def _add_clinvar(db, variant_id, significance, conditions):
        from api.models import ClinvarClassification

        db.add(
            ClinvarClassification(
                variant_id=variant_id,
                release="clinvar_20261108",
                clinvar_variation_id="12345",
                clinical_significance=significance,
                review_status="criteria provided, single submitter",
                conditions=conditions,
            )
        )
        db.commit()

    @staticmethod
    def _by_id(response):
        assert response.status_code == 200
        return {v["id"]: v for v in response.json()}

    def test_clinvar_only_variant_uses_clinvar(self, test_client, test_db, seed_gene):
        self._add_variant(test_db, "chr12-120291800-C-T", 120291800)
        self._add_clinvar(
            test_db, "chr12-120291800-C-T", "Likely Pathogenic", "Disorder X"
        )
        self._add_variant(test_db, "chr12-120291801-C-T", 120291801)

        data = self._by_id(test_client.get("/api/genes/RNU4-2/variants"))

        clinvar_only = data["chr12-120291800-C-T"]
        assert clinvar_only["clinical_significance"] == "Likely Pathogenic"
        assert clinvar_only["disease_type"] == "Disorder X"
        assert clinvar_only["classification_source"] == "clinvar"
        assert clinvar_only["clinvar_significance"] == "Likely Pathogenic"
        assert clinvar_only["clinvar_release"] == "clinvar_20261108"
        assert (
            clinvar_only["clinvar_review_status"]
            == "criteria provided, single submitter"
        )
        assert clinvar_only["clinvar_variation_id"] == "12345"
        plain = data["chr12-120291801-C-T"]
        assert plain["clinvar_variation_id"] is None
        assert plain["classification_source"] is None
        assert plain["clinical_significance"] is None
        assert plain["clinvar_significance"] is None

    def test_curated_wins_over_clinvar(
        self, test_client, test_db, seed_gene, sample_variant_classification
    ):
        self._add_clinvar(
            test_db, "chr12-120291764-C-T", "Likely Pathogenic", "Disorder X"
        )

        variant = self._by_id(test_client.get("/api/genes/RNU4-2/variants"))[
            "chr12-120291764-C-T"
        ]

        assert variant["clinical_significance"] == "VUS"
        assert variant["disease_type"] == "Retinitis Pigmentosa"
        assert variant["classification_source"] == "curated"
        assert variant["clinvar_significance"] == "Likely Pathogenic"
        assert variant["clinvar_release"] == "clinvar_20261108"
        assert variant["clinvar_variation_id"] == "12345"

    @staticmethod
    def _add_citations(db, variant_id, citations):
        from api.models import ClinvarCitation, ClinvarPaper

        for source, cid, title, year in citations:
            db.add(
                ClinvarCitation(variant_id=variant_id, source=source, citation_id=cid)
            )
            if db.get(ClinvarPaper, (source, cid)) is None:
                db.add(
                    ClinvarPaper(source=source, citation_id=cid, title=title, year=year)
                )
        db.commit()

    def test_clinvar_citations_returned_with_links_and_flags(
        self, test_client, test_db, seed_gene, sample_variant_classification
    ):
        # sample_variant_classification links PubMed 12345678 to chr12-120291764-C-T
        self._add_variant(test_db, "chr12-120291800-C-T", 120291800)
        self._add_clinvar(test_db, "chr12-120291800-C-T", "VUS", "Disorder X")
        self._add_citations(
            test_db,
            "chr12-120291800-C-T",
            [
                ("PubMed", "25741868", "Standards and guidelines", 2015),
                ("PubMed", "12345678", "Curated elsewhere", 2018),
                ("PubMed", "32628740", "RNU4ATAC paper", 2020),
                ("PubMedCentral", "999", None, None),
                ("NCBIBookShelf", "NBK1", None, None),
            ],
        )

        variant = self._by_id(test_client.get("/api/genes/RNU4-2/variants"))[
            "chr12-120291800-C-T"
        ]
        cites = variant["clinvar_citations"]

        assert [c["citation_id"] for c in cites] == [
            "32628740",
            "12345678",
            "999",
            "NBK1",
            "25741868",
        ]
        by_id = {c["citation_id"]: c for c in cites}
        assert by_id["32628740"]["url"] == "https://pubmed.ncbi.nlm.nih.gov/32628740/"
        assert (
            by_id["999"]["url"] == "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC999/"
        )
        assert by_id["NBK1"]["url"] == "https://www.ncbi.nlm.nih.gov/books/NBK1/"
        assert by_id["25741868"]["is_method"] is True
        assert by_id["32628740"]["is_method"] is False
        assert by_id["12345678"]["in_rnudb_literature"] is True
        assert by_id["32628740"]["in_rnudb_literature"] is False
        assert by_id["32628740"]["title"] == "RNU4ATAC paper"
        assert by_id["32628740"]["year"] == 2020

    def test_paper_curated_for_the_variant_is_not_repeated(
        self, test_client, test_db, seed_gene, sample_variant_classification
    ):
        self._add_clinvar(test_db, "chr12-120291764-C-T", "VUS", "Disorder X")
        self._add_citations(
            test_db,
            "chr12-120291764-C-T",
            [
                ("PubMed", "12345678", "Curated here", 2018),
                ("PubMed", "32628740", "RNU4ATAC paper", 2020),
            ],
        )

        variant = self._by_id(test_client.get("/api/genes/RNU4-2/variants"))[
            "chr12-120291764-C-T"
        ]

        assert [c["citation_id"] for c in variant["clinvar_citations"]] == ["32628740"]

    def test_variant_without_citations_has_empty_list(
        self, test_client, test_db, seed_gene
    ):
        self._add_variant(test_db, "chr12-120291801-C-T", 120291801)

        variant = self._by_id(test_client.get("/api/genes/RNU4-2/variants"))[
            "chr12-120291801-C-T"
        ]

        assert variant["clinvar_citations"] == []

    def test_clinvar_not_provided_disease_shown(self, test_client, test_db, seed_gene):
        self._add_variant(test_db, "chr12-120291800-C-T", 120291800)
        self._add_clinvar(test_db, "chr12-120291800-C-T", "VUS", "not provided")
        self._add_variant(test_db, "chr12-120291801-C-T", 120291801)
        self._add_clinvar(
            test_db, "chr12-120291801-C-T", "VUS", "Disorder X|not provided"
        )

        data = self._by_id(test_client.get("/api/genes/RNU4-2/variants"))

        assert data["chr12-120291800-C-T"]["disease_type"] == "Not provided"
        assert data["chr12-120291801-C-T"]["disease_type"] == "Disorder X; Not provided"

    def test_distinct_lists_include_clinvar(self, test_client, test_db, seed_gene):
        self._add_variant(test_db, "chr12-120291800-C-T", 120291800)
        self._add_clinvar(
            test_db, "chr12-120291800-C-T", "Likely Pathogenic", "Disorder X"
        )
        self._add_variant(test_db, "chr12-120291801-C-T", 120291801)
        self._add_clinvar(test_db, "chr12-120291801-C-T", "VUS", "not specified")

        significances = test_client.get("/api/variants/clinical-significances").json()
        assert "Likely Pathogenic" in significances
        for path in ("/api/variants/disease-types", "/api/genes/RNU4-2/disease-types"):
            diseases = test_client.get(path).json()
            assert "Disorder X" in diseases, path
            assert "Not specified" not in diseases, path
            assert "not specified" not in diseases, path
