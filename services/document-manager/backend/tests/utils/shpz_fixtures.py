import io
import zipfile

import shapefile

SQUARE = [(0, 0), (0, 1), (1, 1), (1, 0), (0, 0)]


def write_shpz(path, shape_type, parts_per_shape, extra_members=None):
    """Write a zipped shapefile with one record per entry in parts_per_shape.

    Each entry is a list of parts (rings/lines); points may carry Z and M for Z types.
    """
    shp, shx, dbf = io.BytesIO(), io.BytesIO(), io.BytesIO()
    writer = shapefile.Writer(shp=shp, shx=shx, dbf=dbf, shapeType=shape_type)
    writer.field('name', 'C')
    for i, parts in enumerate(parts_per_shape):
        if shape_type == shapefile.POINT:
            writer.point(*parts[0][0])
        elif shape_type == shapefile.POLYGON:
            writer.poly(parts)
        elif shape_type == shapefile.POLYGONZ:
            writer.polyz(parts)
        elif shape_type == shapefile.POLYGONM:
            writer.polym(parts)
        elif shape_type == shapefile.POLYLINE:
            writer.line(parts)
        else:
            raise ValueError(shape_type)
        writer.record(f'record-{i}')
    writer.close()

    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('boundary.shp', shp.getvalue())
        archive.writestr('boundary.shx', shx.getvalue())
        archive.writestr('boundary.dbf', dbf.getvalue())
        for name, content in (extra_members or {}).items():
            archive.writestr(name, content)
    return str(path)


def read_members(path):
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def read_shapes(path):
    members = read_members(path)
    reader = shapefile.Reader(shp=io.BytesIO(members['boundary.shp']),
                              shx=io.BytesIO(members['boundary.shx']))
    return reader.shapeType, reader.shapes()


def noisy_line(count, x0=0.0, y0=0.0):
    """A nearly straight zig-zag line: Douglas-Peucker removes almost all of it."""
    return [(x0 + i, y0 + (0.001 if i % 2 else 0.0)) for i in range(count)]


def noisy_ring(count, x0=0.0, y0=0.0):
    """A closed polygon ring whose bottom edge is a long, nearly straight zig-zag."""
    bottom = noisy_line(count, x0, y0)
    return bottom + [(x0 + count, y0 + 100), (x0, y0 + 100), bottom[0]]
