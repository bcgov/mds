from json import dumps, loads
from hashlib import md5
from werkzeug.exceptions import BadRequest, BadGateway, ServiceUnavailable
from flask_restx import Resource, reqparse

from app.extensions import api
from app.api.utils.access_decorators import requires_any_of, MINESPACE_PROPONENT, EDIT_PARTY, MINE_ADMIN, requires_role_view_all
from app.api.utils.resources_mixins import UserMixin

from app.api.verifiable_credentials.untp_manager import UNTPCredentialManager
from app.api.verifiable_credentials.models.orgbook_publish_status import PermitAmendmentOrgBookPublish
from app.api.mines.permits.permit_amendment.models.permit_amendment import PermitAmendment
from app.api.services.untp_publisher import UNTPPublisherService

from app.api.utils.feature_flag import Feature, is_feature_enabled

PRESENT_PROOF = "present_proof"
CONNECTIONS = "connections"
CREDENTIAL_OFFER = "issue_credential"
OUT_OF_BAND = "out_of_band"
PING = "ping"
ISSUER_CREDENTIAL_REVOKED = "issuer_cred_rev"


class W3CCredentialResource(Resource, UserMixin):

    @api.doc(description='Endpoint to get vc by uri.', params={})
    @requires_role_view_all
    def get(self, vc_unsigned_hash: str):
        return loads(
            PermitAmendmentOrgBookPublish.find_by_unsigned_payload_hash(
                vc_unsigned_hash, unsafe=True).signed_credential)


class W3CCredentialIssueResource(Resource, UserMixin):
    parser = reqparse.RequestParser(trim=True)
    parser.add_argument(
        'permit_amendment_guid',
        type=str,
        help='GUID of the permit amendment.',
        location='json',
        store_missing=False)

    query_parser = reqparse.RequestParser(trim=True)
    query_parser.add_argument(
        'permit_amendment_guid',
        type=str,
        help='GUID of the permit amendment.',
        location='args',
        store_missing=False)

    @api.expect(parser)
    @api.doc(description="issues a w3c credential to the untp publisher")
    @requires_any_of([EDIT_PARTY, MINESPACE_PROPONENT])
    def post(self):
        if not is_feature_enabled(Feature.VC_W3C):
            raise ServiceUnavailable("This feature is not enabled.")

        data = self.parser.parse_args()
        permit_amendment_guid = data["permit_amendment_guid"]

        permit_amendment = PermitAmendment.find_by_permit_amendment_guid(
            permit_amendment_guid, unsafe=True)
        if not permit_amendment:
            raise BadRequest(
                f"permit_amendment could not be found for permit_amendment_guid={permit_amendment_guid}"
            )
        result = UNTPCredentialManager.push_permit_amendment_to_untp_publisher(
            permit_amendment, UNTPPublisherService())
        if result["status"] in ("not_created", "skipped"):
            raise BadRequest(
                result["error_msg"] or
                f"payload could not be produced for permit_amendment_guid={permit_amendment_guid}")
        if result["status"] == "failed":
            raise BadGateway(
                result["error_msg"] or
                f"UNTP publisher failed to publish permit_amendment_guid={permit_amendment_guid}")
        if result["collision"]:
            # A matching record may be from an earlier failed attempt, which shouldn't be reported as published
            existing_record = PermitAmendmentOrgBookPublish.find_by_unsigned_payload_hash(result["hash"])
            if not existing_record or not existing_record.publish_state:
                raise BadGateway(
                    f"A previous publish attempt failed for permit_amendment_guid={permit_amendment_guid}")

        return {
            "hash": result["hash"],
            "existing": result["existing"],
            "collision": result["collision"],
            "response": result["response"]
        }, 200

    @api.expect(query_parser)
    @api.doc(description="returns the prepared payload to be sent to the untp publisher")
    @requires_any_of([EDIT_PARTY, MINESPACE_PROPONENT])
    def get(self):
        if not is_feature_enabled(Feature.VC_W3C):
            raise ServiceUnavailable("This feature is not enabled.")

        data = self.query_parser.parse_args()
        permit_amendment_guid = data["permit_amendment_guid"]

        permit_amendment = PermitAmendment.find_by_permit_amendment_guid(permit_amendment_guid)

        payload, party_guid = UNTPCredentialManager.prepare_permit_amendment_untp_credential_without_id(
            permit_amendment_guid)
        payload_hash = md5(dumps(payload).encode('utf-8')).hexdigest()

        existing: bool = PermitAmendmentOrgBookPublish.find_by_unsigned_payload_hash(
            payload_hash) is not None

        return {"hash": payload_hash, "existing": existing, "payload": payload}


class W3CCredentialRevokeResource(Resource, UserMixin):
    parser = reqparse.RequestParser(trim=True)
    parser.add_argument(
        'permit_amendment_guid',
        type=str,
        help='GUID of the permit amendment.',
        location='json',
        required=True)
    parser.add_argument(
        'revoked_reason',
        type=str,
        help='Inspection or reason for revocation.',
        location='json',
        required=True)

    @api.expect(parser)
    @api.doc(description="revokes a w3c credential from the untp publisher")
    @requires_any_of([MINE_ADMIN])
    def post(self):
        if not is_feature_enabled(Feature.VC_W3C):
            raise ServiceUnavailable("This feature is not enabled.")

        data = self.parser.parse_args()
        permit_amendment_guid = data["permit_amendment_guid"]
        permit_amendment = PermitAmendment.find_by_permit_amendment_guid(
            permit_amendment_guid, unsafe=True)
        if not permit_amendment:
            raise BadRequest(
                f"permit_amendment could not be found for permit_amendment_guid={permit_amendment_guid}"
            )

        publish_status = permit_amendment.active_orgbook_publish_status
        if not publish_status or not publish_status.publish_state or not publish_status.orgbook_credential_id:
            raise BadRequest(
                f"no published credential found for permit_amendment_guid={permit_amendment_guid}")
        revoked = UNTPCredentialManager().revoke_published_untp_credential(
            publish_status.orgbook_credential_id, str(publish_status.party_guid),
            data["revoked_reason"])
        if not revoked:
            raise BadRequest(
                f"credential could not be revoked for permit_amendment_guid={permit_amendment_guid}"
            )

        return {"revoked": True}, 200
