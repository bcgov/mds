import io
import math
import os
import shutil
import tempfile
import zipfile

import shapefile
from flask import current_app

# Geomark rejects geometries with more than 20,000 vertices.
GEOMARK_MAX_VERTICES = 20000
TARGET_VERTICES = 19000
MAX_ITERATIONS = 40

POLYGON_TYPES = {shapefile.POLYGON, shapefile.POLYGONZ, shapefile.POLYGONM}
POLYLINE_TYPES = {shapefile.POLYLINE, shapefile.POLYLINEZ, shapefile.POLYLINEM}


def _douglas_peucker(points, tolerance):
    """Indices of the points to keep; the first and last point are always kept."""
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


def simplify_shpz_if_needed(file_path, max_vertices=TARGET_VERTICES):
    """Reduce a zipped shapefile in place when it has too many vertices for Geomark.

    Uses Douglas-Peucker with a tolerance (in the file's units) that doubles until the
    vertex count fits. Z/M values of the retained vertices are preserved, and the .dbf,
    .prj and other members are left untouched. Returns True if the file was modified.
    """
    try:
        with zipfile.ZipFile(file_path) as zf:
            names = {os.path.splitext(n)[1].lower(): n for n in zf.namelist()}
            if '.shp' not in names or '.shx' not in names:
                return False
            shp_bytes, shx_bytes = zf.read(names['.shp']), zf.read(names['.shx'])
    except zipfile.BadZipFile:
        return False

    reader = shapefile.Reader(shp=io.BytesIO(shp_bytes), shx=io.BytesIO(shx_bytes))
    shape_type = reader.shapeType
    if shape_type not in POLYGON_TYPES | POLYLINE_TYPES:
        return False

    shapes = reader.shapes()
    original_count = _vertex_count(shapes)
    if original_count <= GEOMARK_MAX_VERTICES:
        return False

    bbox = reader.bbox
    tolerance = max(bbox[2] - bbox[0], bbox[3] - bbox[1]) * 1e-6 or 1e-9
    simplified = shapes
    for _ in range(MAX_ITERATIONS):
        simplified = [_simplify_shape(s, shape_type, tolerance) for s in shapes]
        if _vertex_count(simplified) <= max_vertices:
            break
        tolerance *= 2

    shp_out, shx_out = io.BytesIO(), io.BytesIO()
    writer = shapefile.Writer(shp=shp_out, shx=shx_out, dbf=io.BytesIO(), shapeType=shape_type)
    writer.field('_', 'C', size=1)
    for shape in simplified:
        writer.shape(shape)
        writer.record('')
    writer.close()

    fd, tmp_path = tempfile.mkstemp(suffix='.shpz')
    os.close(fd)
    try:
        with zipfile.ZipFile(file_path) as zin, \
                zipfile.ZipFile(tmp_path, 'w', zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                if item.filename == names['.shp']:
                    zout.writestr(item.filename, shp_out.getvalue())
                elif item.filename == names['.shx']:
                    zout.writestr(item.filename, shx_out.getvalue())
                else:
                    zout.writestr(item, zin.read(item.filename))
        shutil.move(tmp_path, file_path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    current_app.logger.warning(
        f'Simplified shapefile from {original_count} to {_vertex_count(simplified)} '
        f'vertices (tolerance {tolerance}) to satisfy Geomark vertex limit')
    return True


# WGS 84 / UTM zone 10N is not a Geomark-supported SRID. It shares the WGS 84 datum with
# EPSG:4326, so the temporary validation copy is expressed in 4326 (no datum shift).
UTM_10N_WGS84_SRID = '32610'
WGS84_SRID = '4326'


def reproject_utm10n_to_wgs84(file_path):
    """Rewrite the temporary validation copy from EPSG:32610 to EPSG:4326 (XY only)."""
    from pyproj import CRS, Transformer

    with zipfile.ZipFile(file_path) as zf:
        names = {os.path.splitext(n)[1].lower(): n for n in zf.namelist()}
        shp_bytes, shx_bytes = zf.read(names['.shp']), zf.read(names['.shx'])

    reader = shapefile.Reader(shp=io.BytesIO(shp_bytes), shx=io.BytesIO(shx_bytes))
    shape_type = reader.shapeType
    transformer = Transformer.from_crs(32610, 4326, always_xy=True)

    shp_out, shx_out = io.BytesIO(), io.BytesIO()
    writer = shapefile.Writer(shp=shp_out, shx=shx_out, dbf=io.BytesIO(), shapeType=shape_type)
    writer.field('_', 'C', size=1)
    for shape in reader.shapes():
        points = [transformer.transform(x, y) for x, y in shape.points]
        writer.shape(shapefile.Shape(
            shapeType=shape_type,
            points=points,
            parts=shape.parts,
            z=getattr(shape, 'z', None) or None,
            m=getattr(shape, 'm', None) or None,
        ))
        writer.record('')
    writer.close()

    prj_wkt = CRS.from_epsg(4326).to_wkt(version='WKT1_ESRI')
    fd, tmp_path = tempfile.mkstemp(suffix='.shpz')
    os.close(fd)
    try:
        with zipfile.ZipFile(file_path) as zin, \
                zipfile.ZipFile(tmp_path, 'w', zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                ext = os.path.splitext(item.filename)[1].lower()
                if ext == '.shp':
                    zout.writestr(item.filename, shp_out.getvalue())
                elif ext == '.shx':
                    zout.writestr(item.filename, shx_out.getvalue())
                elif ext == '.prj':
                    zout.writestr(item.filename, prj_wkt)
                else:
                    zout.writestr(item, zin.read(item.filename))
        shutil.move(tmp_path, file_path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    current_app.logger.info('Re-expressed temporary validation copy from EPSG:32610 to EPSG:4326')
    return True
