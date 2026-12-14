import React, { FC, useState } from "react";
import { Link } from "react-router-dom";
import { useSelector } from "react-redux";
import FormWrapper from "../../forms/FormWrapper";
import { change, Field, getFormValues, reset, touch } from "@mds/common/components/forms/form";
import RenderFileUpload from "../../forms/RenderFileUpload";
import { spatialDocumentBundle } from "@mds/common/redux/utils/Validate";
import { Alert, Button, Row, Steps, Typography } from "antd";
import RenderCancelButton from "../../forms/RenderCancelButton";
import RenderSubmitButton from "../../forms/RenderSubmitButton";
import { closeModal } from "@mds/common/redux/actions/modalActions";
import ViewSpatialDetail from "./ViewSpatialDetail";
import SpatialValidationChecks from "./SpatialValidationChecks";
import { ISpatialBundle } from "@mds/common/interfaces/document/spatialBundle.interface";
import { createDocmanSpatialBundle } from "@mds/common/redux/slices/spatialDataSlice";
import { OTHER_SPATIAL, XML } from "@mds/common/constants/fileTypes";
import { SPATIAL_DATA_STANDARDS_URL } from "@mds/common/constants/strings";
import { MAX_DOCUMENT_NAME_LENGTHS } from "@mds/common/constants/enums";
import { useAppDispatch } from "@mds/common/redux/rootState";

interface AddSpatialDocumentsModalProps {
  formName: string;
  fieldName: string;
  uploadUrl: string;
  transformFile?: (file) => any;
}

const AddSpatialDocumentsModal: FC<AddSpatialDocumentsModalProps> = ({
  formName,
  fieldName,
  uploadUrl,
  transformFile,
}) => {
  const dispatch = useAppDispatch();
  const initialValues = useSelector(getFormValues(formName));
  const initialDocuments = initialValues[fieldName] ?? [];
  const modalFormName = `${formName}_${fieldName}`;
  const currentValues = useSelector(getFormValues(modalFormName));
  const existingDocuments = currentValues ? currentValues[fieldName] : [];
  const spatialAcceptedFileTypesMap = {
    ...OTHER_SPATIAL,
    ...XML,
  };

  const [currentStep, setCurrentStep] = useState(0);
  const [isResetting, setIsResetting] = useState(false);
  const [validation, setValidation] = useState<Partial<ISpatialBundle> | null>(null);
  const isValid = validation?.validation_status === "VALID";
  const hasWarnings = (validation?.validation_checks?.warnings?.length || 0) > 0;
  const isTemporaryFailure = Boolean(validation?.validation_checks?.temporary_failure);

  const handleFileLoad = (document_name, document_manager_guid, version) => {
    const fileData = { document_name, document_manager_guid, version };
    const newUploadedFiles = [
      ...existingDocuments,
      transformFile ? transformFile(fileData) : fileData,
    ];
    dispatch(change(modalFormName, fieldName, newUploadedFiles));
    dispatch(touch(modalFormName, fieldName));
  };

  const handleRemoveFile = (err, fileItem) => {
    const newUploadedFiles = existingDocuments.filter(
      (doc) => doc.document_manager_guid !== fileItem.serverId
    );
    dispatch(change(modalFormName, fieldName, newUploadedFiles));
  };

  const filesHaveGeomarkIds = () => {
    return existingDocuments.some((d) => d.geomark_id);
  };

  const stepContent = [
    {
      title: "Upload Spatial Data Files",
      content: (
        <>
          <Typography.Title level={3}>Upload Spatial Bundle</Typography.Title>
          <Typography.Paragraph>
            You can only submit one KML, KMZ, or Shapefile at a time.
          </Typography.Paragraph>
          <Typography.Paragraph>
            <Alert
              type="info"
              showIcon
              description={
                <>
                  Visit{" "}
                  <Link to={{ pathname: SPATIAL_DATA_STANDARDS_URL }} target="_blank">
                    GIS Shapefile Standards
                  </Link>{" "}
                  to learn more about shapefile requirements and standards.
                </>
              }
            />
          </Typography.Paragraph>
          <Typography.Title level={4}>Spatial Data</Typography.Title>
          <Typography.Paragraph>
            Shapefile component files must include the .shp, .shx, .dbf, and .prj files with the
            same filename prefix.
          </Typography.Paragraph>
        </>
      ),
    },
    {
      title: "Review",
      content: (
        <>
          <Typography.Title level={3}>Review Validation and Map</Typography.Title>
          {validation && isTemporaryFailure && (
            <Alert
              type="warning"
              showIcon
              message="Something went wrong while validating your spatial data. Please try again."
              style={{ marginBottom: 16 }}
            />
          )}
          {validation && !isTemporaryFailure && (
            <>
              <Alert
                type={isValid ? (hasWarnings ? "warning" : "success") : "error"}
                showIcon
                message={
                  isValid
                    ? hasWarnings
                      ? "Spatial data passed required validation with warnings."
                      : "Spatial data passed validation."
                    : "Spatial data failed validation. Review the checks below, then go back and upload corrected files."
                }
                style={{ marginBottom: 16 }}
              />
              <Typography.Title level={5}>Validation Checks</Typography.Title>
              <SpatialValidationChecks
                checks={validation.validation_checks}
                error={validation.validation_error}
              />
            </>
          )}
          <Typography.Title level={5} style={{ marginTop: 16 }}>
            Map
          </Typography.Title>
          {filesHaveGeomarkIds() ? (
            <>
              {isValid && (
                <Typography.Paragraph>
                  Please confirm that the composed map below correctly represents your selected
                  spatial data files.
                </Typography.Paragraph>
              )}
              <ViewSpatialDetail
                spatialDocuments={existingDocuments}
                showValidationChecks={false}
              />
            </>
          ) : (
            <Alert
              type="info"
              showIcon
              message="Map unavailable"
              description="No geometry could be created from these files."
            />
          )}
        </>
      ),
    },
  ];

  const addDocmanBundleInfotoFiles = ({
    docman_bundle_guid,
    geomark_id,
  }: Pick<ISpatialBundle, "docman_bundle_guid" | "geomark_id">) => {
    const newFiles = currentValues[fieldName].map((f) => {
      return {
        ...f,
        docman_bundle_guid,
        geomark_id,
      };
    });
    dispatch(change(modalFormName, fieldName, newFiles));
  };

  const handleSubmit = async (values) => {
    const isFinalStep = currentStep === stepContent.length - 1;
    const newFiles = values[fieldName];
    if (isFinalStep) {
      dispatch(change(formName, fieldName, [...newFiles, ...initialDocuments]));
      setIsResetting(true);
      setValidation(null);
      setCurrentStep(0);
      await dispatch(reset(modalFormName));
      setIsResetting(false);
    } else {
      const bundle_document_guids = newFiles.map((f) => f.document_manager_guid);
      const name = newFiles[0].document_name.split(".")[0];
      const resp = await dispatch(createDocmanSpatialBundle({ name, bundle_document_guids }));
      if (resp.payload) {
        const payload = resp.payload as Partial<ISpatialBundle>;
        setValidation(payload);
        addDocmanBundleInfotoFiles(payload);
        setCurrentStep(currentStep + 1);
      }
    }
  };

  return (
    <FormWrapper
      isModal
      name={modalFormName}
      onSubmit={handleSubmit}
      reduxFormConfig={{
        touchOnChange: true,
      }}
    >
      <Steps current={currentStep} items={stepContent}></Steps>
      {stepContent[currentStep].content}
      {/* hide the input between steps rather than re-render, to keep file data */}
      {!isResetting && (
        <div className={currentStep !== 0 ? "hidden" : undefined}>
          <Field
            name={fieldName}
            onFileLoad={handleFileLoad}
            onRemoveFile={handleRemoveFile}
            component={RenderFileUpload}
            maxFileSize="400MB"
            maxFileNameLength={MAX_DOCUMENT_NAME_LENGTHS.MAJOR_PROJECTS}
            label="Upload Spatial File"
            abbrevLabel
            listedFileTypes={["spatial"]}
            required
            validate={[spatialDocumentBundle]}
            uploadUrl={uploadUrl}
            allowRevert
            acceptedFileTypesMap={spatialAcceptedFileTypesMap}
          />
        </div>
      )}
      <Row justify="end">
        <RenderCancelButton />
        {currentStep + 1 < stepContent.length ? (
          <RenderSubmitButton buttonText="Continue" />
        ) : (
          <>
            <Button onClick={() => setCurrentStep(0)}>Back</Button>
            <RenderSubmitButton
              buttonText="Upload Another"
              disabled={!isValid}
              buttonProps={{ type: "ghost" }}
            />
            <RenderSubmitButton
              buttonText="Confirm"
              disabled={!isValid}
              buttonProps={{
                onClick: () => {
                  dispatch(closeModal());
                },
              }}
            />
          </>
        )}
      </Row>
    </FormWrapper>
  );
};

export default AddSpatialDocumentsModal;
