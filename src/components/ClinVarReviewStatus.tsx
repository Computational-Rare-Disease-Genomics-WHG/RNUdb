import { Star } from "lucide-react";
import { formatClinvarRelease } from "@/components/ClinVarPill";

/** ClinVar's gold stars for an aggregate review status (ClinVar review-status docs).
 * Based on https://www.ncbi.nlm.nih.gov/clinvar/docs/review_status/
 */
const STARS: Record<string, number> = {
  "practice guideline": 4,
  "reviewed by expert panel": 3,
  "criteria provided, multiple submitters, no conflicts": 2,
  "criteria provided, conflicting classifications": 1,
  // ClinVar's older wording for conflicting classifications
  "criteria provided, conflicting interpretations": 1,
  "criteria provided, single submitter": 1,
};

/** 0–4 stars for a ClinVar review status; unknown or missing statuses get 0. */
export const clinvarStars = (status?: string | null): number => {
  if (!status) return 0;
  const key = status.replace(/_/g, " ").trim().toLowerCase();
  return STARS[key] ?? 0;
};

interface ClinVarReviewStatusProps {
  reviewStatus?: string | null;
  release?: string | null;
  /** Show the status text and release date next to the stars. */
  showText?: boolean;
}

/** ClinVar review stars, with the status as text or as hover text. */
export const ClinVarReviewStatus: React.FC<ClinVarReviewStatusProps> = ({
  reviewStatus,
  release,
  showText = false,
}) => {
  if (!reviewStatus) {
    // Keep the release date in running text; nothing to show otherwise.
    return showText && release ? (
      <span className="text-xs text-slate-500">{formatClinvarRelease(release)}</span>
    ) : null;
  }
  const stars = clinvarStars(reviewStatus);
  const text = [reviewStatus, release && formatClinvarRelease(release)]
    .filter(Boolean)
    .join(" · ");
  return (
    <span className="inline-flex items-center gap-1 text-xs" title={text}>
      <span
        role="img"
        aria-label={`${stars} of 4 stars: ${reviewStatus}`}
        className="inline-flex shrink-0 items-center gap-px self-center"
      >
        {[0, 1, 2, 3].map((i) => (
          <Star
            key={i}
            aria-hidden="true"
            data-filled={i < stars ? "true" : "false"}
            className={
              i < stars
                ? "h-3 w-3 fill-amber-400 text-amber-500"
                : "h-3 w-3 text-slate-300"
            }
          />
        ))}
      </span>
      {showText && <span className="text-slate-500">{text}</span>}
    </span>
  );
};
