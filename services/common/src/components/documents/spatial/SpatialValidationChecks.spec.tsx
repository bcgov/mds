import React from "react";
import { render, screen } from "@testing-library/react";
import SpatialValidationChecks from "./SpatialValidationChecks";

describe("SpatialValidationChecks", () => {
  it("lists every check and the failure reason", () => {
    render(
      <SpatialValidationChecks
        checks={{
          file_size_gt_0: true,
          in_bc: false,
          bc_albers: null,
          missing_extensions: [".prj"],
        }}
        error="Geometry must intersect the Province of British Columbia"
      />
    );
    expect(screen.getByText("Required files are present")).toBeInTheDocument();
    expect(screen.getByText("Location is within BC")).toBeInTheDocument();
    expect(screen.getByText("Geometry passes validation")).toBeInTheDocument();
    expect(
      screen.getByText("Geometry must intersect the Province of British Columbia")
    ).toBeInTheDocument();
    // failed checks: missing .prj and outside BC, plus the error alert icon
    expect(screen.getAllByLabelText("close-circle")).toHaveLength(3);
  });

  it("shows projection and geometry-quality findings as warnings", () => {
    render(
      <SpatialValidationChecks
        checks={{
          bc_albers: false,
          isSimple: false,
          warnings: ["BC Albers (EPSG:3005) is preferred.", "Geometry is not simple."],
        }}
      />
    );

    expect(screen.getByText("Uses preferred BC Albers projection")).toBeInTheDocument();
    expect(screen.getByText("Geometry is simple")).toBeInTheDocument();
    expect(screen.getByText("BC Albers (EPSG:3005) is preferred.")).toBeInTheDocument();
    expect(screen.getByText("Geometry is not simple.")).toBeInTheDocument();
    expect(screen.getAllByLabelText("exclamation-circle")).toHaveLength(3);
  });
});
