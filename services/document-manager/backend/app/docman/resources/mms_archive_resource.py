import re
import uuid

from app.config import Config
from app.docman.models.document import Document
from app.extensions import api, db
from app.services.object_store_storage_service import ObjectStoreStorageService
from app.utils.access_decorators import DOCUMENT_UPLOAD_ROLES, requires_any_of
from flask_restx import Resource
from werkzeug.exceptions import BadRequest

# Stable namespace so a given object key always maps to the same document guid.
MMS_ARCHIVE_NAMESPACE = uuid.UUID('6f1c1d3e-5b0a-4a43-9a3e-0d7f6e1f2a11')
MINE_NO_PATTERN = re.compile(r'^[A-Za-z0-9_-]{1,32}$')


def mms_archive_document_guid(key: str) -> uuid.UUID:
    return uuid.uuid5(MMS_ARCHIVE_NAMESPACE, key)


def _utc_naive(value):
    offset = value.utcoffset()
    return (value - offset if offset else value).replace(tzinfo=None)


@api.route('/archive/mines/<string:mine_no>/documents')
class MmsArchiveDocumentListResource(Resource):

    @api.doc(description='Registers the archived MMS files of a mine as documents and returns them. '
             'Idempotent: an object key always maps to the same document guid.')
    @requires_any_of(DOCUMENT_UPLOAD_ROLES)
    def post(self, mine_no):
        if not MINE_NO_PATTERN.match(mine_no):
            raise BadRequest('Invalid mine number')

        prefix = f'{Config.MMS_ARCHIVE_PREFIX}{mine_no}/'
        objects = [
            item for item in ObjectStoreStorageService().list_objects(prefix)
            if not item['key'].endswith('/')
        ]
        guids = {item['key']: mms_archive_document_guid(item['key']) for item in objects}
        existing = set()
        guid_list = list(guids.values())
        for start in range(0, len(guid_list), 500):
            existing.update(
                row.document_guid for row in Document.query.filter(
                    Document.document_guid.in_(guid_list[start:start + 500])).with_entities(
                        Document.document_guid))

        documents = []
        for item in objects:
            key = item['key']
            guid = guids[key]
            relative_path = key[len(prefix):]
            file_name = relative_path.rsplit('/', 1)[-1]
            modified = _utc_naive(item['last_modified'])
            if guid not in existing:
                db.session.add(
                    Document(
                        document_guid=guid,
                        full_storage_path=key,
                        upload_started_date=modified,
                        upload_completed_date=modified,
                        file_display_name=file_name[:255],
                        path_display_name=key,
                        object_store_path=key,
                        status='Success'))
            documents.append({
                'document_guid': str(guid),
                'file_display_name': file_name[:255],
                'path_display_name': relative_path,
                'object_store_path': key,
                'size': item['size'],
                'etag': item['etag'],
                'last_modified': modified.isoformat(),
            })
        db.session.commit()
        return {'mine_no': mine_no, 'documents': documents}
