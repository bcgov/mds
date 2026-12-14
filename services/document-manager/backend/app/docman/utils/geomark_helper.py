import base64
import hashlib
import hmac
import logging
import mimetypes
import os
import time
import urllib.parse
import zipfile
from dataclasses import dataclass
from typing import Optional

import requests
from app.docman.utils.shapefile_reproject import (
    UTM_10N_WGS84_SRID,
    WGS84_SRID,
    reproject_utm10n_to_wgs84,
)
from app.docman.utils.shapefile_simplifier import simplify_shpz_if_needed
from flask import current_app
from requests_toolbelt import MultipartEncoder
from werkzeug.exceptions import InternalServerError


def url_encode(s):
    s1 = urllib.parse.quote(s)
    s2 = str.replace(s1, '_', '%2F')
    return str.replace(s2, '-', '%2B')

def sign(message, key):
    key = bytes(key, 'UTF-8')
    message = bytes(message, 'UTF-8')
    digester = hmac.new(key, message, hashlib.sha1)
    signature = digester.digest()
    signature64 = base64.urlsafe_b64encode(signature)
    return str(signature64, 'UTF-8')


BC_ALBERS_SRID = '3005'
# https://apps.gov.bc.ca/pub/geomark/docs/coordinateSystems.html plus WGS 84 / UTM 10N (see below)
SUPPORTED_SRIDS = {
    '4326', '3857', '3005', '26907', '26908', '26909', '26910', '26911', UTM_10N_WGS84_SRID
}
UNSUPPORTED_CRS_MESSAGE = (
    'The shapefile coordinate system (EPSG:{srid}) is not supported. '
    'Supported coordinate systems: BC Albers (EPSG:3005, preferred), WGS 84 (EPSG:4326), '
    'Web Mercator (EPSG:3857), NAD83 / UTM zones 7N-11N (EPSG:26907-26911) '
    'and WGS 84 / UTM zone 10N (EPSG:32610).'
)
UNDETECTABLE_CRS_MESSAGE = 'Unable to determine the shapefile coordinate system from its .prj file.'
# KML/KMZ coordinates are always WGS 84.
KML_SRID = '4326'
ALLOWED_FORMATS = ('shpz', 'kml', 'kmz')


class UnsupportedCoordinateSystem(Exception):
    """The file can't be sent to Geomark because its CRS is unknown or unsupported."""


def detect_shpz_srid(file_path):
    """EPSG code of the shapefile's .prj, or None when it is missing or not recognised."""
    try:
        from pyproj import CRS
        with zipfile.ZipFile(file_path) as archive:
            prj_name = next((n for n in archive.namelist() if n.lower().endswith('.prj')), None)
            if not prj_name:
                return None
            wkt = archive.read(prj_name).decode('utf-8', errors='ignore')
        epsg = CRS.from_wkt(wkt).to_epsg(min_confidence=70)
        return str(epsg) if epsg else None
    except Exception as e:
        current_app.logger.warning(f'Unable to detect shapefile projection: {e}')
        return None


@dataclass
class UploadPreparation:
    """What the temporary validation copy looks like when it is sent to Geomark."""
    source_srid: str
    srid: str
    dimensions_dropped: Optional[bool] = None
    vertices_simplified: bool = False

    def as_response_fields(self):
        return {
            'srid': self.srid,
            'source_srid': self.source_srid,
            'source_bc_albers': self.source_srid == BC_ALBERS_SRID,
            'dimensions_dropped': self.dimensions_dropped,
            'vertices_simplified': self.vertices_simplified,
        }


def _reproject_utm10n(file_path, prep):
    # Same datum as EPSG:4326, so this only changes how the coordinates are written.
    if prep.source_srid == UTM_10N_WGS84_SRID:
        reproject_utm10n_to_wgs84(file_path)
        prep.srid = WGS84_SRID


def _simplify(file_path, prep):
    prep.vertices_simplified = simplify_shpz_if_needed(file_path)


# Applied in order to the temporary validation copy; the uploaded file is never touched.
SHPZ_PREPARATION_STEPS = (_reproject_utm10n, _simplify)


def prepare_for_geomark(file_path, file_extension):
    """Work out the SRID to send and preprocess the temporary copy.

    Raises UnsupportedCoordinateSystem when Geomark can't take the file's CRS.
    """
    if file_extension != 'shpz':
        return UploadPreparation(source_srid=KML_SRID, srid=KML_SRID, dimensions_dropped=False)

    srid = detect_shpz_srid(file_path)
    if not srid:
        raise UnsupportedCoordinateSystem(UNDETECTABLE_CRS_MESSAGE)
    if srid not in SUPPORTED_SRIDS:
        raise UnsupportedCoordinateSystem(UNSUPPORTED_CRS_MESSAGE.format(srid=srid))

    prep = UploadPreparation(source_srid=srid, srid=srid)
    for step in SHPZ_PREPARATION_STEPS:
        step(file_path, prep)
    return prep


@dataclass
class GeomarkResult:
    """Typed view of the dict returned by GeomarkHelper.send_spatial_file_to_geomark."""
    id: Optional[str] = None
    error: Optional[str] = None
    unable_to_validate: bool = False
    temporary_failure: bool = False
    srid: Optional[str] = None
    source_srid: Optional[str] = None
    source_bc_albers: Optional[bool] = None
    dimensions_dropped: Optional[bool] = None
    vertices_simplified: bool = False

    @classmethod
    def from_response(cls, response):
        return cls(
            id=response.get('id'),
            error=response.get('error'),
            unable_to_validate=bool(response.get('unable_to_validate')),
            temporary_failure=bool(response.get('temporary_failure')),
            srid=response.get('srid'),
            source_srid=response.get('source_srid'),
            source_bc_albers=response.get('source_bc_albers'),
            dimensions_dropped=response.get('dimensions_dropped'),
            vertices_simplified=bool(response.get('vertices_simplified')),
        )

    @property
    def reported_srid(self):
        return self.source_srid or self.srid or BC_ALBERS_SRID

    @property
    def is_bc_albers(self):
        if self.source_bc_albers is not None:
            return self.source_bc_albers
        return (self.srid or BC_ALBERS_SRID) == BC_ALBERS_SRID


class GeomarkHelper:
    def __init__(self):
        self.GEOMARK_GROUP = current_app.config['GEOMARK_GROUP']
        self.GEOMARK_URL_BASE = current_app.config['GEOMARK_URL_BASE']
        self.GEOMARK_SECRET_KEY = current_app.config['GEOMARK_SECRET_KEY']
        self.GEOMARK_PERSIST = current_app.config['GEOMARK_PERSIST']
        self.GEOMARK_UPLOAD_TIMEOUT = current_app.config.get('GEOMARK_UPLOAD_TIMEOUT', 300)

        assert self.GEOMARK_URL_BASE, 'GEOMARK_URL_BASE is not set in the configuration'

        if self.GEOMARK_PERSIST:
            assert self.GEOMARK_GROUP, 'GEOMARK_GROUP is not set in the configuration'
            assert self.GEOMARK_SECRET_KEY, 'GEOMARK_SECRET_KEY is not set in the configuration'
            current_app.logger.info('Geomark is configured to persist data')
        else:
            current_app.logger.warning('Geomark is not configured to persist data. GEOMARK_PERSIST is set to False')


    def add_geomark_to_group(self, geomark_id, group_id):
        # Adds geomark to the given group to permanently store it
        # https://test.apps.gov.bc.ca/pub/geomark/docs/rest-api/#ca.bc.gov.geomark.web.rest.GeomarkGroup.addGeomarkToGroup
        current_app.logger.info(f"Adding geomark {geomark_id} to group {group_id}")
        timestamp = str(int(time.time() * 1000))

        signature = sign(f"/geomarkGroups/{group_id}/geomarks/add:{timestamp}:geomarkId={geomark_id}", self.GEOMARK_SECRET_KEY)
        encoded_signature = url_encode(signature)

        url = f"{self.GEOMARK_URL_BASE}/geomarkGroups/{group_id}/geomarks/add?geomarkId={geomark_id}&signature={encoded_signature}&time={timestamp}"
        response = requests.post(url, headers = {'Accept': 'application/json'}, timeout=30)

        if response.status_code != 200:
            raise InternalServerError('Error adding geomark to group. Geomark service returned status code: ' + str(response.status_code))
        
        resp = response.json()

        if resp.get('status') != 'Added':
            current_app.logger.info(resp)
            raise InternalServerError('Error adding geomark to group. Geomark service returned status: ' + resp.get('status', "No status"))

        current_app.logger.info(f"Geomark {geomark_id} successfully added to group {group_id}")

        return resp

    def send_spatial_file_to_geomark(self, file_path):
        file_extension = os.path.splitext(file_path)[1].lstrip('.')
        assert file_extension in ALLOWED_FORMATS, \
            "Invalid file format. Must be one of: 'shpz', 'kml', 'kmz'."

        try:
            prep = prepare_for_geomark(file_path, file_extension)
        except UnsupportedCoordinateSystem as e:
            return {'error': str(e), 'unable_to_validate': True}

        response = self._post_new_geomark(file_path, file_extension, prep.srid)

        if response.status_code < 200 or response.status_code >= 300:
            current_app.logger.error(
                f'Error uploading spatial file to Geomark: status {response.status_code}')
            return {'error': f'Geomark service returned status code: {response.status_code}',
                    'temporary_failure': True}

        if not response.text.strip():
            return None

        try:
            response_data = response.json()
        except ValueError:
            current_app.logger.error('Error uploading spatial file to Geomark: invalid JSON response')
            return {'error': 'Geomark service returned an invalid response',
                    'temporary_failure': True}

        if isinstance(response_data, dict):
            response_data.update(prep.as_response_fields())

        if response_data:
            self._persist_created_geomark(response_data, response.text)

        return response_data

    def _post_new_geomark(self, file_path, file_extension, srid):
        fields = {
            'resultFormat': 'json',
            'format': file_extension,
            'srid': srid,
            'multiple': 'true',
            'allowOverlap': 'true',
        }

        with open(file_path, 'rb') as file:
            multipart_data = MultipartEncoder(fields={
                'body': (os.path.basename(file_path), file, mimetypes.guess_type(file_path)[0]),
                **fields,
            })
            return requests.post(
                f'{self.GEOMARK_URL_BASE}/geomarks/new',
                data=multipart_data,
                headers={'Content-Type': multipart_data.content_type},
                timeout=self.GEOMARK_UPLOAD_TIMEOUT,
            )

    def _persist_created_geomark(self, response_data, response_text):
        geomark_id = response_data.get('id')
        if not geomark_id:
            current_app.logger.error(f'Error uploading spatial file to Geomark: {response_text}')
            return
        current_app.logger.info(f'Geomark {geomark_id} was successfully created')
        if self.GEOMARK_PERSIST:
            self.add_geomark_to_group(geomark_id, self.GEOMARK_GROUP)

    def fetch_geomark_metadata(self, geomark_id):
        """Fetch the Geomark info resource as returned, without remapping field names."""
        if not geomark_id:
            return None

        encoded_id = urllib.parse.quote(str(geomark_id), safe='')
        url = f'{self.GEOMARK_URL_BASE}/geomarks/{encoded_id}.json'
        try:
            response = requests.get(url, headers={'Accept': 'application/json'}, timeout=30)
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            current_app.logger.warning(f'Failed to fetch Geomark metadata for {geomark_id}: {e}')

        return None
