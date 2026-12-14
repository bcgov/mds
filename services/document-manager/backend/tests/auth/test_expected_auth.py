from types import SimpleNamespace
from unittest import mock

import pytest
from app.docman.resources import document as document_module
from app.docman.resources.document import (
    DocumentListResource,
    DocumentResource,
    check_upload_authorization,
)
from app.docman.resources.document_upload_resource import DocumentUploadResource
<<<<<<< HEAD

<<<<<<< HEAD
from app.docman.resources.document_version_list_resource import (
    DocumentVersionListResource,
)

=======
from app.docman.resources.document_version_list_resource import (
    DocumentVersionListResource,
)

>>>>>>> 01e5e14e6 (MDS-7090 Upgrade docman to Flask 3.1 and fix test suite)
=======
from app.docman.resources.document_version_list_resource import (
    DocumentVersionListResource,
)
>>>>>>> c3f776ab4 (Removed logging check from auth test)
from app.docman.resources.document_version_resource import DocumentVersionResource
from app.docman.resources.tusd_hooks import TusdHooks
from app.utils.access_decorators import DOCUMENT_UPLOAD_ROLES, VIEW_ALL


@pytest.mark.parametrize("resource,method,expected_roles",
                         [(DocumentListResource, "get", []),
                          (DocumentVersionListResource,
                           "post", DOCUMENT_UPLOAD_ROLES),
                          (DocumentVersionResource,
                           "post", DOCUMENT_UPLOAD_ROLES),
                          (TusdHooks, "post", DOCUMENT_UPLOAD_ROLES),
                          (DocumentResource.DocumentZipResource,
                           "post", DOCUMENT_UPLOAD_ROLES + [VIEW_ALL])])
def test_endpoint_auth(resource, method, expected_roles):
    endpoint = getattr(resource, method, None)
    assert endpoint != None, '{0} does not have a {1} method.'.format(
        resource, method.upper())

    assigned_roles = getattr(endpoint, "required_roles", [])
    assert set(expected_roles) == set(
        assigned_roles
    ), "For the {0} {1} method, expected the authorization flags {2}, but had {3} instead.".format(
        resource.__name__, method.upper(), expected_roles, assigned_roles)


class AuthChecked(Exception):
    pass


# These endpoints check roles at runtime via check_upload_authorization (so MineSpace
# access request uploads can bypass it) instead of a @requires_any_of decorator.
@pytest.mark.parametrize("resource,method,path,call_kwargs,expected_check_kwargs", [
    (DocumentListResource, "post", "/documents?folder=mines/abc", {},
     {"folder_path": "mines/abc"}),
    (DocumentResource, "patch", "/documents/doc-guid", {"document_guid": "doc-guid"},
     {"document_guid": "doc-guid"}),
    (DocumentResource, "head", "/documents/doc-guid", {"document_guid": "doc-guid"},
     {"document_guid": "doc-guid"}),
    (DocumentUploadResource, "patch", "/documents/doc-guid/complete-upload",
     {"document_guid": "doc-guid"}, {"document_guid": "doc-guid"}),
])
def test_upload_endpoints_check_authorization_first(
        test_client, resource, method, path, call_kwargs, expected_check_kwargs):
    module = resource.__module__
    with test_client.application.test_request_context(path, method=method.upper()), \
            mock.patch(f'{module}.check_upload_authorization', side_effect=AuthChecked) as check:
        with pytest.raises(AuthChecked):
            getattr(resource(), method)(**call_kwargs)

    check.assert_called_once_with(**expected_check_kwargs)


class TestCheckUploadAuthorization:
    @pytest.fixture
    def requires_any_of(self):
        with mock.patch.object(document_module, 'requires_any_of') as patched:
            yield patched

    def _document(self, path):
        return mock.patch.object(document_module.Document, 'find_by_document_guid',
                                 return_value=SimpleNamespace(full_storage_path=path))

    def test_requires_upload_roles_for_regular_folder(self, requires_any_of):
        check_upload_authorization(folder_path='mines/abc/documents')

        requires_any_of.assert_called_once_with(DOCUMENT_UPLOAD_ROLES)
        requires_any_of.return_value.return_value.assert_called_once_with()

    def test_requires_upload_roles_when_no_folder_or_document(self, requires_any_of):
        check_upload_authorization()

        requires_any_of.assert_called_once_with(DOCUMENT_UPLOAD_ROLES)

    def test_skips_roles_for_access_request_folder(self, requires_any_of):
        check_upload_authorization(folder_path='minespace_access_requests/abc')

        requires_any_of.assert_not_called()

    def test_requires_upload_roles_for_regular_document(self, requires_any_of):
        with self._document('mds-files/mines/abc/file.pdf'):
            check_upload_authorization(document_guid='doc-guid')

        requires_any_of.assert_called_once_with(DOCUMENT_UPLOAD_ROLES)

    def test_skips_roles_for_access_request_document(self, requires_any_of):
        with self._document('mds-files/minespace_access_requests/abc/file.pdf'):
            check_upload_authorization(document_guid='doc-guid')

        requires_any_of.assert_not_called()

    def test_requires_upload_roles_for_unknown_document(self, requires_any_of):
        with mock.patch.object(document_module.Document, 'find_by_document_guid', return_value=None):
            check_upload_authorization(document_guid='missing')

        requires_any_of.assert_called_once_with(DOCUMENT_UPLOAD_ROLES)


def test_escaping_auth_error_returns_401_not_500(test_client):
    from app.extensions import jwt as test_jwt
    from tests.constants import BASE_AUTH_CLAIMS, TOKEN_HEADER

    token = test_jwt.create_jwt({**BASE_AUTH_CLAIMS, 'iss': 'https://oidc.gov.bc.ca/auth'}, TOKEN_HEADER)

    response = test_client.get('/documents/some-guid', headers={'Authorization': f'Bearer {token}'})

    assert response.status_code == 401
