import base64
import json
import time
from unittest import mock

import pytest
import rsa
from flask import Flask, g
from jose import jwt as jose_jwt

from app.config import TestConfig
from app.flask_jwt_oidc_local import AuthError, JwtManager
from tests.constants import BASE_AUTH_CLAIMS, TOKEN_HEADER

AUDIENCE = 'test_audience'
ISSUER = 'test_issuer'
KID = TOKEN_HEADER['kid']


def _manager(**overrides):
    options = dict(
        algorithms='RS256',
        audience=AUDIENCE,
        issuer=ISSUER,
        jwt_oidc_test_mode=True,
        jwt_oidc_test_keys=TestConfig.JWT_OIDC_TEST_KEYS,
        jwt_role_callback=TestConfig.JWT_ROLE_CALLBACK,
        jwt_oidc_test_private_key_pem=TestConfig.JWT_OIDC_TEST_PRIVATE_KEY_PEM,
    )
    options.update(overrides)
    return JwtManager(**options)


def _claims(**overrides):
    return {**BASE_AUTH_CLAIMS, 'iss': ISSUER, 'aud': AUDIENCE, **overrides}


def _token(claims=None, header=None, manager=None):
    return (manager or _manager()).create_jwt(claims or _claims(), header or TOKEN_HEADER)


def _b64(data):
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b'=').decode()


def _error_code(exc_info):
    return exc_info.value.error['code']


@pytest.fixture(scope='module')
def flask_app():
    return Flask(__name__)


@pytest.fixture
def request_with(flask_app):
    """Push a request context carrying the given bearer token (or raw Authorization header)."""
    contexts = []

    def push(token=None, authorization=None):
        if authorization is None and token is not None:
            authorization = f'Bearer {token}'
        headers = {'Authorization': authorization} if authorization is not None else {}
        ctx = flask_app.test_request_context(headers=headers)
        ctx.push()
        contexts.append(ctx)

    yield push

    for ctx in reversed(contexts):
        ctx.pop()


class TestGetTokenAuthHeader:
    def test_returns_bearer_token(self, request_with):
        request_with(authorization='Bearer abc.def.ghi')
        assert JwtManager.get_token_auth_header() == 'abc.def.ghi'

    def test_bearer_scheme_is_case_insensitive(self, request_with):
        request_with(authorization='bearer abc.def.ghi')
        assert JwtManager.get_token_auth_header() == 'abc.def.ghi'

    @pytest.mark.parametrize('authorization, code', [
        (None, 'authorization_header_missing'),
        ('Basic dXNlcjpwYXNz', 'invalid_header'),
        ('Bearer', 'invalid_header'),
        ('Bearer a b', 'invalid_header'),
    ])
    def test_rejects_malformed_header(self, request_with, authorization, code):
        request_with(authorization=authorization)

        with pytest.raises(AuthError) as exc_info:
            JwtManager.get_token_auth_header()

        assert _error_code(exc_info) == code
        assert exc_info.value.status_code == 401


class TestValidateToken:
    def test_valid_token_stores_payload_on_g(self, request_with):
        request_with()
        _manager()._validate_token(_token())

        assert g.jwt_oidc_token_info['aud'] == AUDIENCE
        assert g.jwt_oidc_token_info['iss'] == ISSUER

    def test_rejects_expired_token(self, request_with):
        request_with()
        token = _token(_claims(exp=int(time.time()) - 60))

        with pytest.raises(AuthError) as exc_info:
            _manager()._validate_token(token)

        assert _error_code(exc_info) == 'token_expired'

    @pytest.mark.parametrize('claims', [
        {'aud': 'some_other_audience'},
        {'iss': 'https://evil.example.com'},
    ])
    def test_rejects_wrong_audience_or_issuer(self, request_with, claims):
        request_with()

        with pytest.raises(AuthError) as exc_info:
            _manager()._validate_token(_token(_claims(**claims)))

        assert _error_code(exc_info) == 'invalid_claims'

    def test_rejects_token_with_tampered_payload(self, request_with):
        request_with()
        header, _, signature = _token().split('.')
        elevated = _b64(_claims(client_roles=['core_admin']))

        with pytest.raises(AuthError) as exc_info:
            _manager()._validate_token(f'{header}.{elevated}.{signature}')

        assert _error_code(exc_info) == 'invalid_header'

    def test_rejects_token_signed_with_another_key(self, request_with):
        request_with()
        _, foreign_key = rsa.newkeys(1024)
        forged = jose_jwt.encode(_claims(), foreign_key.save_pkcs1().decode(), headers=TOKEN_HEADER,
                                 algorithm='RS256')

        with pytest.raises(AuthError) as exc_info:
            _manager()._validate_token(forged)

        assert _error_code(exc_info) == 'invalid_header'

    def test_rejects_unsigned_alg_none_token(self, request_with):
        request_with()
        unsigned = f"{_b64({'alg': 'none', 'typ': 'JWT', 'kid': KID})}.{_b64(_claims())}."

        with pytest.raises(AuthError) as exc_info:
            _manager()._validate_token(unsigned)

        assert exc_info.value.status_code == 401

    def test_rejects_hs256_token(self, request_with):
        request_with()
        hs256 = jose_jwt.encode(_claims(), 'shared-secret', algorithm='HS256', headers={'kid': KID})

        with pytest.raises(AuthError) as exc_info:
            _manager()._validate_token(hs256)

        assert 'RS256' in exc_info.value.error['description']

    def test_rejects_token_without_kid(self, request_with):
        request_with()
        token = _token(header={'alg': 'RS256', 'typ': 'JWT'})

        with pytest.raises(AuthError) as exc_info:
            _manager()._validate_token(token)

        assert 'No KID' in exc_info.value.error['description']

    def test_rejects_token_with_unknown_kid(self, request_with):
        request_with()
        token = _token(header={**TOKEN_HEADER, 'kid': 'unknown-kid'})

        with pytest.raises(AuthError) as exc_info:
            _manager()._validate_token(token)

        assert 'Unable to find jwks key' in exc_info.value.error['description']

    def test_rejects_garbage_token(self, request_with):
        request_with()

        with pytest.raises(AuthError) as exc_info:
            _manager()._validate_token('not-a-jwt')

        assert _error_code(exc_info) == 'invalid_header'


class TestJwks:
    def test_test_mode_uses_configured_keys(self):
        assert _manager().get_jwks() is TestConfig.JWT_OIDC_TEST_KEYS

    def test_fetches_keys_when_caching_disabled(self):
        manager = _manager(jwt_oidc_test_mode=False)

        with mock.patch.object(manager, '_fetch_jwks_from_url', return_value={'keys': []}) as fetch:
            assert manager.get_jwks() == {'keys': []}
            assert manager.get_jwks() == {'keys': []}

        assert fetch.call_count == 2

    def test_caches_fetched_keys(self, flask_app):
        manager = _manager(jwt_oidc_test_mode=False, caching_enabled=True)
        manager.init_app(flask_app)

        with mock.patch.object(manager, '_fetch_jwks_from_url', return_value={'keys': []}) as fetch:
            manager.get_jwks()
            manager.get_jwks()

        fetch.assert_called_once()

    def test_refetches_keys_when_kid_is_missing_from_cache(self, flask_app, request_with):
        """A token signed with a rotated key is accepted once the refreshed JWKS contains it."""
        request_with()
        manager = _manager(jwt_oidc_test_mode=False, caching_enabled=True)
        manager.init_app(flask_app)
        manager.cache.set('jwks', {'keys': []})

        with mock.patch.object(manager, '_fetch_jwks_from_url',
                               return_value=TestConfig.JWT_OIDC_TEST_KEYS) as fetch:
            manager._validate_token(_token())

        fetch.assert_called_once()
        assert g.jwt_oidc_token_info['sub'] == BASE_AUTH_CLAIMS['sub']

    def test_fetch_reads_jwks_uri(self):
        manager = _manager(jwt_oidc_test_mode=False, jwks_uri='https://idp.example.com/certs')
        response = mock.Mock(read=mock.Mock(return_value=b'{"keys": ["k"]}'))

        with mock.patch('app.flask_jwt_oidc_local.jwt_manager.urlopen', return_value=response) as urlopen:
            assert manager.get_jwks() == {'keys': ['k']}

        urlopen.assert_called_once_with('https://idp.example.com/certs')

    def test_get_rsa_key_returns_empty_for_unknown_kid(self):
        assert JwtManager.get_rsa_key(TestConfig.JWT_OIDC_TEST_KEYS, 'unknown') == {}


class TestInitApp:
    def test_loads_jwks_uri_and_issuer_from_well_known_config(self, flask_app):
        well_known = {'jwks_uri': 'https://idp.example.com/certs', 'issuer': 'https://idp.example.com'}
        response = mock.Mock(read=mock.Mock(return_value=json.dumps(well_known).encode()))
        manager = _manager(issuer=None, well_known_config='https://idp.example.com/.well-known')

        with mock.patch('app.flask_jwt_oidc_local.jwt_manager.urlopen', return_value=response):
            manager.init_app(flask_app)

        assert manager.jwks_uri == well_known['jwks_uri']
        assert manager.issuer == well_known['issuer']

    def test_explicit_issuer_overrides_well_known_issuer(self, flask_app):
        well_known = {'jwks_uri': 'https://idp.example.com/certs', 'issuer': 'http://keycloak:8080'}
        response = mock.Mock(read=mock.Mock(return_value=json.dumps(well_known).encode()))
        manager = _manager(issuer='http://localhost:8080', well_known_config='https://idp.example.com/.well-known')

        with mock.patch('app.flask_jwt_oidc_local.jwt_manager.urlopen', return_value=response):
            manager.init_app(flask_app)

        assert manager.issuer == 'http://localhost:8080'

    def test_registered_error_handler_returns_auth_error_status(self):
        app = Flask(__name__)
        _manager().init_app(app)

        @app.route('/protected')
        def protected():
            raise AuthError({'code': 'token_expired', 'description': 'token has expired'}, 401)

        response = app.test_client().get('/protected')

        assert response.status_code == 401
        assert response.json == {'code': 'token_expired', 'description': 'token has expired'}


class TestRoles:
    @pytest.fixture
    def manager(self):
        return _manager()

    def _protected(self, decorator):
        handler = mock.Mock(return_value='ok')
        return decorator(handler), handler

    def test_contains_role_matches_any(self, manager, request_with):
        request_with(_token(_claims(client_roles=['a', 'b'])))

        assert manager.contains_role(['b', 'z'])
        assert not manager.contains_role(['y', 'z'])

    def test_validate_roles_requires_all(self, manager, request_with):
        request_with(_token(_claims(client_roles=['a', 'b'])))

        assert manager.validate_roles(['a', 'b'])
        assert not manager.validate_roles(['a', 'z'])

    def test_get_all_roles(self, manager, request_with):
        request_with(_token(_claims(client_roles=['a', 'b'])))

        assert manager.get_all_roles() == ['a', 'b']

    def test_get_all_roles_without_role_claim(self, manager, request_with):
        claims = _claims()
        del claims['client_roles']
        request_with(_token(claims))

        assert manager.get_all_roles() == []

    def test_has_one_of_roles_calls_handler(self, manager, request_with):
        request_with(_token(_claims(client_roles=['a'])))
        wrapped, handler = self._protected(manager.has_one_of_roles(['a', 'b']))

        assert wrapped() == 'ok'
        handler.assert_called_once()

    def test_has_one_of_roles_rejects_missing_role(self, manager, request_with):
        request_with(_token(_claims(client_roles=['c'])))
        wrapped, handler = self._protected(manager.has_one_of_roles(['a', 'b']))

        with pytest.raises(AuthError) as exc_info:
            wrapped()

        assert _error_code(exc_info) == 'missing_a_valid_role'
        handler.assert_not_called()

    def test_requires_roles_rejects_partial_match(self, manager, request_with):
        request_with(_token(_claims(client_roles=['a'])))
        wrapped, handler = self._protected(manager.requires_roles(['a', 'b']))

        with pytest.raises(AuthError) as exc_info:
            wrapped()

        assert _error_code(exc_info) == 'missing_required_roles'
        handler.assert_not_called()

    def test_role_check_validates_signature_first(self, manager, request_with):
        """Roles in a forged token must never be trusted, even though role checks read unverified claims."""
        header, _, signature = _token().split('.')
        request_with(f"{header}.{_b64(_claims(client_roles=['a']))}.{signature}")
        wrapped, handler = self._protected(manager.has_one_of_roles(['a']))

        with pytest.raises(AuthError):
            wrapped()

        handler.assert_not_called()

    def test_requires_auth(self, manager, request_with):
        request_with(_token())
        wrapped, handler = self._protected(manager.requires_auth)

        assert wrapped() == 'ok'

    def test_requires_auth_rejects_missing_header(self, manager, request_with):
        request_with()
        wrapped, handler = self._protected(manager.requires_auth)

        with pytest.raises(AuthError):
            wrapped()

        handler.assert_not_called()

    def test_requires_auth_cookie(self, flask_app, manager):
        wrapped, handler = self._protected(manager.requires_auth_cookie)

        with flask_app.test_request_context(headers={'Cookie': f'oidc-jwt={_token()}'}):
            assert wrapped() == 'ok'

        with flask_app.test_request_context():
            with pytest.raises(AuthError) as exc_info:
                wrapped()

        assert _error_code(exc_info) == 'authorization_cookie_missing'

    def test_get_bceid_user_name(self, manager, request_with):
        request_with(_token(_claims(bceid_username='proponent')))

        assert manager.get_bceid_user_name() == 'proponent'
