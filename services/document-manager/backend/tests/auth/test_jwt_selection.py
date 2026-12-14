from unittest import mock

import pytest
from flask import Flask
from jose import jwt as jose_jwt

from app import extensions
from app.extensions import get_jwt_by_audience, getJwtManager
from app.flask_jwt_oidc_local import AuthError
from tests.constants import BASE_AUTH_CLAIMS, TOKEN_HEADER

TEST_ISSUER = 'test_issuer'


def _token(**claims):
    # Signature is irrelevant: manager selection only reads unverified claims
    return jose_jwt.encode({**BASE_AUTH_CLAIMS, **claims}, 'secret', algorithm='HS256', headers=TOKEN_HEADER)


@pytest.fixture
def select_for():
    app = Flask(__name__)

    def select(authorization):
        with app.test_request_context(headers={'Authorization': authorization}):
            return getJwtManager()

    with mock.patch.object(extensions.test_config, 'JWT_OIDC_TEST_ISSUER', TEST_ISSUER):
        yield select


@pytest.fixture
def audiences(monkeypatch):
    monkeypatch.setenv('JWT_OIDC_AUDIENCE', 'mds-public-client')
    monkeypatch.setenv('JWT_OIDC_AUDIENCE_CORE_INTERNAL', 'mds-core-api-internal')
    monkeypatch.setenv('JWT_OIDC_AUDIENCE_CYPRESS', 'account')


def test_selects_test_manager_for_test_issuer(select_for):
    assert select_for(f'Bearer {_token(iss=TEST_ISSUER)}') is extensions.jwt


@pytest.mark.parametrize('issuer', ['', 'test', '_issuer'])
def test_test_manager_requires_exact_issuer(select_for, audiences, issuer):
    with pytest.raises(AuthError) as exc_info:
        select_for(f"Bearer {_token(iss=issuer, aud='unknown')}")

    assert exc_info.value.status_code == 401


@pytest.mark.parametrize('aud, expected', [
    ('mds-public-client', 'jwt_main'),
    ('mds-core-api-internal', 'jwt_core_internal'),
    ('account', 'jwt_cypress'),
    (['account', 'mds-core-api-internal'], 'jwt_core_internal'),
])
def test_selects_manager_by_audience(select_for, audiences, aud, expected):
    issuer = 'https://loginproxy.gov.bc.ca/auth/realms/standard'

    assert select_for(f'Bearer {_token(iss=issuer, aud=aud)}') is getattr(extensions, expected)


def test_rejects_unknown_audience(select_for, audiences):
    with pytest.raises(AuthError) as exc_info:
        select_for(f"Bearer {_token(iss='https://idp.example.com', aud='someone-else')}")

    assert 'Unknown Issuer' in exc_info.value.error['description']


def test_rejects_legacy_issuer(select_for):
    with pytest.raises(AuthError) as exc_info:
        select_for(f"Bearer {_token(iss='https://oidc.gov.bc.ca/auth/realms/mds')}")

    assert 'no longer supported' in exc_info.value.error['description']


@pytest.mark.parametrize('claims', [{'iss': None}, {'aud': None}])
def test_rejects_token_missing_issuer_or_audience(select_for, audiences, claims):
    token = _token(**{'iss': 'https://idp.example.com', 'aud': 'someone-else', **claims})

    with pytest.raises(AuthError) as exc_info:
        select_for(f'Bearer {token}')

    assert exc_info.value.status_code == 401


def test_rejects_unparseable_token(select_for):
    with pytest.raises(AuthError) as exc_info:
        select_for('Bearer not-a-jwt')

    assert exc_info.value.status_code == 401


def test_audience_unset_in_environment_is_ignored(monkeypatch):
    for name in ('JWT_OIDC_AUDIENCE', 'JWT_OIDC_AUDIENCE_CORE_INTERNAL', 'JWT_OIDC_AUDIENCE_CYPRESS'):
        monkeypatch.delenv(name, raising=False)

    assert get_jwt_by_audience('mds-public-client') is None
