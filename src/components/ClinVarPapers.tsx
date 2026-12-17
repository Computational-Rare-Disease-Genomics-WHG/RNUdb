import { ChevronDown, ChevronRight, ExternalLink } from "lucide-react";
import { useState } from "react";
import type { ClinvarCitation } from "@/types";

const VISIBLE_EVIDENCE = 5;

const PaperLink: React.FC<{ paper: ClinvarCitation }> = ({ paper }) => (
  <li className="flex items-start gap-1.5">
    <a
      href={paper.url}
      target="_blank"
      rel="noopener noreferrer"
      className="text-slate-600 hover:text-slate-900 hover:underline"
    >
      {paper.title || `${paper.source} ${paper.citation_id}`}
      {paper.year != null && ` (${paper.year})`}
      <ExternalLink
        className="ml-1 inline h-3 w-3 align-middle text-slate-400"
        aria-hidden="true"
      />
    </a>
    {paper.in_rnudb_literature && (
      <span className="shrink-0 rounded border border-teal-200 bg-teal-50 px-1 text-[10px] text-teal-700">
        In RNUdb literature
      </span>
    )}
  </li>
);

/** Papers ClinVar cites for a variant: evidence first, guidelines grouped and collapsed. */
export const ClinVarPapers: React.FC<{ citations?: ClinvarCitation[] }> = ({
  citations,
}) => {
  const [showAll, setShowAll] = useState(false);
  const [showGuidelines, setShowGuidelines] = useState(false);
  if (!citations || citations.length === 0) return null;

  const evidence = citations.filter((c) => !c.is_method);
  const guidelines = citations.filter((c) => c.is_method);
  const shown = showAll ? evidence : evidence.slice(0, VISIBLE_EVIDENCE);

  return (
    <div className="mb-2 text-xs">
      <p className="mb-1 font-semibold text-slate-700">Papers (ClinVar)</p>
      {shown.length > 0 && (
        <ul className="space-y-0.5">
          {shown.map((p) => (
            <PaperLink key={`${p.source}:${p.citation_id}`} paper={p} />
          ))}
        </ul>
      )}
      {evidence.length > VISIBLE_EVIDENCE && !showAll && (
        <button
          type="button"
          onClick={() => setShowAll(true)}
          className="mt-0.5 text-slate-500 hover:text-slate-700 hover:underline"
        >
          Show all ({evidence.length})
        </button>
      )}
      {guidelines.length > 0 && (
        <div className="mt-1">
          <button
            type="button"
            aria-expanded={showGuidelines}
            onClick={() => setShowGuidelines((v) => !v)}
            className="inline-flex items-center gap-0.5 text-slate-500 hover:text-slate-700"
          >
            {showGuidelines ? (
              <ChevronDown className="h-3 w-3" aria-hidden="true" />
            ) : (
              <ChevronRight className="h-3 w-3" aria-hidden="true" />
            )}
            Classification guidelines cited ({guidelines.length})
          </button>
          {showGuidelines && (
            <ul className="mt-0.5 space-y-0.5 pl-4">
              {guidelines.map((p) => (
                <PaperLink key={`${p.source}:${p.citation_id}`} paper={p} />
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
};
