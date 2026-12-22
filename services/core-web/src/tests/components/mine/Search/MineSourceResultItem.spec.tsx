import React from "react";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import MineSourceResultItem from "@/components/mine/Search/MineSourceResultItem";
import { parseRecordContent, searchTerms } from "@/components/mine/Search/mineSearchFormat";

const content = [
  "Report submission",
  "Mine: Anderson-Adams - 25702422",
  "Required report: Annual Reconciliation",
  "Status: Received",
  "Submission date: 2026-09-12T08:22:25.333058",
  "Due date: 2026-08-25T00:00:00",
  "Submitter: Tracy Simpson",
  "Latest submission: No",
  "Submission year: 2029",
].join("\n");

describe("mine search record formatting", () => {
  it("parses labelled lines, formats dates and drops indicator-style fields", () => {
    const parsed = parseRecordContent(content);
    expect(parsed?.mine).toBe("Anderson-Adams - 25702422");
    expect(parsed?.fields.find((f) => f.label === "Due date")?.value).toBe("Aug 25, 2026");
    expect(parseRecordContent("Mine summary\nMajor mine Ind: Yes\nRegion: SE")?.fields).toEqual([
      { label: "Region", value: "SE" },
    ]);
  });

  it("returns null for unstructured text", () => {
    expect(parseRecordContent("Permit evidence")).toBeNull();
    expect(searchTerms("a upcoming Reports")).toEqual(["upcoming", "reports"]);
  });

  it("renders a record card with prefixed title, breadcrumb and highlighted terms", () => {
    render(
      <MemoryRouter>
        <MineSourceResultItem
          query="tracy"
          result={{
            id: "1",
            content,
            score: 1,
            meta: {
              mine_guid: "m",
              source_type: "report_submission",
              source_label: "Annual Reconciliation",
              source_number: 1,
            },
          }}
        />
      </MemoryRouter>
    );
    expect(screen.getByText("Report submission – Annual Reconciliation")).toBeInTheDocument();
    expect(screen.getByText("Anderson-Adams - 25702422")).toBeInTheDocument();
    expect(screen.getByText("Tracy").tagName).toBe("MARK");
    expect(screen.queryByText("Latest submission")).not.toBeInTheDocument();
    expect(screen.getByText(/Show all fields/)).toBeInTheDocument();
  });
});
