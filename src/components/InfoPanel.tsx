import {
  Database,
  Dna,
  Globe,
  Search,
  AlertTriangle,
  CheckCircle,
  HelpCircle,
  ExternalLink,
} from "lucide-react";
import React from "react";
import { useNavigate } from "react-router";
import { buildGnomadGeneUrl, buildUcscRegionUrl } from "../lib/externalLinks";
import { getAffectedNucleotideIds } from "../lib/rnaUtils";
import { ClinVarPapers } from "@/components/ClinVarPapers";
import { ClinVarLink, ClinVarPill } from "@/components/ClinVarPill";
import { ClinVarReviewStatus } from "@/components/ClinVarReviewStatus";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type {
  SnRNAGene,
  Literature,
  Variant,
  Nucleotide,
  LiteratureCounts,
} from "@/types";

interface InfoPanelProps {
  currentData: SnRNAGene;
  paperData: Literature[];
  literatureCounts: LiteratureCounts[];
  variantData: Variant[];
  variantEquivalents?: { variant: any; counterpart: any | null }[];
  overlayMode: "none" | "clinvar" | "gnomad" | "function_score" | "depletion_group";
  onCycleOverlay: () => void;
  hoveredNucleotide: Nucleotide | null;
  onNavigateToVariant?: (nucleotideId: number) => void;
}

// ACMG functional evidence codes assigned per-variant in the De Jonghe et al.
// 2026 SGE dataset (source of truth). Codes are rendered directly from the
// variant's evidence_code field — no score-derived interpolation.
const SGE_EVIDENCE_STYLES: Record<string, { badge: string; tooltip: string }> = {
  PS3: {
    badge: "bg-red-600 text-white border-red-700",
    tooltip: "Strong pathogenic evidence (SGE, +4 pts)",
  },
  PS3_mod: {
    badge: "bg-red-100 text-red-700 border-red-200",
    tooltip: "Moderate pathogenic evidence (SGE, +2 pts)",
  },
  PS3_supp: {
    badge: "bg-amber-100 text-amber-700 border-amber-200",
    tooltip: "Supporting pathogenic evidence (SGE, +1 pt)",
  },
  indeterminate: {
    badge: "bg-slate-100 text-slate-600 border-slate-200",
    tooltip: "No directional evidence from SGE (0 pts)",
  },
  BS3_supp: {
    badge: "bg-emerald-100 text-emerald-700 border-emerald-200",
    tooltip: "Supporting benign evidence (SGE, +1 pt)",
  },
  BS3_mod: {
    badge: "bg-emerald-100 text-emerald-700 border-emerald-200",
    tooltip: "Moderate benign evidence (SGE, +2 pts)",
  },
  BS3: {
    badge: "bg-emerald-600 text-white border-emerald-700",
    tooltip: "Strong benign evidence (SGE, +4 pts)",
  },
};

const SgeEvidenceBadge: React.FC<{ code?: string | null }> = ({ code }) => {
  if (!code) return null;
  const style = SGE_EVIDENCE_STYLES[code];
  if (!style) return null; // unknown dataset code -> render nothing
  return (
    <Badge
      className={`${style.badge} shrink-0`}
      title={`SGE functional evidence: ${style.tooltip} (De Jonghe et al. 2026)`}
    >
      {code}
    </Badge>
  );
};

const InfoPanel: React.FC<InfoPanelProps> = ({
  currentData,
  paperData,
  literatureCounts,
  hoveredNucleotide,
  variantData,
  variantEquivalents = [],
}) => {
  const navigate = useNavigate();
  const geneLength = currentData.end - currentData.start + 1;

  const getVariantInfoForNucleotide = (nucleotideId: number) => {
    const relevantVariants = variantData.filter((variant) => {
      if (
        variant.nucleotidePosition !== undefined &&
        variant.nucleotidePosition !== null
      ) {
        return getAffectedNucleotideIds(
          variant.hgvs,
          variant.nucleotidePosition,
        ).includes(nucleotideId);
      } else if (variant.position) {
        let nucleotidePos: number;
        if (currentData.strand === "-") {
          nucleotidePos = currentData.end - variant.position + 1;
        } else {
          nucleotidePos = variant.position - currentData.start + 1;
        }
        return getAffectedNucleotideIds(variant.hgvs, nucleotidePos).includes(
          nucleotideId,
        );
      }
      return false;
    });

    const filteredVariants = relevantVariants.filter(
      (variant) =>
        variant.clinical_significance ||
        variant.gnomad_ac ||
        variant.aou_ac ||
        variant.ukbb_ac,
    );

    const clinicalVariants = filteredVariants.filter((v) => v.clinical_significance);
    const populationVariants = filteredVariants.filter(
      (v) => !v.clinical_significance && (v.gnomad_ac || v.aou_ac || v.ukbb_ac),
    );

    return {
      clinicalVariants,
      populationVariants,
      allVariants: filteredVariants,
    };
  };

  const normalizeVariantId = (id: string) => id.replace(/^chr/, "");

  const getSignificanceIcon = (significance?: string) => {
    if (!significance) return <HelpCircle className="h-3 w-3" />;
    const lower = significance.toLowerCase();
    if (
      lower === "path" ||
      (lower.includes("pathogenic") && !lower.includes("likely"))
    ) {
      return <AlertTriangle className="h-3 w-3" />;
    } else if (lower === "lp" || lower.includes("likely pathogenic")) {
      return <AlertTriangle className="h-3 w-3" />;
    } else if (lower.includes("benign")) {
      return <CheckCircle className="h-3 w-3" />;
    }
    return <HelpCircle className="h-3 w-3" />;
  };

  const getSignificanceColor = (significance?: string) => {
    if (!significance) return "bg-gray-100 text-gray-700 border-gray-200";
    const lower = significance.toLowerCase();
    if (
      lower === "path" ||
      (lower.includes("pathogenic") && !lower.includes("likely"))
    ) {
      return "bg-red-50 text-red-700 border-red-200";
    } else if (lower === "lp" || lower.includes("likely pathogenic")) {
      return "bg-orange-50 text-orange-700 border-orange-200";
    } else if (lower.includes("benign")) {
      return "bg-green-50 text-green-700 border-green-200";
    } else if (lower === "vus" || lower.includes("uncertain")) {
      return "bg-blue-50 text-blue-700 border-blue-200";
    }
    return "bg-gray-50 text-gray-700 border-gray-200";
  };

  const handleVariantClick = (variant: Variant) => {
    if (variant.position) {
      navigate(`/curate?gene=${currentData.name}&variant=${variant.id}`);
    }
  };

  const getPaperGroupsForVariant = (variantId: string) => {
    const directCounts = literatureCounts.filter((lc) => lc.variant_id === variantId);
    const linkedCounts = literatureCounts.filter((lc) => {
      if (!lc.linked_variant_ids) return false;
      const linkedIds = lc.linked_variant_ids.split(",").map((id) => id.trim());
      return linkedIds.includes(variantId);
    });
    const allCounts = [...directCounts, ...linkedCounts];

    const paperMap = new Map<
      string,
      {
        literature: Literature;
        rows: {
          count: number;
          zygosity?: string;
          linkedHgvs: string[];
        }[];
      }
    >();

    for (const count of allCounts) {
      const literature = paperData.find((p) => p.id === count.literature_id);
      if (!literature) continue;

      const linkedIds = count.linked_variant_ids
        ? count.linked_variant_ids.split(",").map((id) => id.trim())
        : [];
      const linkedHgvs = linkedIds
        .map((id) => {
          const linkedVar = variantData.find(
            (v) => v.id === id || `chr${v.id}` === id || v.id === `chr${id}`,
          );
          return linkedVar ? linkedVar.hgvs || `${linkedVar.ref}>${linkedVar.alt}` : id;
        })
        .filter((h): h is string => h !== undefined);

      if (paperMap.has(literature.id)) {
        paperMap.get(literature.id)!.rows.push({
          count: count.counts,
          zygosity: count.zygosity,
          linkedHgvs,
        });
      } else {
        paperMap.set(literature.id, {
          literature,
          rows: [{ count: count.counts, zygosity: count.zygosity, linkedHgvs }],
        });
      }
    }

    return Array.from(paperMap.values()).sort((a, b) => {
      if (a.literature.year !== b.literature.year) {
        return parseInt(b.literature.year) - parseInt(a.literature.year);
      }
      return a.literature.authors.localeCompare(b.literature.authors);
    });
  };

  return (
    <div className="space-y-4">
      <Card className="bg-gradient-to-br from-teal-800 via-teal-700 to-teal-600 border-teal-900 shadow-md">
        <CardHeader className="pb-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-white/20 rounded-lg shadow-md backdrop-blur-sm">
              <Dna className="h-5 w-5 text-white" />
            </div>
            <div className="flex-1 min-w-0">
              <CardTitle className="text-xl font-bold text-white">
                {currentData.name}
              </CardTitle>
              <CardDescription className="text-sm text-teal-200 font-medium">
                {currentData.fullName}
              </CardDescription>
            </div>
            <Badge className="bg-white/20 text-white border-white/30 px-2.5 py-1 text-xs font-semibold backdrop-blur-sm">
              snRNA
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-teal-100 leading-relaxed line-clamp-3">
            {currentData.description}
          </p>

          <div className="grid grid-cols-3 gap-2">
            <div className="col-span-2 text-center p-2 bg-white/10 rounded-lg border border-white/20 shadow-sm backdrop-blur-sm">
              <div className="text-[10px] text-teal-300 font-medium mb-1">
                Coordinate
              </div>
              <div className="text-xs font-mono text-white leading-tight">
                {currentData.chromosome}:{currentData.start}-{currentData.end}
              </div>
            </div>
            <div className="text-center p-2 bg-white/10 rounded-lg border border-white/20 shadow-sm backdrop-blur-sm">
              <div className="text-[10px] text-teal-300 font-medium mb-1">Length</div>
              <div className="text-xs font-bold text-white">{geneLength} bp</div>
            </div>
          </div>

          <div className="flex gap-2 pt-2">
            {buildGnomadGeneUrl(currentData.name) && (
              <a
                href={buildGnomadGeneUrl(currentData.name)}
                target="_blank"
                rel="noopener noreferrer"
                className="flex-1"
              >
                <Button
                  size="sm"
                  className="w-full h-8 border border-white/30 bg-transparent text-white hover:bg-white/20 backdrop-blur-sm"
                >
                  <Globe className="h-3.5 w-3.5 mr-1.5" />
                  gnomAD
                </Button>
              </a>
            )}
            {buildUcscRegionUrl(currentData) && (
              <a
                href={buildUcscRegionUrl(currentData)}
                target="_blank"
                rel="noopener noreferrer"
                className="flex-1"
              >
                <Button
                  size="sm"
                  className="w-full h-8 border border-white/30 bg-transparent text-white hover:bg-white/20 backdrop-blur-sm"
                >
                  <Search className="h-3.5 w-3.5 mr-1.5" />
                  UCSC
                </Button>
              </a>
            )}
            <a
              href={`https://www.omim.org/search?search=${currentData.name}`}
              target="_blank"
              rel="noopener noreferrer"
              className="flex-1"
            >
              <Button
                size="sm"
                className="w-full h-8 border border-white/30 bg-transparent text-white hover:bg-white/20 backdrop-blur-sm"
              >
                <Database className="h-3.5 w-3.5 mr-1.5" />
                OMIM
              </Button>
            </a>
          </div>
        </CardContent>
      </Card>

      <Card className="bg-white border-slate-200 shadow-md overflow-hidden">
        {hoveredNucleotide ? (
          <>
            <CardHeader className="pb-3 border-b border-slate-100">
              <div className="flex items-center gap-3">
                <div className="p-2.5 bg-slate-100 rounded-lg">
                  <span className="text-lg font-bold text-slate-700">
                    {hoveredNucleotide.base}
                  </span>
                </div>
                <div className="flex-1 min-w-0">
                  <CardTitle className="text-base font-bold text-slate-900">
                    Nucleotide {hoveredNucleotide.id}
                  </CardTitle>
                  <CardDescription className="text-xs text-slate-500">
                    Genomic:{" "}
                    {(currentData.strand === "-"
                      ? currentData.end - hoveredNucleotide.id + 1
                      : currentData.start + hoveredNucleotide.id - 1
                    ).toLocaleString()}
                  </CardDescription>
                </div>
              </div>
            </CardHeader>
            <CardContent className="p-4">
              {(() => {
                const variantInfo = getVariantInfoForNucleotide(hoveredNucleotide.id);
                const totalVariants = variantInfo.allVariants.length;

                if (totalVariants === 0) {
                  return (
                    <div className="flex flex-col items-center justify-center py-8 text-center">
                      <svg
                        className="w-12 h-12 mb-3 text-slate-300"
                        viewBox="0 0 56 56"
                        fill="none"
                        xmlns="http://www.w3.org/2000/svg"
                      >
                        <circle
                          cx="28"
                          cy="28"
                          r="24"
                          stroke="currentColor"
                          strokeWidth="2"
                        />
                        <path
                          d="M20 28l4 4 12-12"
                          stroke="currentColor"
                          strokeWidth="2.5"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                      <div className="text-sm font-medium text-slate-600">
                        No known variants
                      </div>
                    </div>
                  );
                }

                return (
                  <div className="space-y-4">
                    {variantInfo.clinicalVariants.length > 0 && (
                      <div className="space-y-3">
                        {variantInfo.clinicalVariants.map(
                          (variant: Variant, index: number) => {
                            const paperGroups = getPaperGroupsForVariant(variant.id);
                            const hasMeta =
                              variant.gnomad_ac != null ||
                              variant.gnomad_hom != null ||
                              variant.aou_ac != null ||
                              variant.aou_hom != null ||
                              variant.ukbb_ac != null ||
                              (variant.function_score !== undefined &&
                                variant.function_score !== null) ||
                              variant.depletion_group != null;

                            return (
                              <div
                                key={index}
                                className="p-3 bg-slate-50 rounded-lg border border-slate-200"
                              >
                                <div className="flex items-center justify-between mb-1">
                                  <div className="flex items-center gap-2 flex-wrap">
                                    <div className="flex items-center gap-1.5">
                                      {getSignificanceIcon(
                                        variant.clinical_significance,
                                      )}
                                      <span
                                        className={`text-xs font-semibold px-1.5 py-0.5 rounded ${getSignificanceColor(
                                          variant.clinical_significance,
                                        )}`}
                                      >
                                        {variant.clinical_significance}
                                      </span>
                                      {variant.classification_source === "clinvar" && (
                                        <>
                                          <ClinVarPill
                                            reviewStatus={variant.clinvar_review_status}
                                            release={variant.clinvar_release}
                                          />
                                          <ClinVarLink
                                            variationId={variant.clinvar_variation_id}
                                          />
                                        </>
                                      )}
                                    </div>
                                    <span className="text-sm font-semibold text-slate-900">
                                      {variant.hgvs || `${variant.ref}>${variant.alt}`}
                                    </span>
                                    {variant.zygosity && (
                                      <span
                                        className={`text-[11px] font-medium ${
                                          variant.zygosity === "hom"
                                            ? "text-purple-600 bg-purple-50 border border-purple-200"
                                            : "text-blue-600 bg-blue-50 border border-blue-200"
                                        } px-1.5 py-0.5 rounded`}
                                      >
                                        {variant.zygosity === "hom" ? "Hom" : "Het"}
                                      </span>
                                    )}
                                  </div>
                                </div>

                                <button
                                  onClick={() => handleVariantClick(variant)}
                                  className="text-xs text-slate-400 hover:text-slate-600 hover:underline mb-2 block"
                                >
                                  {normalizeVariantId(variant.id)}
                                </button>

                                {variant.classification_source === "clinvar" && (
                                  <p className="mb-2">
                                    <ClinVarReviewStatus
                                      reviewStatus={variant.clinvar_review_status}
                                      release={variant.clinvar_release}
                                      showText
                                    />
                                  </p>
                                )}

                                {variant.classification_source === "curated" &&
                                  variant.clinvar_significance && (
                                    <p className="text-xs text-slate-500 mb-2">
                                      ClinVar: {variant.clinvar_significance}{" "}
                                      <ClinVarReviewStatus
                                        reviewStatus={variant.clinvar_review_status}
                                        release={variant.clinvar_release}
                                        showText
                                      />{" "}
                                      <ClinVarLink
                                        variationId={variant.clinvar_variation_id}
                                        compact
                                      />
                                    </p>
                                  )}

                                <ClinVarPapers citations={variant.clinvar_citations} />

                                {hasMeta && (
                                  <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-slate-500 mb-2">
                                    {variant.gnomad_ac != null && (
                                      <span>
                                        gnomAD AC: {variant.gnomad_ac.toLocaleString()}
                                      </span>
                                    )}
                                    {variant.gnomad_hom != null && (
                                      <span>
                                        gnomAD Hom:{" "}
                                        {variant.gnomad_hom.toLocaleString()}
                                      </span>
                                    )}
                                    {variant.aou_ac != null && (
                                      <span>
                                        AoU AC: {variant.aou_ac.toLocaleString()}
                                      </span>
                                    )}
                                    {variant.aou_hom != null && (
                                      <span>
                                        AoU Hom: {variant.aou_hom.toLocaleString()}
                                      </span>
                                    )}
                                    {variant.ukbb_ac != null && (
                                      <span>
                                        UKBB AC: {variant.ukbb_ac.toLocaleString()}
                                      </span>
                                    )}
                                    {variant.function_score !== undefined &&
                                      variant.function_score !== null && (
                                        <span>
                                          Func. {variant.function_score.toFixed(3)}
                                        </span>
                                      )}
                                    <SgeEvidenceBadge code={variant.evidence_code} />
                                    {variant.depletion_group != null && (
                                      <span>
                                        Depletion Group: {variant.depletion_group}
                                      </span>
                                    )}
                                  </div>
                                )}

                                {paperGroups.length > 0 && (
                                  <div className="border-t border-slate-200 pt-2 mt-1">
                                    {paperGroups.map((paperGroup) => (
                                      <div
                                        key={paperGroup.literature.id}
                                        className="mb-2 last:mb-0"
                                      >
                                        <div className="flex items-center justify-between text-xs">
                                          <span className="font-semibold text-slate-700">
                                            {paperGroup.literature.authors} (
                                            {paperGroup.literature.year})
                                          </span>
                                          <a
                                            href={`https://doi.org/${paperGroup.literature.doi}`}
                                            target="_blank"
                                            rel="noopener noreferrer"
                                            className="text-slate-400 hover:text-slate-600 ml-2 shrink-0"
                                          >
                                            <ExternalLink className="h-3 w-3" />
                                          </a>
                                        </div>
                                        {paperGroup.rows.map((row, rowIndex) => (
                                          <div
                                            key={rowIndex}
                                            className="flex items-center gap-1.5 text-xs text-slate-500 pl-3 py-0.5"
                                          >
                                            <span className="font-medium text-slate-600">
                                              {row.count}
                                              {row.zygosity === "Heterozygous"
                                                ? " het"
                                                : row.zygosity === "Homozygous"
                                                  ? " hom"
                                                  : ""}
                                            </span>
                                            {row.linkedHgvs.length > 0 && (
                                              <span className="text-slate-400">
                                                + {row.linkedHgvs.join(", ")}
                                              </span>
                                            )}
                                          </div>
                                        ))}
                                      </div>
                                    ))}
                                  </div>
                                )}
                              </div>
                            );
                          },
                        )}
                      </div>
                    )}

                    {variantInfo.populationVariants.length > 0 && (
                      <div className="space-y-2">
                        <div className="text-xs font-medium text-slate-500">
                          Population ({variantInfo.populationVariants.length})
                        </div>
                        {variantInfo.populationVariants.map(
                          (variant: Variant, index: number) => {
                            return (
                              <div
                                key={index}
                                className="p-2.5 bg-slate-50 rounded-lg border border-slate-100"
                              >
                                <div className="flex items-center justify-between">
                                  <div>
                                    <div className="text-sm text-slate-700">
                                      {variant.hgvs || `${variant.ref}>${variant.alt}`}
                                    </div>
                                    <button
                                      onClick={() => handleVariantClick(variant)}
                                      className="text-xs text-slate-400 hover:text-slate-600"
                                    >
                                      {normalizeVariantId(variant.id)}
                                    </button>
                                  </div>
                                  <div className="flex flex-wrap gap-x-2 text-xs text-slate-500">
                                    {variant.gnomad_ac != null && (
                                      <span>gnomAD AC: {variant.gnomad_ac}</span>
                                    )}
                                    {variant.gnomad_hom != null && (
                                      <span>gnomAD Hom: {variant.gnomad_hom}</span>
                                    )}
                                    {variant.aou_ac != null && (
                                      <span>AoU AC: {variant.aou_ac}</span>
                                    )}
                                    {variant.aou_hom != null && (
                                      <span>AoU Hom: {variant.aou_hom}</span>
                                    )}
                                    {variant.ukbb_ac != null && (
                                      <span>UKBB AC: {variant.ukbb_ac}</span>
                                    )}
                                    {variant.function_score !== undefined &&
                                      variant.function_score !== null && (
                                        <span>
                                          Func. {variant.function_score.toFixed(2)}
                                        </span>
                                      )}
                                    <SgeEvidenceBadge code={variant.evidence_code} />
                                    {variant.depletion_group && (
                                      <span>
                                        Depletion Group: {variant.depletion_group}
                                      </span>
                                    )}
                                  </div>
                                </div>
                              </div>
                            );
                          },
                        )}
                      </div>
                    )}

                    {(() => {
                      const nucPos = hoveredNucleotide.id;
                      const equivs =
                        variantEquivalents?.filter((e) => {
                          const v = e.variant;
                          if (!v || !v.nucleotidePosition) return false;
                          let nId: number;
                          if (v.nucleotidePosition !== undefined) {
                            nId = v.nucleotidePosition;
                          } else {
                            nId =
                              currentData.strand === "-"
                                ? currentData.end - v.position + 1
                                : v.position - currentData.start + 1;
                          }
                          return nId === nucPos;
                        }) || [];

                      if (equivs.length === 0) return null;

                      return (
                        <div className="space-y-2 mt-3">
                          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
                            <span>
                              PM5 — Equivalent Variants (Rec 8) ({equivs.length})
                            </span>
                            <Tooltip>
                              <TooltipTrigger asChild>
                                <button
                                  type="button"
                                  aria-label="About PM5 equivalent variants"
                                  className="inline-flex items-center text-slate-400 hover:text-violet-600 transition-colors"
                                >
                                  <HelpCircle className="h-3.5 w-3.5" />
                                </button>
                              </TooltipTrigger>
                              <TooltipContent className="max-w-xs text-xs leading-relaxed">
                                <p className="font-semibold mb-1">
                                  Recommendation 8 (PM5 — equivalent variants)
                                </p>
                                <p>
                                  Where two paralogous genes or minor/major spliceosomal
                                  analogs are both linked to disease with the same
                                  underlying mechanism, a (likely) pathogenic or
                                  (likely) benign variant in one gene can be used as
                                  evidence toward an exact- equivalent variant in the
                                  other gene.
                                </p>
                                <ul className="list-disc pl-4 mt-1 space-y-0.5">
                                  <li>
                                    Do <span className="font-medium">not</span> use when
                                    the mechanism differs.
                                  </li>
                                  <li>
                                    The reference variant must be classified (likely)
                                    pathogenic/benign without evidence from this variant
                                    (avoid circularity).
                                  </li>
                                </ul>
                              </TooltipContent>
                            </Tooltip>
                          </div>
                          {equivs.map((e: any, i: number) => {
                            const cp = e.counterpart;
                            if (!cp) return null;
                            const sig = (cp.clinical_significance || "").toLowerCase();
                            const isP =
                              sig.includes("pathogenic") || sig === "p" || sig === "lp";
                            return (
                              <div
                                key={i}
                                className="p-2.5 bg-violet-50 rounded-lg border border-violet-200"
                              >
                                <div className="flex items-center gap-2 flex-wrap">
                                  <button
                                    onClick={() => navigate(`/gene/${cp.geneId}`)}
                                    className="text-sm font-semibold text-slate-900 hover:text-violet-700 hover:underline text-left"
                                  >
                                    {cp.geneId} {cp.hgvs || `${cp.ref}>{cp.alt}`}
                                  </button>
                                  {cp.clinical_significance && (
                                    <span className="text-xs font-semibold px-1.5 py-0.5 rounded bg-orange-50 text-orange-700 border border-orange-200">
                                      {cp.clinical_significance}
                                    </span>
                                  )}
                                  {isP && (
                                    <Badge className="bg-violet-600 text-white border-violet-700 text-[10px] px-1.5">
                                      PM5
                                    </Badge>
                                  )}
                                  {cp.is_synthetic && (
                                    <Badge className="bg-amber-100 text-amber-700 border-amber-200 text-[10px] px-1.5">
                                      Equivalent (created)
                                    </Badge>
                                  )}
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      );
                    })()}
                  </div>
                );
              })()}
            </CardContent>
          </>
        ) : (
          <>
            <CardHeader className="pb-3">
              <CardTitle className="text-base font-bold text-slate-900">
                Nucleotide Details
              </CardTitle>
              <CardDescription className="text-sm text-slate-500">
                Hover over a nucleotide to view variant information
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="flex flex-col items-center justify-center py-10 text-center">
                <svg
                  className="w-12 h-12 mb-3 text-slate-300"
                  viewBox="0 0 64 64"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                >
                  <circle
                    cx="32"
                    cy="32"
                    r="28"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeDasharray="4 2"
                  />
                  <path
                    d="M32 12v8M32 44v8M12 32h8M44 32h8"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                  />
                  <circle cx="32" cy="32" r="8" fill="currentColor" opacity="0.3" />
                  <circle cx="32" cy="32" r="4" fill="currentColor" opacity="0.5" />
                </svg>
                <div className="text-sm font-medium text-slate-600">
                  Hover over a nucleotide
                </div>
              </div>
            </CardContent>
          </>
        )}
      </Card>
    </div>
  );
};

export default InfoPanel;
