"""Build a QGIS project with styled layers, a print layout, and a map export."""

from __future__ import annotations

import os
import zipfile
from pathlib import Path

from makueni.config import CRS_UTM37S, DATA_PROCESSED, MAPS, ROOT


def _init_qgis():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from qgis.core import QgsApplication

    QgsApplication.setPrefixPath("/usr", True)
    app = QgsApplication([], False)
    app.initQgis()
    return app


def _graduated(layer, field, ramp_name="RdYlGn", n=5, invert=False):
    from qgis.core import (
        QgsClassificationQuantile,
        QgsGradientColorRamp,
        QgsGraduatedSymbolRenderer,
        QgsStyle,
        QgsSymbol,
    )
    from qgis.PyQt.QtGui import QColor

    symbol = QgsSymbol.defaultSymbol(layer.geometryType())
    ramp = QgsStyle.defaultStyle().colorRamp(ramp_name)
    if ramp is None:
        ramp = QgsGradientColorRamp(QColor("#d73027"), QColor("#1a9850"))
    if invert:
        ramp.invert()
    renderer = QgsGraduatedSymbolRenderer(field)
    renderer.setSourceSymbol(symbol.clone())
    renderer.setClassificationMethod(QgsClassificationQuantile())
    renderer.updateClasses(layer, n)
    renderer.updateColorRamp(ramp)
    layer.setRenderer(renderer)


def _categorized(layer, field, colors):
    from qgis.core import QgsCategorizedSymbolRenderer, QgsRendererCategory, QgsSymbol
    from qgis.PyQt.QtGui import QColor

    cats = []
    for value, hex_color in colors.items():
        symbol = QgsSymbol.defaultSymbol(layer.geometryType())
        symbol.setColor(QColor(hex_color))
        if layer.geometryType() == 0:  # point
            symbol.setSize(2.4)
        cats.append(QgsRendererCategory(value, symbol, str(value)))
    layer.setRenderer(QgsCategorizedSymbolRenderer(field, cats))


def build_qgis_project() -> dict:
    app = _init_qgis()
    from qgis.core import (
        QgsCoordinateReferenceSystem,
        QgsFillSymbol,
        QgsLayoutExporter,
        QgsLayoutItemLabel,
        QgsLayoutItemLegend,
        QgsLayoutItemMap,
        QgsLayoutItemScaleBar,
        QgsLayoutPoint,
        QgsLayoutSize,
        QgsPrintLayout,
        QgsProject,
        QgsRectangle,
        QgsSingleSymbolRenderer,
        QgsUnitTypes,
        QgsVectorLayer,
        QgsLineSymbol,
        QgsMarkerSymbol,
    )
    from qgis.PyQt.QtGui import QColor, QFont

    MAPS.mkdir(parents=True, exist_ok=True)
    gpkg = DATA_PROCESSED / "makueni_access.gpkg"
    project_path = MAPS / "makueni_healthcare_access.qgz"

    project = QgsProject.instance()
    project.clear()
    project.setCrs(QgsCoordinateReferenceSystem(CRS_UTM37S))
    project.setTitle("Makueni healthcare access")
    project.setFileName(str(project_path))

    def add_layer(layer_name, display, style_fn=None):
        uri = f"{gpkg}|layername={layer_name}"
        layer = QgsVectorLayer(uri, display, "ogr")
        if not layer.isValid():
            raise RuntimeError(f"Could not load {uri}")
        if style_fn:
            style_fn(layer)
        project.addMapLayer(layer)
        return layer

    county = add_layer(
        "county",
        "Makueni County",
        lambda lyr: lyr.setRenderer(
            QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "0,0,0,0", "outline_color": "#212529", "outline_width": "0.6"}))
        ),
    )
    add_layer(
        "roads",
        "OSM drive roads",
        lambda lyr: lyr.setRenderer(
            QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({"color": "#adb5bd", "width": "0.15"}))
        ),
    )
    wards = add_layer("wards_access", "Wards — % within 5 km", lambda lyr: _graduated(lyr, "pct_within_5km", "RdYlGn"))
    add_layer("subcounties_access", "Sub-counties — % within 5 km", lambda lyr: _graduated(lyr, "pct_within_5km", "RdYlGn"))
    facilities = add_layer(
        "facilities",
        "Health facilities by type",
        lambda lyr: _categorized(
            lyr,
            "facility_type",
            {
                "Hospital": "#9b2226",
                "Health centre": "#bb3e03",
                "Dispensary": "#0a9396",
                "Clinic": "#005f73",
                "Other": "#6c757d",
            },
        ),
    )

    # Print layout
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName("Makueni access A4")
    page = layout.pageCollection().page(0)
    from qgis.core import QgsLayoutItemPage
    page.setPageSize("A4", QgsLayoutItemPage.Landscape)

    map_item = QgsLayoutItemMap(layout)
    layout.addLayoutItem(map_item)
    map_item.attemptMove(QgsLayoutPoint(12, 22, QgsUnitTypes.LayoutMillimeters))
    map_item.attemptResize(QgsLayoutSize(185, 165, QgsUnitTypes.LayoutMillimeters))
    extent = wards.extent()
    extent.scale(1.08)
    map_item.setExtent(extent)
    map_item.setLayers([facilities, wards, county])
    map_item.setFrameEnabled(True)

    title = QgsLayoutItemLabel(layout)
    title.setText("Healthcare access in Makueni County: share of population within 5 km of a facility")
    title.setFont(QFont("DejaVu Sans", 12, QFont.Bold))
    layout.addLayoutItem(title)
    title.attemptMove(QgsLayoutPoint(12, 8, QgsUnitTypes.LayoutMillimeters))
    title.attemptResize(QgsLayoutSize(270, 10, QgsUnitTypes.LayoutMillimeters))

    legend = QgsLayoutItemLegend(layout)
    legend.setLinkedMap(map_item)
    legend.setTitle("Legend")
    layout.addLayoutItem(legend)
    legend.attemptMove(QgsLayoutPoint(205, 22, QgsUnitTypes.LayoutMillimeters))
    legend.attemptResize(QgsLayoutSize(80, 120, QgsUnitTypes.LayoutMillimeters))

    scale = QgsLayoutItemScaleBar(layout)
    scale.setLinkedMap(map_item)
    scale.setStyle("Single Box")
    scale.setUnits(QgsUnitTypes.DistanceKilometers)
    scale.setNumberOfSegments(4)
    scale.setUnitsPerSegment(10)
    scale.setUnitLabel("km")
    layout.addLayoutItem(scale)
    scale.attemptMove(QgsLayoutPoint(12, 190, QgsUnitTypes.LayoutMillimeters))

    credit = QgsLayoutItemLabel(layout)
    credit.setText(
        "CRS: EPSG:21037 WGS 84 / UTM 37S. Facilities: Maina et al. 2019 + KMHFL/OSM. "
        "Population: WorldPop 2025. Boundaries: geoBoundaries. Roads: OpenStreetMap."
    )
    credit.setFont(QFont("DejaVu Sans", 7))
    layout.addLayoutItem(credit)
    credit.attemptMove(QgsLayoutPoint(70, 190, QgsUnitTypes.LayoutMillimeters))
    credit.attemptResize(QgsLayoutSize(210, 12, QgsUnitTypes.LayoutMillimeters))

    project.layoutManager().addLayout(layout)

    # Save first with absolute paths, then rewrite to relative paths for Windows.
    project.write(str(project_path))

    export_png = MAPS / "qgis_layout_access_5km.png"
    exporter = QgsLayoutExporter(layout)
    settings = QgsLayoutExporter.ImageExportSettings()
    settings.dpi = 150
    exporter.exportToImage(str(export_png), settings)

    app.exitQgis()
    _rewrite_relative_paths(project_path)
    return {"project": str(project_path), "layout_png": str(export_png)}


def QgsLayoutItemPageOrientation_Landscape():
    from qgis.core import QgsLayoutItemPage

    return QgsLayoutItemPage.Landscape


def _rewrite_relative_paths(qgz_path: Path) -> None:
    """Rewrite absolute VM paths so the project opens on another computer."""
    with zipfile.ZipFile(qgz_path, "r") as zf:
        names = zf.namelist()
        qgs_name = next(n for n in names if n.endswith(".qgs"))
        xml = zf.read(qgs_name).decode("utf-8")
        extras = {n: zf.read(n) for n in names if n != qgs_name}

    # Point GeoPackage sources at ../data/processed/makueni_access.gpkg
    replacements = [
        (str(DATA_PROCESSED / "makueni_access.gpkg"), "../data/processed/makueni_access.gpkg"),
        (str(DATA_PROCESSED.resolve() / "makueni_access.gpkg"), "../data/processed/makueni_access.gpkg"),
        (str(ROOT), ".."),
    ]
    for old, new in replacements:
        xml = xml.replace(old, new)
        xml = xml.replace(old.replace("\\", "/"), new)

    tmp = qgz_path.with_suffix(".qgz.tmp")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(qgs_name, xml)
        for name, data in extras.items():
            zf.writestr(name, data)
    tmp.replace(qgz_path)


if __name__ == "__main__":
    print(build_qgis_project())
