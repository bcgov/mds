from datetime import date
from decimal import Decimal, InvalidOperation

from flask import request
from flask_restx import Resource, inputs
from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy_filters import apply_pagination
from werkzeug.exceptions import BadRequest

from app.extensions import api, db
from app.api.mines.mine.models.mine import Mine
from app.api.mines.mine.models.mine_type import MineType
from app.api.mines.mine.models.mine_tenure_type_code import MineTenureTypeCode
from app.api.mines.permits.permit.models.mine_permit_xref import MinePermitXref
from app.api.mines.permits.permit.models.permit import Permit
from app.api.mines.permits.permit.models.permit_status_code import PermitStatusCode
from app.api.mines.permits.permit_amendment.models.permit_amendment import PermitAmendment
from app.api.parties.party.models.party import Party
from app.api.parties.party.models.party_bc_registration import PartyBCRegistration
from app.api.parties.party_appt.models.mine_party_appt import MinePartyAppointment
from app.api.mineshare.response_models import MINESHARE_MINE_LIST_MODEL
from app.api.utils.access_decorators import requires_any_of, MINESHARE

PAGE_DEFAULT = 1
PER_PAGE_DEFAULT = 25
MAX_PER_PAGE = 100

MINE_CLASS_MAJOR = 'major'
MINE_CLASS_REGIONAL = 'regional'
# mine_class value -> Mine.major_mine_ind
MINE_CLASSES = {MINE_CLASS_MAJOR: True, MINE_CLASS_REGIONAL: False}

REPEATABLE_NOTE = 'Repeat to match any of several values.'

FILTER_PARAMS = {
    'permit_no': f'Partial match on permit number. {REPEATABLE_NOTE}',
    'mine_name': f'Partial match on mine name. {REPEATABLE_NOTE}',
    'mine_no': f'Exact match on mine number (Core Mine ID). {REPEATABLE_NOTE}',
    'mine_class': f'{" or ".join(MINE_CLASSES)}. {REPEATABLE_NOTE}',
    'mine_tenure_type_code':
    f'BCL (Public Land), COL (Coal), MIN (Mineral), PLR (Placer), PRL (Private Land). {REPEATABLE_NOTE}',
    'permittee_name': f'Partial match on the current permittee name. {REPEATABLE_NOTE}',
    'bc_registration_number':
    f'Exact match on the current permittee BC registration number. {REPEATABLE_NOTE}',
    'permit_status_code': f'O (Open) or C (Closed). {REPEATABLE_NOTE}',
    'first_issued_date_from': 'Permit first issued on or after this date (YYYY-MM-DD).',
    'first_issued_date_to': 'Permit first issued on or before this date (YYYY-MM-DD).',
    'authorization_end_date_from': 'Permit authorization ends on or after this date (YYYY-MM-DD).',
    'authorization_end_date_to': 'Permit authorization ends on or before this date (YYYY-MM-DD).',
    'latitude': 'Exact mine latitude. Requires longitude.',
    'longitude': 'Exact mine longitude. Requires latitude.',
}

# Options change how results are returned, but don't count as a filter
OPTION_PARAMS = {
    'include_deleted': 'true to also return deleted mines (flagged with deleted_ind). Default: false',
}

PAGING_PARAMS = {
    'page': f'The page number to return. Default: {PAGE_DEFAULT}',
    'per_page': f'Records per page. Default: {PER_PAGE_DEFAULT}, max: {MAX_PER_PAGE}',
}

ALL_PARAMS = {**FILTER_PARAMS, **OPTION_PARAMS, **PAGING_PARAMS}


def _filter_values(key):
    """A filter's values from the request, trimmed, ignoring blank ones"""
    return [value.strip() for value in request.args.getlist(key) if value.strip()]


def _any_of(values, condition):
    """OR together one condition per repeated value of a filter"""
    return or_(*[condition(value) for value in values])


def _contains(column, value):
    """Case-insensitive partial match that treats %, _ and \\ in the value as plain characters"""
    escaped = value.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
    return column.ilike(f'%{escaped}%', escape='\\')


def _validate_codes(param, values, valid_codes):
    invalid = [value for value in values if value not in valid_codes]
    if invalid:
        raise BadRequest(
            f'Invalid {param}. Valid options: {", ".join(valid_codes)}')


def _only_one(param, values):
    if len(values) > 1:
        raise BadRequest(f'{param} can only be given once')
    return values[0]


def _single_value(filters, param):
    return _only_one(param, filters[param])


def _single_arg(param, default):
    """A paging or option param's value, which can only be given once"""
    values = request.args.getlist(param)
    return _only_one(param, values) if values else default


def _validate_params():
    """Reject unknown parameters, so a misspelled filter doesn't silently widen the results"""
    unknown = [param for param in request.args if param not in ALL_PARAMS]
    if unknown:
        raise BadRequest(
            f'Unknown parameter(s): {", ".join(unknown)}. Valid parameters: {", ".join(ALL_PARAMS)}')


def _parse_int(param, value):
    try:
        return int(value)
    except ValueError:
        raise BadRequest(f'{param} must be a whole number')


def _parse_decimal(param, value):
    try:
        number = Decimal(value)
        # Decimal also parses NaN and Infinity
        if number.is_finite():
            return number
    except InvalidOperation:
        pass
    raise BadRequest(f'{param} must be a number')


def _parse_bool(param, value):
    try:
        return inputs.boolean(value)
    except ValueError:
        raise BadRequest(f'{param} must be true or false')


def _mine_conditions(filters):
    conditions = []
    if 'mine_no' in filters:
        conditions.append(Mine.mine_no.in_(filters['mine_no']))
    if 'mine_name' in filters:
        conditions.append(
            _any_of(filters['mine_name'], lambda name: _contains(Mine.mine_name, name)))
    if 'mine_class' in filters:
        _validate_codes('mine_class', filters['mine_class'], list(MINE_CLASSES))
        conditions.append(
            Mine.major_mine_ind.in_({MINE_CLASSES[value] for value in filters['mine_class']}))
    if 'mine_tenure_type_code' in filters:
        codes = filters['mine_tenure_type_code']
        _validate_codes('mine_tenure_type_code', codes,
                        [code.mine_tenure_type_code for code in MineTenureTypeCode.get_all()])
        # Uses the mine_type relationship, so it matches the tenures returned in results
        conditions.append(Mine.mine_type.any(MineType.mine_tenure_type_code.in_(codes)))
    if 'latitude' in filters or 'longitude' in filters:
        if not ('latitude' in filters and 'longitude' in filters):
            raise BadRequest('latitude and longitude must be given together')
        conditions.append(
            Mine.latitude == _parse_decimal('latitude', _single_value(filters, 'latitude')))
        conditions.append(
            Mine.longitude == _parse_decimal('longitude', _single_value(filters, 'longitude')))
    return conditions


def _parse_date(param, value):
    try:
        return inputs.date_from_iso8601(value)
    except ValueError:
        raise BadRequest(f'{param} must be a date (YYYY-MM-DD)')


def _date_range_conditions(filters, name, column):
    """Conditions for a {name}_from / {name}_to date range"""
    date_from, date_to = (
        _parse_date(param, _single_value(filters, param)) if param in filters else None
        for param in (f'{name}_from', f'{name}_to'))
    if date_from and date_to and date_from > date_to:
        raise BadRequest(f'{name}_from must be on or before {name}_to')
    conditions = []
    if date_from:
        conditions.append(column >= date_from)
    if date_to:
        conditions.append(column <= date_to)
    return conditions


def _issued_amendments_subquery(column):
    """The same amendments as _issued_amendments, for the permit and mine in the outer query"""
    return db.session.query(column).filter(
        PermitAmendment.permit_id == Permit.permit_id,
        PermitAmendment.mine_guid == MinePermitXref.mine_guid,
        PermitAmendment.deleted_ind == False,
        PermitAmendment.permit_amendment_status_code != 'DFT').correlate(Permit, MinePermitXref)


def _current_permittee_guid_subquery():
    """The current permittee, picked the same way as Permit.permittee_appointments[0]"""
    return db.session.query(MinePartyAppointment.party_guid).filter(
        MinePartyAppointment.permit_id == Permit.permit_id,
        MinePartyAppointment.deleted_ind == False,
        MinePartyAppointment.mine_party_appt_type_code == 'PMT').order_by(
            MinePartyAppointment.start_date.desc(),
            MinePartyAppointment.mine_party_appt_id.desc()).limit(1).correlate(
                Permit).scalar_subquery()


def _permit_conditions(filters):
    conditions = []
    if 'permit_no' in filters:
        conditions.append(
            _any_of(filters['permit_no'],
                    lambda permit_no: _contains(Permit.permit_no, permit_no)))
    if 'permit_status_code' in filters:
        codes = filters['permit_status_code']
        # get_all only returns active codes, which leaves out D (Draft)
        _validate_codes('permit_status_code', codes,
                        [code.permit_status_code for code in PermitStatusCode.get_all()])
        conditions.append(Permit.permit_status_code.in_(codes))

    permittee_conditions = []
    if 'permittee_name' in filters:
        permittee_conditions.append(
            _any_of(filters['permittee_name'], lambda name: _contains(Party.name, name)))
    if 'bc_registration_number' in filters:
        permittee_conditions.append(
            Party.party_bc_registration.has(
                PartyBCRegistration.registration_id.in_(filters['bc_registration_number'])))
    if permittee_conditions:
        conditions.append(
            db.session.query(Party).filter(
                Party.party_guid == _current_permittee_guid_subquery(),
                *permittee_conditions).exists())

    # First issued = oldest issued amendment, authorization end = newest one's (as in MineSpace)
    conditions += _date_range_conditions(
        filters, 'first_issued_date',
        _issued_amendments_subquery(func.min(PermitAmendment.issue_date)).scalar_subquery())
    conditions += _date_range_conditions(
        filters, 'authorization_end_date',
        _issued_amendments_subquery(PermitAmendment.authorization_end_date).order_by(
            PermitAmendment.issue_date.desc(),
            PermitAmendment.permit_amendment_id.desc()).limit(1).scalar_subquery())
    return conditions


def _permit_filter(filters):
    """All permit filters must match the same permit on the mine"""
    conditions = _permit_conditions(filters)
    if not conditions:
        return []
    # Same permits as Mine.mine_permit: not deleted, not draft
    permit_mine_guids = db.session.query(MinePermitXref.mine_guid).join(
        Permit, Permit.permit_id == MinePermitXref.permit_id).filter(
            MinePermitXref.deleted_ind == False, Permit.deleted_ind == False,
            Permit.permit_status_code != 'D', *conditions)
    return [Mine.mine_guid.in_(permit_mine_guids)]


def _issued_amendments(mine, permit):
    """This mine's non-draft amendments for the permit, newest first, as MineSpace's PermitsTable shows them"""
    amendments = [
        amendment for amendment in mine._mine_permit_amendments
        if amendment.permit_id == permit.permit_id and not amendment.deleted_ind
        and amendment.permit_amendment_status_code != 'DFT'
    ]
    # Same order as Permit._all_permit_amendments and the SQL subqueries (Postgres sorts null issue dates as newest)
    return sorted(
        amendments,
        key=lambda amendment: (amendment.issue_date is None, amendment.issue_date or date.min,
                               amendment.permit_amendment_id),
        reverse=True)


def _permit_record(mine, permit):
    amendments = _issued_amendments(mine, permit)
    permittee = permit.permittee_appointments[0].party if permit.permittee_appointments else None
    bc_registration = permittee.party_bc_registration if permittee else None
    return {
        'permit_no': permit.permit_no,
        'permit_status_code': permit.permit_status_code,
        'first_issued_date': amendments[-1].issue_date if amendments else None,
        'authorization_end_date': amendments[0].authorization_end_date if amendments else None,
        'permittee_name': permittee.name if permittee else None,
        'bc_registration_number': bc_registration.registration_id if bc_registration else None,
    }


def _mine_record(mine):
    return {
        'mine_no': mine.mine_no,
        'mine_name': mine.mine_name,
        'mine_class': MINE_CLASS_MAJOR if mine.major_mine_ind else MINE_CLASS_REGIONAL,
        'mine_tenure_type_codes':
        sorted({mine_type.mine_tenure_type_code for mine_type in mine.mine_type}),
        'latitude': mine.latitude,
        'longitude': mine.longitude,
        'deleted_ind': mine.deleted_ind,
        # mine_permit skips deleted and draft permits
        'permits': [_permit_record(mine, permit) for permit in mine.mine_permit],
    }


class MineshareMineListResource(Resource):
    @api.doc(
        description=
        'Search Core mines. At least one filter is required. A mine must match every filter given; '
        'permit filters must all match the same permit. Results are sorted by mine_no.',
        params=ALL_PARAMS)
    @requires_any_of([MINESHARE])
    @api.marshal_with(MINESHARE_MINE_LIST_MODEL, code=200)
    def get(self):
        _validate_params()
        filters = {key: values for key in FILTER_PARAMS if (values := _filter_values(key))}
        if not filters:
            raise BadRequest(f'At least one filter is required: {", ".join(FILTER_PARAMS)}')

        page = _parse_int('page', _single_arg('page', PAGE_DEFAULT))
        per_page = min(_parse_int('per_page', _single_arg('per_page', PER_PAGE_DEFAULT)),
                       MAX_PER_PAGE)
        if page < 1 or per_page < 1:
            raise BadRequest('page and per_page must be 1 or more')

        query = Mine.query.filter(*_mine_conditions(filters), *_permit_filter(filters))
        if not _parse_bool('include_deleted', _single_arg('include_deleted', 'false')):
            query = query.filter(Mine.deleted_ind == False)

        # Load related data a page at a time instead of one mine/permit at a time
        query = query.options(
            selectinload(Mine._permit_identities).selectinload(
                Permit.permittee_appointments).joinedload(MinePartyAppointment.party).selectinload(
                    Party.party_bc_registration))

        paginated_query, pagination_details = apply_pagination(
            query.order_by(Mine.mine_no, Mine.mine_guid), page, per_page)

        return {
            'records': [_mine_record(mine) for mine in paginated_query.all()],
            'current_page': pagination_details.page_number,
            'total_pages': pagination_details.num_pages,
            'items_per_page': pagination_details.page_size,
            'total': pagination_details.total_results,
        }
