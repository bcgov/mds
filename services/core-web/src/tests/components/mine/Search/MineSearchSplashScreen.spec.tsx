import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import MineSearchSplashScreen from "@/components/mine/Search/MineSearchSplashScreen";

describe("MineSearchSplashScreen", () => {
  it("groups example queries and runs a selected example", () => {
    const onSearch = jest.fn();
    render(<MineSearchSplashScreen onSearch={onSearch} loading={false} />);

    expect(screen.getByText("Permits & conditions")).toBeInTheDocument();
    expect(screen.getByText("Reports")).toBeInTheDocument();
    expect(screen.getByText("Contacts")).toBeInTheDocument();
    expect(screen.getByText("Documents")).toBeInTheDocument();
    expect(screen.getByText("Mine summary")).toBeInTheDocument();

    fireEvent.click(screen.getByText("What reclamation requirements apply?"));
    expect(onSearch).toHaveBeenCalledWith("What reclamation requirements apply?");

    fireEvent.keyDown(screen.getByText("Which reports are overdue?"), { key: "Enter" });
    expect(onSearch).toHaveBeenCalledWith("Which reports are overdue?");
  });
});
