import math

import shapefile
from app.docman.utils.shpz_io import InvalidShpz, read_shpz, rewrite_shpz, serialize_shapes
from flask import current_app

# Geomark rejects geometries with more than 20,000 vertices.
GEOMARK_MAX_VERTICES = 20000
# Simplification aims below the hard limit to leave some headroom.
TARGET_VERTICES = 19000
INITIAL_TOLERANCE_RATIO = 1e-4  # of the bbox's largest dimension
MAX_ITERATIONS = 40

POLYGON_TYPES = {shapefile.POLYGON, shapefile.POLYGONZ, shapefile.POLYGONM}
POLYLINE_TYPES = {shapefile.POLYLINE, shapefile.POLYLINEZ, shapefile.POLYLINEM}


def _douglas_peucker(points, tolerance):
    """Indices of the points to keep; the first and last point are always kept.

    Douglas-Peucker line simplification
    (https://en.wikipedia.org/wiki/Ramer%E2%80%93Douglas%E2%80%93Peucker_algorithm):

    1. Draw a straight line from the first to the last point of a run of points.
    2. Find the point farthest (perpendicular distance) from that line.
    3. If it is farther than `tolerance`, keep it and repeat steps 1-3 on the two
       sub-runs either side of it; otherwise every point in between is dropped.

    The result never deviates from the original by more than `tolerance` (in the
    coordinates' units), so a larger tolerance removes more vertices. This is
    implemented iteratively with an explicit stack to avoid recursion limits on
    large rings. If the first and last point coincide (a closed ring), the line has
    zero length and distance falls back to the straight-line distance from that point.
    """
    count = len(points)
    keep = [False] * count
    keep[0] = keep[-1] = True
    stack = [(0, count - 1)]
    while stack:
        start, end = stack.pop()
        if end <= start + 1:
            continue
        x1, y1 = points[start][0], points[start][1]
        dx, dy = points[end][0] - x1, points[end][1] - y1
        length = math.hypot(dx, dy)
        max_dist, index = -1.0, start
        for i in range(start + 1, end):
            px, py = points[i][0] - x1, points[i][1] - y1
            dist = abs(dx * py - dy * px) / length if length else math.hypot(px, py)
            if dist > max_dist:
                max_dist, index = dist, i
        if max_dist > tolerance:
            keep[index] = True
            stack.append((start, index))
            stack.append((index, end))
    return [i for i, flag in enumerate(keep) if flag]


def _simplify_shape(shape, shape_type, tolerance):
    if not shape.points or shape_type not in POLYGON_TYPES | POLYLINE_TYPES:
        return shape

    min_points = 4 if shape_type in POLYGON_TYPES else 2
    has_z = hasattr(shape, 'z') and shape.z
    has_m = hasattr(shape, 'm') and shape.m
    bounds = list(shape.parts) + [len(shape.points)]

    points, z_values, m_values, parts = [], [], [], []
    for start, end in zip(bounds[:-1], bounds[1:]):
        ring = shape.points[start:end]
        kept = _douglas_peucker(ring, tolerance) if len(ring) > min_points else None
        if kept is None or len(kept) < min_points:
            kept = list(range(len(ring)))
        parts.append(len(points))
        for i in kept:
            points.append(ring[i])
            if has_z:
                z_values.append(shape.z[start + i])
            if has_m:
                m_values.append(shape.m[start + i])

    return shapefile.Shape(
        shapeType=shape.shapeType,
        points=points,
        parts=parts,
        z=z_values if has_z else None,
        m=m_values if has_m else None,
    )




def _vertex_count(shapes):
    return sum(len(s.points) for s in shapes)


def simplify_to_limit(shapes, shape_type, bbox, target=TARGET_VERTICES):
    """Douglas-Peucker with a tolerance (in the data's units) that doubles until the shapes fit.

    Returns (simplified_shapes, tolerance), or (None, tolerance) if the target was not reached.
    """
    tolerance = max(bbox[2] - bbox[0], bbox[3] - bbox[1]) * INITIAL_TOLERANCE_RATIO or 1e-9
    for _ in range(MAX_ITERATIONS):
        simplified = [_simplify_shape(s, shape_type, tolerance) for s in shapes]
        if _vertex_count(simplified) <= target:
            return simplified, tolerance
        tolerance *= 2
    return None, tolerance


def simplify_shpz_if_needed(file_path, max_vertices=TARGET_VERTICES):
    """Reduce a zipped shapefile in place when it has too many vertices for Geomark.

    Z/M values of the retained vertices are preserved, and the .dbf, .prj and other members
    are left untouched. Returns True only if the file was modified; if the vertex target
    cannot be reached the file is left as is (Geomark will report the limit itself).
    """
    try:
        reader, _ = read_shpz(file_path)
    except InvalidShpz:
        return False

    shape_type = reader.shapeType
    if shape_type not in POLYGON_TYPES | POLYLINE_TYPES:
        return False

    shapes = reader.shapes()
    original_count = _vertex_count(shapes)
    if original_count <= GEOMARK_MAX_VERTICES:
        return False

    simplified, tolerance = simplify_to_limit(shapes, shape_type, reader.bbox, max_vertices)
    if simplified is None:
        current_app.logger.warning(
            f'Unable to simplify shapefile below {max_vertices} vertices '
            f'(started at {original_count}, final tolerance {tolerance})')
        return False

    shp_bytes, shx_bytes = serialize_shapes(shape_type, simplified)
    rewrite_shpz(file_path, {'.shp': shp_bytes, '.shx': shx_bytes})

    current_app.logger.warning(
        f'Simplified shapefile from {original_count} to {_vertex_count(simplified)} '
        f'vertices (tolerance {tolerance}) to satisfy Geomark vertex limit')
    return True
