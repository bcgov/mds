from datetime import datetime, timezone
from unittest import mock

from app.docman.models.document import Document
from app.docman.resources.mms_archive_resource import mms_archive_document_guid

LISTING = [
    {'key': 'mms-archive/1234/', 'size': 0, 'etag': '', 'last_modified': datetime(2020, 1, 1, tzinfo=timezone.utc)},
    {
        'key': 'mms-archive/1234/reports/annual.pdf',
        'size': 10,
        'etag': 'abc',
        'last_modified': datetime(2020, 1, 2, tzinfo=timezone.utc),
    },
]


def _register(test_client, auth_headers, mine_no='1234'):
    with mock.patch(
            'app.docman.resources.mms_archive_resource.ObjectStoreStorageService.list_objects',
            return_value=iter(LISTING)), mock.patch(
                'app.docman.resources.mms_archive_resource.ObjectStoreStorageService.__init__',
                return_value=None):
        return test_client.post(f'/archive/mines/{mine_no}/documents', headers=auth_headers['full_auth_header'])


def test_register_creates_documents_idempotently(test_client, db_session, auth_headers):
    first = _register(test_client, auth_headers)
    second = _register(test_client, auth_headers)

    assert first.status_code == 200
    documents = first.json['documents']
    assert [d['path_display_name'] for d in documents] == ['reports/annual.pdf']
    guid = str(mms_archive_document_guid('mms-archive/1234/reports/annual.pdf'))
    assert documents[0]['document_guid'] == guid
    assert second.json['documents'][0]['document_guid'] == guid
    stored = Document.query.filter_by(document_guid=guid).all()
    assert len(stored) == 1
    assert stored[0].object_store_path == 'mms-archive/1234/reports/annual.pdf'
    assert stored[0].status == 'Success'


def test_register_rejects_path_like_mine_numbers(test_client, db_session, auth_headers):
    assert _register(test_client, auth_headers, mine_no='..%2Fsecret').status_code in (400, 404)
