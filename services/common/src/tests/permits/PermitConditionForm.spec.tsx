import React from "react";
import { fireEvent, render, waitFor } from "@testing-library/react";
import { ReduxWrapper } from "@mds/common/tests/utils/ReduxWrapper";
import { PERMITS } from "@mds/common/constants/reducerTypes";
import * as MOCK from "@mds/common/tests/mocks/dataMocks";
import PermitConditionForm from "../../components/permits/PermitConditionForm";
import { PermitConditionsProvider } from "@mds/common/components/permits/PermitConditionsContext";
import { MAX_PERMIT_CONDITION_LEVELS, MAX_PERMIT_CONDITION_LEVELS_MESSAGE } from "@mds/common/constants/strings";

const condition = MOCK.PERMITS[0].permit_amendments[0].conditions[0];
const initialState = {
    [PERMITS]: {
        permits: MOCK.PERMITS,
        latestPermitAmendments: {
            [MOCK.PERMITS[0].permit_guid]: MOCK.PERMITS[0].permit_amendments[0]
        },
        permitConditionTags: MOCK.PERMIT_CONDITION_TAGS,
    },
};

function mockFunction() {
    const original = jest.requireActual("react-router-dom");
    return {
        ...original,
        useParams: jest.fn().mockReturnValue({
            id: MOCK.MINES.mineIds[0],
            permitGuid: MOCK.PERMITS[0].permit_guid,
        }),
    };
}

jest.mock("react-router-dom", () => mockFunction());

describe("PermitConditionForm", () => {
    const params = {
        mineGuid: MOCK.PERMITS[0].mine_guid,
        permitGuid: MOCK.PERMITS[0].permit_guid,
        amendmentGuid: MOCK.PERMITS[0].permit_amendments[0].permit_amendment_guid,
        latestAmendment: MOCK.PERMITS[0].permit_amendments[0],
        previousAmendment: MOCK.PERMITS[0].permit_amendments[1],
        currentAmendment: MOCK.PERMITS[0].permit_amendments[0],
        loading: false,
        setLoading: jest.fn()
    };

    it("renders properly in edit mode", async () => {
        const { container, findByText } = render(<ReduxWrapper initialState={initialState}>
            <PermitConditionsProvider value={params}>
                <PermitConditionForm
                    isExtracted
                    permitAmendmentGuid={MOCK.PERMITS[0].permit_amendments[0].permit_amendment_guid}
                    condition={condition}
                    canEditPermitConditions={true}
                    onEdit={jest.fn()}
                    setEditingFormName={jest.fn()}
                    editingFormName={undefined}
                    moveUp={jest.fn()}
                    moveDown={jest.fn()}
                    refreshData={jest.fn()}
                    setIsAddingListItem={jest.fn()}
                    isAddingListItem={false}
                />
            </PermitConditionsProvider>
        </ReduxWrapper>);

        const editElement = container.querySelector(`[aria-label='Edit Condition ${condition.stepPath}']`)
        fireEvent.click(editElement);
        await findByText("Report Added");
        expect(container).toMatchSnapshot()
    });
    it("does not allow edit when it shouldn't", async () => {
        const { container } = render(<ReduxWrapper initialState={initialState}>
            <PermitConditionsProvider value={params}>
                <PermitConditionForm
                    isExtracted
                    permitAmendmentGuid={MOCK.PERMITS[0].permit_amendments[0].permit_amendment_guid}
                    condition={condition}
                    canEditPermitConditions={false}
                    onEdit={jest.fn()}
                    setEditingFormName={jest.fn()}
                    editingFormName={undefined}
                    moveUp={jest.fn()}
                    moveDown={jest.fn()}
                    refreshData={jest.fn()}
                    setIsAddingListItem={jest.fn()}
                    isAddingListItem={false}
                />
            </PermitConditionsProvider>
        </ReduxWrapper>);

        const editElements = container.querySelectorAll("[aria-label='Edit Condition']");
        expect(Array.from(editElements)).toEqual([]);

        // and make sure that it's not just missing the aria-label and nothing happens on click
        const conditionColumn = container.querySelector(".condition-column");
        fireEvent.click(conditionColumn);
        await waitFor(() => {
            const editButtons = container.querySelectorAll(".condition-edit-buttons");
            expect(Array.from(editButtons)).toEqual([])
        })
    });

    describe("Condition Data Variables menu", () => {
        const renderNowEditorInEditMode = async (isAddingListItem: boolean) => {
            const utils = render(<ReduxWrapper initialState={initialState}>
                <PermitConditionsProvider value={{ ...params, isNowEditor: true }}>
                    <PermitConditionForm
                        isExtracted={false}
                        permitAmendmentGuid={MOCK.PERMITS[0].permit_amendments[0].permit_amendment_guid}
                        condition={condition}
                        canEditPermitConditions={true}
                        onEdit={jest.fn()}
                        setEditingFormName={jest.fn()}
                        editingFormName={undefined}
                        moveUp={jest.fn()}
                        moveDown={jest.fn()}
                        refreshData={jest.fn()}
                        setIsAddingListItem={jest.fn()}
                        isAddingListItem={isAddingListItem}
                    />
                </PermitConditionsProvider>
            </ReduxWrapper>);
            fireEvent.click(utils.container.querySelector(`[aria-label='Edit Condition ${condition.stepPath}']`));
            const menuButton = (await utils.findByText("Condition Data Variables")).closest("button");
            return { ...utils, menuButton };
        };

        it("is enabled while editing the condition", async () => {
            const { menuButton } = await renderNowEditorInEditMode(false);
            expect(menuButton).not.toBeDisabled();
        });

        it("is disabled while a new list item is being added, and explains why", async () => {
            // The new list item has its own menu, and this condition's editor is read-only meanwhile
            const { menuButton, findByText } = await renderNowEditorInEditMode(true);
            expect(menuButton).toBeDisabled();

            fireEvent.mouseEnter(menuButton.parentElement);
            expect(await findByText(/to use Condition Data Variables here/)).toBeInTheDocument();
        });
    });

    describe("maximum condition levels", () => {
        type Editor = "now" | "standard" | "extracted" | "nowLinkedOnPermitPage";
        const editorContext: Record<Editor, object> = {
            now: { isNowEditor: true },
            standard: { isStandardConditionEditor: true },
            extracted: {},
            // A NoW-linked amendment opened from the mine's permit page, where it's shown like an extracted permit
            nowLinkedOnPermitPage: {
                currentAmendment: { ...params.currentAmendment, now_application_guid: "a1b2c3d4-0000-0000-0000-000000000000" },
            },
        };

        // level is 0-based, so level 8 is the 9th (deepest supported) level
        const renderInEditMode = async (level: number, editor: Editor) => {
            const utils = render(<ReduxWrapper initialState={initialState}>
                <PermitConditionsProvider value={{ ...params, ...editorContext[editor] }}>
                    <PermitConditionForm
                        isExtracted={editor === "extracted" || editor === "nowLinkedOnPermitPage"}
                        permitAmendmentGuid={MOCK.PERMITS[0].permit_amendments[0].permit_amendment_guid}
                        condition={condition}
                        canEditPermitConditions={true}
                        onEdit={jest.fn()}
                        setEditingFormName={jest.fn()}
                        editingFormName={undefined}
                        moveUp={jest.fn()}
                        moveDown={jest.fn()}
                        refreshData={jest.fn()}
                        setIsAddingListItem={jest.fn()}
                        isAddingListItem={false}
                        level={level}
                    />
                </PermitConditionsProvider>
            </ReduxWrapper>);
            fireEvent.click(utils.container.querySelector(`[aria-label='Edit Condition ${condition.stepPath}']`));
            const addButton = await waitFor(() => {
                const button = utils.container.querySelector(".condition-edit-buttons button") as HTMLButtonElement;
                expect(button).toBeInTheDocument();
                expect(button).toHaveTextContent(/^(Condition|List Item)$/);
                return button;
            });
            return { ...utils, addButton };
        };

        it("allows adding a sub-condition below the maximum level in the NoW editor", async () => {
            const { addButton } = await renderInEditMode(MAX_PERMIT_CONDITION_LEVELS - 2, "now");
            expect(addButton).not.toBeDisabled();
        });

        it("disables adding a sub-condition at the maximum level in the NoW editor and explains why", async () => {
            const { addButton, findByText } = await renderInEditMode(MAX_PERMIT_CONDITION_LEVELS - 1, "now");
            expect(addButton).toBeDisabled();

            fireEvent.mouseEnter(addButton.parentElement);
            expect(await findByText(MAX_PERMIT_CONDITION_LEVELS_MESSAGE)).toBeInTheDocument();
        });

        it("disables adding a sub-condition at the maximum level in the standard conditions editor", async () => {
            const { addButton } = await renderInEditMode(MAX_PERMIT_CONDITION_LEVELS - 1, "standard");
            expect(addButton).toBeDisabled();
        });

        it("allows adding a sub-condition at the maximum level for extracted permits", async () => {
            // Extracted permits aren't rendered through the permit template, so they can be nested deeper
            const { addButton } = await renderInEditMode(MAX_PERMIT_CONDITION_LEVELS - 1, "extracted");
            expect(addButton).not.toBeDisabled();
        });

        it("disables adding a sub-condition at the maximum level for a NoW-linked amendment outside the NoW editor", async () => {
            // Same rule as the backend, which applies the limit to any amendment linked to a NoW
            const { addButton } = await renderInEditMode(MAX_PERMIT_CONDITION_LEVELS - 1, "nowLinkedOnPermitPage");
            expect(addButton).toBeDisabled();
        });
    });
});