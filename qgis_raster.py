"""Удирдамжийн 3×3 жишээг QGIS-д дахин ангилж, ойн талбайг тооцно."""
import sys
from pathlib import Path
from tempfile import mkdtemp
import numpy as np
from osgeo import gdal, osr
from qgis.core import (QgsRasterLayer, QgsProject, QgsRasterShader, QgsColorRampShader,
                       QgsSingleBandPseudoColorRenderer, QgsPalettedRasterRenderer,
                       QgsMultiBandColorRenderer)
from qgis.PyQt.QtGui import QColor
import processing

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
from raster_algorithms import DEM, COVER, CLASSES, HEIGHTS, area_by_class

out = Path(mkdtemp(prefix="lab7-", dir=root))
crs = osr.SpatialReference()
crs.ImportFromEPSG(32648)


def raster(name, bands):
    path = str(out / (name + ".tif"))
    ds = gdal.GetDriverByName("GTiff").Create(path, 3, 3, len(bands), gdal.GDT_Int16)
    ds.SetProjection(crs.ExportToWkt())
    ds.SetGeoTransform((650000, 30, 0, 5305090, 0, -30))
    for i, data in enumerate(bands, 1):
        ds.GetRasterBand(i).WriteArray(np.asarray(data))
    ds = None
    return QgsRasterLayer(path, name)


def reclass(layer, table, boundaries, name):
    return processing.run("native:reclassifybytable", {
        "INPUT_RASTER": layer, "RASTER_BAND": 1, "TABLE": table,
        "RANGE_BOUNDARIES": boundaries, "NODATA_FOR_MISSING": True,
        "NO_DATA": -9999, "DATA_TYPE": 1, "OUTPUT": str(out / name)})["OUTPUT"]


dem = raster("dem", [DEM])
cover = raster("landcover", [COVER])
colors = dict(zip(CLASSES, ["#18753b", "#36894c", "#579c5b", "#ca9565", "#599bcc", "#cbbc71"]))
palette = [QgsPalettedRasterRenderer.Class(v, QColor(color), str(v)) for v, color in colors.items()]
cover.setRenderer(QgsPalettedRasterRenderer(cover.dataProvider(), 1, palette))
ramp = QgsColorRampShader()
ramp.setColorRampType(QgsColorRampShader.Interpolated)
ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(v, QColor(col), str(v))
                           for v, col in [(5,"#d9f0a3"), (65,"#78c679"), (120,"#80552c")]])
shader = QgsRasterShader()
shader.setRasterShaderFunction(ramp)
dem.setRenderer(QgsSingleBandPseudoColorRenderer(dem.dataProvider(), 1, shader))
rgb = raster("rgb", [[[QColor(colors[v]).getRgb()[k] for v in row] for row in COVER] for k in range(3)])
rgb.setRenderer(QgsMultiBandColorRenderer(rgb.dataProvider(), 1, 2, 3))

# Бүхэл утгатай DEM дээр сүүлчийн ангид 175 м-ийг оруулна.
h = reclass(dem, [x for lo, hi, code in HEIGHTS for x in (lo, hi + int(hi == 175), code)], 1, "height.tif")
c = reclass(cover, [x for key, code in CLASSES.items() for x in (key, key, code)], 2, "cover.tif")
summed = processing.run("gdal:rastercalculator", {"INPUT_A": h, "BAND_A": 1, "INPUT_B": c, "BAND_B": 1,
    "FORMULA": "A+B", "RTYPE": 1, "NO_DATA": -9999, "OUTPUT": str(out/"overlay.tif")})["OUTPUT"]
mask = processing.run("gdal:rastercalculator", {"INPUT_A": summed, "BAND_A": 1, "FORMULA": "A==104",
    "RTYPE": 0, "NO_DATA": 255, "OUTPUT": str(out/"forest.tif")})["OUTPUT"]
areas = area_by_class(gdal.Open(mask).ReadAsArray().tolist(), 30)
assert areas == {0: 5400, 1: 2700}
for layer in [dem, cover, rgb, QgsRasterLayer(h, "Өндрийн анги"), QgsRasterLayer(c, "Бүрхэвчийн анги"),
              QgsRasterLayer(summed, "Давхцуулалт"), QgsRasterLayer(mask, "60–100 м дэх ой")]:
    QgsProject.instance().addMapLayer(layer)
print("Ойн талбай:", areas[1], "м². Гаралтын хавтас:", out)
