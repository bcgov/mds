import pytest
import shapefile
from app.docman.utils import shapefile_simplifier
from app.docman.utils.shapefile_simplifier import (
    GEOMARK_MAX_VERTICES,
    _douglas_peucker,
    _simplify_shape,
    simplify_shpz_if_needed,
    simplify_to_limit,
)
from flask import Flask

from tests.utils.shpz_fixtures import (
    SQUARE,
    noisy_line,
    noisy_ring,
    read_members,
    read_shapes,
    write_shpz,
)


@pytest.fixture
def app_context():
    with Flask(__name__).app_context():
        yield


class TestDouglasPeucker:
    def test_collinear_points_reduce_to_endpoints(self):
        points = [(i, 2 * i) for i in range(10)]
        assert _douglas_peucker(points, 0.01) == [0, 9]

    def test_keeps_point_beyond_tolerance(self):
        points = [(0, 0), (1, 0), (2, 5), (3, 0), (4, 0)]
        assert _douglas_peucker(points, 1) == [0, 2, 4]

    def test_drops_point_within_tolerance(self):
        points = [(0, 0), (1, 0.5), (2, 0)]
        assert _douglas_peucker(points, 1) == [0, 2]
        assert _douglas_peucker(points, 0.1) == [0, 1, 2]

    def test_closed_ring_uses_distance_from_start_point(self):
        # First == last, so the baseline has zero length.
        assert _douglas_peucker(SQUARE, 0.5) == [0, 1, 2, 3, 4]
        assert _douglas_peucker(SQUARE, 10) == [0, 4]

    def test_result_stays_within_tolerance(self):
        points = noisy_line(500)
        assert _douglas_peucker(points, 0.01) == [0, 499]
        # Tolerance below the zig-zag amplitude keeps every vertex.
        assert _douglas_peucker(points, 0.0001) == list(range(500))


def _shapes(tmp_path, shape_type, parts_per_shape):
    path = write_shpz(tmp_path / 'in.shpz', shape_type, parts_per_shape)
    return read_shapes(path)[1]


class TestSimplifyShape:
    def test_simplifies_each_part_independently(self, tmp_path):
        ring_a = noisy_ring(50)
        ring_b = noisy_ring(30, x0=1000)
        shape = _shapes(tmp_path, shapefile.POLYGON, [[ring_a, ring_b]])[0]

        result = _simplify_shape(shape, shapefile.POLYGON, 0.01)

        assert len(result.parts) == 2
        assert result.parts[0] == 0
        part_a = result.points[:result.parts[1]]
        part_b = result.points[result.parts[1]:]
        assert [tuple(p) for p in part_a] == [ring_a[0], ring_a[49], ring_a[50], ring_a[51], ring_a[0]]
        assert [tuple(p) for p in part_b] == [ring_b[0], ring_b[29], ring_b[30], ring_b[31], ring_b[0]]

    def test_polygon_ring_never_drops_below_four_points(self, tmp_path):
        shape = _shapes(tmp_path, shapefile.POLYGON, [[SQUARE]])[0]

        result = _simplify_shape(shape, shapefile.POLYGON, 1000)

        assert [tuple(p) for p in result.points] == SQUARE

    def test_polyline_can_reduce_to_two_points(self, tmp_path):
        shape = _shapes(tmp_path, shapefile.POLYLINE, [[noisy_line(100)]])[0]

        result = _simplify_shape(shape, shapefile.POLYLINE, 1)

        assert [tuple(p) for p in result.points] == [(0, 0), (99, 0.001)]

    def test_preserves_z_and_m_of_kept_vertices(self, tmp_path):
        ring = [(x, y, float(i), float(100 + i)) for i, (x, y) in enumerate(noisy_ring(20)[:-1])]
        ring.append(ring[0])
        shape = _shapes(tmp_path, shapefile.POLYGONZ, [[ring]])[0]

        result = _simplify_shape(shape, shapefile.POLYGONZ, 0.01)

        kept = [0, 19, 20, 21, 22]
        assert list(result.z) == [ring[i][2] for i in kept]
        assert list(result.m) == [ring[i][3] for i in kept]

    def test_non_line_types_are_returned_unchanged(self, tmp_path):
        shape = _shapes(tmp_path, shapefile.POINT, [[[(1, 2)]]])[0]
        assert _simplify_shape(shape, shapefile.POINT, 1) is shape


class TestSimplifyToLimit:
    def test_returns_shapes_within_target(self, tmp_path):
        shapes = _shapes(tmp_path, shapefile.POLYGON, [[noisy_ring(1000)]])

        simplified, tolerance = simplify_to_limit(shapes, shapefile.POLYGON, (0, 0, 1000, 100), 10)

        assert sum(len(s.points) for s in simplified) <= 10
        assert tolerance > 0

    def test_returns_none_when_target_unreachable(self, tmp_path):
        # Each square ring is already at the 5-point minimum.
        shapes = _shapes(tmp_path, shapefile.POLYGON, [[SQUARE]] * 5)

        simplified, _ = simplify_to_limit(shapes, shapefile.POLYGON, (0, 0, 1, 1), 10)

        assert simplified is None


class TestSimplifyShpzIfNeeded:
    def test_leaves_small_files_untouched(self, tmp_path, app_context):
        path = write_shpz(tmp_path / 'a.shpz', shapefile.POLYGON, [[noisy_ring(100)]])
        before = read_members(path)

        assert simplify_shpz_if_needed(path) is False
        assert read_members(path) == before

    def test_ignores_invalid_zip(self, tmp_path, app_context):
        path = tmp_path / 'bad.shpz'
        path.write_bytes(b'nope')

        assert simplify_shpz_if_needed(str(path)) is False

    def test_ignores_point_shapefiles(self, tmp_path, app_context):
        path = write_shpz(tmp_path / 'a.shpz', shapefile.POINT, [[[(1, 2)]]])
        assert simplify_shpz_if_needed(path) is False

    def test_simplifies_large_file_and_keeps_other_members(self, tmp_path, app_context):
        ring = noisy_ring(GEOMARK_MAX_VERTICES + 1000)
        path = write_shpz(tmp_path / 'a.shpz', shapefile.POLYGON, [[ring]],
                          extra_members={'boundary.prj': 'PRJ'})
        before = read_members(path)

        assert simplify_shpz_if_needed(path) is True

        after = read_members(path)
        assert after['boundary.dbf'] == before['boundary.dbf']
        assert after['boundary.prj'] == before['boundary.prj']
        shape_type, shapes = read_shapes(path)
        assert shape_type == shapefile.POLYGON
        assert len(shapes) == 1
        assert 4 <= len(shapes[0].points) <= shapefile_simplifier.TARGET_VERTICES
        assert tuple(shapes[0].points[0]) == tuple(shapes[0].points[-1]) == ring[0]

    def test_leaves_file_untouched_when_target_unreachable(self, tmp_path, app_context):
        squares = [[[(x + i * 2, y) for x, y in SQUARE]] for i in range(GEOMARK_MAX_VERTICES // 5 + 1)]
        path = write_shpz(tmp_path / 'a.shpz', shapefile.POLYGON, squares)
        before = read_members(path)

        assert simplify_shpz_if_needed(path) is False
        assert read_members(path) == before
