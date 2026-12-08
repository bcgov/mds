from types import SimpleNamespace
from unittest.mock import patch

import pytest
import requests
from app import create_app
from app.config import TestConfig
from app.docman.utils.spatial_bundle_service import (
    VALIDATION_STATUS_INVALID,
    VALIDATION_STATUS_UNABLE_TO_VALIDATE,
    VALIDATION_STATUS_VALID,
    SpatialBundleService,
)
from app.docman.utils.spatial_validation import (
    TEMPORARY_FAILURE_MESSAGE,
    ValidationChecks,
    can_verify_metadata,
    evaluate_metadata,
)
from werkzeug.exceptions import BadRequest

GEOMARK_OUT_OF_AREA_ERROR = (
    'Geometry is outside the valid area for coordinate system NAD83 / BC Albers (3005). '
    'Check the geometry and coordinate system.'
)


@pytest.fixture(scope='module', autouse=True)
def app_context():
    """Processing logs through current_app, and also runs on workers with no request context."""
    ctx = create_app(TestConfig).app_context()
    ctx.push()
    yield
    ctx.pop()


def _doc(name, guid=None):
    return SimpleNamespace(
        file_display_name=name,
        document_guid=guid or name,
        document_bundle_guid=None,
        document_bundle=None,
        upload_completed_date=None,
    )


class TestSpatialBundleServiceGrouping:
    def test_groups_shapefile_by_basename(self):
        docs = [
            _doc('boundary.shp'),
            _doc('boundary.shx'),
            _doc('boundary.dbf'),
            _doc('boundary.prj'),
            _doc('other.shp'),
            _doc('site.kmz'),
        ]
        groups = SpatialBundleService.group_documents_by_basename(docs)
        assert len(groups) == 3
        names = {tuple(sorted(d.file_display_name for d in g)) for g in groups}
        assert ('boundary.dbf', 'boundary.prj', 'boundary.shp', 'boundary.shx') in names
        assert ('other.shp',) in names
        assert ('site.kmz',) in names

    def test_ignores_non_spatial(self):
        docs = [_doc('report.pdf'), _doc('notes.txt')]
        assert SpatialBundleService.group_documents_by_basename(docs) == []

    def test_ignores_xml_without_a_shapefile(self):
        docs = [_doc('report.xml'), _doc('notes.sbn')]
        assert SpatialBundleService.group_documents_by_basename(docs) == []

    def test_analyze_complete_shapefile(self):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        analysis = SpatialBundleService.analyze_group(docs)
        assert analysis['complete'] is True
        assert analysis['missing_extensions'] == []
        assert analysis['name'] == 'b'

    def test_analyze_incomplete_shapefile(self):
        docs = [_doc('b.shp'), _doc('b.shx'), _doc('b.dbf')]
        analysis = SpatialBundleService.analyze_group(docs)
        assert analysis['complete'] is False
        assert analysis['missing_extensions'] == ['.prj']

    def test_analyze_kml_single(self):
        analysis = SpatialBundleService.analyze_group([_doc('area.kml')])
        assert analysis['complete'] is True
        assert analysis['is_single_file'] is True

    def test_analyze_rejects_extra_non_spatial_file(self):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj', 'pdf')]
        analysis = SpatialBundleService.analyze_group(docs)
        assert analysis['complete'] is False
        assert analysis['extra_extensions'] == ['.pdf']

    def test_analyze_rejects_non_spatial_single_file(self):
        analysis = SpatialBundleService.analyze_group([_doc('report.jpg')])
        assert analysis['complete'] is False
        assert analysis['extra_extensions'] == ['.jpg']


class TestSpatialBundleServiceErrorMapping:
    def test_maps_bc_intersect_error(self):
        checks = ValidationChecks()
        checks.record_geomark_error('Geomark must intersect the Province of British Columbia')
        assert checks.in_bc is False
        assert checks.bc_albers is None

    def test_maps_out_of_area_error(self):
        checks = ValidationChecks()
        checks.record_geomark_error(GEOMARK_OUT_OF_AREA_ERROR)
        assert checks.bc_albers is False
        assert checks.in_bc is None

    def test_unreadable_file_is_not_reported_as_a_projection_failure(self):
        checks = ValidationChecks()
        checks.record_geomark_error(
            'Unable to read geometry. Check the file is a valid format=KML - Google Earth file.'
        )
        assert checks.bc_albers is None
        assert checks.in_bc is None


class TestMetadataRules:
    def test_quality_findings_are_warnings_and_validity_findings_are_errors(self):
        warnings, errors = evaluate_metadata({
            'isValid': False,
            'validationError': 'Self-intersection',
            'isSimple': False,
            'isRobust': False,
            'area': 0,
        })
        assert warnings == ['Geometry is not simple.', 'Geometry is not robust.']
        assert errors == ['Self-intersection', 'Total geometry area must be greater than 0.']

    def test_clean_metadata_has_no_findings(self):
        assert evaluate_metadata({'isValid': True, 'isSimple': True, 'area': 5}) == ([], [])

    @pytest.mark.parametrize('metadata,expected', [
        (None, False),
        ({}, False),
        ({'isValid': True}, False),
        ({'isValid': True, 'area': 1}, True),
        ({'isValid': False}, True),
    ])
    def test_can_verify_metadata(self, metadata, expected):
        assert can_verify_metadata(metadata) is expected

    def test_checks_to_dict_keeps_geomark_metadata_and_omits_unset_optional_keys(self):
        checks = ValidationChecks(in_bc=True, metadata={'isValid': True})
        result = checks.to_dict()
        assert result['isValid'] is True
        assert result['in_bc'] is True
        assert 'source_srid' not in result


class TestSpatialBundleServiceProcess:
    @patch('app.docman.utils.spatial_bundle_service.db')
    def test_incomplete_non_blocking_creates_unable_to_validate(self, mock_db):
        docs = [_doc('b.shp'), _doc('b.shx'), _doc('b.dbf')]
        result = SpatialBundleService.process_document_group(docs, blocking=False)
        assert result['validation_status'] == VALIDATION_STATUS_UNABLE_TO_VALIDATE
        assert '.prj' in result['validation_error']
        assert result['docman_bundle_guid'] is not None
        mock_db.session.commit.assert_called()

    def test_incomplete_blocking_raises(self):
        docs = [_doc('b.shp'), _doc('b.shx'), _doc('b.dbf')]
        with pytest.raises(BadRequest):
            SpatialBundleService.process_document_group(docs, blocking=True)

    def test_extra_file_blocking_raises(self):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj', 'pdf')]
        with pytest.raises(BadRequest, match='non spatial bundle file types'):
            SpatialBundleService.process_document_group(docs, blocking=True)

    def test_non_spatial_single_file_blocking_raises(self):
        with pytest.raises(BadRequest, match='non spatial bundle file types'):
            SpatialBundleService.process_document_group([_doc('report.jpg')], blocking=True)

    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_valid_geomark_result(
        self, _makedirs, _getsize, _exists, mock_db, mock_upload_helper, mock_geomark
    ):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        mock_geomark.return_value.send_spatial_file_to_geomark.return_value = {
            'id': 'gm-test',
            'url': 'https://example/gm-test',
            'srid': '3005',
            'source_srid': '3005',
            'source_bc_albers': True,
        }
        mock_geomark.return_value.fetch_geomark_metadata.return_value = {
            'geometryType': 'Polygon',
            'minX': 1,
            'minY': 2,
            'maxX': 3,
            'maxY': 4,
            'area': 10,
            'isValid': True,
        }

        result = SpatialBundleService.process_document_group(docs, name='b', blocking=False)

        assert result['validation_status'] == VALIDATION_STATUS_VALID
        assert result['geomark_id'] == 'gm-test'
        assert result['validation_checks']['in_bc'] is True
        assert result['validation_checks']['bc_albers'] is True
        assert result['validation_checks']['geometryType'] == 'Polygon'
        assert result['validation_checks']['minX'] == 1
        assert 'numVertices' not in result['validation_checks']

    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_valid_result_carries_geomark_info_keys(
        self, _makedirs, _getsize, _exists, mock_db, mock_upload_helper, mock_geomark
    ):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        mock_geomark.return_value.send_spatial_file_to_geomark.return_value = {'id': 'gm-test'}
        mock_geomark.return_value.fetch_geomark_metadata.return_value = {
            'geometryType': 'Polygon',
            'centroidX': -128.1,
            'centroidY': 54.7,
            'numParts': 1,
            'numVertices': 13,
            'area': 5000000,
            'length': 12500,
            'minimumClearance': 0.0004,
            'isValid': True,
            'isSimple': True,
            'isRobust': False,
        }

        checks = SpatialBundleService.process_document_group(
            docs, name='b', blocking=False)['validation_checks']

        assert checks['numParts'] == 1
        assert checks['numVertices'] == 13
        assert checks['area'] == 5000000
        assert checks['length'] == 12500
        assert checks['minimumClearance'] == 0.0004
        assert checks['isValid'] is True
        assert checks['isSimple'] is True
        assert checks['isRobust'] is False
        assert checks['centroidX'] == -128.1

    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_geomark_response_without_id_is_not_marked_valid(
        self, _makedirs, _getsize, _exists, mock_db, mock_upload_helper, mock_geomark
    ):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        mock_geomark.return_value.send_spatial_file_to_geomark.return_value = {
            'url': 'https://example/gm-test',
        }

        result = SpatialBundleService.process_document_group(docs, name='b', blocking=False)

        assert result['validation_status'] == VALIDATION_STATUS_UNABLE_TO_VALIDATE
        assert result['validation_error'] == TEMPORARY_FAILURE_MESSAGE
        assert result['validation_checks']['temporary_failure'] is True
        mock_geomark.return_value.fetch_geomark_metadata.assert_not_called()

    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_processing_failure_does_not_expose_exception_details(
        self, _makedirs, _exists, mock_db, mock_upload_helper
    ):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        mock_upload_helper.zip_spatial_files.side_effect = RuntimeError(
            'database password=/secret/private')

        result = SpatialBundleService.process_document_group(docs, name='b', blocking=False)

        assert result['validation_status'] == VALIDATION_STATUS_UNABLE_TO_VALIDATE
        assert result['validation_error'] == 'Unable to process spatial file.'
        assert 'password' not in result['validation_error']
        assert 'temporary_failure' not in result['validation_checks']

    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_blocking_processing_failure_does_not_persist(self, _makedirs, _exists, mock_db,
                                                          mock_upload_helper):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        mock_upload_helper.zip_spatial_files.side_effect = RuntimeError('disk full')

        with pytest.raises(BadRequest):
            SpatialBundleService.process_document_group(docs, name='b', blocking=True)

        mock_db.session.commit.assert_not_called()

    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_invalid_geometry_is_not_marked_valid(
        self, _makedirs, _getsize, _exists, mock_db, mock_upload_helper, mock_geomark
    ):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        mock_geomark.return_value.send_spatial_file_to_geomark.return_value = {'id': 'gm-test'}
        mock_geomark.return_value.fetch_geomark_metadata.return_value = {
            'isValid': False,
            'validationError': 'Self-intersection',
            'area': 1,
        }

        result = SpatialBundleService.process_document_group(docs, name='b', blocking=False)

        assert result['validation_status'] == VALIDATION_STATUS_INVALID
        assert result['validation_error'] == 'Self-intersection'

    @staticmethod
    def _bundled_docs(geomark_id='gm-existing', error=None):
        bundle = SimpleNamespace(
            name='boundary',
            geomark_id=geomark_id,
            error=error,
            bundle_guid='bundle-guid',
            update_user=None,
        )
        docs = [_doc(f'boundary.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        for doc in docs:
            doc.document_bundle_guid = bundle.bundle_guid
            doc.document_bundle = bundle
        return bundle, docs

    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_already_bundled_group_is_revalidated_by_geomark(
        self, _makedirs, _getsize, _exists, mock_db, mock_upload_helper, mock_geomark
    ):
        bundle, docs = self._bundled_docs()
        mock_geomark.return_value.send_spatial_file_to_geomark.return_value = {'id': 'gm-fresh'}
        mock_geomark.return_value.fetch_geomark_metadata.return_value = {
            'area': 100,
            'isValid': True,
        }

        results = SpatialBundleService.process_all_spatial_documents(docs, blocking=False)

        mock_geomark.return_value.send_spatial_file_to_geomark.assert_called_once()
        assert len(results) == 1
        assert results[0]['validation_status'] == VALIDATION_STATUS_VALID
        assert results[0]['geomark_id'] == 'gm-fresh'
        # The bundle is updated in place rather than duplicated.
        assert results[0]['docman_bundle_guid'] == 'bundle-guid'
        assert bundle.geomark_id == 'gm-fresh'

    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_failed_revalidation_clears_the_stored_geomark(
        self, _makedirs, _getsize, _exists, mock_db, mock_upload_helper, mock_geomark
    ):
        bundle, docs = self._bundled_docs()
        mock_geomark.return_value.send_spatial_file_to_geomark.return_value = {
            'error': 'Geomark must intersect the Province of British Columbia',
        }

        results = SpatialBundleService.process_all_spatial_documents(docs, blocking=False)

        assert results[0]['validation_status'] == VALIDATION_STATUS_INVALID
        assert results[0]['geomark_id'] is None
        assert results[0]['docman_bundle_guid'] == 'bundle-guid'
        assert bundle.geomark_id is None
        assert bundle.error == 'Geomark must intersect the Province of British Columbia'

    @pytest.mark.parametrize('geomark_response', [
        {'id': 'gm-test'},
        {'error': 'Geomark must intersect the Province of British Columbia'},
        {},
        None,
    ])
    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_every_outcome_carries_a_validation_status(
        self, _makedirs, _getsize, _exists, mock_db, mock_upload_helper, mock_geomark,
        geomark_response
    ):
        """Core rejects a bundle POST without one, so no path may leave it unset."""
        mock_geomark.return_value.send_spatial_file_to_geomark.return_value = geomark_response
        mock_geomark.return_value.fetch_geomark_metadata.return_value = {}
        groups = [
            [_doc(f'complete.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')],
            [_doc('incomplete.shp'), _doc('incomplete.shx')],
            [_doc('area.kml')],
        ]

        results = SpatialBundleService.process_all_spatial_documents(
            [doc for group in groups for doc in group], blocking=False)

        assert len(results) == 3
        assert all(
            result['validation_status'] in (
                VALIDATION_STATUS_VALID,
                VALIDATION_STATUS_INVALID,
                VALIDATION_STATUS_UNABLE_TO_VALIDATE,
            ) and result.get('docman_bundle_guid')
            for result in results
        )

    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_geomark_bc_error_maps_to_invalid(
        self, _makedirs, _getsize, _exists, mock_db, mock_upload_helper, mock_geomark
    ):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        mock_geomark.return_value.send_spatial_file_to_geomark.return_value = {
            'error': 'Geomark must intersect the Province of British Columbia',
        }

        result = SpatialBundleService.process_document_group(docs, name='b', blocking=False)

        assert result['validation_status'] == VALIDATION_STATUS_INVALID
        assert result['validation_checks']['in_bc'] is False
        assert result['validation_error'] == (
            'Geomark must intersect the Province of British Columbia')

    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_non_albers_projection_is_a_warning(
        self, _makedirs, _getsize, _exists, _mock_db, _mock_upload, mock_geomark
    ):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        mock_geomark.return_value.send_spatial_file_to_geomark.return_value = {
            'id': 'gm-utm',
            'srid': '32610',
            'source_srid': '32610',
            'source_bc_albers': False,
        }
        mock_geomark.return_value.fetch_geomark_metadata.return_value = {
            'area': 100,
            'isValid': True,
        }

        result = SpatialBundleService.process_document_group(docs, blocking=False)

        assert result['validation_status'] == VALIDATION_STATUS_VALID
        assert result['validation_checks']['bc_albers'] is False
        assert result['validation_checks']['warnings'] == [
            'BC Albers (EPSG:3005) is preferred; this file uses EPSG:32610.'
        ]

    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_zero_total_area_is_blocking(
        self, _makedirs, _getsize, _exists, _mock_db, _mock_upload, mock_geomark
    ):
        docs = [_doc(f'line.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        mock_geomark.return_value.send_spatial_file_to_geomark.return_value = {'id': 'gm-line'}
        mock_geomark.return_value.fetch_geomark_metadata.return_value = {
            'geometryType': 'LineString',
            'area': 0,
            'isValid': True,
        }

        result = SpatialBundleService.process_document_group(docs, blocking=False)

        assert result['validation_status'] == VALIDATION_STATUS_INVALID
        assert result['validation_checks']['total_area_gt_0'] is False
        assert result['validation_error'] == 'Total geometry area must be greater than 0.'

    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_noncritical_geometry_quality_checks_are_warnings(
        self, _makedirs, _getsize, _exists, _mock_db, _mock_upload, mock_geomark
    ):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        mock_geomark.return_value.send_spatial_file_to_geomark.return_value = {'id': 'gm-test'}
        mock_geomark.return_value.fetch_geomark_metadata.return_value = {
            'area': 100,
            'isValid': True,
            'isSimple': False,
            'isRobust': False,
        }

        result = SpatialBundleService.process_document_group(docs, blocking=False)

        assert result['validation_status'] == VALIDATION_STATUS_VALID
        assert result['validation_checks']['warnings'] == [
            'Geometry is not simple.',
            'Geometry is not robust.',
        ]

    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_missing_area_or_validity_is_unable_to_validate(
        self, _makedirs, _getsize, _exists, _mock_db, _mock_upload, mock_geomark
    ):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        mock_geomark.return_value.send_spatial_file_to_geomark.return_value = {'id': 'gm-test'}
        mock_geomark.return_value.fetch_geomark_metadata.return_value = {'area': 10}

        result = SpatialBundleService.process_document_group(docs, blocking=False)

        assert result['validation_status'] == VALIDATION_STATUS_UNABLE_TO_VALIDATE
        assert result['validation_checks']['total_area_gt_0'] is None
        assert result['validation_checks']['temporary_failure'] is True

    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_metadata_fetch_failure_asks_the_user_to_try_again(
        self, _makedirs, _getsize, _exists, _mock_db, _mock_upload, mock_geomark
    ):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        mock_geomark.return_value.send_spatial_file_to_geomark.return_value = {'id': 'gm-test'}
        mock_geomark.return_value.fetch_geomark_metadata.return_value = None

        result = SpatialBundleService.process_document_group(docs, blocking=False)

        assert result['validation_status'] == VALIDATION_STATUS_UNABLE_TO_VALIDATE
        assert result['validation_error'] == TEMPORARY_FAILURE_MESSAGE
        assert result['validation_checks']['temporary_failure'] is True
        assert result['geomark_id'] == 'gm-test'

    @pytest.mark.parametrize('geomark_side_effect', [
        {'return_value': {'error': 'Geomark service returned status code: 504',
                          'temporary_failure': True}},
        {'side_effect': requests.Timeout('read timed out')},
    ])
    @patch('app.docman.utils.spatial_bundle_service.GeomarkHelper')
    @patch('app.docman.utils.spatial_bundle_service.DocumentUploadHelper')
    @patch('app.docman.utils.spatial_bundle_service.db')
    @patch('app.docman.utils.spatial_bundle_service.os.path.exists', return_value=True)
    @patch('app.docman.utils.spatial_bundle_service.os.path.getsize', return_value=100)
    @patch('app.docman.utils.spatial_bundle_service.os.makedirs')
    def test_geomark_outage_is_not_reported_as_invalid(
        self, _makedirs, _getsize, _exists, _mock_db, _mock_upload, mock_geomark,
        geomark_side_effect
    ):
        docs = [_doc(f'b.{ext}') for ext in ('shp', 'shx', 'dbf', 'prj')]
        mock_geomark.return_value.send_spatial_file_to_geomark.configure_mock(
            **geomark_side_effect)

        result = SpatialBundleService.process_document_group(docs, blocking=False)

        assert result['validation_status'] == VALIDATION_STATUS_UNABLE_TO_VALIDATE
        assert result['validation_error'] == TEMPORARY_FAILURE_MESSAGE
        assert result['validation_checks']['temporary_failure'] is True
