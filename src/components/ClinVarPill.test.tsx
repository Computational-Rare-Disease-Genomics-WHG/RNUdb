import { fireEvent, render, screen } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { ClinVarLink, ClinVarPill, formatClinvarRelease } from "./ClinVarPill";

describe("ClinVarPill", () => {
  it("labels the classification as ClinVar with review status and release", () => {
    render(
      <ClinVarPill
        reviewStatus="criteria provided, single submitter"
        release="clinvar_20261108"
      />,
    );
    expect(screen.getByText("ClinVar")).toHaveAttribute(
      "title",
      "criteria provided, single submitter · 2026-11-08",
    );
  });

  it("omits missing parts from the title", () => {
    render(<ClinVarPill release="clinvar_20261108" />);
    expect(screen.getByText("ClinVar")).toHaveAttribute("title", "2026-11-08");
  });
});

describe("formatClinvarRelease", () => {
  it("turns a ClinVar release name into a date", () => {
    expect(formatClinvarRelease("clinvar_20261108")).toBe("2026-11-08");
  });

  it("returns anything else unchanged", () => {
    expect(formatClinvarRelease("weekly")).toBe("weekly");
  });
});

describe("ClinVarLink", () => {
  it("links to the ClinVar record in a new tab", () => {
    render(<ClinVarLink variationId="12345" />);
    const link = screen.getByRole("link", {
      name: "Open ClinVar record 12345 in a new tab",
    });
    expect(link).toHaveAttribute(
      "href",
      "https://www.ncbi.nlm.nih.gov/clinvar/variation/12345/",
    );
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    expect(link).toHaveTextContent("");
    expect(link.querySelector("svg")).not.toBeNull();
    expect(link).toHaveClass("h-6", "w-6");
  });

  it("renders a plain inline icon when compact", () => {
    render(<ClinVarLink variationId="12345" compact />);
    const link = screen.getByRole("link");
    expect(link).not.toHaveClass("h-6");
    expect(link).toHaveClass("inline-flex", "align-middle");
    expect(link.querySelector("svg")).toHaveClass("h-3", "w-3");
  });

  it("renders nothing without a valid ID", () => {
    const { container } = render(<ClinVarLink variationId="abc" />);
    expect(container).toBeEmptyDOMElement();
  });

  it("does not trigger a parent click handler", () => {
    const onParentClick = vi.fn();
    render(
      <div onClick={onParentClick}>
        <ClinVarLink variationId="12345" />
      </div>,
    );
    fireEvent.click(screen.getByRole("link"));
    expect(onParentClick).not.toHaveBeenCalled();
  });
});
