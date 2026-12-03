import React, { FC, useEffect, useRef } from "react";
import { Col } from "antd";
import Quill from "quill";
import { TextAreaRef } from "antd/lib/input/TextArea";
import { Field } from "@mds/common/components/forms/form";
import RenderAutoSizeField from "@mds/common/components/forms/RenderAutoSizeField";
import { useFeatureFlag } from "@mds/common/providers/featureFlags/useFeatureFlag";
import { Feature } from "@mds/common/utils/featureFlag";
import { usePermitConditions } from "./PermitConditionsContext";
import VariableConditionMenu from "./VariableConditionMenu";
import ConditionRichTextEditor from "./ConditionRichTextEditor";

// Whether condition text is edited in the rich text editor (Figure/Document pills) or the plain textarea
export const useRichTextConditionEditor = () => {
  const { isFeatureEnabled } = useFeatureFlag();
  return isFeatureEnabled(Feature.CDV_PERMIT_PACKAGE_FILES);
};

interface ConditionTextEditorProps {
  // The form the CDV menu inserts into
  formName: string;
  disabled?: boolean;
  autoFocus?: boolean;
  validate?: ((value: any) => string | undefined)[];
  ariaLabel?: string;
  menuDisabled?: boolean;
  menuDisabledReason?: string;
}

// The condition text field with its CDV menu, shared by new and saved conditions so both always get the same editor
const ConditionTextEditor: FC<ConditionTextEditorProps> = ({
  formName,
  disabled,
  autoFocus,
  validate,
  ariaLabel,
  menuDisabled,
  menuDisabledReason,
}) => {
  const { isStandardConditionEditor, isNowEditor } = usePermitConditions();
  const richTextConditionEditorEnabled = useRichTextConditionEditor();
  const showVariableConditionMenu = isStandardConditionEditor || isNowEditor;
  const conditionInputRef = useRef<TextAreaRef | null>(null);
  const conditionQuillRef = useRef<Quill | null>(null);

  // Quill has no autoFocus prop, so focus it on mount to match the textarea's autoFocus.
  // Deferred a tick because react-quill resets its tracked selection right after mounting.
  // Focusing before that reset means it never sees the blur, so the required error wouldn't show.
  useEffect(() => {
    if (!autoFocus || !richTextConditionEditorEnabled) {
      return;
    }
    const focusTimeout = setTimeout(() => conditionQuillRef.current?.focus(), 0);
    return () => clearTimeout(focusTimeout);
  }, []);

  return (
    <Col className="condition-editor">
      {showVariableConditionMenu && (
        <VariableConditionMenu
          inputRef={richTextConditionEditorEnabled ? undefined : conditionInputRef}
          quillRef={richTextConditionEditorEnabled ? conditionQuillRef : undefined}
          isManagementView={isStandardConditionEditor}
          conditionForm={formName}
          disabled={menuDisabled}
          disabledReason={menuDisabledReason}
        />
      )}
      {richTextConditionEditorEnabled ? (
        <Field
          name="condition"
          component={ConditionRichTextEditor}
          disabled={disabled}
          quillEditorRef={conditionQuillRef}
          ariaLabel={ariaLabel}
          validate={validate}
        />
      ) : (
        <Field
          name="condition"
          component={RenderAutoSizeField}
          autoFocus={autoFocus}
          disabled={disabled}
          inputRef={conditionInputRef}
          ariaLabel={ariaLabel}
          validate={validate}
        />
      )}
    </Col>
  );
};

export default ConditionTextEditor;
