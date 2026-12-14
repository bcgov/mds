import json
from datetime import date
from decimal import Decimal

from app.api.mineshare.resources.mineshare_mine_list_resource import MAX_PER_PAGE
from app.api.mines.permits.permit.models.mine_permit_xref import MinePermitXref
from tests.factories import (MineFactory, MinePartyAppointmentFactory, MineTypeFactory,
                             PartyBCRegistrationFactory, PartyFactory, PermitAmendmentFactory,
                             PermitFactory)

URL = '/mineshare/mines'


def _get(test_client, auth_headers, query=''):
    get_resp = test_client.get(f'{URL}?{query}', headers=auth_headers['mineshare_auth_header'])
    return get_resp.status_code, json.loads(get_resp.data.decode())


def _mine_nos(get_data):
    return [record['mine_no'] for record in get_data['records']]


def _mine(mine_no, mine_name='Mineshare Test Mine', **kwargs):
    return MineFactory(minimal=True, mine_no=mine_no, mine_name=mine_name, **kwargs)


def _permit(mine, **kwargs):
    permit = PermitFactory(**kwargs)
    permit._all_mines.append(mine)
    return permit


def _amendment(mine, permit, **kwargs):
    return PermitAmendmentFactory(mine=mine, permit=permit, conditions=0, **kwargs)


def _permittee(mine, permit, party, **kwargs):
    return MinePartyAppointmentFactory(
        mine=mine, permittee=True, permit_id=permit.permit_id, party=party, **kwargs)


def test_get_without_mineshare_role_returns_403(test_client, db_session, auth_headers):
    get_resp = test_client.get(f'{URL}?mine_no=1000001', headers=auth_headers['full_auth_header'])
    assert get_resp.status_code == 403


def test_get_without_filters_returns_400(test_client, db_session, auth_headers):
    status_code, get_data = _get(test_client, auth_headers, 'include_deleted=true&page=1')
    assert status_code == 400
    assert 'At least one filter is required' in get_data['message']


def test_get_with_only_blank_filters_returns_400(test_client, db_session, auth_headers):
    _mine('1000001')

    status_code, get_data = _get(test_client, auth_headers, 'mine_name=&permit_no=%20%20')
    assert status_code == 400
    assert 'At least one filter is required' in get_data['message']


def test_get_trims_values_and_ignores_blank_repeats(test_client, db_session, auth_headers):
    _mine('1000001', mine_name='Alpha Copper')
    _mine('1000002', mine_name='Beta Gold')

    status_code, get_data = _get(test_client, auth_headers, 'mine_name=%20copper%20&mine_name=')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001']


def test_get_by_mine_no_exact_and_repeatable(test_client, db_session, auth_headers):
    _mine('1000001')
    _mine('1000002')
    _mine('10000011')

    status_code, get_data = _get(test_client, auth_headers, 'mine_no=1000001&mine_no=1000002')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001', '1000002']


def test_get_by_mine_name_partial_case_insensitive_and_repeatable(test_client, db_session,
                                                                 auth_headers):
    _mine('1000001', mine_name='Alpha Copper')
    _mine('1000002', mine_name='Beta Gold')
    _mine('1000003', mine_name='Gamma Coal')

    status_code, get_data = _get(test_client, auth_headers, 'mine_name=copper&mine_name=GOLD')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001', '1000002']


def test_get_by_mine_class(test_client, db_session, auth_headers):
    _mine('1000001', major_mine_ind=True)
    _mine('1000002', major_mine_ind=False)

    status_code, get_data = _get(test_client, auth_headers, 'mine_class=major')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001']
    assert get_data['records'][0]['mine_class'] == 'major'

    status_code, get_data = _get(test_client, auth_headers, 'mine_class=regional')
    assert _mine_nos(get_data) == ['1000002']
    assert get_data['records'][0]['mine_class'] == 'regional'


def test_get_by_invalid_mine_class_returns_400(test_client, db_session, auth_headers):
    status_code, get_data = _get(test_client, auth_headers, 'mine_class=huge')
    assert status_code == 400
    assert 'Valid options: major, regional' in get_data['message']


def test_get_by_tenure(test_client, db_session, auth_headers):
    coal_mine = _mine('1000001')
    MineTypeFactory(mine=coal_mine, mine_tenure_type_code='COL')
    placer_mine = _mine('1000002')
    MineTypeFactory(mine=placer_mine, mine_tenure_type_code='PLR')

    status_code, get_data = _get(test_client, auth_headers, 'mine_tenure_type_code=COL')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001']
    assert get_data['records'][0]['mine_tenure_type_codes'] == ['COL']


def test_get_by_invalid_tenure_returns_400(test_client, db_session, auth_headers):
    status_code, get_data = _get(test_client, auth_headers, 'mine_tenure_type_code=XYZ')
    assert status_code == 400
    assert 'Invalid mine_tenure_type_code. Valid options:' in get_data['message']


def test_get_by_lat_long_exact(test_client, db_session, auth_headers):
    _mine('1000001', latitude=Decimal('49.1234567'), longitude=Decimal('-123.1234567'))
    _mine('1000002', latitude=Decimal('49.1234568'), longitude=Decimal('-123.1234567'))

    status_code, get_data = _get(test_client, auth_headers,
                                 'latitude=49.1234567&longitude=-123.1234567')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001']


def test_get_by_invalid_lat_long_returns_400(test_client, db_session, auth_headers):
    for query in ['latitude=49', 'latitude=abc&longitude=-123',
                  'latitude=&longitude=-123', 'latitude=NaN&longitude=-123',
                  'latitude=49&longitude=-Infinity']:
        status_code, _ = _get(test_client, auth_headers, query)
        assert status_code == 400, query


def test_get_with_multiple_filters_matches_all(test_client, db_session, auth_headers):
    _mine('1000001', mine_name='Alpha Copper', major_mine_ind=True)
    _mine('1000002', mine_name='Beta Copper', major_mine_ind=False)

    status_code, get_data = _get(test_client, auth_headers, 'mine_name=copper&mine_class=major')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001']


def test_get_excludes_deleted_mines_unless_requested(test_client, db_session, auth_headers):
    _mine('1000001')
    _mine('1000002', deleted_ind=True)

    status_code, get_data = _get(test_client, auth_headers, 'mine_name=mineshare')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001']

    status_code, get_data = _get(test_client, auth_headers,
                                 'mine_name=mineshare&include_deleted=true')
    assert _mine_nos(get_data) == ['1000001', '1000002']
    assert [record['deleted_ind'] for record in get_data['records']] == [False, True]

    # Case-insensitive, e.g. a .NET client sends True
    status_code, get_data = _get(test_client, auth_headers,
                                 'mine_name=mineshare&include_deleted=True')
    assert _mine_nos(get_data) == ['1000001', '1000002']

    status_code, _ = _get(test_client, auth_headers, 'mine_name=mineshare&include_deleted=yes')
    assert status_code == 400


def test_get_sorts_by_mine_no_and_pages(test_client, db_session, auth_headers):
    _mine('1000003')
    _mine('1000001')
    _mine('1000002')

    status_code, get_data = _get(test_client, auth_headers, 'mine_name=mineshare&per_page=1&page=2')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000002']
    assert get_data['current_page'] == 2
    assert get_data['total_pages'] == 3
    assert get_data['items_per_page'] == 1
    assert get_data['total'] == 3


def test_get_caps_per_page(test_client, db_session, auth_headers):
    # More mines than the cap, as items_per_page shrinks to the total when there are fewer
    for mine_no in range(1000001, 1000001 + MAX_PER_PAGE + 1):
        _mine(str(mine_no))

    status_code, get_data = _get(test_client, auth_headers,
                                 f'mine_name=mineshare&per_page={MAX_PER_PAGE + 1}')
    assert status_code == 200
    assert get_data['items_per_page'] == MAX_PER_PAGE
    assert len(get_data['records']) == MAX_PER_PAGE
    assert get_data['total'] == MAX_PER_PAGE + 1


def test_get_with_invalid_page_returns_400(test_client, db_session, auth_headers):
    for query in [
            'mine_name=mineshare&page=0', 'mine_name=mineshare&per_page=0',
            'mine_name=mineshare&page=abc', 'mine_name=mineshare&per_page=abc'
    ]:
        status_code, _ = _get(test_client, auth_headers, query)
        assert status_code == 400, query


def test_get_repeated_single_value_param_uses_first(test_client, db_session, auth_headers):
    _mine('1000001')
    _mine('1000002', deleted_ind=True)
    permit = _permit(_mine('1000003'), permit_status_code='O')
    _amendment(permit._all_mines[0], permit, issue_date=date(2001, 1, 1))

    status_code, get_data = _get(test_client, auth_headers,
                                 'mine_name=mineshare&per_page=1&per_page=2')
    assert status_code == 200
    assert get_data['items_per_page'] == 1

    status_code, get_data = _get(
        test_client, auth_headers, 'mine_name=mineshare&include_deleted=true&include_deleted=false')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001', '1000002', '1000003']

    status_code, get_data = _get(
        test_client, auth_headers,
        'first_issued_date_from=2001-01-01&first_issued_date_from=2002-01-01')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000003']


def test_get_with_unknown_param_returns_400(test_client, db_session, auth_headers):
    _mine('1000001')

    # A misspelled filter would otherwise be ignored and widen the results
    status_code, get_data = _get(test_client, auth_headers, 'mine_name=mineshare&permitee_name=acme')
    assert status_code == 400
    assert 'Unknown arguments: permitee_name' in get_data['message']


def test_get_returns_permit_details(test_client, db_session, auth_headers):
    mine = _mine('1000001')
    permit = _permit(mine, permit_no='C-1234', permit_status_code='O')
    _amendment(mine, permit, issue_date=date(2001, 1, 1), authorization_end_date=date(2030, 1, 1))
    _amendment(mine, permit, issue_date=date(2010, 1, 1), authorization_end_date=date(2040, 1, 1))
    # A newer draft amendment is ignored
    _amendment(
        mine,
        permit,
        issue_date=date(2020, 1, 1),
        authorization_end_date=date(2050, 1, 1),
        permit_amendment_status_code='DFT')
    # Another mine's amendment on the same permit is ignored
    other_mine = _mine('1000002')
    permit._all_mines.append(other_mine)
    _amendment(other_mine, permit, issue_date=date(1990, 1, 1), authorization_end_date=date(2060, 1, 1))

    party = PartyFactory(company=True, party_name='Acme Mining Ltd')
    PartyBCRegistrationFactory(party=party, registration_id='BC1234567')
    MinePartyAppointmentFactory(mine=mine, permittee=True, permit_id=permit.permit_id, party=party)
    # Draft permits are not returned
    _permit(mine, permit_status_code='D')

    status_code, get_data = _get(test_client, auth_headers, 'mine_no=1000001')
    assert status_code == 200
    assert get_data['records'][0]['permits'] == [{
        'permit_no': 'C-1234',
        'permit_status_code': 'O',
        'first_issued_date': '2001-01-01',
        'authorization_end_date': '2040-01-01',
        'permittee_name': 'Acme Mining Ltd',
        'bc_registration_number': 'BC1234567',
    }]


def test_get_permit_without_permittee_returns_nulls(test_client, db_session, auth_headers):
    mine = _mine('1000001')
    _permit(mine, permit_status_code='O')

    status_code, get_data = _get(test_client, auth_headers, 'mine_no=1000001')
    assert status_code == 200
    permit_record = get_data['records'][0]['permits'][0]
    assert permit_record['permittee_name'] is None
    assert permit_record['bc_registration_number'] is None


def test_get_permit_dates_with_null_issue_date(test_client, db_session, auth_headers):
    mine = _mine('1000001')
    permit = _permit(mine, permit_status_code='O')
    _amendment(mine, permit, issue_date=date(2001, 1, 1), authorization_end_date=date(2030, 1, 1))
    _amendment(mine, permit, issue_date=date(2010, 1, 1), authorization_end_date=date(2040, 1, 1))
    # Sorted as newest, like Permit._all_permit_amendments
    _amendment(mine, permit, issue_date=None, authorization_end_date=date(2050, 1, 1))

    status_code, get_data = _get(test_client, auth_headers, 'mine_no=1000001')
    assert status_code == 200
    permit_record = get_data['records'][0]['permits'][0]
    assert permit_record['first_issued_date'] == '2001-01-01'
    assert permit_record['authorization_end_date'] == '2050-01-01'

    # The date filters use the same amendments as the response
    for query in [
            'first_issued_date_from=2001-01-01&first_issued_date_to=2001-01-01',
            'authorization_end_date_from=2050-01-01&authorization_end_date_to=2050-01-01'
    ]:
        status_code, get_data = _get(test_client, auth_headers, query)
        assert _mine_nos(get_data) == ['1000001'], query


def test_get_by_permit_no_partial_and_repeatable(test_client, db_session, auth_headers):
    _permit(_mine('1000001'), permit_no='C-1111', permit_status_code='O')
    _permit(_mine('1000002'), permit_no='M-2222', permit_status_code='O')
    _permit(_mine('1000003'), permit_no='P-3333', permit_status_code='O')

    status_code, get_data = _get(test_client, auth_headers, 'permit_no=c-11&permit_no=2222')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001', '1000002']


def test_get_by_permit_status_code(test_client, db_session, auth_headers):
    _permit(_mine('1000001'), permit_status_code='O')
    _permit(_mine('1000002'), permit_status_code='C')

    status_code, get_data = _get(test_client, auth_headers,
                                 'mine_name=mineshare&permit_status_code=C')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000002']


def test_get_by_invalid_permit_status_code_returns_400(test_client, db_session, auth_headers):
    for code in ['D', 'X']:
        status_code, get_data = _get(test_client, auth_headers, f'permit_status_code={code}')
        assert status_code == 400
        assert 'Invalid permit_status_code. Valid options:' in get_data['message']
        assert set(get_data['message'].split('Valid options: ')[1].split(', ')) == {'O', 'C'}


def test_get_by_permittee_name_matches_company_and_person(test_client, db_session, auth_headers):
    company_mine = _mine('1000001')
    _permittee(company_mine, _permit(company_mine, permit_status_code='O'),
               PartyFactory(company=True, party_name='Acme Mining Ltd'))
    person_mine = _mine('1000002')
    _permittee(person_mine, _permit(person_mine, permit_status_code='O'),
               PartyFactory(person=True, first_name='Jane', party_name='Smith'))

    status_code, get_data = _get(test_client, auth_headers, 'permittee_name=acme')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001']

    status_code, get_data = _get(test_client, auth_headers, 'permittee_name=jane smith')
    assert _mine_nos(get_data) == ['1000002']


def test_get_by_permittee_name_only_matches_current_permittee(test_client, db_session,
                                                              auth_headers):
    mine = _mine('1000001')
    permit = _permit(mine, permit_status_code='O')
    _permittee(mine, permit, PartyFactory(company=True, party_name='Old Owner Corp'),
               start_date=date(2000, 1, 1))
    _permittee(mine, permit, PartyFactory(company=True, party_name='New Owner Corp'),
               start_date=date(2020, 1, 1))

    status_code, get_data = _get(test_client, auth_headers, 'permittee_name=old owner')
    assert status_code == 200
    assert _mine_nos(get_data) == []

    status_code, get_data = _get(test_client, auth_headers, 'permittee_name=new owner')
    assert _mine_nos(get_data) == ['1000001']


def test_get_by_bc_registration_number_exact(test_client, db_session, auth_headers):
    mine = _mine('1000001')
    party = PartyFactory(company=True)
    PartyBCRegistrationFactory(party=party, registration_id='BC1234567')
    _permittee(mine, _permit(mine, permit_status_code='O'), party)

    status_code, get_data = _get(test_client, auth_headers, 'bc_registration_number=BC1234567')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001']

    status_code, get_data = _get(test_client, auth_headers, 'bc_registration_number=BC123')
    assert _mine_nos(get_data) == []


def test_get_by_first_issued_date_range(test_client, db_session, auth_headers):
    mine = _mine('1000001')
    permit = _permit(mine, permit_status_code='O')
    _amendment(mine, permit, issue_date=date(2001, 1, 1))
    # An older draft amendment is ignored
    _amendment(mine, permit, issue_date=date(1995, 1, 1), permit_amendment_status_code='DFT')
    # Another mine's older amendment on the same permit only counts for that mine
    other_mine = _mine('1000002')
    permit._all_mines.append(other_mine)
    _amendment(other_mine, permit, issue_date=date(1990, 1, 1))

    status_code, get_data = _get(
        test_client, auth_headers,
        'first_issued_date_from=2001-01-01&first_issued_date_to=2001-01-01')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001']

    status_code, get_data = _get(test_client, auth_headers, 'first_issued_date_to=1999-12-31')
    assert _mine_nos(get_data) == ['1000002']


def test_get_by_authorization_end_date_range(test_client, db_session, auth_headers):
    mine = _mine('1000001')
    permit = _permit(mine, permit_status_code='O')
    _amendment(mine, permit, issue_date=date(2001, 1, 1), authorization_end_date=date(2030, 1, 1))
    _amendment(mine, permit, issue_date=date(2010, 1, 1), authorization_end_date=date(2040, 1, 1))
    _amendment(
        mine,
        permit,
        issue_date=date(2020, 1, 1),
        authorization_end_date=date(2050, 1, 1),
        permit_amendment_status_code='DFT')

    status_code, get_data = _get(
        test_client, auth_headers,
        'authorization_end_date_from=2040-01-01&authorization_end_date_to=2040-01-01')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001']

    # Only the newest issued amendment counts
    for query in ['authorization_end_date_from=2045-01-01', 'authorization_end_date_to=2035-01-01']:
        status_code, get_data = _get(test_client, auth_headers, query)
        assert _mine_nos(get_data) == [], query


def test_get_permit_filters_must_match_same_permit(test_client, db_session, auth_headers):
    mine = _mine('1000001')
    _permit(mine, permit_no='C-1111', permit_status_code='O')
    _permit(mine, permit_no='C-2222', permit_status_code='C')

    status_code, get_data = _get(test_client, auth_headers, 'permit_no=C-1111&permit_status_code=C')
    assert status_code == 200
    assert _mine_nos(get_data) == []

    status_code, get_data = _get(test_client, auth_headers, 'permit_no=C-2222&permit_status_code=C')
    assert _mine_nos(get_data) == ['1000001']


def test_get_permit_filters_skip_deleted_and_draft_permits(test_client, db_session, auth_headers):
    _permit(_mine('1000001'), permit_no='C-1111', permit_status_code='O', deleted_ind=True)
    _permit(_mine('1000002'), permit_no='C-1112', permit_status_code='D')
    unlinked_mine = _mine('1000003')
    unlinked_permit = _permit(unlinked_mine, permit_no='C-1113', permit_status_code='O')
    db_session.flush()
    MinePermitXref.query.filter_by(
        mine_guid=unlinked_mine.mine_guid, permit_id=unlinked_permit.permit_id).one().deleted_ind = True
    db_session.flush()

    status_code, get_data = _get(test_client, auth_headers, 'permit_no=C-111')
    assert status_code == 200
    assert _mine_nos(get_data) == []


def test_get_permit_and_mine_filters_must_both_match(test_client, db_session, auth_headers):
    _permit(_mine('1000001', mine_name='Alpha Copper'), permit_no='C-1111', permit_status_code='O')
    _permit(_mine('1000002', mine_name='Beta Gold'), permit_no='C-1112', permit_status_code='O')

    status_code, get_data = _get(test_client, auth_headers, 'permit_no=C-111&mine_name=copper')
    assert status_code == 200
    assert _mine_nos(get_data) == ['1000001']


def test_get_by_invalid_dates_returns_400(test_client, db_session, auth_headers):
    for query in [
            'first_issued_date_from=2020-13-01',
            'first_issued_date_from=abc',
            'first_issued_date_from=2021-01-01&first_issued_date_to=2020-01-01',
            # A blank single-value filter is invalid, not ignored
            'first_issued_date_from=',
    ]:
        status_code, _ = _get(test_client, auth_headers, query)
        assert status_code == 400, query


def test_get_partial_matches_treat_wildcards_literally(test_client, db_session, auth_headers):
    literal_mine = _mine('1000001', mine_name='100% Copper_Mine')
    _permittee(literal_mine, _permit(literal_mine, permit_no='C-10_1', permit_status_code='O'),
               PartyFactory(company=True, party_name='A%B_C Mining'))
    other_mine = _mine('1000002', mine_name='1000 CopperXMine')
    _permittee(other_mine, _permit(other_mine, permit_no='C-1001', permit_status_code='O'),
               PartyFactory(company=True, party_name='AXBXC Mining'))

    for query in ['mine_name=%25', 'mine_name=_', 'mine_name=0%25 copper_',
                  'permit_no=10_1', 'permittee_name=a%25b_c']:
        status_code, get_data = _get(test_client, auth_headers, query)
        assert status_code == 200
        assert _mine_nos(get_data) == ['1000001'], query

    status_code, get_data = _get(test_client, auth_headers, 'mine_name=%5C')
    assert status_code == 200
    assert _mine_nos(get_data) == []
