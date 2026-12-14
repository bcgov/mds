from datetime import date
from decimal import Decimal

from flask_restx import Resource, inputs, reqparse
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
SINGLE_NOTE = 'If given more than once, only the first value is used.'


def _finite_decimal(value):
    """A number, rejecting the NaN and Infinity that Decimal also parses"""
    number = Decimal(value)
    if not number.is_finite():
        raise ValueError('must be a number')
    return number


def _filter_value(value):
    """A filter's parsed value, ignoring blank values of a repeatable filter"""
    return [item for item in value if item] if isinstance(value, list) else value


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
        conditions.append(Mine.latitude == filters['latitude'])
        conditions.append(Mine.longitude == filters['longitude'])
    return conditions


def _date_range_conditions(filters, name, column):
    """Conditions for a {name}_from / {name}_to date range"""
    date_from, date_to = filters.get(f'{name}_from'), filters.get(f'{name}_to')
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
    parser = reqparse.RequestParser(trim=True)
    parser.add_argument('permit_no', type=str, action='append', location='args',
                        help=f'Partial match on permit number. {REPEATABLE_NOTE}')
    parser.add_argument('mine_name', type=str, action='append', location='args',
                        help=f'Partial match on mine name. {REPEATABLE_NOTE}')
    parser.add_argument('mine_no', type=str, action='append', location='args',
                        help=f'Exact match on mine number (Core Mine ID). {REPEATABLE_NOTE}')
    parser.add_argument('mine_class', type=str, action='append', location='args',
                        help=f'{" or ".join(MINE_CLASSES)}. {REPEATABLE_NOTE}')
    parser.add_argument(
        'mine_tenure_type_code', type=str, action='append', location='args',
        help=f'BCL (Public Land), COL (Coal), MIN (Mineral), PLR (Placer), PRL (Private Land). {REPEATABLE_NOTE}')
    parser.add_argument('permittee_name', type=str, action='append', location='args',
                        help=f'Partial match on the current permittee name. {REPEATABLE_NOTE}')
    parser.add_argument(
        'bc_registration_number', type=str, action='append', location='args',
        help=f'Exact match on the current permittee BC registration number. {REPEATABLE_NOTE}')
    parser.add_argument('permit_status_code', type=str, action='append', location='args',
                        help=f'O (Open) or C (Closed). {REPEATABLE_NOTE}')
    parser.add_argument('first_issued_date_from', type=inputs.date_from_iso8601, location='args',
                        help=f'Permit first issued on or after this date (YYYY-MM-DD). {SINGLE_NOTE}')
    parser.add_argument('first_issued_date_to', type=inputs.date_from_iso8601, location='args',
                        help=f'Permit first issued on or before this date (YYYY-MM-DD). {SINGLE_NOTE}')
    parser.add_argument(
        'authorization_end_date_from', type=inputs.date_from_iso8601, location='args',
        help=f'Permit authorization ends on or after this date (YYYY-MM-DD). {SINGLE_NOTE}')
    parser.add_argument(
        'authorization_end_date_to', type=inputs.date_from_iso8601, location='args',
        help=f'Permit authorization ends on or before this date (YYYY-MM-DD). {SINGLE_NOTE}')
    parser.add_argument('latitude', type=_finite_decimal, location='args',
                        help=f'Exact mine latitude. Requires longitude. {SINGLE_NOTE}')
    parser.add_argument('longitude', type=_finite_decimal, location='args',
                        help=f'Exact mine longitude. Requires latitude. {SINGLE_NOTE}')
    # Every argument above is a filter; the ones below only change how results are returned
    FILTER_PARAMS = [arg.name for arg in parser.args]
    parser.add_argument(
        'include_deleted', type=inputs.boolean, default=False, location='args',
        help=f'true to also return deleted mines (flagged with deleted_ind). Default: false. {SINGLE_NOTE}')
    parser.add_argument('page', type=inputs.positive, default=PAGE_DEFAULT, location='args',
                        help=f'The page number to return. Default: {PAGE_DEFAULT}. {SINGLE_NOTE}')
    parser.add_argument(
        'per_page', type=inputs.positive, default=PER_PAGE_DEFAULT, location='args',
        help=f'Records per page. Default: {PER_PAGE_DEFAULT}, max: {MAX_PER_PAGE}. {SINGLE_NOTE}')

    @api.doc(
        description=
        'Search Core mines. At least one filter is required. A mine must match every filter given; '
        'permit filters must all match the same permit. Results are sorted by mine_no.')
    @api.expect(parser)
    @requires_any_of([MINESHARE])
    @api.marshal_with(MINESHARE_MINE_LIST_MODEL, code=200)
    def get(self):
        # strict: a misspelled parameter is rejected instead of potentially widening the results
        args = self.parser.parse_args(strict=True)
        filters = {
            key: value
            for key in self.FILTER_PARAMS if (value := _filter_value(args[key])) not in (None, [])
        }
        if not filters:
            raise BadRequest(f'At least one filter is required: {", ".join(self.FILTER_PARAMS)}')

        query = Mine.query.filter(*_mine_conditions(filters), *_permit_filter(filters))
        if not args['include_deleted']:
            query = query.filter(Mine.deleted_ind == False)

        # Load related data a page at a time instead of one mine/permit at a time
        query = query.options(
            selectinload(Mine._permit_identities).selectinload(
                Permit.permittee_appointments).joinedload(MinePartyAppointment.party).selectinload(
                    Party.party_bc_registration))

        paginated_query, pagination_details = apply_pagination(
            query.order_by(Mine.mine_no, Mine.mine_guid), args['page'],
            min(args['per_page'], MAX_PER_PAGE))

        return {
            'records': [_mine_record(mine) for mine in paginated_query.all()],
            'current_page': pagination_details.page_number,
            'total_pages': pagination_details.num_pages,
            'items_per_page': pagination_details.page_size,
            'total': pagination_details.total_results,
        }
