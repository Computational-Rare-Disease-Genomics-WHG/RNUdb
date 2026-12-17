import { fireEvent, render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { ClinVarPapers } from "./ClinVarPapers";
import type { ClinvarCitation } from "@/types";

const paper = (overrides: Partial<ClinvarCitation> = {}): ClinvarCitation => ({
  source: "PubMed",
  citation_id: "32628740",
  title: "Clinical interpretation of RNU4ATAC variants.",
  year: 2020,
  url: "https://pubmed.ncbi.nlm.nih.gov/32628740/",
  is_method: false,
  in_rnudb_literature: false,
  ...overrides,
});

const guideline = paper({
  citation_id: "25741868",
  title: "Standards and guidelines.",
  year: 2015,
  url: "https://pubmed.ncbi.nlm.nih.gov/25741868/",
  is_method: true,
});

describe("ClinVarPapers", () => {
  it("renders nothing without citations", () => {
    const { container: empty } = render(<ClinVarPapers citations={[]} />);
    expect(empty).toBeEmptyDOMElement();
    const { container: missing } = render(<ClinVarPapers />);
    expect(missing).toBeEmptyDOMElement();
  });

  it("lists evidence papers as links that open in a new tab", () => {
    render(<ClinVarPapers citations={[paper()]} />);
    expect(screen.getByText("Papers (ClinVar)")).toBeInTheDocument();
    const link = screen.getByRole("link", {
      name: /Clinical interpretation of RNU4ATAC variants\. \(2020\)/,
    });
    expect(link).toHaveAttribute("href", "https://pubmed.ncbi.nlm.nih.gov/32628740/");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("names an untitled paper by its source and ID", () => {
    render(<ClinVarPapers citations={[paper({ title: null, year: null })]} />);
    expect(screen.getByRole("link", { name: /PubMed 32628740/ })).toBeInTheDocument();
  });

  it("marks papers already in RNUdb's literature", () => {
    render(<ClinVarPapers citations={[paper({ in_rnudb_literature: true })]} />);
    expect(screen.getByText("In RNUdb literature")).toBeInTheDocument();
  });

  it("groups guidelines in a collapsed section that opens on click", () => {
    render(<ClinVarPapers citations={[paper(), guideline]} />);
    const toggle = screen.getByRole("button", {
      name: /Classification guidelines cited \(1\)/,
    });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText(/Standards and guidelines/)).toBeNull();
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText(/Standards and guidelines/)).toBeInTheDocument();
  });

  it("shows only the guidelines section when there are no evidence papers", () => {
    render(<ClinVarPapers citations={[guideline]} />);
    expect(
      screen.getByRole("button", { name: /Classification guidelines cited \(1\)/ }),
    ).toBeInTheDocument();
    expect(screen.queryAllByRole("link")).toHaveLength(0);
  });

  it("shows five evidence papers and a toggle for the rest", () => {
    const many = Array.from({ length: 7 }, (_, i) =>
      paper({ citation_id: String(i), title: `Paper ${i}` }),
    );
    render(<ClinVarPapers citations={many} />);
    expect(screen.getAllByRole("link")).toHaveLength(5);
    fireEvent.click(screen.getByRole("button", { name: "Show all (7)" }));
    expect(screen.getAllByRole("link")).toHaveLength(7);
  });
});
