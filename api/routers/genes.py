"""Gene-related API endpoints."""

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from api.models import (
    Annotation,
    AnnotationModel,
    BasePair,
    BasePairModel,
    Gene,
    GeneCreate,
    GenePublic,
    GeneUpdate,
    Literature,
    LiteraturePublic,
    Nucleotide,
    NucleotideModel,
    RNAStructure,
    RNAStructureCreate,
    StructuralFeature,
    StructuralFeatureModel,
    Variant,
    VariantClassification,
    VariantPublic,
)
from api.routers.auth import require_admin, require_curator
from rnudb_utils.clinvar import clinvar_disease, merge_disease_lists
from rnudb_utils.clinvar_citations import citations_for_display
from rnudb_utils.database import audit_log, get_db

router = APIRouter()

_ALLOWED_GENE_COLUMNS = {
    "name",
    "fullName",
    "chromosome",
    "start",
    "end",
    "strand",
    "sequence",
    "description",
}


@router.get("/genes", response_model=list[GenePublic])
async def get_all_genes(db: Session = Depends(get_db)):
    """Get all genes"""
    genes = db.execute(select(Gene)).scalars().all()
    return [GenePublic.model_validate(g) for g in genes]


@router.get("/genes/{gene_id}", response_model=GenePublic)
async def get_gene(gene_id: str, db: Session = Depends(get_db)):
    """Get specific gene by ID"""
    gene = db.get(Gene, gene_id)
    if not gene:
        raise HTTPException(status_code=404, detail="Gene not found")
    return GenePublic.model_validate(gene)


@router.post("/genes", response_model=GenePublic)
async def create_gene(
    gene: GeneCreate,
    db: Session = Depends(get_db),
    user: dict = Depends(require_curator),
    fetch_population_data: bool = True,
):
    """Create a new gene (curator only)"""

    if db.get(Gene, gene.id):
        raise HTTPException(status_code=409, detail=f"Gene {gene.id} already exists")

    new_gene = Gene.model_validate(gene)
    db.add(new_gene)
    db.commit()
    db.refresh(new_gene)

    audit_log(
        "genes",
        gene.id,
        "CREATE",
        None,
        gene.model_dump(),
        user["github_login"],
        db,
    )

    if fetch_population_data:
        from rnudb_utils.external_apis import merge_population_variants

        variants_to_insert = merge_population_variants(
            gene.id, gene.chromosome, gene.start, gene.end
        )
        gnomad_count = sum(1 for v in variants_to_insert if v.get("gnomad_ac"))
        aou_count = sum(1 for v in variants_to_insert if v.get("aou_ac"))

        for v in variants_to_insert:
            db.execute(
                text("""
                    INSERT INTO variants
                    (id, geneId, position, ref, alt, gnomad_ac,
                     gnomad_hom, aou_ac, aou_hom)
                    VALUES
                    (:id, :geneId, :position, :ref, :alt, :gnomad_ac,
                     :gnomad_hom, :aou_ac, :aou_hom)
                    ON CONFLICT(id) DO UPDATE SET
                        gnomad_ac = EXCLUDED.gnomad_ac,
                        gnomad_hom = EXCLUDED.gnomad_hom,
                        aou_ac = EXCLUDED.aou_ac,
                        aou_hom = EXCLUDED.aou_hom
                """),
                v,
            )

        db.commit()

        audit_log(
            "variants",
            "population_import",
            "CREATE",
            None,
            {"geneId": gene.id, "gnomad_count": gnomad_count, "aou_count": aou_count},
            user["github_login"],
            db,
        )

    return GenePublic.model_validate(new_gene)


@router.put("/genes/{gene_id}", response_model=GenePublic)
async def update_gene(
    gene_id: str,
    gene: GeneUpdate,
    db: Session = Depends(get_db),
    user: dict = Depends(require_curator),
):
    """Update an existing gene (curator only)"""

    existing = db.get(Gene, gene_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Gene not found")

    old_values = existing.model_dump()

    for field, value in gene.model_dump(exclude_unset=True).items():
        if field in _ALLOWED_GENE_COLUMNS:
            setattr(existing, field, value)

    db.commit()

    audit_log(
        "genes",
        gene_id,
        "UPDATE",
        old_values,
        gene.model_dump(exclude_unset=True),
        user["github_login"],
        db,
    )

    updated = db.get(Gene, gene_id)
    return GenePublic.model_validate(updated)


@router.post("/genes/{gene_id}/refresh-variants", response_model=GenePublic)
async def refresh_gene_variants(
    gene_id: str,
    db: Session = Depends(get_db),
    user: dict = Depends(require_curator),
):
    """Refresh population data (gnomAD and All of Us) for a gene (curator only)"""

    gene = db.get(Gene, gene_id)
    if not gene:
        raise HTTPException(status_code=404, detail="Gene not found")

    from rnudb_utils.external_apis import merge_population_variants

    variants_to_insert = merge_population_variants(
        gene.id, gene.chromosome, gene.start, gene.end
    )
    gnomad_count = sum(1 for v in variants_to_insert if v.get("gnomad_ac"))
    aou_count = sum(1 for v in variants_to_insert if v.get("aou_ac"))

    for v in variants_to_insert:
        db.execute(
            text("""
                INSERT INTO variants
                (id, geneId, position, ref, alt, gnomad_ac, gnomad_hom, gnomad_af,
                 aou_ac, aou_hom, aou_af)
                VALUES
                (:id, :geneId, :position, :ref, :alt, :gnomad_ac, :gnomad_hom,
                 :gnomad_af, :aou_ac, :aou_hom, :aou_af)
                ON CONFLICT(id) DO UPDATE SET
                    gnomad_ac = EXCLUDED.gnomad_ac,
                    gnomad_hom = EXCLUDED.gnomad_hom,
                    gnomad_af = EXCLUDED.gnomad_af,
                    aou_ac = EXCLUDED.aou_ac,
                    aou_hom = EXCLUDED.aou_hom,
                    aou_af = EXCLUDED.aou_af
            """),
            v,
        )

    db.commit()

    audit_log(
        "variants",
        "population_refresh",
        "UPDATE",
        None,
        {"geneId": gene.id, "gnomad_count": gnomad_count, "aou_count": aou_count},
        user["github_login"],
        db,
    )

    return GenePublic.model_validate(gene)


@router.delete("/genes/{gene_id}")
async def delete_gene(
    gene_id: str, db: Session = Depends(get_db), user: dict = Depends(require_admin)
):
    """Delete a gene and all its data (admin only; curators: approval)."""

    existing = db.get(Gene, gene_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Gene not found")

    old_values = existing.model_dump()

    # Cascade delete all dependent rows (variants, structures and their child
    # rows, bed tracks, links, classifications) before the gene itself.
    from rnudb_utils.database import delete_gene_cascade

    delete_gene_cascade(db, gene_id)
    db.commit()

    audit_log(
        "genes",
        gene_id,
        "DELETE",
        old_values,
        None,
        user["github_login"],
        db,
    )

    return {"message": f"Gene {gene_id} deleted"}


@router.get("/genes/{gene_id}/variants", response_model=list[VariantPublic])
async def get_gene_variants(gene_id: str, db: Session = Depends(get_db)):
    """Get all variants for a specific gene"""
    sql = text("""
        SELECT v.*,
               GROUP_CONCAT(DISTINCT vl1.variant_id_2) as linked_ids_1,
               GROUP_CONCAT(DISTINCT vl2.variant_id_1) as linked_ids_2
        FROM variants v
        LEFT JOIN variant_links vl1 ON v.id = vl1.variant_id_1
        LEFT JOIN variant_links vl2 ON v.id = vl2.variant_id_2
        WHERE v.geneId = :gene_id
        GROUP BY v.id
    """)

    rows = db.execute(sql, {"gene_id": gene_id}).fetchall()

    variant_classifications_sql = text("""
        SELECT vc.variant_id, vc.literature_id, vc.clinical_significance, vc.zygosity,
               vc.disease, vc.linked_variant_ids, vc.inheritance
        FROM variant_classifications vc
        JOIN variants v ON vc.variant_id = v.id
        WHERE v.geneId = :gene_id
    """)
    classifications_rows = db.execute(
        variant_classifications_sql, {"gene_id": gene_id}
    ).fetchall()

    classifications_by_variant = {}
    for row in classifications_rows:
        row_dict = dict(row._mapping)
        vid = row_dict["variant_id"]
        if vid not in classifications_by_variant:
            classifications_by_variant[vid] = []
        classifications_by_variant[vid].append(row_dict)

    clinvar_rows = db.execute(
        text("""
            SELECT cc.variant_id, cc.clinical_significance, cc.review_status,
                   cc.release, cc.conditions, cc.clinvar_variation_id
            FROM clinvar_classifications cc
            JOIN variants v ON cc.variant_id = v.id
            WHERE v.geneId = :gene_id
        """),
        {"gene_id": gene_id},
    ).fetchall()
    clinvar_by_variant = {row.variant_id: row for row in clinvar_rows}

    citations_by_variant: dict[str, list[dict]] = {}
    for row in db.execute(
        text("""
            SELECT c.variant_id, c.source, c.citation_id, p.title, p.year
            FROM clinvar_citations c
            JOIN variants v ON c.variant_id = v.id
            LEFT JOIN clinvar_papers p
              ON p.source = c.source AND p.citation_id = c.citation_id
            WHERE v.geneId = :gene_id
        """),
        {"gene_id": gene_id},
    ).fetchall():
        citations_by_variant.setdefault(row.variant_id, []).append(dict(row._mapping))
    literature_pmids = {
        row.pmid
        for row in db.execute(
            text("SELECT pmid FROM literature WHERE pmid IS NOT NULL AND pmid != ''")
        ).fetchall()
    }
    curated_pmids: dict[str, set[str]] = {}
    for row in db.execute(
        text("""
            SELECT vc.variant_id, l.pmid
            FROM variant_classifications vc
            JOIN literature l ON vc.literature_id = l.id
            JOIN variants v ON vc.variant_id = v.id
            WHERE v.geneId = :gene_id AND l.pmid IS NOT NULL
        """),
        {"gene_id": gene_id},
    ).fetchall():
        curated_pmids.setdefault(row.variant_id, set()).add(row.pmid)

    variants = []
    for row in rows:
        row_dict = dict(row._mapping)
        linked_ids = []
        if row_dict.get("linked_ids_1"):
            linked_ids.extend(row_dict["linked_ids_1"].split(","))
        if row_dict.get("linked_ids_2"):
            linked_ids.extend(row_dict["linked_ids_2"].split(","))
        row_dict.pop("linked_ids_1", None)
        row_dict.pop("linked_ids_2", None)
        if linked_ids:
            row_dict["linkedVariantIds"] = linked_ids

        variant_id = row_dict["id"]
        classifications = classifications_by_variant.get(variant_id, [])

        if classifications:
            primary_class = classifications[0]
            row_dict["clinical_significance"] = primary_class.get(
                "clinical_significance"
            )
            row_dict["disease_type"] = primary_class.get("disease")
            raw_zyg = primary_class.get("zygosity")
            row_dict["zygosity"] = (
                "hom"
                if raw_zyg == "Homozygous"
                else "het"
                if raw_zyg == "Heterozygous"
                else None
            )
            row_dict["classification_source"] = "curated"

            linked_ids = primary_class.get("linked_variant_ids")
            if linked_ids:
                linked_id_list = [v.strip() for v in linked_ids.split(",") if v.strip()]
                if linked_id_list:
                    row_dict["linkedVariantIds"] = linked_id_list

        clinvar_row = clinvar_by_variant.get(variant_id)
        if clinvar_row:
            row_dict["clinvar_significance"] = clinvar_row.clinical_significance
            row_dict["clinvar_review_status"] = clinvar_row.review_status
            row_dict["clinvar_release"] = clinvar_row.release
            row_dict["clinvar_variation_id"] = clinvar_row.clinvar_variation_id
            if not classifications:
                row_dict["clinical_significance"] = clinvar_row.clinical_significance
                row_dict["disease_type"] = clinvar_disease(clinvar_row.conditions)
                row_dict["classification_source"] = "clinvar"

        row_dict["clinvar_citations"] = citations_for_display(
            citations_by_variant.get(variant_id, []),
            literature_pmids,
            curated_pmids.get(variant_id, set()),
        )
        variants.append(VariantPublic(**row_dict))

    return variants


@router.get("/genes/{gene_id}/disease-types")
async def get_gene_disease_types(gene_id: str, db: Session = Depends(get_db)):
    """Get all distinct disease types for variants of a specific gene"""
    rows = db.execute(
        text("""
            SELECT DISTINCT vc.disease
            FROM variant_classifications vc
            JOIN variants v ON vc.variant_id = v.id
            WHERE v.geneId = :gene_id
              AND vc.disease IS NOT NULL AND vc.disease != ''
            ORDER BY vc.disease
        """),
        {"gene_id": gene_id},
    ).fetchall()
    clinvar_rows = db.execute(
        text("""
            SELECT DISTINCT cc.conditions
            FROM clinvar_classifications cc
            JOIN variants v ON cc.variant_id = v.id
            WHERE v.geneId = :gene_id AND cc.conditions IS NOT NULL
        """),
        {"gene_id": gene_id},
    ).fetchall()
    return merge_disease_lists(
        [row._mapping["disease"] for row in rows],
        [row._mapping["conditions"] for row in clinvar_rows],
    )


@router.get("/genes/{gene_id}/literature", response_model=list[LiteraturePublic])
async def get_gene_literature(gene_id: str, db: Session = Depends(get_db)):
    """Get all literature for a specific gene"""
    literature = (
        db.execute(
            select(Literature)
            .join(
                VariantClassification,
                Literature.id == VariantClassification.literature_id,
            )
            .join(Variant, VariantClassification.variant_id == Variant.id)
            .where(Variant.geneId == gene_id)
            .distinct()
        )
        .scalars()
        .all()
    )
    return [LiteraturePublic.model_validate(lit) for lit in literature]


@router.get("/genes/{gene_id}/pdb", response_class=JSONResponse)
async def get_gene_pdb(gene_id: str):
    """Serve a static PDB file for a given gene (demo: rnu4-2 only)"""
    if gene_id != "RNU4-2":
        raise HTTPException(status_code=404, detail="PDB not found for this gene")
    pdb_path = Path(__file__).parent.parent.parent / "data" / "rnu4-2" / "structure.pdb"
    if not pdb_path.exists():
        raise HTTPException(status_code=404, detail="PDB file missing")
    return {
        "geneId": gene_id,
        "pdbData": pdb_path.read_text(),
    }


@router.get("/genes/{gene_id}/structures", response_model=list[RNAStructureCreate])
async def get_gene_structures(gene_id: str, db: Session = Depends(get_db)):
    """Get all RNA structures for a specific gene"""
    structures = (
        db.execute(select(RNAStructure).where(RNAStructure.geneId == gene_id))
        .scalars()
        .all()
    )

    result = []
    if not structures:
        return result

    structure_ids = [s.id for s in structures]

    nucleotide_rows = (
        db.execute(select(Nucleotide).where(Nucleotide.structure_id.in_(structure_ids)))
        .scalars()
        .all()
    )
    base_pair_rows = (
        db.execute(select(BasePair).where(BasePair.structure_id.in_(structure_ids)))
        .scalars()
        .all()
    )
    annotation_rows = (
        db.execute(select(Annotation).where(Annotation.structure_id.in_(structure_ids)))
        .scalars()
        .all()
    )
    feature_rows = (
        db.execute(
            select(StructuralFeature).where(
                StructuralFeature.structure_id.in_(structure_ids)
            )
        )
        .scalars()
        .all()
    )

    nucleotides_by_structure: dict[str, list[Nucleotide]] = {
        sid: [] for sid in structure_ids
    }
    for n in nucleotide_rows:
        nucleotides_by_structure[n.structure_id].append(n)

    base_pairs_by_structure: dict[str, list[BasePair]] = {
        sid: [] for sid in structure_ids
    }
    for bp in base_pair_rows:
        base_pairs_by_structure[bp.structure_id].append(bp)

    annotations_by_structure: dict[str, list[Annotation]] = {
        sid: [] for sid in structure_ids
    }
    for a in annotation_rows:
        annotations_by_structure[a.structure_id].append(a)

    features_by_structure: dict[str, list[StructuralFeature]] = {
        sid: [] for sid in structure_ids
    }
    for f in feature_rows:
        features_by_structure[f.structure_id].append(f)

    for structure in structures:
        nucleotides = [
            NucleotideModel.model_validate(row)
            for row in nucleotides_by_structure[structure.id]
        ]
        base_pairs = [
            BasePairModel(from_pos=row.from_pos, to_pos=row.to_pos)
            for row in base_pairs_by_structure[structure.id]
        ]
        annotations = [
            AnnotationModel.model_validate(row)
            for row in annotations_by_structure[structure.id]
        ]
        structural_features = []
        for row in features_by_structure[structure.id]:
            feature = {
                "id": row.id,
                "feature_type": row.feature_type,
                "nucleotide_ids": (
                    json.loads(row.nucleotide_ids) if row.nucleotide_ids else []
                ),
                "label_text": row.label_text,
                "label_x": row.label_x,
                "label_y": row.label_y,
                "label_font_size": row.label_font_size,
                "label_color": row.label_color,
                "description": row.description,
                "color": row.color,
            }
            structural_features.append(StructuralFeatureModel(**feature))

        result.append(
            RNAStructureCreate(
                id=structure.id,
                gene_id=structure.geneId,
                nucleotides=nucleotides,
                base_pairs=base_pairs,
                annotations=annotations,
                structural_features=structural_features,
            )
        )

    return result


@router.delete("/genes/{gene_id}/structures/{structure_id}")
async def delete_gene_structure(
    gene_id: str,
    structure_id: str,
    db: Session = Depends(get_db),
    user: dict = Depends(require_admin),
):
    """Delete a specific RNA structure (admin only - curators route through approval)"""

    existing = db.execute(
        select(RNAStructure).where(
            RNAStructure.id == structure_id, RNAStructure.geneId == gene_id
        )
    ).scalar_one_or_none()

    if not existing:
        raise HTTPException(status_code=404, detail="Structure not found")

    old_values = existing.model_dump()

    # Cascade delete child rows (nucleotides, base_pairs, annotations, features)
    from rnudb_utils.database import delete_structure_cascade

    delete_structure_cascade(db, structure_id)
    db.commit()

    audit_log(
        "rna_structures",
        structure_id,
        "DELETE",
        old_values,
        None,
        user["github_login"],
        db,
    )

    return {"message": f"Structure {structure_id} deleted"}
