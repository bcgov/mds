import os
import zipfile

import pytest
import shapefile
from app.docman.utils.shpz_io import InvalidShpz, read_shpz, rewrite_shpz, serialize_shapes

from tests.utils.shpz_fixtures import SQUARE, read_members, read_shapes, write_shpz


def test_read_shpz_returns_reader_and_member_names(tmp_path):
    path = write_shpz(tmp_path / 'a.shpz', shapefile.POLYGON, [[SQUARE]])

    reader, names = read_shpz(path)

    assert reader.shapeType == shapefile.POLYGON
    assert [list(map(tuple, s.points)) for s in reader.shapes()] == [SQUARE]
    assert names == {'.shp': 'boundary.shp', '.shx': 'boundary.shx', '.dbf': 'boundary.dbf'}


def test_read_shpz_matches_extensions_case_insensitively(tmp_path):
    src = write_shpz(tmp_path / 'a.shpz', shapefile.POLYGON, [[SQUARE]])
    members = read_members(src)
    path = tmp_path / 'upper.shpz'
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('BOUNDARY.SHP', members['boundary.shp'])
        archive.writestr('BOUNDARY.SHX', members['boundary.shx'])

    _, names = read_shpz(str(path))

    assert names == {'.shp': 'BOUNDARY.SHP', '.shx': 'BOUNDARY.SHX'}


def test_read_shpz_rejects_non_zip(tmp_path):
    path = tmp_path / 'not.shpz'
    path.write_bytes(b'not a zip')

    with pytest.raises(InvalidShpz):
        read_shpz(str(path))


@pytest.mark.parametrize('missing', ['boundary.shp', 'boundary.shx'])
def test_read_shpz_rejects_missing_members(tmp_path, missing):
    members = read_members(write_shpz(tmp_path / 'a.shpz', shapefile.POLYGON, [[SQUARE]]))
    path = tmp_path / 'partial.shpz'
    with zipfile.ZipFile(path, 'w') as archive:
        for name, content in members.items():
            if name != missing:
                archive.writestr(name, content)

    with pytest.raises(InvalidShpz):
        read_shpz(str(path))


def test_rewrite_shpz_replaces_only_listed_members(tmp_path):
    path = write_shpz(tmp_path / 'a.shpz', shapefile.POLYGON, [[SQUARE]],
                      extra_members={'boundary.prj': 'old-prj', 'README.txt': 'keep me'})
    original = read_members(path)

    rewrite_shpz(path, {'.prj': 'new-prj', '.shx': b'new-shx'})

    rewritten = read_members(path)
    assert rewritten['boundary.prj'] == b'new-prj'
    assert rewritten['boundary.shx'] == b'new-shx'
    for name in ('boundary.shp', 'boundary.dbf', 'README.txt'):
        assert rewritten[name] == original[name]
    assert list(rewritten) == list(original)


def test_rewrite_shpz_cleans_up_and_keeps_original_on_failure(tmp_path, monkeypatch):
    path = write_shpz(tmp_path / 'a.shpz', shapefile.POLYGON, [[SQUARE]])
    original = read_members(path)
    temp_paths = []

    def failing_move(src, dst):
        temp_paths.append(src)
        raise OSError('disk full')

    monkeypatch.setattr('app.docman.utils.shpz_io.shutil.move', failing_move)

    with pytest.raises(OSError):
        rewrite_shpz(path, {'.shp': b'broken'})

    assert read_members(path) == original
    assert temp_paths and not os.path.exists(temp_paths[0])


def test_serialize_shapes_round_trips(tmp_path):
    path = write_shpz(tmp_path / 'a.shpz', shapefile.POLYGON, [[SQUARE], [SQUARE]])
    reader, _ = read_shpz(path)

    shp_bytes, shx_bytes = serialize_shapes(reader.shapeType, reader.shapes())
    rewrite_shpz(path, {'.shp': shp_bytes, '.shx': shx_bytes})

    shape_type, shapes = read_shapes(path)
    assert shape_type == shapefile.POLYGON
    assert [list(map(tuple, s.points)) for s in shapes] == [SQUARE, SQUARE]
