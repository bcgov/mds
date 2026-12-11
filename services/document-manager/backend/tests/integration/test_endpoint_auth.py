"""HTTP-level auth tests: every request goes through routing, the auth decorators, JWT validation and the error handlers."""
import base64
import json
import time
import uuid
from datetime import datetime
from unittest import mock

import pytest

from app.docman.models.document_version import DocumentVersion
from app.extensions import jwt as _jwt
from app.utils import access_decorators
from app.utils.access_decorators import DOCUMENT_UPLOAD_ROLES, EDIT_PERMIT, GIS, MINESPACE_PROPONENT, VIEW_ALL
from app.utils.include.user_info import User
from tests.constants import BASE_AUTH_CLAIMS, FULL_AUTH_CLAIMS, TOKEN_HEADER
from tests.factories import DocumentFactory

ALL_ROLES = sorted({value for name, value in vars(access_decorators).items()
                    if name.isupper() and isinstance(value, str)})
VIEW_ROLES = [VIEW_ALL, MINESPACE_PROPONENT, GIS]
GUID = str(uuid.uuid4())
VERSION_GUID = str(uuid.uuid4())

# (method, url, roles allowed by the endpoint's requires_any_of / requires_role_* decorator)
DECORATED_ENDPOINTS = [
    ('get', f'/documents/{GUID}', VIEW_ROLES),
    ('post', '/documents/zip', DOCUMENT_UPLOAD_ROLES + [VIEW_ALL]),
    ('patch', '/documents/complete-bundle', DOCUMENT_UPLOAD_ROLES),
    ('post', '/documents/spatial-bundles', DOCUMENT_UPLOAD_ROLES),
    ('post', f'/documents/{GUID}/versions', DOCUMENT_UPLOAD_ROLES),
    ('get', f'/documents/{GUID}/versions/{VERSION_GUID}', VIEW_ROLES),
    ('post', f'/documents/{GUID}/versions/{VERSION_GUID}', DOCUMENT_UPLOAD_ROLES),
    ('delete', f'/documents/{GUID}/versions/{VERSION_GUID}', DOCUMENT_UPLOAD_ROLES),
    ('post', '/tusd-hooks', DOCUMENT_UPLOAD_ROLES),
    ('get', '/import-now-submission-documents', [VIEW_ALL]),
    ('post', '/import-now-submission-documents', [EDIT_PERMIT]),
]

# Upload endpoints that call check_upload_authorization inline, so MineSpace access requests can skip the role check
INLINE_AUTH_ENDPOINTS = [
    ('post', '/documents'),
    ('head', f'/documents/{GUID}'),
    ('patch', f'/documents/{GUID}'),
    ('patch', f'/documents/{GUID}/complete-upload'),
]

# Routes that intentionally have no role check. Adding a route here is a security decision.
PUBLIC_ROUTES = {
    ('GET', '/'),
    ('GET', '/health'),
    ('GET', '/swagger.json'),
    ('GET', '/documents'),  # Download, authorized by a short-lived download token issued by core-api
    ('OPTIONS', '/documents/<string:document_guid>'),  # tus/CORS preflight
    ('GET', '/documents/<string:document_guid>/upload-status'),
    ('GET', '/documents/zip/<task_id>'),
}
INLINE_AUTH_ROUTES = {
    ('POST', '/documents'),
    ('HEAD', '/documents/<string:document_guid>'),
    ('PATCH', '/documents/<string:document_guid>'),
    ('PATCH', '/documents/<string:document_guid>/complete-upload'),
}

# A token that fails validation is rejected with 401 or 403 depending on where the AuthError is raised.
# requires_any_of turns signature/expiry failures into 403 Forbidden.
REJECTED = (401, 403)


def _bearer(token):
    return {'Authorization': f'Bearer {token}'}


def _token(roles, **claims):
    return _jwt.create_jwt({**FULL_AUTH_CLAIMS, 'client_roles': roles, **claims}, TOKEN_HEADER)


def _tampered(roles):
    """Valid signature from a role-less token, with the payload swapped for one granting the given roles."""
    header, _, signature = _token([]).split('.')
    payload = base64.urlsafe_b64encode(json.dumps({**FULL_AUTH_CLAIMS, 'client_roles': roles}).encode())
    return f"{header}.{payload.rstrip(b'=').decode()}.{signature}"


def _unsigned(roles):
    def b64(data):
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b'=').decode()

    header = {'alg': 'none', 'typ': 'JWT', 'kid': TOKEN_HEADER['kid']}
    return f"{b64(header)}.{b64({**FULL_AUTH_CLAIMS, 'client_roles': roles})}."


def _send(client, method, url, headers=None, **kwargs):
    return getattr(client, method)(url, headers=headers or {}, **kwargs)


def _endpoint_id(endpoint):
    return f'{endpoint[0].upper()} {endpoint[1]}'


@pytest.fixture(autouse=True)
def no_background_tasks():
    """Keep authorized requests from reaching Celery."""
    with mock.patch('app.services.commands_helper.create_zip_task', return_value={}), \
            mock.patch('app.services.commands_helper.create_process_spatial_documents_task', return_value={}), \
            mock.patch('app.services.commands_helper.create_import_now_submission_documents', return_value={}):
        yield


def test_every_route_declares_its_auth(test_client):
    undeclared = []
    for rule in test_client.application.url_map.iter_rules():
        view = test_client.application.view_functions.get(rule.endpoint)
        resource = getattr(view, 'view_class', None)
        if resource is None or rule.endpoint.startswith('restx_doc'):
            continue

        for method in resource.methods:
            handler = getattr(resource, method.lower())
            route = (method, rule.rule)
            if not getattr(handler, 'required_roles', None) and route not in PUBLIC_ROUTES | INLINE_AUTH_ROUTES:
                undeclared.append(route)

    assert undeclared == [], 'Routes without a role check must be added to PUBLIC_ROUTES or INLINE_AUTH_ROUTES'


@pytest.mark.parametrize('endpoint', DECORATED_ENDPOINTS + [e + (DOCUMENT_UPLOAD_ROLES,) for e in INLINE_AUTH_ENDPOINTS],
                         ids=_endpoint_id)
class TestProtectedEndpoints:
    def test_missing_token_is_unauthorized(self, test_client, endpoint):
        method, url, _ = endpoint

        assert _send(test_client, method, url).status_code == 401

    @pytest.mark.parametrize('make_token', [
        _tampered,
        _unsigned,
        lambda roles: _token(roles, exp=int(time.time()) - 60),
        lambda roles: _token(roles, aud='another_audience'),
    ], ids=['tampered', 'alg-none', 'expired', 'wrong-audience'])
    def test_invalid_token_is_rejected(self, test_client, endpoint, make_token):
        method, url, _ = endpoint

        response = _send(test_client, method, url, _bearer(make_token(ALL_ROLES)))

        assert response.status_code in REJECTED

    def test_token_without_allowed_role_is_forbidden(self, test_client, endpoint):
        method, url, allowed = endpoint
        other_roles = [role for role in ALL_ROLES if role not in allowed]

        response = _send(test_client, method, url, _bearer(_token(other_roles)))

        assert response.status_code == 403

    def test_each_allowed_role_is_authorized(self, test_client, db_session, endpoint):
        method, url, allowed = endpoint

        for role in allowed:
            response = _send(test_client, method, url, _bearer(_token([role])))
            assert response.status_code not in REJECTED, f'{role}: {response.status_code} {response.json}'


@pytest.mark.parametrize('authorization', ['Bearer not-a-jwt', 'Basic dXNlcjpwYXNz', 'Bearer'])
def test_malformed_authorization_header_is_unauthorized(test_client, authorization):
    response = test_client.get(f'/documents/{GUID}', headers={'Authorization': authorization})

    assert response.status_code == 401


@pytest.mark.parametrize('claims', [{'iss': None}, {'iss': 'https://idp.example.com', 'aud': None}])
def test_token_missing_issuer_or_audience_is_unauthorized(test_client, claims):
    token = _jwt.create_jwt({**BASE_AUTH_CLAIMS, **claims}, TOKEN_HEADER)

    response = test_client.get(f'/documents/{GUID}', headers=_bearer(token))

    assert response.status_code == 401


def test_authorized_request_returns_document(test_client, db_session):
    document = DocumentFactory(file_display_name='report.pdf')

    response = test_client.get(f'/documents/{document.document_guid}', headers=_bearer(_token([VIEW_ALL])))

    assert response.status_code == 200
    assert response.json['document_guid'] == str(document.document_guid)
    assert response.json['file_display_name'] == 'report.pdf'


class TestMinespaceAccessRequestUploads:
    ACCESS_REQUEST_FOLDER = 'minespace_access_requests'

    def _start_upload(self, client, folder, headers=None):
        return client.post('/documents', json={'folder': folder, 'filename': 'id.pdf'}, headers=headers or {})

    def test_user_without_roles_can_upload_to_access_request_folder(self, test_client):
        response = self._start_upload(test_client, self.ACCESS_REQUEST_FOLDER, _bearer(_token([])))

        assert response.status_code not in REJECTED

    def test_user_without_roles_cannot_upload_elsewhere(self, test_client):
        response = self._start_upload(test_client, 'mines/123/permits', _bearer(_token([])))

        assert response.status_code == 403

    def test_user_without_roles_can_continue_access_request_upload(self, test_client, db_session):
        document = DocumentFactory(path_root=f'/app/document_uploads/{self.ACCESS_REQUEST_FOLDER}')

        response = test_client.patch(f'/documents/{document.document_guid}', headers=_bearer(_token([])))

        assert response.status_code not in REJECTED

    def test_user_without_roles_cannot_continue_other_uploads(self, test_client, db_session):
        document = DocumentFactory(path_root='/app/document_uploads/mines/123')

        response = test_client.patch(f'/documents/{document.document_guid}', headers=_bearer(_token([])))

        assert response.status_code == 403

    @pytest.mark.xfail(strict=True, reason='Security gap: the access-request bypass skips token validation entirely, '
                                           'although core-api expects these users to be authenticated with BCeID')
    def test_access_request_upload_requires_a_valid_token(self, test_client):
        assert self._start_upload(test_client, self.ACCESS_REQUEST_FOLDER).status_code == 401

    @pytest.mark.xfail(strict=True, reason="Security gap: any folder containing 'minespace_access_requests' skips the "
                                           'role check, but core-api only ever sends exactly that folder')
    def test_only_the_access_request_folder_skips_the_role_check(self, test_client):
        folder = f'mines/123/{self.ACCESS_REQUEST_FOLDER}'

        assert self._start_upload(test_client, folder, _bearer(_token([]))).status_code == 403


class TestDocumentVersionOwnership:
    OWNER = 'idir\\test-user'  # realm from client_roles + preferred_username

    @pytest.fixture
    def pending_version(self, db_session):
        def create(created_by, document=None):
            document = document or DocumentFactory()
            version = DocumentVersion(
                id=uuid.uuid4(),
                document_guid=document.document_guid,
                created_by=created_by,
                created_date=datetime.utcnow(),
                file_display_name='replacement.pdf',
            )
            db_session.add(version)
            db_session.flush()
            return document, version

        return create

    @pytest.fixture
    def send_as_user(self, test_client, monkeypatch):
        """Send a request where the username comes from the token instead of the test-mode dummy user.

        Test data must be created first, as the audit columns need a request context once test mode is off."""
        def send(method, document, version):
            monkeypatch.setattr(User, '_test_mode', False)
            url = f'/documents/{document.document_guid}/versions/{version.id}'
            with mock.patch('app.docman.resources.document_version_resource.ObjectStoreStorageService') as storage:
                response = _send(test_client, method, url, _bearer(_token(['idir', *DOCUMENT_UPLOAD_ROLES])))
            monkeypatch.setattr(User, '_test_mode', True)
            return response, storage

        return send

    def test_uploader_can_discard_their_replacement(self, pending_version, send_as_user):
        document, version = pending_version(self.OWNER)

        response, storage = send_as_user('delete', document, version)

        assert response.status_code == 204
        storage.return_value.delete_file.assert_called_once()
        assert DocumentVersion.find_by_id(version.id) is None

    @pytest.mark.parametrize('method', ['delete', 'post'])
    def test_other_users_cannot_change_a_replacement(self, pending_version, send_as_user, method):
        document, version = pending_version('idir\\someone-else')

        response, storage = send_as_user(method, document, version)

        assert response.status_code == 403
        storage.assert_not_called()
        assert DocumentVersion.find_by_id(version.id) is not None

    def test_version_must_belong_to_the_document(self, pending_version, send_as_user):
        _, version = pending_version(self.OWNER)
        other_document = DocumentFactory()

        response, _ = send_as_user('delete', other_document, version)

        assert response.status_code == 400
        assert DocumentVersion.find_by_id(version.id) is not None
