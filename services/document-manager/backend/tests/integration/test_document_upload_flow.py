"""End-to-end tus upload through the API with tusd mocked: start, resume, upload in chunks, then download."""
import base64
import uuid
from unittest import mock

import pytest
import requests

from app.config import Config
from app.constants import (DOWNLOAD_TOKEN, FILE_UPLOAD_EXPIRY, FILE_UPLOAD_OFFSET, FILE_UPLOAD_PATH,
                           FILE_UPLOAD_SIZE, OBJECT_STORE_PATH, OBJECT_STORE_UPLOAD_RESOURCE)
from app.docman.models.document import Document
from app.extensions import cache

CONTENT = b'0123456789' * 3
TUSD_URL = 'http://tusd.local/files/'
TUSD_UPLOAD_ID = 'abc123+multipart-id'
UPLOAD_CACHE_KEYS = [FILE_UPLOAD_EXPIRY, FILE_UPLOAD_SIZE, FILE_UPLOAD_OFFSET, FILE_UPLOAD_PATH,
                     OBJECT_STORE_PATH, OBJECT_STORE_UPLOAD_RESOURCE]


def _tusd_response(status, **headers):
    response = requests.Response()
    response.status_code = status
    response.headers.update(headers)
    response.request = requests.Request('GET', TUSD_URL).prepare()
    return response


@pytest.fixture
def tusd(monkeypatch):
    monkeypatch.setattr(Config, 'OBJECT_STORE_ENABLED', True)
    monkeypatch.setattr(Config, 'TUSD_URL', TUSD_URL)
    with mock.patch('requests.post', return_value=_tusd_response(201, Location=f'{TUSD_URL}{TUSD_UPLOAD_ID}')) as post, \
            mock.patch('requests.patch', return_value=_tusd_response(204)) as patch, \
            mock.patch('requests.head', return_value=_tusd_response(200)) as head:
        yield mock.Mock(post=post, patch=patch, head=head)


@pytest.fixture
def start_upload(test_client, auth_headers, tusd):
    def start(folder='mines/123/permits', filename='permit.pdf'):
        metadata = f"filename {base64.b64encode(filename.encode()).decode()}"
        headers = {
            **auth_headers['full_auth_header'],
            'Tus-Resumable': '1.0.0',
            'Upload-Length': str(len(CONTENT)),
            'Upload-Metadata': metadata,
        }
        return test_client.post('/documents', json={'folder': folder, 'pretty_folder': 'Mine/Permits',
                                                    'filename': filename}, headers=headers)

    return start


def _upload_chunk(client, auth_headers, document_guid, offset, chunk):
    headers = {**auth_headers['full_auth_header'], 'Tus-Resumable': '1.0.0', 'Upload-Offset': str(offset),
               'Content-Type': 'application/offset+octet-stream'}
    return client.patch(f'/documents/{document_guid}', data=chunk, headers=headers)


def test_upload_document_in_chunks(test_client, db_session, auth_headers, tusd, start_upload):
    response = start_upload()

    assert response.status_code == 201
    document_guid = response.json['document_manager_guid']
    assert response.headers['Location'].endswith(f'/documents/{document_guid}')
    assert response.headers['Upload-Offset'] == '0'

    tusd_metadata = tusd.post.call_args.kwargs['headers']['Upload-Metadata']
    assert f"doc_guid {base64.b64encode(document_guid.encode()).decode()}" in tusd_metadata

    document = Document.find_by_document_guid(document_guid)
    assert document.file_display_name == 'permit.pdf'
    assert document.object_store_path == f'{Config.S3_PREFIX}abc123'
    assert document.upload_completed_date is None
    assert cache.get(OBJECT_STORE_UPLOAD_RESOURCE(document_guid)) == TUSD_UPLOAD_ID

    # The client resumes by asking where the upload got to
    head = test_client.head(f'/documents/{document_guid}', headers=auth_headers['full_auth_header'])
    assert head.status_code == 200
    assert head.headers['Upload-Offset'] == '0'
    assert head.headers['Upload-Length'] == str(len(CONTENT))
    assert tusd.head.call_args.kwargs['url'] == f'{TUSD_URL}{TUSD_UPLOAD_ID}'

    first = _upload_chunk(test_client, auth_headers, document_guid, 0, CONTENT[:20])
    assert first.status_code == 204
    assert first.headers['Upload-Offset'] == '20'
    assert cache.get(FILE_UPLOAD_OFFSET(document_guid)) == 20
    assert Document.find_by_document_guid(document_guid).upload_completed_date is None

    last = _upload_chunk(test_client, auth_headers, document_guid, 20, CONTENT[20:])
    assert last.status_code == 204
    assert last.headers['Upload-Offset'] == str(len(CONTENT))
    assert [c.kwargs['data'] for c in tusd.patch.call_args_list] == [CONTENT[:20], CONTENT[20:]]

    assert Document.find_by_document_guid(document_guid).upload_completed_date is not None
    assert all(cache.get(key(document_guid)) is None for key in UPLOAD_CACHE_KEYS)


@pytest.mark.parametrize('offset, chunk, status', [
    (5, CONTENT[:10], 409),  # client and server disagree on how much has been uploaded
    (0, CONTENT + b'extra', 409),  # more data than the declared Upload-Length
])
def test_rejects_inconsistent_chunks(test_client, db_session, auth_headers, tusd, start_upload, offset, chunk, status):
    document_guid = start_upload().json['document_manager_guid']

    response = _upload_chunk(test_client, auth_headers, document_guid, offset, chunk)

    assert response.status_code == status
    tusd.patch.assert_not_called()
    assert cache.get(FILE_UPLOAD_OFFSET(document_guid)) == 0


def test_failed_chunk_keeps_the_upload_resumable(test_client, db_session, auth_headers, tusd, start_upload):
    document_guid = start_upload().json['document_manager_guid']
    tusd.patch.return_value = _tusd_response(500)

    response = _upload_chunk(test_client, auth_headers, document_guid, 0, CONTENT[:10])

    assert response.status_code == 502
    assert cache.get(FILE_UPLOAD_OFFSET(document_guid)) == 0


def test_tusd_failure_does_not_create_a_document(test_client, db_session, tusd, start_upload):
    tusd.post.return_value = _tusd_response(500)
    documents_before = Document.query.count()

    response = start_upload()

    assert response.status_code == 502
    assert Document.query.count() == documents_before


@pytest.mark.parametrize('filename', ['malware.exe', 'script.js'])
def test_forbidden_file_types_are_rejected(db_session, tusd, start_upload, filename):
    response = start_upload(filename=filename)

    assert response.status_code == 400
    tusd.post.assert_not_called()


def test_patch_for_unknown_upload_is_not_found(test_client, auth_headers, tusd):
    response = _upload_chunk(test_client, auth_headers, str(uuid.uuid4()), 0, CONTENT)

    assert response.status_code == 404


class TestDownload:
    def test_download_token_streams_the_document(self, test_client, db_session, tusd, start_upload):
        document_guid = start_upload().json['document_manager_guid']
        token = str(uuid.uuid4())
        cache.set(DOWNLOAD_TOKEN(token), document_guid)

        with mock.patch('app.docman.resources.document.ObjectStoreStorageService') as storage:
            storage.return_value.download_file.return_value = ('file', 200)
            response = test_client.get(f'/documents?token={token}')

        assert response.status_code == 200
        download = storage.return_value.download_file.call_args.kwargs
        assert download['path'] == f'{Config.S3_PREFIX}abc123'
        assert download['as_attachment'] is False  # PDFs open in the browser

    @pytest.mark.parametrize('token', ['', str(uuid.uuid4())])
    def test_unknown_token_is_rejected(self, test_client, token):
        assert test_client.get(f'/documents?token={token}').status_code == 400
