import shapefile
from app.docman.utils.shpz_io import read_shpz, rewrite_shpz, serialize_shapes
from flask import current_app

# WGS 84 / UTM zone 10N is not a Geomark-supported SRID. It shares the WGS 84 datum with
# EPSG:4326, so the temporary validation copy is expressed in 4326 (no datum shift).
UTM_10N_WGS84_SRID = '32610'
WGS84_SRID = '4326'


def reproject_utm10n_to_wgs84(file_path):
    """Rewrite the temporary validation copy from EPSG:32610 to EPSG:4326 (XY only)."""
    # Imported lazily: pyproj is heavy and only needed for this one CRS.
    from pyproj import CRS, Transformer

    reader, _ = read_shpz(file_path)
    shape_type = reader.shapeType
    transformer = Transformer.from_crs(32610, 4326, always_xy=True)

    shapes = [
        shapefile.Shape(
            shapeType=shape_type,
            points=[transformer.transform(x, y) for x, y in shape.points],
            parts=shape.parts,
            z=getattr(shape, 'z', None) or None,
            m=getattr(shape, 'm', None) or None,
        )
        for shape in reader.shapes()
    ]
    shp_bytes, shx_bytes = serialize_shapes(shape_type, shapes)
    rewrite_shpz(file_path, {
        '.shp': shp_bytes,
        '.shx': shx_bytes,
        '.prj': CRS.from_epsg(4326).to_wkt(version='WKT1_ESRI'),
    })

    current_app.logger.info('Re-expressed temporary validation copy from EPSG:32610 to EPSG:4326')
    return True
