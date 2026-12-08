import pytest
import shapefile
from app.docman.utils.shapefile_reproject import reproject_utm10n_to_wgs84
from app.docman.utils.shpz_io import InvalidShpz
from flask import Flask

from tests.utils.shpz_fixtures import read_members, read_shapes, write_shpz

# 500000 E is the zone 10 central meridian (123 W).
UTM_RING = [(500000, 5500000), (500000, 5510000), (510000, 5510000), (510000, 5500000), (500000, 5500000)]


@pytest.fixture
def app_context():
    with Flask(__name__).app_context():
        yield


def test_reprojects_points_and_rewrites_prj(tmp_path, app_context):
    path = write_shpz(tmp_path / 'a.shpz', shapefile.POLYGON, [[UTM_RING]],
                      extra_members={'boundary.prj': 'UTM 10N'})
    dbf_before = read_members(path)['boundary.dbf']

    assert reproject_utm10n_to_wgs84(path) is True

    shape_type, shapes = read_shapes(path)
    assert shape_type == shapefile.POLYGON
    points = shapes[0].points
    assert len(points) == len(UTM_RING)
    assert points[0][0] == pytest.approx(-123.0)
    assert points[0][1] == pytest.approx(49.6525, abs=1e-3)
    assert all(-124 < lon < -122 and 49 < lat < 50 for lon, lat in points)
    assert tuple(points[0]) == tuple(points[-1])

    members = read_members(path)
    assert b'GCS_WGS_1984' in members['boundary.prj']
    assert members['boundary.dbf'] == dbf_before


def test_preserves_parts_and_z_values(tmp_path, app_context):
    ring_z = [(x, y, 7.0, 0.0) for x, y in UTM_RING]
    hole = [(502000, 5502000, 1.0, 0.0), (508000, 5502000, 1.0, 0.0),
            (508000, 5508000, 1.0, 0.0), (502000, 5502000, 1.0, 0.0)]
    path = write_shpz(tmp_path / 'a.shpz', shapefile.POLYGONZ, [[ring_z, hole]])

    reproject_utm10n_to_wgs84(path)

    shape_type, shapes = read_shapes(path)
    assert shape_type == shapefile.POLYGONZ
    assert list(shapes[0].parts) == [0, len(ring_z)]
    assert list(shapes[0].z) == [7.0] * len(ring_z) + [1.0] * len(hole)


def test_rejects_zip_without_shapefile(tmp_path, app_context):
    path = tmp_path / 'bad.shpz'
    path.write_bytes(b'nope')

    with pytest.raises(InvalidShpz):
        reproject_utm10n_to_wgs84(str(path))
