import base64
import mimetypes
import os
import time
import zipfile
from datetime import datetime
from urllib.parse import urlparse
from wsgiref.handlers import format_date_time

import requests
from app.config import Config
from app.constants import (
    FILE_UPLOAD_EXPIRY,
    FILE_UPLOAD_OFFSET,
    FILE_UPLOAD_PATH,
    FILE_UPLOAD_SIZE,
    FORBIDDEN_FILETYPES,
    OBJECT_STORE_PATH,
    OBJECT_STORE_UPLOAD_RESOURCE,
    TIMEOUT_24_HOURS,
    TUS_API_SUPPORTED_VERSIONS,
    TUS_API_VERSION,
)
from app.docman.models.document import Document
from app.docman.models.document_bundle import DocumentBundle
from app.docman.models.document_version import DocumentVersion
from app.extensions import cache, db
from app.services.object_store_storage_service import ObjectStoreStorageService
from flask import current_app, jsonify, make_response, request
from requests_toolbelt import MultipartEncoder
from werkzeug.exceptions import (
    BadGateway,
    BadRequest,
    InternalServerError,
    NotFound,
    RequestEntityTooLarge,
)
from werkzeug.utils import secure_filename

from .geomark_helper import GeomarkHelper

CACHE_TIMEOUT = TIMEOUT_24_HOURS


def handle_status_and_update_doc(status, doc_guid):
    doc = Document.find_by_document_guid(doc_guid)
    db.session.rollback()
    doc.status = str(status)
    db.session.add(doc)
    db.session.commit()


class DocumentUploadHelper:

    @classmethod
    def _resolve_content_type(cls, filename):
        inferred_content_type, _ = mimetypes.guess_type(filename or "")
        return inferred_content_type or 'application/octet-stream'

    @classmethod
    def version_temp_key(cls, document_guid, version_guid):
        """
        Temporary S3 key a replacement file is uploaded to.
        The file stays here until the user confirms the replacement or cancels it,
        so the document's real file is never touched before the user clicks "Replace".
        """
        doc_guid = base64.b64encode(str(document_guid).encode('utf-8')).decode('utf-8')
        return f'{Config.S3_PREFIX}multipart/{doc_guid}/{version_guid}'

    @classmethod
    def initiate_document_upload(cls, document_guid, file_path, folder, file_size, version_guid=None, filename=None):
        folder = secure_filename(folder) if folder else None
        file_path = secure_filename(file_path)

        # If the object store is enabled, send the post request through to TUSD to the object store
        object_store_path = None
        s3_upload = None
        multipart_upload_path = None
        is_s3_multipart = False

        if Config.OBJECT_STORE_ENABLED:

            # Add the path to be used in the post-finish tusd hook to set the correct object store path
            headers = {key: value for (
                key, value) in request.headers if key != 'Host'}
            path = base64.b64encode(file_path.encode('utf-8')).decode('utf-8')
            doc_guid = base64.b64encode(
                document_guid.encode('utf-8')).decode('utf-8')

            is_s3_multipart = headers.get('Upload-Protocol') == 's3-multipart'
            upload_metadata = request.headers['Upload-Metadata']
            headers['Upload-Metadata'] = f'{upload_metadata},path {path},doc_guid {doc_guid}'

            if version_guid is not None:
                ver_guid = base64.b64encode(
                    str(version_guid).encode('utf-8')).decode('utf-8')

                headers['Upload-Metadata'] = headers['Upload-Metadata'] + \
                                             f',version_guid {ver_guid}'

            # Send the request
            if is_s3_multipart:
                if version_guid is not None:
                    object_store_path = cls.version_temp_key(document_guid, version_guid)
                else:
                    object_store_path = Config.S3_PREFIX + 'multipart/' + doc_guid
                multipart_upload_path = object_store_path
                content_type = cls._resolve_content_type(filename)
                s3_upload = ObjectStoreStorageService().create_multipart_upload(
                    object_store_path,
                    file_size,
                    content_type=content_type,
                )
            else:
                object_store_path = cls._initialize_tusd_upload(document_guid, headers)
        # Else, create an empty file at this path in the file system
        else:
            try:
                if not os.path.exists(folder):
                    os.makedirs(folder)
                with open(file_path, 'wb') as f:
                    f.seek(file_size - 1)
                    f.write(b'\0')
            except IOError as e:
                current_app.logger.error(e)
                raise InternalServerError('Unable to create file')

        # Cache data to be used in future PATCH requests
        upload_expiry = format_date_time(time.time() + CACHE_TIMEOUT)

        if not is_s3_multipart:
            cache.set(FILE_UPLOAD_EXPIRY(document_guid),
                      upload_expiry, CACHE_TIMEOUT)
            cache.set(FILE_UPLOAD_SIZE(document_guid), file_size, CACHE_TIMEOUT)
            cache.set(FILE_UPLOAD_OFFSET(document_guid), 0, CACHE_TIMEOUT)
            cache.set(FILE_UPLOAD_PATH(document_guid), file_path, CACHE_TIMEOUT)

        # Create and send response
        response = make_response(
            jsonify(
                document_manager_guid=document_guid,
                upload=s3_upload
            ), 201)

        if version_guid is not None:
            response = make_response(
                jsonify(
                    document_manager_guid=document_guid,
                    document_manager_version_guid=version_guid,
                    upload=s3_upload
                ), 201)

        if not is_s3_multipart:
            response.headers['Tus-Resumable'] = TUS_API_VERSION
            response.headers['Tus-Version'] = TUS_API_SUPPORTED_VERSIONS
            response.headers[
                'Access-Control-Expose-Headers'] = 'Tus-Resumable,Tus-Version,Location,Upload-Offset,Upload-Expires,Content-Type'

        response.headers['Location'] = f'{Config.DOCUMENT_MANAGER_URL}/documents/{document_guid}'
        response.headers['Upload-Offset'] = 0
        response.headers['Upload-Expires'] = upload_expiry

        if version_guid is not None:
            response.headers['Document-Version'] = version_guid

            if not is_s3_multipart:
                response.headers[
                    'Access-Control-Expose-Headers'] = response.headers[
                                                           'Access-Control-Expose-Headers'] + ',Document-Version'

        response.autocorrect_location_header = False

        return response, object_store_path, multipart_upload_path, s3_upload[
            'uploadId'] if s3_upload is not None else None

    @classmethod
    def _initialize_tusd_upload(cls, document_guid, headers):
        resp = None
        try:
            resp = requests.post(url=Config.TUSD_URL,
                                 headers=headers, data=request.data)
        except Exception as e:
            message = f'POST request to object store raised an exception:\n{e}'
            current_app.logger.error(message)
            raise InternalServerError(message)

            # Validate the request
        if resp.status_code != requests.codes.created:
            message = f'POST request to object store failed: {resp.status_code} ({resp.reason}): {resp._content}'
            current_app.logger.error(
                f'POST resp.request:\n{resp.request.__dict__}')
            current_app.logger.error(f'POST resp:\n{resp.__dict__}')
            current_app.logger.error(message)
            if resp.status_code == requests.codes.not_found:
                raise NotFound(message)
            raise BadGateway(message)

            # Set object store upload data in cache
        object_store_upload_resource = urlparse(
            resp.headers['Location']).path.split('/')[-1]
        object_store_path = Config.S3_PREFIX + \
                            object_store_upload_resource.split('+')[0]
        cache.set(
            OBJECT_STORE_UPLOAD_RESOURCE(
                document_guid), object_store_upload_resource,
            CACHE_TIMEOUT)
        cache.set(OBJECT_STORE_PATH(document_guid),
                  object_store_path, CACHE_TIMEOUT)

        return object_store_path

    @classmethod
    def parse_and_validate_uploaded_file(cls, data):
        """
        Parses and validates the given parsed request data
        to make sure the file and the associated metadata is
        Tusd compatible and matches files that the system can accept
        """
        if request.headers.get('Tus-Resumable') is None and request.headers.get('Upload-Protocol') != 's3-multipart':
            raise BadRequest(
                'Received file upload for unsupported file transfer protocol')

        # Validate the file size
        file_size = request.headers.get('Upload-Length')
        if not file_size:
            raise BadRequest('Received file upload of unspecified size')
        file_size = int(file_size)
        max_file_size = Config.MAX_CONTENT_LENGTH
        if file_size > max_file_size:
            raise RequestEntityTooLarge(
                f'The maximum file upload size is {max_file_size / 1024 / 1024}MB.')

        # Validate the file name and file type
        filename = data.get('filename') or request.headers.get('Filename')
        if not filename:
            raise BadRequest('File name cannot be empty')
        if filename.endswith(FORBIDDEN_FILETYPES):
            raise BadRequest('File type is forbidden')

        return file_size, data, filename

    @classmethod
    def complete_multipart_upload(cls, upload_id, parts, document, version=None, is_bundle=False):
        # Work out the final destination first, so a bad destination fails before anything is written
        upload_destination_path = cls.upload_destination_path(document)

        if version is not None:
            # Replacement file: only assemble the uploaded parts in its temporary location. The copy over the
            # document's real file happens when the user confirms the replacement, so backing out leaves the
            # document untouched.
            temp_key = cls.version_temp_key(document.document_guid, version.id)
            ObjectStoreStorageService().complete_multipart_upload(upload_id, temp_key, parts)
            return ('', 204)

        ObjectStoreStorageService().complete_multipart_upload(upload_id, document.multipart_upload_path, parts)

        # File has been uploaded to S3 in the {Config.S3_PREFIX}/multipart folder, now move it to its final destination
        return cls.complete_upload(
            key=document.multipart_upload_path,
            new_key=upload_destination_path,
            doc_guid=str(document.document_guid),
            versions=None,
            version_guid=None,
            info_key=None,
            is_bundle=is_bundle
        )

    @classmethod
    def upload_destination_path(cls, document):
        """
        Object store key of the document's file, where an uploaded file (or a committed replacement) is copied to.
        Raises if it isn't a real file key.
        """
        key_prefix = Config.S3_PREFIX[:-1] if Config.S3_PREFIX and Config.S3_PREFIX != '/' else ''
        if document.full_storage_path:
            destination = f'{key_prefix}{document.full_storage_path}'
        else:
            # Imported NoW documents (vFCBC/NROS) have no full_storage_path; their key is object_store_path
            destination = document.object_store_path

        cls._validate_upload_destination(destination, document.document_guid)
        return destination

    @staticmethod
    def _validate_upload_destination(destination, document_guid):
        """
        Refuses destinations that are not a real file key, such as the bare prefix
        or the multipart staging folder, which would be shared across documents.
        """
        prefix = Config.S3_PREFIX or ''
        bare_prefixes = {prefix, prefix.rstrip('/')}
        multipart_prefix = f'{prefix}multipart/'

        if (not destination
                or destination in bare_prefixes
                or destination.endswith('/')
                or destination.startswith(multipart_prefix)):
            message = f'Invalid upload destination "{destination}" for document {document_guid}'
            current_app.logger.error(message)
            raise InternalServerError(message)

    @classmethod
    def complete_upload(cls, key, new_key, doc_guid, versions=None, version_guid=None, info_key=None, is_bundle=False,
                        update_doc_status_on_error=True, new_file_display_name=None):
        """
        Copies the uploaded file from its temporary location to its final location and then removes the temporary file.
        """
        oss = ObjectStoreStorageService()

        def on_error(e):
            if update_doc_status_on_error:
                handle_status_and_update_doc(e, doc_guid)
            else:
                db.session.rollback()
                current_app.logger.error(f'Failed to complete upload of {key} for document {doc_guid}: {e}')

        # Copy the file to its new location
        try:

            oss.copy_file(source_key=key, key=new_key)

            if version_guid is not None and versions is None:
                all_versions = oss.list_versions(new_key).get('Versions', [])
                versions = [v for v in all_versions if v['Key'] == new_key]

        except Exception as e:
            on_error(e)
            raise e

        # Update the document's object store path and create a new version
        try:
            db.session.rollback()

            doc = Document.find_by_document_guid(doc_guid)
            if doc.object_store_path != new_key:
                doc.object_store_path = new_key
                doc.update_user = 'mds'

                if not is_bundle:
                    doc.upload_completed_date = datetime.utcnow()

                db.session.add(doc)

            previous_version = DocumentVersion.find_by_id(version_guid) if version_guid is not None else None

            # update the record of the previous version
            if previous_version is not None and versions is not None and len(versions) >= 2:
                # Sort the versions
                versions.sort(key=lambda v: v["LastModified"], reverse=True)

                # get the versionId of the previous version (the second newest)
                previous_version.object_store_version_id = versions[1]["VersionId"]
                previous_version.upload_completed_date = datetime.utcnow()

                db.session.add(previous_version)

            if previous_version is not None and new_file_display_name is not None:
                previous_version.file_display_name = doc.file_display_name
                doc.file_display_name = new_file_display_name
                if previous_version.upload_completed_date is None:
                    previous_version.upload_completed_date = datetime.utcnow()

                db.session.add(previous_version)
                db.session.add(doc)

            db.session.commit()

        except Exception as e:
            on_error(e)
            raise e

        # Delete the old file and its .info file
        try:
            ObjectStoreStorageService().delete_file(key)

            if info_key:
                ObjectStoreStorageService().delete_file(info_key)
        except Exception as e:
            if not update_doc_status_on_error:
                current_app.logger.error(f'Failed to delete temporary file {key} for document {doc_guid}: {e}')
            else:
                on_error(e)
                raise e

        # If there are no exceptions up to this point, set the status to 'Success'
        handle_status_and_update_doc('Success', doc_guid)

        return ('', 204)

    @classmethod
    def zip_spatial_files(cls, bundle_documents, file_path):
        oss_service = ObjectStoreStorageService()

        with zipfile.ZipFile(file_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for doc in bundle_documents:
                response = oss_service.download_file(doc.object_store_path, doc.file_display_name, False)

                if response.status_code == 200:
                    current_app.logger.info(f"Successfully downloaded document: {doc.file_display_name}")
                    file_data = response.get_data()

                    zipf.writestr(os.path.basename(doc.file_display_name), file_data)
                else:
                    raise Exception(f"Failed to download document: {doc.file_display_name}")

    @classmethod
    def download_kml_kmz_files(cls, doc, file_path):
        # Download the file from object store
        response = ObjectStoreStorageService().download_file(doc.object_store_path, doc.file_display_name, False)

        # Check the response status
        if response.status_code == 200:
            file_data = response.get_data()  # obtain file data from response body

            with open(file_path, 'wb') as file:
                file.write(file_data)
        else:
            raise FileNotFoundError(f"Failed to download file: {doc.file_display_name}")

    @classmethod
    def complete_bundle_upload(cls, bundle_document_guids, name):
        from app.docman.utils.spatial_bundle_service import SpatialBundleService

        # Validation failures are returned in the payload (not raised) so the client can show
        # which checks passed or failed, and still render the map when a geometry exists.
        result = SpatialBundleService.process_document_guids(
            bundle_document_guids, name=name, blocking=False)

        current_app.logger.info(f'Completed bundle upload: {result.get("geomark_id")}')
        return {
            'geomark_id': result.get('geomark_id'),
            'docman_bundle_guid': result.get('docman_bundle_guid'),
            'validation_status': result.get('validation_status'),
            'validation_error': result.get('validation_error'),
            'validation_checks': result.get('validation_checks'),
        }
