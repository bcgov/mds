import json
import uuid

from app.api.constants import MAX_PERMIT_CONDITION_LEVELS, MAX_PERMIT_CONDITION_LEVELS_MESSAGE
from app.api.mines.permits.permit_conditions.models.standard_permit_conditions import StandardPermitConditions
from tests.factories import StandardPermitConditionsFactory, PermitConditionTagFactory, StandardPermitConditionTagXrefFactory

NOTICE_OF_WORK_TYPE ='SAG'

STD_PERMIT_CONDITIONS_DATA = {
    'notice_of_work_type': NOTICE_OF_WORK_TYPE,
    'condition_category_code': 'HSC',
    "parent_permit_condition_id": None,
    "top_level_parent_permit_condition_id": None,
    'condition_type_code': 'LIS',
    'condition': 'test',
    'display_order': 1}


def test_get_standard_permit_not_found(test_client, db_session, auth_headers):
    notice_of_work_type = 'TEST'
    get_resp = test_client.get(
        f'/mines/permits/standard-conditions/{notice_of_work_type}',
        headers=auth_headers['full_auth_header'])
    get_data = json.loads(get_resp.data.decode())
    assert 'No standard permit conditions found' in get_data['message']
    assert get_resp.status_code == 404


def test_get_standard_permit_by_notice_of_work_type(test_client, db_session, auth_headers):
    standard_permit_condition = StandardPermitConditionsFactory()
    notice_of_work_type= standard_permit_condition.notice_of_work_type

    get_resp = test_client.get(
        f'/mines/permits/standard-conditions/{notice_of_work_type}',
        headers=auth_headers['full_auth_header'])
    
    assert get_resp.status_code == 200


def test_post_standard_permit_conditions(test_client, db_session, auth_headers):
    data = {
        "standard_permit_condition": STD_PERMIT_CONDITIONS_DATA
    }

    post_resp = test_client.post(
        f'/mines/permits/standard-conditions/{NOTICE_OF_WORK_TYPE}',
        headers=auth_headers['full_auth_header'],
        json=data)

    assert post_resp.status_code == 201, post_resp.response


def _create_standard_condition_chain(db_session, levels):
    """Creates standard conditions nested `levels` deep and returns the deepest one."""
    parent = None
    for level in range(1, levels + 1):
        parent = StandardPermitConditionsFactory(
            notice_of_work_type=NOTICE_OF_WORK_TYPE,
            condition_category_code='HSC',
            condition=f'Level {level}',
            parent=parent)
    db_session.flush()
    return parent


def _post_standard_sub_condition(test_client, auth_headers, parent, condition_text):
    # Mirrors the frontend payload, which sends the parent under both names
    data = {
        "standard_permit_condition": {
            **STD_PERMIT_CONDITIONS_DATA,
            'condition': condition_text,
            'parent_permit_condition_id': parent.standard_permit_condition_id,
            'parent_standard_permit_condition_id': parent.standard_permit_condition_id,
        }
    }
    return test_client.post(
        f'/mines/permits/standard-conditions/{NOTICE_OF_WORK_TYPE}',
        headers=auth_headers['full_auth_header'],
        json=data)


def test_post_standard_permit_condition_at_max_level(test_client, db_session, auth_headers):
    parent = _create_standard_condition_chain(db_session, MAX_PERMIT_CONDITION_LEVELS - 1)

    post_resp = _post_standard_sub_condition(test_client, auth_headers, parent, 'Deepest allowed level')

    assert post_resp.status_code == 201, post_resp.response
    created = StandardPermitConditions.query.filter_by(condition='Deepest allowed level').one()
    assert created.get_level() == MAX_PERMIT_CONDITION_LEVELS


def test_post_standard_permit_condition_beyond_max_level_is_rejected(test_client, db_session, auth_headers):
    parent = _create_standard_condition_chain(db_session, MAX_PERMIT_CONDITION_LEVELS)

    post_resp = _post_standard_sub_condition(test_client, auth_headers, parent, 'One level too deep')

    assert post_resp.status_code == 400, post_resp.response
    assert json.loads(post_resp.data.decode())['message'] == f'400 Bad Request: {MAX_PERMIT_CONDITION_LEVELS_MESSAGE}'
    assert StandardPermitConditions.query.filter_by(condition='One level too deep').count() == 0


def test_put_standard_permit(test_client, db_session, auth_headers):
    standard_permit_condition = StandardPermitConditionsFactory()

    put_resp = test_client.put(
        f'/mines/permits/standard-conditions/{standard_permit_condition.standard_permit_condition_guid}',
        headers=auth_headers['full_auth_header'],
        json=STD_PERMIT_CONDITIONS_DATA)

    assert put_resp.status_code == 200

def test_delete_standard_permit(test_client, db_session, auth_headers):
    standard_permit_condition = StandardPermitConditionsFactory()

    del_resp = test_client.delete(
        f'/mines/permits/standard-conditions/{standard_permit_condition.standard_permit_condition_guid}',
        headers=auth_headers['full_auth_header'])

    assert del_resp.status_code == 204



def test_delete_not_found_standard_permit(test_client, db_session, auth_headers):
    standard_permit_guid = uuid.uuid4()

    del_resp = test_client.delete(
        f'/mines/permits/standard-conditions/{standard_permit_guid}',
        headers=auth_headers['full_auth_header'])

    del_data = json.loads(del_resp.data.decode())

    assert 'No standard permit condition found with that guid.' in del_data['message']
    assert del_resp.status_code == 400

def test_standard_permit_condition_tags(test_client, db_session, auth_headers):
    standard_permit_condition = StandardPermitConditionsFactory()
    tag = PermitConditionTagFactory()
    StandardPermitConditionTagXrefFactory(
        permit_condition_tag=tag,
        standard_permit_condition=standard_permit_condition
    )

    new_tag = PermitConditionTagFactory()

    put_json = STD_PERMIT_CONDITIONS_DATA | {
        "condition_tags": [new_tag.permit_condition_tag_guid]
    }
    put_resp = test_client.put(
        f'/mines/permits/standard-conditions/{standard_permit_condition.standard_permit_condition_guid}',
        headers=auth_headers['full_auth_header'],
        json=put_json)

    assert put_resp.status_code == 200
    put_data = json.loads(put_resp.data.decode())
    assert len(put_data['condition_tags']) == 1
    assert put_data['condition_tags'][0] == str(new_tag.permit_condition_tag_guid)
