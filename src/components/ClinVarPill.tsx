import { ExternalLink } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { buildClinvarVariationUrl } from "@/lib/externalLinks";

/** "clinvar_20261108" → "2026-11-08"; anything else is returned unchanged. */
export const formatClinvarRelease = (release: string): string => {
  const match = /^clinvar_(\d{4})(\d{2})(\d{2})$/.exec(release);
  return match ? `${match[1]}-${match[2]}-${match[3]}` : release;
};

interface ClinVarPillProps {
  reviewStatus?: string | null;
  release?: string | null;
}

/** Marks a classification that comes from ClinVar rather than expert curation. */
export const ClinVarPill: React.FC<ClinVarPillProps> = ({ reviewStatus, release }) => {
  const title = [reviewStatus, release && formatClinvarRelease(release)]
    .filter(Boolean)
    .join(" · ");
  return (
    <Badge
      variant="outline"
      className="text-[10px] px-1.5 py-0 border-indigo-300 text-indigo-700"
      title={title || undefined}
    >
      ClinVar
    </Badge>
  );
};

interface ClinVarLinkProps {
  variationId?: string | null;
  /** Plain small icon for running text, like InfoPanel's paper links. */
  compact?: boolean;
}

/** Opens the variant's ClinVar record in a new tab; renders nothing without a valid ID. */
export const ClinVarLink: React.FC<ClinVarLinkProps> = ({
  variationId,
  compact = false,
}) => {
  const url = buildClinvarVariationUrl(variationId);
  if (!url) return null;
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={`Open ClinVar record ${variationId} in a new tab`}
      title={`ClinVar record ${variationId}`}
      onClick={(e) => e.stopPropagation()}
      className={
        compact
          ? "inline-flex align-middle text-slate-400 hover:text-slate-600"
          : "inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md border border-slate-200 text-slate-500 hover:bg-teal-50 hover:border-teal-300 hover:text-teal-600"
      }
    >
      <ExternalLink
        className={compact ? "h-3 w-3" : "h-3.5 w-3.5"}
        aria-hidden="true"
      />
    </a>
  );
};
