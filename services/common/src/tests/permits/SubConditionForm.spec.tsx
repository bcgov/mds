import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { ReduxWrapper } from "@mds/common/tests/utils/ReduxWrapper";
import * as MOCK from "@mds/common/tests/mocks/dataMocks";
import SubConditionForm from "@mds/common/components/permits/SubConditionForm";
import { createDropDownList } from "@mds/common/redux/utils/helpers";
import { PermitConditionsProvider } from "@mds/common/components/permits/PermitConditionsContext";
import { Feature } from "@mds/common/utils/featureFlag";

// Overrides the global all-flags-on mock so the rich text editor flag can be switched off per test
let mockCdvPermitPackageFilesEnabled = true;
jest.mock("@mds/common/providers/featureFlags/useFeatureFlag", () => ({
    useFeatureFlag: () => ({
        isFeatureEnabled: (feature: Feature) =>
            feature === Feature.CDV_PERMIT_PACKAGE_FILES ? mockCdvPermitPackageFilesEnabled : true,
    }),
}));

const condition = MOCK.PERMITS[0].permit_amendments[0].conditions[0];
const conditionCategories = MOCK.PERMITS[0].permit_amendments[0].condition_categories;
const conditionCategory = {
    ...conditionCategories[0],
    href: "href",
    title: <div>{conditionCategories[0].description}</div>,
    condition_category: conditionCategories[0],
    conditions: [condition]
}
const standardCategories = MOCK.BULK_STATIC_CONTENT_RESPONSE.permitConditionCategoryOptions;
const dropdownOptions = [
    {
        groupName: "Custom Categories",
        opt: createDropDownList(
            conditionCategories,
            "description",
            "condition_category_code"
        )
    },
    {
        groupName: "Standard Categories",
        opt: createDropDownList(
            standardCategories,
            "description",
            "condition_category_code"
        )
    }
]
const initialState = {}

const providerParams = {
    mineGuid: "mineGuid",
    permitGuid: "permitGuid",
    latestAmendment: null,
    previousAmendment: null,
    currentAmendment: null,
    loading: false,
    setLoading: jest.fn(),
    refreshData: jest.fn(),
};

describe("SubConditionForm", () => {
    beforeEach(() => {
        mockCdvPermitPackageFilesEnabled = true;
    });

    it("renders properly for adding list item", async () => {
        const { container } = render(<ReduxWrapper initialState={initialState}>
            <PermitConditionsProvider value={providerParams}>
                <SubConditionForm
                    level={2}
                    permitAmendmentGuid={MOCK.PERMITS[0].permit_amendments[0].permit_amendment_guid}
                    parentCondition={condition}
                    handleCancel={jest.fn()}
                    onSubmit={jest.fn()}
                />
            </PermitConditionsProvider>
        </ReduxWrapper>);

        expect(container).toMatchSnapshot()
    });
    it("renders properly for adding to category", () => {
        const { container } = render(<ReduxWrapper initialState={initialState}>
            <PermitConditionsProvider value={providerParams}>
                <SubConditionForm
                    permitAmendmentGuid={MOCK.PERMITS[0].permit_amendments[0].permit_amendment_guid}
                    conditionCategory={conditionCategory}
                    handleCancel={jest.fn()}
                    onSubmit={jest.fn()}
                    categoryOptions={dropdownOptions}
                /></PermitConditionsProvider>
        </ReduxWrapper>);

        const label = Array.from(container.querySelectorAll("label")).find((l) =>
            l.textContent?.includes("Enter Sub-Section title")
        );
        expect(label).toBeInTheDocument();
    });

    describe("Condition Data Variables menu", () => {
        const renderListItemForm = (editorContext: object) =>
            render(<ReduxWrapper initialState={initialState}>
                <PermitConditionsProvider value={{ ...providerParams, ...editorContext }}>
                    <SubConditionForm
                        level={2}
                        permitAmendmentGuid={MOCK.PERMITS[0].permit_amendments[0].permit_amendment_guid}
                        parentCondition={condition}
                        handleCancel={jest.fn()}
                        onSubmit={jest.fn()}
                    />
                </PermitConditionsProvider>
            </ReduxWrapper>);

        it("is not shown outside the NoW and standard condition editors", () => {
            renderListItemForm({});
            expect(screen.queryByText("Condition Data Variables")).not.toBeInTheDocument();
        });

        it("is shown in the NoW editor", () => {
            renderListItemForm({ isNowEditor: true });
            expect(screen.getByText("Condition Data Variables").closest("button")).not.toBeDisabled();
        });

        it("is shown in the standard condition editor", () => {
            renderListItemForm({ isStandardConditionEditor: true });
            expect(screen.getByText("Condition Data Variables").closest("button")).not.toBeDisabled();
        });

        it("uses the rich text editor when the permit package files flag is on, so figures and documents insert as pills", () => {
            const { container } = renderListItemForm({ isNowEditor: true });
            expect(container.querySelector(".condition-rich-text-editor")).toBeInTheDocument();
            expect(container.querySelector("textarea")).not.toBeInTheDocument();
        });

        it("uses the rich text editor on the extracted permit page too, so a new item matches the saved ones", () => {
            const { container } = renderListItemForm({});
            expect(container.querySelector(".condition-rich-text-editor")).toBeInTheDocument();
            expect(screen.queryByText("Condition Data Variables")).not.toBeInTheDocument();
        });

        it("uses the plain textarea when the permit package files flag is off", () => {
            mockCdvPermitPackageFilesEnabled = false;
            const { container } = renderListItemForm({ isNowEditor: true });
            expect(container.querySelector("textarea")).toBeInTheDocument();
            expect(container.querySelector(".condition-rich-text-editor")).not.toBeInTheDocument();
        });

        it("focuses the rich text editor on mount, matching the textarea's autoFocus", async () => {
            const { container } = renderListItemForm({ isNowEditor: true });
            const editorRoot = container.querySelector(".ql-editor");
            await waitFor(() => expect(document.activeElement).toBe(editorRoot));
        });
    });
});