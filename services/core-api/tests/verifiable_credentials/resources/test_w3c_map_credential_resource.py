from unittest.mock import patch, MagicMock

from tests.factories import create_mine_and_permit

RESOURCE_PATH = "app.api.verifiable_credentials.resources.w3c_map_credential_resource"
FEATURE_FLAG_PATCH = f"{RESOURCE_PATH}.is_feature_enabled"
PUBLISHER_SERVICE_PATCH = f"{RESOURCE_PATH}.UNTPPublisherService"
PUSH_PATCH = f"{RESOURCE_PATH}.UNTPCredentialManager.push_permit_amendment_to_untp_publisher"
FIND_PUBLISH_RECORD_PATCH = f"{RESOURCE_PATH}.PermitAmendmentOrgBookPublish.find_by_unsigned_payload_hash"


def _push_result(status, collision=False):
    return {
        "status": status,
        "hash": "payload-hash",
        "existing": collision,
        "collision": collision,
        "response": None,
        "error_msg": "publisher error" if status == "failed" else None,
    }


def _post_issue(test_client, auth_headers, permit_amendment_guid):
    return test_client.post(
        "/verifiable-credentials/credentials/issue",
        json={"permit_amendment_guid": str(permit_amendment_guid)},
        headers=auth_headers["full_auth_header"])


@patch(PUSH_PATCH)
@patch(PUBLISHER_SERVICE_PATCH)
@patch(FEATURE_FLAG_PATCH)
def test_issue_credential_returns_502_when_publish_fails(mock_feature_flag, mock_publisher_service,
                                                         mock_push, test_client, db_session,
                                                         auth_headers):
    mock_feature_flag.return_value = True
    mock_push.return_value = _push_result("failed")
    mine, permit = create_mine_and_permit()

    post_resp = _post_issue(test_client, auth_headers,
                            permit.permit_amendments[0].permit_amendment_guid)

    assert post_resp.status_code == 502


@patch(FIND_PUBLISH_RECORD_PATCH)
@patch(PUSH_PATCH)
@patch(PUBLISHER_SERVICE_PATCH)
@patch(FEATURE_FLAG_PATCH)
def test_issue_credential_returns_502_when_previous_attempt_failed(
        mock_feature_flag, mock_publisher_service, mock_push, mock_find_publish_record,
        test_client, db_session, auth_headers):
    mock_feature_flag.return_value = True
    mock_push.return_value = _push_result("collision", collision=True)
    mock_find_publish_record.return_value = MagicMock(publish_state=False)
    mine, permit = create_mine_and_permit()

    post_resp = _post_issue(test_client, auth_headers,
                            permit.permit_amendments[0].permit_amendment_guid)

    assert post_resp.status_code == 502


@patch(FIND_PUBLISH_RECORD_PATCH)
@patch(PUSH_PATCH)
@patch(PUBLISHER_SERVICE_PATCH)
@patch(FEATURE_FLAG_PATCH)
def test_issue_credential_returns_200_when_already_published(
        mock_feature_flag, mock_publisher_service, mock_push, mock_find_publish_record,
        test_client, db_session, auth_headers):
    mock_feature_flag.return_value = True
    mock_push.return_value = _push_result("collision", collision=True)
    mock_find_publish_record.return_value = MagicMock(publish_state=True)
    mine, permit = create_mine_and_permit()

    post_resp = _post_issue(test_client, auth_headers,
                            permit.permit_amendments[0].permit_amendment_guid)

    assert post_resp.status_code == 200
    assert post_resp.json["existing"] is True
