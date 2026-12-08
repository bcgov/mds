from flask_restx import fields

from app.extensions import api
from app.api.mines.response_models import PAGINATED_LIST

MINESHARE_PERMIT_MODEL = api.model(
    'MinesharePermit', {
        'permit_no': fields.String,
        'permit_status_code': fields.String,
        'first_issued_date': fields.Date,
        'authorization_end_date': fields.Date,
        'permittee_name': fields.String,
        'bc_registration_number': fields.String,
    })

MINESHARE_MINE_MODEL = api.model(
    'MineshareMine', {
        'mine_no': fields.String,
        'mine_name': fields.String,
        'mine_class': fields.String,
        'mine_tenure_type_codes': fields.List(fields.String),
        'latitude': fields.Fixed(description='fixed precision decimal.', decimals=7),
        'longitude': fields.Fixed(description='fixed precision decimal.', decimals=7),
        'deleted_ind': fields.Boolean,
        'permits': fields.List(fields.Nested(MINESHARE_PERMIT_MODEL)),
    })

MINESHARE_MINE_LIST_MODEL = api.inherit('MineshareMineList', PAGINATED_LIST, {
    'records': fields.List(fields.Nested(MINESHARE_MINE_MODEL)),
})
