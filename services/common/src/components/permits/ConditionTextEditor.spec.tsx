import React from "react";
import { render, screen } from "@testing-library/react";
import { ReduxWrapper } from "@mds/common/tests/utils/ReduxWrapper";
import FormWrapper from "@mds/common/components/forms/FormWrapper";
import { PermitConditionsProvider } from "@mds/common/components/permits/PermitConditionsContext";
import ConditionTextEditor from "./ConditionTextEditor";

const providerParams = {
  mineGuid: "mineGuid",
  permitGuid: "permitGuid",
  latestAmendment: null,
  previousAmendment: null,
  currentAmendment: null,
  loading: false,
  setLoading: jest.fn(),
  refreshData: jest.fn(),
  isNowEditor: true,
};

const renderEditor = (props: Partial<React.ComponentProps<typeof ConditionTextEditor>> = {}) =>
  render(
    <ReduxWrapper initialState={{}}>
      <PermitConditionsProvider value={providerParams}>
        <FormWrapper name="condition_text_editor_test" onSubmit={jest.fn()} scrollOnToggleEdit={false}>
          <ConditionTextEditor formName="condition_text_editor_test" {...props} />
        </FormWrapper>
      </PermitConditionsProvider>
    </ReduxWrapper>
  );

describe("ConditionTextEditor", () => {
  beforeEach(() => {
    jest.useFakeTimers();
  });

  afterEach(() => {
    jest.useRealTimers();
  });

  it("doesn't take focus unless asked to, so opening a saved condition doesn't steal it", () => {
    const { container } = renderEditor();
    jest.runOnlyPendingTimers();
    expect(document.activeElement).not.toBe(container.querySelector(".ql-editor"));
  });

  it("greys out the CDV menu when told to", () => {
    renderEditor({ menuDisabled: true, menuDisabledReason: "Busy" });
    expect(screen.getByText("Condition Data Variables").closest("button")).toBeDisabled();
  });
});
