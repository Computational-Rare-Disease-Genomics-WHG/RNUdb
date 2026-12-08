import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { ClinVarReviewStatus, clinvarStars } from "./ClinVarReviewStatus";

describe("clinvarStars", () => {
  it.each([
    ["practice guideline", 4],
    ["reviewed by expert panel", 3],
    ["criteria provided, multiple submitters, no conflicts", 2],
    ["criteria provided, conflicting classifications", 1],
    ["criteria provided, conflicting interpretations", 1],
    ["criteria provided, single submitter", 1],
    ["no assertion criteria provided", 0],
    ["no classification provided", 0],
    ["no classification for the individual variant", 0],
  ])("maps %s to %i stars", (status, stars) => {
    expect(clinvarStars(status)).toBe(stars);
  });

  it("ignores case and underscores", () => {
    expect(clinvarStars("Criteria_Provided,_Single_Submitter")).toBe(1);
  });

  it("gives 0 stars to unknown, empty or missing statuses", () => {
    expect(clinvarStars("something new")).toBe(0);
    expect(clinvarStars("")).toBe(0);
    expect(clinvarStars(null)).toBe(0);
    expect(clinvarStars(undefined)).toBe(0);
  });
});

const starCounts = (el: HTMLElement) => ({
  filled: el.querySelectorAll('svg[data-filled="true"]').length,
  empty: el.querySelectorAll('svg[data-filled="false"]').length,
});

describe("ClinVarReviewStatus", () => {
  it("shows the stars with an accessible label", () => {
    render(
      <ClinVarReviewStatus reviewStatus="criteria provided, multiple submitters, no conflicts" />,
    );
    const stars = screen.getByRole("img", {
      name: "2 of 4 stars: criteria provided, multiple submitters, no conflicts",
    });
    expect(starCounts(stars)).toEqual({ filled: 2, empty: 2 });
  });

  it("shows the status and release date when showText is set", () => {
    render(
      <ClinVarReviewStatus
        reviewStatus="criteria provided, single submitter"
        release="clinvar_20261122"
        showText
      />,
    );
    expect(
      screen.getByText("criteria provided, single submitter · 2026-11-22"),
    ).toBeInTheDocument();
  });

  it("puts the text in the hover title when showText is not set", () => {
    const { container } = render(
      <ClinVarReviewStatus
        reviewStatus="criteria provided, single submitter"
        release="clinvar_20261122"
      />,
    );
    expect(
      screen.queryByText("criteria provided, single submitter · 2026-11-22"),
    ).toBeNull();
    expect(container.firstChild).toHaveAttribute(
      "title",
      "criteria provided, single submitter · 2026-11-22",
    );
  });

  it("shows 0 stars and the raw text for an unknown status", () => {
    render(<ClinVarReviewStatus reviewStatus="something new" showText />);
    expect(starCounts(screen.getByRole("img"))).toEqual({ filled: 0, empty: 4 });
    expect(screen.getByText("something new")).toBeInTheDocument();
  });

  it("shows just the release date in text mode when there is no status", () => {
    render(<ClinVarReviewStatus release="clinvar_20261122" showText />);
    expect(screen.getByText("2026-11-22")).toBeInTheDocument();
    expect(screen.queryByRole("img")).toBeNull();
  });

  it("renders nothing without a status", () => {
    const { container } = render(<ClinVarReviewStatus release="clinvar_20261122" />);
    expect(container).toBeEmptyDOMElement();
  });
});
