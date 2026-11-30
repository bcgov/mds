import json

from app.api.mines.permits.permit_conditions.models.permit_conditions import PermitConditions
from app.api.mines.reports.models.mine_report_permit_requirement import (
    MineReportPermitRequirement,
)
from app.api.constants import MAX_PERMIT_CONDITION_LEVELS, MAX_PERMIT_CONDITION_LEVELS_MESSAGE
from tests.factories import create_mine_and_permit, MineReportPermitRequirementFactory, MineReportReqPermitConditionXrefFactory, PermitConditionsFactory
from tests.now_application_factories import NOWApplicationIdentityFactory


def _create_condition_chain(db_session, permit_amendment, levels):
    """Creates conditions nested `levels` deep and returns the deepest one."""
    parent = None
    for level in range(1, levels + 1):
        parent = PermitConditionsFactory(
            permit_amendment=permit_amendment,
            condition_category_code='GEC',
            condition=f'Level {level}',
            parent=parent)
    db_session.flush()
    return parent


def _post_sub_condition(test_client, auth_headers, permit_amendment, parent, condition_text):
    data = {
        "permit_condition": {
            "condition": condition_text,
            "condition_category_code": "GEC",
            "parent_permit_condition_id": parent.permit_condition_id,
            "top_level_parent_permit_condition_id": None,
            "display_order": 1,
            "condition_type_code": "LIS"
        }
    }
    return test_client.post(
        f'/mines/{permit_amendment.mine_guid}/permits/{permit_amendment.permit_guid}/amendments/{permit_amendment.permit_amendment_guid}/conditions',
        headers=auth_headers['full_auth_header'],
        json=data)

# POST
def test_get_permit_conditions_by_permit_amendment_by_guid(test_client, db_session, auth_headers):
    mine, permit = create_mine_and_permit()
    permit_amendment = permit.permit_amendments[0]

    data = {
        "permit_condition": {
            "condition": "test",
            "condition_category_code": "GEC",
            "parent_permit_condition_id": None,
            "top_level_parent_permit_condition_id": None,
            "display_order": 3,
            "condition_type_code": "LIS"
        }
    }
    post_resp = test_client.post(
        f'/mines/{permit_amendment.mine_guid}/permits/{permit_amendment.permit_guid}/amendments/{permit_amendment.permit_amendment_guid}/conditions',
        headers=auth_headers['full_auth_header'],
        json=data)
    post_data = json.loads(post_resp.data.decode())
    assert post_resp.status_code == 201, post_resp.response
    assert str(post_data['permit_amendment_id']) == str(permit_amendment.permit_amendment_id)


def _create_now_permit_amendment(db_session):
    """Returns a permit amendment linked to a Notice of Work, so it renders through the permit template."""
    mine, permit = create_mine_and_permit()
    permit_amendment = permit.permit_amendments[0]
    permit_amendment.now_application_guid = NOWApplicationIdentityFactory(mine=mine).now_application_guid
    db_session.flush()
    return permit_amendment


def test_post_permit_condition_at_max_level(test_client, db_session, auth_headers):
    permit_amendment = _create_now_permit_amendment(db_session)
    parent = _create_condition_chain(db_session, permit_amendment, MAX_PERMIT_CONDITION_LEVELS - 1)

    post_resp = _post_sub_condition(test_client, auth_headers, permit_amendment, parent, 'Deepest allowed level')

    assert post_resp.status_code == 201, post_resp.response
    created = PermitConditions.find_by_permit_condition_guid(json.loads(post_resp.data.decode())['permit_condition_guid'])
    assert created.get_level() == MAX_PERMIT_CONDITION_LEVELS


def test_post_permit_condition_beyond_max_level_is_rejected(test_client, db_session, auth_headers):
    permit_amendment = _create_now_permit_amendment(db_session)
    parent = _create_condition_chain(db_session, permit_amendment, MAX_PERMIT_CONDITION_LEVELS)

    post_resp = _post_sub_condition(test_client, auth_headers, permit_amendment, parent, 'One level too deep')

    assert post_resp.status_code == 400, post_resp.response
    assert json.loads(post_resp.data.decode())['message'] == f'400 Bad Request: {MAX_PERMIT_CONDITION_LEVELS_MESSAGE}'
    assert PermitConditions.query.filter_by(condition='One level too deep').count() == 0


def test_post_permit_condition_beyond_max_level_allowed_without_notice_of_work(test_client, db_session, auth_headers):
    # Extracted and uploaded permits aren't rendered through the permit template, so they can be nested deeper
    mine, permit = create_mine_and_permit()
    permit_amendment = permit.permit_amendments[0]
    assert permit_amendment.now_application_guid is None
    parent = _create_condition_chain(db_session, permit_amendment, MAX_PERMIT_CONDITION_LEVELS)

    post_resp = _post_sub_condition(test_client, auth_headers, permit_amendment, parent, 'Deeper extracted level')

    assert post_resp.status_code == 201, post_resp.response
    created = PermitConditions.find_by_permit_condition_guid(json.loads(post_resp.data.decode())['permit_condition_guid'])
    assert created.get_level() == MAX_PERMIT_CONDITION_LEVELS + 1

# DELETE
def test_delete_permit_condition(test_client, db_session, auth_headers):
    mine, permit = create_mine_and_permit()
    permit_amendment = permit.permit_amendments[0]
    condition = permit_amendment.conditions[0]

    requirement = MineReportPermitRequirementFactory(
        permit_amendment=permit_amendment
    )

    MineReportReqPermitConditionXrefFactory(
        permit_condition=condition,
        mine_report_permit_requirement=requirement
    )

    db_session.commit()

    delete_resp = test_client.delete(
        f'/mines/{permit_amendment.mine_guid}/permits/{permit_amendment.permit_guid}/amendments/{permit_amendment.permit_amendment_guid}/conditions/{condition.permit_condition_guid}',
        headers=auth_headers['full_auth_header'])

    # the API returned success
    assert delete_resp.status_code == 204
    # the first condition should now be deleted
    assert permit_amendment.conditions[0].permit_condition_guid != condition.permit_condition_guid
    # deleted items should be filtered out
    assert permit_amendment.conditions[0].deleted_ind != True
    # the report permit requirement should be deleted
    mine_report_permit_requirement = MineReportPermitRequirement.query.get(
        requirement.mine_report_permit_requirement_id
    )
    assert mine_report_permit_requirement.deleted_ind != False


# PUT
def test_put_permit_condition(test_client, db_session, auth_headers):
    mine, permit = create_mine_and_permit()
    permit_amendment = permit.permit_amendments[0]
    condition = permit_amendment.conditions[0]

    data = {
        "permit_condition_guid": condition.permit_condition_guid,
        "permit_amendment_id": condition.permit_amendment_id,
        "condition_category_code": condition.condition_category_code,
        "condition_type_code": condition.condition_type_code,
        "condition": "edited",
        "display_order": "2",
    }

    put_resp = test_client.put(
        f'/mines/{permit_amendment.mine_guid}/permits/{permit_amendment.permit_guid}/amendments/{permit_amendment.permit_amendment_guid}/conditions/{condition.permit_condition_guid}',
        headers=auth_headers['full_auth_header'],
        json=data)

    # the API returned success
    assert put_resp.status_code == 200

    response_json = put_resp.json
    assert "permit_condition_guid" in response_json
    permit_condition_guid = response_json["permit_condition_guid"]

    # Fetch the updated condition using the class method
    updated_condition = PermitConditions.find_by_permit_condition_guid(permit_condition_guid)

    # Access the versioning table
    version_records = list(updated_condition.versions)

    # Ensure there are version records
    assert len(version_records) == 1

    # Get the latest version record
    latest_version = version_records[len(version_records) - 1]

    # Assert the latest version has the updated values
    assert latest_version.condition == data['condition']

    assert latest_version.permit_amendment_id == data['permit_amendment_id']
    assert latest_version.condition_category_code == data['condition_category_code']
    assert latest_version.condition_type_code == data['condition_type_code']

    data_b = {
        "permit_condition_guid": condition.permit_condition_guid,
        "permit_amendment_id": condition.permit_amendment_id,
        "condition_category_code": condition.condition_category_code,
        "condition_type_code": condition.condition_type_code,
        "condition": "version 2",
        "display_order": "3",
    }

    put_resp_b = test_client.put(
        f'/mines/{permit_amendment.mine_guid}/permits/{permit_amendment.permit_guid}/amendments/{permit_amendment.permit_amendment_guid}/conditions/{condition.permit_condition_guid}',
        headers=auth_headers['full_auth_header'],
        json=data_b)

    assert put_resp_b.status_code == 200

    version_records = list(updated_condition.versions)

    # Ensure there are now 2 version records
    assert len(version_records) == 2

    latest_version = version_records[len(version_records) - 1]
    assert latest_version.condition == data_b['condition']
