import React from "react";
import { render } from "@testing-library/react";
import RenderAutoSizeField from "./RenderAutoSizeField";
import { inputMeta, inputProps } from "./testHelper";

describe("RenderAutoSizeField", () => {
    it("renders properly", () => {
        const { container } = render(<RenderAutoSizeField
            id="autoInput"
            maximumCharacters={50}
            input={{ value: "", name: "autoInput", ...inputProps }}
            meta={inputMeta}
        />);
        expect(container).toMatchSnapshot();
    })

    it("sets the textarea's accessible name from ariaLabel", () => {
        const { getByRole } = render(<RenderAutoSizeField
            id="autoInput"
            maximumCharacters={50}
            ariaLabel="Enter list item text for 1.a"
            input={{ value: "", name: "autoInput", ...inputProps }}
            meta={inputMeta}
        />);
        expect(getByRole("textbox", { name: "Enter list item text for 1.a" })).toBeInTheDocument();
    })
})