import os
import re
import tempfile
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime

import requests
from app.docman.models.document import Document
from app.docman.models.document_bundle import DocumentBundle
from app.docman.utils.document_upload_helper import DocumentUploadHelper
from app.docman.utils.geomark_helper import GeomarkHelper, GeomarkResult
from app.docman.utils.spatial_validation import (
    MAX_ERROR_LENGTH,
    TEMPORARY_FAILURE_MESSAGE,
    SpatialValidationFailure,
    ValidationChecks,
    ValidationOutcome,
    ValidationStatus,
    can_verify_metadata,
    clean_geomark_error,
    evaluate_metadata,
    is_out_of_area_error,
    projection_warning,
    temporary_failure,
)
from app.extensions import db
from app.utils.include.user_info import User
from flask import current_app
from werkzeug.exceptions import BadRequest, NotFound
from werkzeug.utils import secure_filename

SYSTEM_USER = 'mds'

VALIDATION_STATUS_VALID = ValidationStatus.VALID.value
VALIDATION_STATUS_INVALID = ValidationStatus.INVALID.value
VALIDATION_STATUS_UNABLE_TO_VALIDATE = ValidationStatus.UNABLE_TO_VALIDATE.value

REQUIRED_SHAPEFILE_EXTENSIONS = {'.shp', '.shx', '.dbf', '.prj'}
OPTIONAL_SHAPEFILE_EXTENSIONS = {'.sbn', '.sbx', '.xml'}
ALL_SHAPEFILE_EXTENSIONS = REQUIRED_SHAPEFILE_EXTENSIONS | OPTIONAL_SHAPEFILE_EXTENSIONS
SINGLE_FILE_EXTENSIONS = {'.kml', '.kmz'}
SPATIAL_EXTENSIONS = ALL_SHAPEFILE_EXTENSIONS | SINGLE_FILE_EXTENSIONS


class SpatialBundleService:
    """Shared spatial detect / validate / Geomark pipeline.

    Modes:
      blocking=True  — raise BadRequest on INVALID (MMA / Project Summary upload)
      blocking=False — always return a result dict; never fail the parent job (NoW import)
    """

    @classmethod
    def _audit_user(cls):
        """The AuditMixin defaults read the request's token; Celery tasks have no request."""
        try:
            return User().get_user_username()
        except Exception:
            return SYSTEM_USER

    @classmethod
    def _new_bundle(cls, name, error=None):
        user = cls._audit_user()
        return DocumentBundle(name=name, error=error, create_user=user, update_user=user)

    @classmethod
    def _link_documents(cls, bundle, bundle_documents, set_upload_completed=False):
        user = cls._audit_user()
        for doc in bundle_documents:
            doc.document_bundle = bundle
            doc.update_user = user
            if set_upload_completed:
                doc.upload_completed_date = datetime.utcnow()
            db.session.add(doc)
        db.session.add(bundle)
        db.session.commit()

    @classmethod
    def is_spatial_filename(cls, filename):
        if not filename:
            return False
        ext = os.path.splitext(filename)[1].lower()
        return ext in SPATIAL_EXTENSIONS

    @classmethod
    def group_documents_by_basename(cls, documents):
        """Group Document (or objects with file_display_name) into spatial bundles by basename."""
        singles = []
        groups = defaultdict(list)

        for doc in documents:
            name = getattr(doc, 'file_display_name', None) or getattr(doc, 'document_name', None) or ''
            if not cls.is_spatial_filename(name):
                continue
            basename, ext = os.path.splitext(name)
            ext = ext.lower()
            if ext in SINGLE_FILE_EXTENSIONS:
                singles.append([doc])
            else:
                groups[basename].append(doc)

        shapefile_groups = []
        for group in groups.values():
            extensions = {
                os.path.splitext(
                    getattr(d, 'file_display_name', None) or getattr(d, 'document_name', '') or ''
                )[1].lower()
                for d in group
            }
            # .xml/.sbn/.sbx are sidecars; a lone report.xml is not a spatial bundle.
            if extensions & REQUIRED_SHAPEFILE_EXTENSIONS:
                shapefile_groups.append(group)
        return shapefile_groups + singles

    @classmethod
    def analyze_group(cls, bundle_documents):
        """Return local validation info without calling Geomark."""
        names = [
            getattr(d, 'file_display_name', None) or getattr(d, 'document_name', '')
            for d in bundle_documents
        ]
        extensions = {os.path.splitext(n)[1].lower() for n in names}
        basename = os.path.splitext(names[0])[0] if names else 'spatial'

        if len(bundle_documents) == 1 and extensions.issubset(SINGLE_FILE_EXTENSIONS):
            return {
                'name': names[0],
                'is_single_file': True,
                'missing_extensions': [],
                'extra_extensions': [],
                'found_extensions': sorted(extensions),
                'complete': True,
            }

        missing = sorted(REQUIRED_SHAPEFILE_EXTENSIONS - extensions)
        extra = sorted(extensions - ALL_SHAPEFILE_EXTENSIONS)
        return {
            'name': basename,
            'is_single_file': False,
            'missing_extensions': missing,
            'extra_extensions': extra,
            'found_extensions': sorted(extensions),
            'complete': len(missing) == 0 and len(extra) == 0,
        }

    @classmethod
    @contextmanager
    def _temporary_file(cls, suffix):
        os.makedirs('/tmp/spatial', exist_ok=True)
        file_descriptor, file_path = tempfile.mkstemp(
            prefix='spatial-', suffix=suffix, dir='/tmp/spatial')
        os.close(file_descriptor)
        try:
            yield file_path
        finally:
            if os.path.exists(file_path):
                os.remove(file_path)

    @classmethod
    def _existing_bundle(cls, bundle_documents):
        """The bundle this group already belongs to, if they all agree on one."""
        bundles = [
            bundle for bundle in (
                getattr(doc, 'document_bundle', None) for doc in bundle_documents)
            if bundle is not None
        ]
        if not bundles or any(bundle is not bundles[0] for bundle in bundles):
            return None
        return bundles[0]

    @classmethod
    def _attach_bundle(cls, result, bundle_documents, set_upload_completed=False):
        """Write the result onto the group's bundle, reusing it when reprocessing."""
        bundle = cls._existing_bundle(bundle_documents)
        if bundle is None:
            bundle = cls._new_bundle(result['name'])
        else:
            bundle.name = result['name']
            bundle.update_user = cls._audit_user()
        # Assigned unconditionally so a failed revalidation drops a stale geomark.
        bundle.error = result.get('validation_error')
        bundle.geomark_id = result.get('geomark_id')
        cls._link_documents(bundle, bundle_documents, set_upload_completed=set_upload_completed)
        result['docman_bundle_guid'] = str(bundle.bundle_guid)
        return result

    @classmethod
    def _result_dict(cls, name, document_guids, outcome, checks):
        return {
            'name': name,
            'geomark_id': outcome.geomark_id,
            'docman_bundle_guid': None,
            'document_guids': document_guids,
            'validation_status': outcome.status.value,
            'validation_error': outcome.error,
            'validation_checks': checks.to_dict(),
        }

    @classmethod
    def process_document_group(cls, bundle_documents, name=None, blocking=True):
        """Validate and optionally Geomark a group of Document records.

        Returns dict:
          name, geomark_id, docman_bundle_guid, document_guids,
          validation_status, validation_error, validation_checks
        """
        if not bundle_documents:
            raise ValueError('No documents provided')

        analysis = cls.analyze_group(bundle_documents)
        bundle_name = name or analysis['name']
        document_guids = [str(d.document_guid) for d in bundle_documents]
        checks = ValidationChecks(missing_extensions=analysis['missing_extensions'])

        try:
            cls._require_complete(analysis)
            geomark = cls._send_to_geomark(bundle_documents, analysis, checks)
            outcome = cls._interpret_geomark_result(bundle_name, geomark, checks)
        except SpatialValidationFailure as failure:
            outcome = failure.outcome

        if blocking and outcome.status != ValidationStatus.VALID:
            raise BadRequest(outcome.error or 'Spatial validation failed')

        result = cls._result_dict(bundle_name, document_guids, outcome, checks)
        cls._attach_bundle(
            result, bundle_documents, set_upload_completed=bool(outcome.geomark_id))
        current_app.logger.info(
            f"Completed spatial bundle '{bundle_name}' status={result['validation_status']} "
            f"geomark={result.get('geomark_id')}"
        )
        return result

    @classmethod
    def _require_complete(cls, analysis):
        if analysis['complete']:
            return
        if analysis['extra_extensions']:
            error = ('Found non spatial bundle file types in spatial bundle: '
                     f"{', '.join(analysis['extra_extensions'])}")
        else:
            error = f"Missing required file types: {', '.join(analysis['missing_extensions'])}"
        raise SpatialValidationFailure(ValidationStatus.UNABLE_TO_VALIDATE, error)

    @classmethod
    def _send_to_geomark(cls, bundle_documents, analysis, checks):
        """Build the temporary spatial file, check it is not empty and send it to Geomark."""
        try:
            if analysis['is_single_file']:
                suffix = os.path.splitext(secure_filename(bundle_documents[0].file_display_name))[1]
            else:
                suffix = '.shpz'
            with cls._temporary_file(suffix) as file_path:
                if analysis['is_single_file']:
                    DocumentUploadHelper.download_kml_kmz_files(bundle_documents[0], file_path)
                else:
                    DocumentUploadHelper.zip_spatial_files(bundle_documents, file_path)

                has_content = os.path.exists(file_path) and os.path.getsize(file_path) > 0
                checks.file_size_gt_0 = has_content
                if not has_content:
                    raise SpatialValidationFailure(
                        ValidationStatus.INVALID, 'File size must be greater than 0')
                return GeomarkHelper().send_spatial_file_to_geomark(file_path)
        except SpatialValidationFailure:
            raise
        except requests.RequestException:
            current_app.logger.exception('Geomark request failed')
            checks.temporary_failure = True
            raise SpatialValidationFailure(
                ValidationStatus.UNABLE_TO_VALIDATE, TEMPORARY_FAILURE_MESSAGE)
        except Exception:
            current_app.logger.exception('Spatial bundle processing failed')
            raise SpatialValidationFailure(
                ValidationStatus.UNABLE_TO_VALIDATE, 'Unable to process spatial file.')

    @classmethod
    def _interpret_geomark_result(cls, bundle_name, response, checks):
        if not response:
            current_app.logger.warning(f"Empty Geomark response for spatial bundle '{bundle_name}'")
            return temporary_failure(checks)
        geomark = GeomarkResult.from_response(response)
        if geomark.temporary_failure:
            current_app.logger.warning(
                f"Geomark unavailable for spatial bundle '{bundle_name}': {geomark.error}")
            return temporary_failure(checks)
        if geomark.error:
            return cls._interpret_rejection(bundle_name, geomark, checks)
        if geomark.id:
            return cls._interpret_created_geomark(geomark, checks)
        current_app.logger.warning(f"Unexpected Geomark response for spatial bundle '{bundle_name}'")
        return temporary_failure(checks)

    @classmethod
    def _interpret_rejection(cls, bundle_name, geomark, checks):
        current_app.logger.warning(
            f"Geomark rejected spatial bundle '{bundle_name}': {geomark.error}")
        checks.file_size_gt_0 = True
        checks.record_geomark_error(geomark.error, geomark.srid)
        wrong_crs = geomark.source_bc_albers is False
        if wrong_crs:
            checks.bc_albers = False
            checks.warnings.append(projection_warning(geomark.source_srid))

        crs_is_the_likely_cause = wrong_crs and is_out_of_area_error(geomark.error)
        status = (ValidationStatus.UNABLE_TO_VALIDATE
                  if geomark.unable_to_validate or crs_is_the_likely_cause
                  else ValidationStatus.INVALID)
        error = clean_geomark_error(geomark.error) or 'Geomark validation failed'
        return ValidationOutcome(status, error[:MAX_ERROR_LENGTH])

    @classmethod
    def _interpret_created_geomark(cls, geomark, checks):
        checks.file_size_gt_0 = True
        checks.in_bc = True
        checks.bc_albers = geomark.is_bc_albers
        checks.source_bc_albers = geomark.is_bc_albers
        checks.source_srid = geomark.reported_srid
        checks.dimensions_dropped = bool(geomark.dimensions_dropped)
        checks.vertices_simplified = geomark.vertices_simplified

        metadata = GeomarkHelper().fetch_geomark_metadata(geomark.id)
        checks.metadata = metadata or {}

        if not can_verify_metadata(metadata):
            current_app.logger.warning(f'Unable to verify Geomark metadata for {geomark.id}')
            return temporary_failure(checks, geomark.id)

        warnings = []
        if not checks.bc_albers:
            warnings.append(projection_warning(geomark.reported_srid))
        if geomark.vertices_simplified:
            warnings.append(
                'This geometry has more than 20,000 vertices, so the map view below shows a '
                'simplified version. Your uploaded file is unchanged.')
        rule_warnings, errors = evaluate_metadata(metadata)
        checks.warnings = warnings + rule_warnings
        if isinstance(metadata.get('area'), (int, float)):
            checks.total_area_gt_0 = metadata['area'] > 0

        if errors:
            return ValidationOutcome(
                ValidationStatus.INVALID, ' '.join(errors)[:MAX_ERROR_LENGTH], geomark.id)
        return ValidationOutcome(ValidationStatus.VALID, None, geomark.id)

    @classmethod
    def process_document_guids(cls, bundle_document_guids, name, blocking=True):
        bundle_documents = Document.find_by_document_guid_many(bundle_document_guids)
        if len(bundle_documents) != len(bundle_document_guids) or not bundle_documents:
            raise NotFound('One or more documents not found')
        return cls.process_document_group(bundle_documents, name=name, blocking=blocking)

    @classmethod
    def process_all_spatial_documents(cls, documents, blocking=False):
        """Group and process all spatial documents. Returns list of result dicts."""
        groups = cls.group_documents_by_basename(documents)
        results = []
        for group in groups:
            try:
                results.append(cls.process_document_group(group, blocking=blocking))
            except BadRequest as e:
                if blocking:
                    raise
                current_app.logger.warning(f'Spatial group failed (non-blocking): {e}')
        return results
