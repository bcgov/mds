import io
import os
import shutil
import tempfile
import zipfile

import shapefile


class InvalidShpz(Exception):
    """The zip does not contain both a .shp and a .shx member."""


def read_shpz(file_path):
    """Return (reader, member names by lowercase extension) for a zipped shapefile."""
    try:
        with zipfile.ZipFile(file_path) as zf:
            names = {os.path.splitext(n)[1].lower(): n for n in zf.namelist()}
            if '.shp' not in names or '.shx' not in names:
                raise InvalidShpz('Zip must contain .shp and .shx members')
            shp_bytes, shx_bytes = zf.read(names['.shp']), zf.read(names['.shx'])
    except zipfile.BadZipFile as e:
        raise InvalidShpz('Not a valid zip file') from e

    reader = shapefile.Reader(shp=io.BytesIO(shp_bytes), shx=io.BytesIO(shx_bytes))
    return reader, names


def serialize_shapes(shape_type, shapes):
    """Return (shp_bytes, shx_bytes) for the shapes; attributes are not written."""
    shp_out, shx_out = io.BytesIO(), io.BytesIO()
    writer = shapefile.Writer(shp=shp_out, shx=shx_out, dbf=io.BytesIO(), shapeType=shape_type)
    writer.field('_', 'C', size=1)
    for shape in shapes:
        writer.shape(shape)
        writer.record('')
    writer.close()
    return shp_out.getvalue(), shx_out.getvalue()


def rewrite_shpz(file_path, replacements):
    """Replace zip members in place; keys are lowercase extensions (e.g. '.shp'), values bytes/str.

    All other members are copied unchanged.
    """
    fd, tmp_path = tempfile.mkstemp(suffix='.shpz')
    os.close(fd)
    try:
        with zipfile.ZipFile(file_path) as zin, \
                zipfile.ZipFile(tmp_path, 'w', zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                ext = os.path.splitext(item.filename)[1].lower()
                if ext in replacements:
                    zout.writestr(item.filename, replacements[ext])
                else:
                    zout.writestr(item, zin.read(item.filename))
        shutil.move(tmp_path, file_path)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
