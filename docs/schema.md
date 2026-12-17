# Database Schema

This document describes the database tables in RNUdb.

## Overview

- **Database**: SQLite
- **ORM**: SQLAlchemy (via SQLModel)
- **Migrations**: Alembic

## Tables

### 1. genes

Stores gene information for snRNA genes.

| Column      | Type    | Constraints | Description                      |
| ----------- | ------- | ----------- | -------------------------------- |
| id          | TEXT    | PRIMARY KEY | Gene identifier (e.g., RNU4-2)   |
| name        | TEXT    | NOT NULL    | Gene name                        |
| fullName    | TEXT    | NOT NULL    | Full gene name                   |
| chromosome  | TEXT    | NOT NULL    | Chromosome number                |
| start       | INTEGER | NOT NULL    | Genomic start position (1-based) |
| end         | INTEGER | NOT NULL    | Genomic end position             |
| strand      | TEXT    | NOT NULL    | Strand (+ or -)                  |
| sequence    | TEXT    | NOT NULL    | DNA sequence                     |
| description | TEXT    | NOT NULL    | Gene description                 |

---

### 2. variants

Stores variant information with clinical and population data.

| Column                | Type    | Constraints | Description                               |
| --------------------- | ------- | ----------- | ----------------------------------------- |
| id                    | TEXT    | PRIMARY KEY | Variant ID (chr{chrom}-{pos}-{ref}-{alt}) |
| geneId                | TEXT    | NOT NULL    | Foreign key to genes.id                   |
| position              | INTEGER | NOT NULL    | Genomic position                          |
| nucleotidePosition    | INTEGER | NULLABLE    | Position in RNA sequence                  |
| ref                   | TEXT    | NOT NULL    | Reference allele                          |
| alt                   | TEXT    | NOT NULL    | Alternate allele                          |
| hgvs                  | TEXT    | NULLABLE    | HGVS notation                             |
| consequence           | TEXT    | NULLABLE    | Variant consequence                       |
| clinvar_significance  | TEXT    | NULLABLE    | ClinVar significance                      |
| clinical_significance | TEXT    | NULLABLE    | Clinical significance (ACMG)              |
| disease_type          | TEXT    | NULLABLE    | Associated disease                        |
| pmid                  | TEXT    | NULLABLE    | PubMed ID                                 |
| function_score        | REAL    | NULLABLE    | Functional score                          |
| pvalues               | REAL    | NULLABLE    | P-value                                   |
| qvalues               | REAL    | NULLABLE    | Q-value (adjusted)                        |
| depletion_group       | TEXT    | NULLABLE    | Depletion group                           |
| evidence_code         | TEXT    | NULLABLE    | ACMG functional evidence code from SGE (De Jonghe et al.) |
| gnomad_ac             | INTEGER | NULLABLE    | gnomAD allele count                       |
| gnomad_hom            | INTEGER | NULLABLE    | gnomAD homozygous count                   |
| gnomad_af             | REAL    | NULLABLE    | gnomAD allele frequency                   |
| aou_ac                | INTEGER | NULLABLE    | All of Us allele count                    |
| aou_hom               | INTEGER | NULLABLE    | All of Us homozygous count                |
| aou_af                | REAL    | NULLABLE    | All of Us allele frequency                |
| ukbb_ac               | INTEGER | NULLABLE    | UK Biobank allele count                   |
| ukbb_hom              | INTEGER | NULLABLE    | UK Biobank homozygous count               |
| zygosity              | TEXT    | NULLABLE    | Zygosity type                             |
| cohort                | TEXT    | NULLABLE    | Cohort name                               |

---

### 3. literature

Stores publication information.

| Column  | Type | Constraints | Description       |
| ------- | ---- | ----------- | ----------------- |
| id      | TEXT | PRIMARY KEY | Literature ID     |
| title   | TEXT | NOT NULL    | Publication title |
| authors | TEXT | NOT NULL    | Author list       |
| journal | TEXT | NOT NULL    | Journal name      |
| year    | TEXT | NOT NULL    | Publication year  |
| doi     | TEXT | NOT NULL    | DOI               |

---

### 4. variant_classifications

Links variants to literature with clinical classifications.

| Column                | Type    | Constraints                                | Description                      |
| --------------------- | ------- | ------------------------------------------ | -------------------------------- |
| variant_id            | TEXT    | PRIMARY KEY (composite with literature_id) | Foreign key to variants.id       |
| literature_id         | TEXT    | PRIMARY KEY (composite with variant_id)    | Foreign key to literature.id     |
| clinical_significance | TEXT    | NULLABLE                                   | ACMG clinical significance       |
| zygosity              | TEXT    | NULLABLE                                   | Zygosity type                    |
| inheritance           | TEXT    | NULLABLE                                   | Inheritance pattern              |
| disease               | TEXT    | NULLABLE                                   | Associated disease               |
| counts                | INTEGER | NULLABLE                                   | Individuals diagnosed            |
| linked_variant_ids    | TEXT    | NULLABLE                                   | JSON array of linked variant IDs |

Constraint: `PrimaryKeyConstraint("variant_id", "literature_id")`

---

### 4a. clinvar_classifications

ClinVar's classification of a variant, kept separate from the paper-based (curated) classifications above. One row per variant, loaded by `scripts/import_clinvar.py`; a newer ClinVar release replaces the row.

| Column                   | Type     | Constraints | Description                                                           |
| ------------------------ | -------- | ----------- | --------------------------------------------------------------------- |
| variant_id               | TEXT     | PRIMARY KEY | Foreign key to variants.id                                            |
| release                  | TEXT     | NOT NULL    | ClinVar release, e.g. `clinvar_20261108`                              |
| clinvar_variation_id     | TEXT     | NULLABLE    | ClinVar VariationID                                                   |
| allele_id                | TEXT     | NULLABLE    | ClinVar AlleleID                                                      |
| clinical_significance    | TEXT     | NULLABLE    | Significance in the app's spelling (e.g. `VUS`, `Likely Pathogenic`) |
| raw_significance         | TEXT     | NULLABLE    | Significance as ClinVar wrote it (e.g. `Uncertain_significance`)      |
| conflicting_significance | TEXT     | NULLABLE    | Per-classification counts when submitters disagree                    |
| review_status            | TEXT     | NULLABLE    | ClinVar review status                                                 |
| conditions               | TEXT     | NULLABLE    | `\|`-separated condition names                                        |
| condition_ids            | TEXT     | NULLABLE    | Disease database identifiers (MONDO, MedGen, OMIM)                    |
| scv_accessions           | TEXT     | NULLABLE    | Submissions behind the classification                                 |
| imported_at              | DATETIME | NULLABLE    | When the row was imported or last replaced                            |
| citations_fetched        | TEXT     | NULLABLE    | Date (`YYYY-MM-DD`) of the ClinVar citation file last applied          |

`GET /api/genes/{geneId}/variants` uses a curated classification when one exists and falls back to ClinVar otherwise; `classification_source` (`curated` / `clinvar`) says which, and `clinvar_significance`, `clinvar_review_status`, `clinvar_release` and `clinvar_variation_id` are filled whenever a ClinVar row exists. `clinvar_citations` lists the papers ClinVar cites for the variant (`source`, `citation_id`, `title`, `year`, `url`, `is_method`, `in_rnudb_literature`): evidence papers first, newest first, then classification-method papers. A paper already linked to the variant through `variant_classifications` is left out.

### 4b. clinvar_citations

Papers ClinVar cites for a variant, one row per variant and paper, from ClinVar's `var_citations.txt`. Loaded with the latest release only: ClinVar keeps only the current citation file. A PubMed Central citation of a paper that has a PubMed ID is stored as that PubMed citation.

| Column      | Type | Constraints | Description                                    |
| ----------- | ---- | ----------- | ---------------------------------------------- |
| variant_id  | TEXT | PRIMARY KEY | Foreign key to variants.id                     |
| source      | TEXT | PRIMARY KEY | `PubMed`, `PubMedCentral` or `NCBIBookShelf`   |
| citation_id | TEXT | PRIMARY KEY | PubMed ID, PMC number or Bookshelf ID (`NBK…`) |

### 4c. clinvar_papers

Title and year of each paper in `clinvar_citations`, from NCBI E-utilities.

| Column      | Type    | Constraints | Description                              |
| ----------- | ------- | ----------- | ---------------------------------------- |
| source      | TEXT    | PRIMARY KEY | As in `clinvar_citations`                |
| citation_id | TEXT    | PRIMARY KEY | As in `clinvar_citations`                |
| title       | TEXT    | NULLABLE    | Null when NCBI has no record for the ID |
| year        | INTEGER | NULLABLE    | Publication year                         |

---

### 5. literature_counts

Links variants to literature with diagnosed individuals counts.

| Column        | Type    | Constraints | Description                  |
| ------------- | ------- | ----------- | ---------------------------- |
| variant_id    | TEXT    | PRIMARY KEY | Foreign key to variants.id   |
| literature_id | TEXT    | PRIMARY KEY | Foreign key to literature.id |
| counts        | INTEGER | NOT NULL    | Individuals diagnosed        |

---

### 6. rna_structures

Stores RNA secondary structure metadata.

| Column | Type | Constraints | Description             |
| ------ | ---- | ----------- | ----------------------- |
| id     | TEXT | PRIMARY KEY | Structure ID            |
| geneId | TEXT | NOT NULL    | Foreign key to genes.id |

---

### 7. nucleotides

Stores nucleotide positions for RNA structures.

| Column       | Type    | Constraints | Description                      |
| ------------ | ------- | ----------- | -------------------------------- |
| id           | INTEGER | PRIMARY KEY | Nucleotide position in structure |
| structure_id | TEXT    | PRIMARY KEY | Foreign key to rna_structures.id |
| base         | TEXT    | NOT NULL    | Nucleotide base (A, G, C, T, U)  |
| x            | REAL    | NOT NULL    | X coordinate for visualization   |
| y            | REAL    | NOT NULL    | Y coordinate for visualization   |

---

### 8. base_pairs

Stores base pair information for RNA structures.

| Column       | Type    | Constraints | Description                      |
| ------------ | ------- | ----------- | -------------------------------- |
| structure_id | TEXT    | PRIMARY KEY | Foreign key to rna_structures.id |
| from_pos     | INTEGER | PRIMARY KEY | Start nucleotide position        |
| to_pos       | INTEGER | PRIMARY KEY | End nucleotide position          |

---

### 9. annotations

Stores text annotations on RNA structures.

| Column       | Type    | Constraints | Description                      |
| ------------ | ------- | ----------- | -------------------------------- |
| id           | TEXT    | PRIMARY KEY | Annotation ID                    |
| structure_id | TEXT    | PRIMARY KEY | Foreign key to rna_structures.id |
| text         | TEXT    | NOT NULL    | Annotation text                  |
| x            | REAL    | NOT NULL    | X position                       |
| y            | REAL    | NOT NULL    | Y position                       |
| font_size    | INTEGER | NOT NULL    | Font size                        |
| color        | TEXT    | NULLABLE    | Text color                       |

---

### 10. structural_features

Stores structural feature annotations.

| Column          | Type    | Constraints | Description                        |
| --------------- | ------- | ----------- | ---------------------------------- |
| id              | TEXT    | PRIMARY KEY | Feature ID                         |
| structure_id    | TEXT    | PRIMARY KEY | Foreign key to rna_structures.id   |
| feature_type    | TEXT    | NOT NULL    | Type of feature                    |
| nucleotide_ids  | TEXT    | NOT NULL    | JSON array of nucleotide positions |
| label_text      | TEXT    | NOT NULL    | Label text                         |
| label_x         | REAL    | NOT NULL    | Label X position                   |
| label_y         | REAL    | NOT NULL    | Label Y position                   |
| label_font_size | INTEGER | NOT NULL    | Label font size                    |
| label_color     | TEXT    | NULLABLE    | Label color                        |
| description     | TEXT    | NULLABLE    | Feature description                |
| color           | TEXT    | NULLABLE    | Feature color                      |

---

### 11. variant_links

Stores biallelic variant relationships.

| Column       | Type | Constraints | Description       |
| ------------ | ---- | ----------- | ----------------- |
| variant_id_1 | TEXT | PRIMARY KEY | First variant ID  |
| variant_id_2 | TEXT | PRIMARY KEY | Second variant ID |

Constraint: `variant_id_1 < variant_id_2` (prevents duplicates)

---

### 12. users

Stores user information and roles.

| Column       | Type     | Constraints | Description                |
| ------------ | -------- | ----------- | -------------------------- |
| github_login | TEXT     | PRIMARY KEY | GitHub username            |
| name         | TEXT     | NULLABLE    | Display name               |
| email        | TEXT     | NULLABLE    | Email address              |
| avatar_url   | TEXT     | NULLABLE    | GitHub avatar URL          |
| role         | TEXT     | NOT NULL    | User role                  |
| created_at   | DATETIME | NULLABLE    | Account creation timestamp |
| updated_at   | DATETIME | NULLABLE    | Last update timestamp      |

**Role Constraint**: Must be one of: `guest`, `pending`, `curator`, `admin`

---

### 13. audit_log

Tracks all database changes for audit purposes.

| Column     | Type     | Constraints        | Description                          |
| ---------- | -------- | ------------------ | ------------------------------------ |
| id         | INTEGER  | PRIMARY KEY (auto) | Audit entry ID                       |
| table_name | TEXT     | NOT NULL           | Name of modified table               |
| record_id  | TEXT     | NULLABLE           | ID of modified record                |
| action     | TEXT     | NOT NULL           | Action type (CREATE, UPDATE, DELETE) |
| old_values | JSON     | NULLABLE           | Previous values (JSON)               |
| new_values | JSON     | NULLABLE           | New values (JSON)                    |
| user_login | TEXT     | NOT NULL           | User who made the change             |
| timestamp  | DATETIME | NULLABLE           | When the change occurred             |

**Action Constraint**: Must be one of: `CREATE`, `UPDATE`, `DELETE`

---

### 13. bed_tracks

Stores BED annotation tracks for genomic visualization.

| Column         | Type     | Constraints        | Description             |
| -------------- | -------- | ------------------ | ----------------------- |
| id             | INTEGER  | PRIMARY KEY (auto) | Track ID                |
| geneId         | TEXT     | NOT NULL           | Foreign key to genes.id |
| track_name     | TEXT     | NOT NULL           | Track name              |
| chrom          | TEXT     | NOT NULL           | Chromosome              |
| interval_start | INTEGER  | NOT NULL           | Start position          |
| interval_end   | INTEGER  | NOT NULL           | End position            |
| label          | TEXT     | NULLABLE           | Track label             |
| score          | REAL     | NULLABLE           | Score value             |
| color          | TEXT     | NULLABLE           | Track color             |
| created_at     | DATETIME | NULLABLE           | Creation timestamp      |
| created_by     | TEXT     | NOT NULL           | GitHub login of creator |

---

### 14. pending_changes

Stores curator changes awaiting admin approval.

| Column       | Type     | Constraints        | Description                                   |
| ------------ | -------- | ------------------ | --------------------------------------------- |
| id           | INTEGER  | PRIMARY KEY (auto) | Change ID                                     |
| entity_type  | TEXT     | NOT NULL           | Type of entity                                |
| entity_id    | TEXT     | NULLABLE           | ID of entity being changed                    |
| gene_id      | TEXT     | NOT NULL           | Associated gene                               |
| action       | TEXT     | NOT NULL           | Action (create, update, delete)               |
| payload      | JSON     | NOT NULL           | Change data (JSON)                            |
| requested_by | TEXT     | NOT NULL           | GitHub login of requester                     |
| requested_at | DATETIME | NULLABLE           | Request timestamp                             |
| status       | TEXT     | NOT NULL           | Status (pending, approved, rejected, applied) |
| reviewed_by  | TEXT     | NULLABLE           | GitHub login of reviewer                      |
| reviewed_at  | DATETIME | NULLABLE           | Review timestamp                              |
| review_notes | TEXT     | NULLABLE           | Review comments                               |
| applied_at   | DATETIME | NULLABLE           | Timestamp when change was applied             |

**Constraints:**

- `entity_type`: gene, variant, literature, structure, bed_track, equivalence
- `action`: create, update, delete, import
- `status`: pending, approved, rejected, applied, failed

---

### 15. equivalent_positions

Manually curated, base-for-base bijective position mapping between two snRNA
genes (Recommendation 8 / PM5). Each row pairs one transcript position in gene
A with one transcript position in gene B; the transcript bases at the two
positions must be identical.

| Column | Type    | Constraints                      | Description                   |
| ------ | ------- | -------------------------------- | ----------------------------- |
| gene_a | TEXT    | PK, FK → genes.id                | First gene (alphabetically)   |
| pos_a  | INTEGER | PK                               | Transcript position in gene_a |
| gene_b | TEXT    | FK → genes.id, UNIQUE with pos_b | Second gene                   |
| pos_b  | INTEGER | UNIQUE with gene_b               | Transcript position in gene_b |
| notes  | TEXT    | NULLABLE                         | Optional curation notes       |

**Constraints:**

- `(gene_a, pos_a)` primary key; `(gene_b, pos_b)` unique — enforces the bijection
- `gene_a < gene_b` — rows are always stored in canonical order
- `gene_a != gene_b` — a gene cannot map to itself
- Writes go through the approval workflow (`entity_type = 'equivalence'`)

---

## Entity Relationships

```
genes
  ├── variants (one-to-many)
  ├── literature (one-to-many via variant_literature)
  ├── rna_structures (one-to-many)
  │   ├── nucleotides (one-to-many)
  │   ├── base_pairs (one-to-many)
  │   ├── annotations (one-to-many)
  │   └── structural_features (one-to-many)
  └── bed_tracks (one-to-many)

variant_links (self-referential via variants)
literature_counts (variant ↔ literature many-to-many)
clinvar_classifications (one-to-one with variants)
clinvar_citations (many-to-one with variants)

users → pending_changes (one-to-many)
users → audit_log (one-to-many)
users → bed_tracks (created_by)
```

---

## API Endpoints

For interactive API documentation, visit: `/api-docs` (when running locally) or https://rnudb.rarediseasegenomics.org/api-docs

### Public Endpoints

| Endpoint                                   | Methods | Description                       |
| ------------------------------------------ | ------- | --------------------------------- |
| `/api/genes`                               | GET     | List all genes                    |
| `/api/genes/{geneId}`                      | GET     | Get gene details                  |
| `/api/genes/{geneId}/variants`             | GET     | Get variants for gene             |
| `/api/genes/{geneId}/structure`            | GET     | Get RNA structure                 |
| `/api/genes/{geneId}/bed-tracks`           | GET     | Get BED tracks                    |
| `/api/genes/{geneId}/literature`           | GET     | Get literature                    |
| `/api/genes/{geneId}/pdb`                  | GET     | Get PDB data                      |
| `/api/variants`                            | GET     | List all variants                 |
| `/api/variants/{variantId}`                | GET     | Get variant details               |
| `/api/variants/disease-types`              | GET     | List disease types                |
| `/api/variants/clinical-significances`     | GET     | List clinical significances       |
| `/api/literature`                          | GET     | List literature                   |
| `/api/literature/{literatureId}`           | GET     | Get literature details            |
| `/api/literature-counts`                   | GET     | Get literature counts             |
| `/api/bed-tracks`                          | GET     | List all BED tracks               |
| `/api/equivalent-positions`                | GET     | List all equivalent positions     |
| `/api/genes/{geneId}/equivalent-positions` | GET     | Get equivalent positions for gene |
| `/api/genes/{geneId}/variant-equivalents`  | GET     | Get variants with counterparts    |
| `/api/variants/{variantId}/equivalent`     | GET     | Get counterpart for a variant     |

### Authenticated Endpoints

| Endpoint                              | Methods   | Roles          | Description                 |
| ------------------------------------- | --------- | -------------- | --------------------------- |
| `/api/auth/me`                        | GET       | All            | Get current user            |
| `/api/curate`                         | GET, POST | Curator, Admin | Curate data                 |
| `/api/approvals`                      | GET       | Admin          | List pending approvals      |
| `/api/approvals/{id}`                 | POST      | Admin          | Approve/reject              |
| `/api/users`                          | GET, POST | Admin          | Manage users                |
| `/api/import/*`                       | POST      | Curator, Admin | Batch imports               |
| `/api/variant-classifications/import` | POST      | Curator, Admin | Bulk import classifications |
| `/api/genes/refresh-variants`         | POST      | Curator, Admin | Refresh population data     |

---

## Notes

- All timestamps are in UTC
- JSON fields store structured data
- The database uses SQLite which is file-based (stored at `data/database.db`)
- Migrations are managed via Alembic (see `alembic/versions/`)
