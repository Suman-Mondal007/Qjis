"""
================================================================================
Project     : Howrah GIS QC & Digitization Portfolio
Script      : 02_setup_project.py
Description : Builds and configures the master QGIS Project (06_qgis_project/howrah_qc.qgz).
              - Sets Project CRS to EPSG:32645 (UTM Zone 45N)
              - Imports spatial layers from 02_data/howrah_digitization.gpkg
              - Applies production cartographic styling:
                  * roads     : Categorized by road_class with hierarchical hierarchy
                  * buildings : Semi-transparent architectural fill with crisp stroke
                  * wards     : Transparent fill, bold dashed administrative border, halo labels
                  * aoi       : Bold crimson dash-dot project boundary
                  * qc_errors : High-visibility categorized severity markers
              - Adds reference XYZ basemaps: Esri World Imagery & OpenStreetMap Standard
              - Configures drawing order, layer tree groupings, and saves as .qgz project.
Run Modes   : 1. QGIS Python Console (Ctrl+Alt+P inside QGIS)
              2. Standalone OSGeo4W Python (python-qgis)
================================================================================
"""

import os
import sys

# ==============================================================================
# CONFIGURATION BLOCK
# ==============================================================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

CONFIG = {
    # Path to master GeoPackage database
    "GPKG_PATH": os.path.join(PROJECT_ROOT, "02_data", "howrah_digitization.gpkg"),
    # Path to target QGIS project file
    "OUTPUT_PROJECT": os.path.join(PROJECT_ROOT, "06_qgis_project", "howrah_qc.qgz"),
    # Target Project CRS (WGS 84 / UTM Zone 45N)
    "PROJECT_CRS": "EPSG:32645",
    # Reference XYZ basemap sources
    "BASEMAPS": [
        {
            "name": "Esri World Imagery (Satellite)",
            "url": "type=xyz&url=https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}&zmax=19&zmin=0",
            "visible": True,
            "opacity": 1.0
        },
        {
            "name": "OpenStreetMap Standard (Reference)",
            "url": "type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmax=19&zmin=0",
            "visible": False,
            "opacity": 0.8
        }
    ]
}

# ==============================================================================
# ENVIRONMENT & PYQGIS INITIALIZATION
# ==============================================================================
IS_STANDALONE = False
qgs_app = None

try:
    from qgis.core import (
        QgsApplication,
        QgsCoordinateReferenceSystem,
        QgsProject,
        QgsVectorLayer,
        QgsRasterLayer,
        QgsSymbol,
        QgsSimpleLineSymbolLayer,
        QgsSimpleFillSymbolLayer,
        QgsSimpleMarkerSymbolLayer,
        QgsCategorizedSymbolRenderer,
        QgsRendererCategory,
        QgsSingleSymbolRenderer,
        QgsPalLayerSettings,
        QgsVectorLayerSimpleLabeling,
        QgsTextFormat,
        QgsTextBufferSettings,
        QgsLayerTreeGroup,
        QgsLayerTreeLayer
    )
    from PyQt5.QtGui import QColor, QFont
    from PyQt5.QtCore import Qt
except ImportError:
    print("[ERROR] PyQGIS libraries not found in this Python interpreter.")
    print("Please execute inside the QGIS Python Console or via OSGeo4W Shell ('python-qgis').")
    sys.exit(1)

if "iface" not in globals():
    IS_STANDALONE = True
    print("[INFO] Standalone execution mode. Initializing QgsApplication...")
    qgs_app = QgsApplication([], False)
    qgs_app.initQgis()


# ==============================================================================
# STYLING ENGINE FUNCTIONS
# ==============================================================================

def style_aoi(layer):
    """Styles the AOI boundary with a distinct crimson dash-dot line and no fill."""
    symbol = QgsSymbol.defaultSymbol(layer.geometryType())
    sym_layer = symbol.symbolLayer(0)
    sym_layer.setStrokeColor(QColor(220, 20, 60, 255))      # Crimson
    sym_layer.setStrokeWidth(1.0)
    sym_layer.setStrokeStyle(Qt.DashDotLine)
    sym_layer.setBrushStyle(Qt.NoBrush)                      # Completely transparent fill
    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


def style_wards(layer):
    """Styles Wards with transparent fill, bold dashed boundary and white-halo labels."""
    # 1. Geometry symbology: No fill, purple dashed border
    symbol = QgsSymbol.defaultSymbol(layer.geometryType())
    sym_layer = symbol.symbolLayer(0)
    sym_layer.setStrokeColor(QColor(128, 0, 128, 255))      # Deep Purple
    sym_layer.setStrokeWidth(0.8)
    sym_layer.setStrokeStyle(Qt.DashLine)
    sym_layer.setBrushStyle(Qt.NoBrush)                      # Transparent fill
    layer.setRenderer(QgsSingleSymbolRenderer(symbol))

    # 2. Administrative Labels: Ward No with high-contrast halo buffer
    label_settings = QgsPalLayerSettings()
    label_settings.fieldName = "'Ward ' || coalesce(to_string(\"ward_no\"), \"ward_name\", '')"
    label_settings.isExpression = True

    text_format = QgsTextFormat()
    font = QFont("Arial", 9, QFont.Bold)
    text_format.setFont(font)
    text_format.setColor(QColor(80, 0, 80))

    # Halo Buffer
    buffer = QgsTextBufferSettings()
    buffer.setEnabled(True)
    buffer.setSize(1.2)
    buffer.setColor(QColor(255, 255, 255, 230))
    text_format.setBuffer(buffer)

    label_settings.setFormat(text_format)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(label_settings))
    layer.setLabelsEnabled(True)
    layer.triggerRepaint()


def style_roads(layer):
    """Styles Roads categorized by road_class with clear visual hierarchy."""
    class_styles = [
        # (value, label, hex_color, stroke_width_mm, dash_style)
        ("Primary", "Primary Arterial / Highway", "#d73027", 1.2, Qt.SolidLine),
        ("Secondary", "Secondary Collector", "#f46d43", 0.9, Qt.SolidLine),
        ("Tertiary", "Tertiary Local", "#fdae61", 0.7, Qt.SolidLine),
        ("Residential", "Residential Street", "#3182bd", 0.5, Qt.SolidLine),
        ("Lane", "Lane / Narrow Alleyway", "#74c476", 0.35, Qt.SolidLine),
        ("Footpath", "Footpath / Pedestrian", "#9e9ac8", 0.3, Qt.DashLine),
    ]

    categories = []
    for val, lbl, hex_col, width, stroke_style in class_styles:
        sym = QgsSymbol.defaultSymbol(layer.geometryType())
        sl = sym.symbolLayer(0)
        sl.setColor(QColor(hex_col))
        sl.setWidth(width)
        sl.setStrokeStyle(stroke_style)
        categories.append(QgsRendererCategory(val, sym, lbl))

    # Catch-all category for unclassified segments
    default_sym = QgsSymbol.defaultSymbol(layer.geometryType())
    default_sl = default_sym.symbolLayer(0)
    default_sl.setColor(QColor(150, 150, 150))
    default_sl.setWidth(0.35)
    categories.append(QgsRendererCategory(None, default_sym, "Other / Unclassified"))

    renderer = QgsCategorizedSymbolRenderer("road_class", categories)
    layer.setRenderer(renderer)
    layer.triggerRepaint()


def style_buildings(layer):
    """Styles Building footprints with semi-transparent warm fill and crisp outline."""
    symbol = QgsSymbol.defaultSymbol(layer.geometryType())
    sym_layer = symbol.symbolLayer(0)
    # Semi-transparent warm architectural ochre fill (~55% opacity)
    sym_layer.setColor(QColor(230, 150, 80, 140))
    # Crisp contrasting dark brown border
    sym_layer.setStrokeColor(QColor(100, 50, 15, 255))
    sym_layer.setStrokeWidth(0.3)
    sym_layer.setStrokeStyle(Qt.SolidLine)
    layer.setRenderer(QgsSingleSymbolRenderer(symbol))
    layer.triggerRepaint()


def style_qc_errors(layer):
    """Styles Quality Control error points by severity using distinct high-visibility markers."""
    severity_styles = [
        # (severity, label, hex_color, marker_shape, size_mm)
        ("Critical", "Critical Severity", "#d73027", "cross", 3.8),
        ("High", "High Severity", "#f46d43", "triangle", 3.4),
        ("Medium", "Medium Severity", "#fee08b", "circle", 2.8),
        ("Low", "Low Severity", "#4575b4", "diamond", 2.4),
    ]

    categories = []
    for val, lbl, hex_col, shape_name, sz in severity_styles:
        sym = QgsSymbol.defaultSymbol(layer.geometryType())
        sl = sym.symbolLayer(0)
        sl.setShape(QgsSimpleMarkerSymbolLayer.decodeShape(shape_name)[0] if hasattr(QgsSimpleMarkerSymbolLayer, 'decodeShape') else QgsSimpleMarkerSymbolLayer.Circle)
        sl.setColor(QColor(hex_col))
        sl.setStrokeColor(QColor(0, 0, 0, 255))
        sl.setStrokeWidth(0.4)
        sl.setSize(sz)
        categories.append(QgsRendererCategory(val, sym, lbl))

    renderer = QgsCategorizedSymbolRenderer("severity", categories)
    layer.setRenderer(renderer)
    layer.triggerRepaint()


# ==============================================================================
# MAIN PROJECT SETUP ROUTINE
# ==============================================================================

def main():
    print("=" * 80)
    print("HOWRAH GIS QC & DIGITIZATION - MASTER QGIS PROJECT SETUP")
    print("=" * 80)
    print(f"Master GPKG     : {CONFIG['GPKG_PATH']}")
    print(f"Target Project  : {CONFIG['OUTPUT_PROJECT']}")
    print(f"Project CRS     : {CONFIG['PROJECT_CRS']}")
    print("-" * 80)

    # 1. Check prerequisites
    if not os.path.exists(CONFIG["GPKG_PATH"]):
        print(f"[ERROR] Master GeoPackage not found at: {CONFIG['GPKG_PATH']}")
        print("Please run '03_scripts/01_create_geopackage.py' first.")
        return False

    out_dir = os.path.dirname(CONFIG["OUTPUT_PROJECT"])
    if not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)

    # 2. Initialize QGIS Project
    project = QgsProject.instance()
    project.clear()
    project.setTitle("Digitization & QC - Howrah, West Bengal")

    # Set Project CRS
    crs = QgsCoordinateReferenceSystem(CONFIG["PROJECT_CRS"])
    if not crs.isValid():
        print(f"[ERROR] Could not parse CRS: {CONFIG['PROJECT_CRS']}")
        return False
    project.setCrs(crs)

    root = project.layerTreeRoot()

    # 3. Define Layer Hierarchy & Group Containers
    groups_config = [
        {"name": "05_Quality_Control", "layers": ["qc_errors"]},
        {"name": "04_Structures",      "layers": ["buildings"]},
        {"name": "03_Infrastructure",  "layers": ["roads"]},
        {"name": "02_Administrative",  "layers": ["wards"]},
        {"name": "01_Reference",       "layers": ["aoi"]},
        {"name": "00_Basemaps",        "layers": []}  # Handled separately
    ]

    loaded_vector_layers = {}
    gpkg_path = CONFIG["GPKG_PATH"]

    print("\n[STEP 1/4] Loading and styling GeoPackage spatial layers...")
    for grp_info in groups_config:
        grp_name = grp_info["name"]
        layer_group = root.addGroup(grp_name)

        for l_name in grp_info["layers"]:
            uri = f"{gpkg_path}|layername={l_name}"
            layer = QgsVectorLayer(uri, l_name, "ogr")
            if not layer.isValid():
                print(f"  [WARN] Layer '{l_name}' could not be opened from GeoPackage.")
                continue

            # Apply production cartographic symbology
            if l_name == "aoi":
                style_aoi(layer)
            elif l_name == "wards":
                style_wards(layer)
            elif l_name == "roads":
                style_roads(layer)
            elif l_name == "buildings":
                style_buildings(layer)
            elif l_name == "qc_errors":
                style_qc_errors(layer)

            # Add to project without auto-adding to root tree, then add to group
            project.addMapLayer(layer, False)
            layer_group.addLayer(layer)
            loaded_vector_layers[l_name] = layer
            print(f"  [OK] Added & Styled layer: {l_name} (Group: {grp_name})")

    # 4. Add XYZ Basemap Reference Layers
    print("\n[STEP 2/4] Integrating XYZ Reference Basemaps...")
    basemap_group = root.findGroup("00_Basemaps")
    basemap_layers = []

    for bm in CONFIG["BASEMAPS"]:
        bm_layer = QgsRasterLayer(bm["url"], bm["name"], "wms")
        if bm_layer.isValid():
            bm_layer.setOpacity(bm.get("opacity", 1.0))
            project.addMapLayer(bm_layer, False)
            tree_layer = basemap_group.addLayer(bm_layer)
            # Set default visibility
            tree_layer.setItemVisibilityChecked(bm.get("visible", True))
            basemap_layers.append(bm_layer)
            print(f"  [OK] Added basemap: {bm['name']} (Visible: {bm.get('visible', True)})")
        else:
            print(f"  [WARN] Failed to connect to basemap: {bm['name']}")

    # 5. Enforce Master Drawing Order
    print("\n[STEP 3/4] Establishing Master Rendering Layer Order...")
    order = []
    # Vector layers top to bottom
    for l_key in ["qc_errors", "roads", "buildings", "wards", "aoi"]:
        if l_key in loaded_vector_layers:
            order.append(loaded_vector_layers[l_key])
    # Basemaps at the bottom
    for bm_layer in basemap_layers:
        order.append(bm_layer)

    project.layerTreeRoot().setCustomLayerOrder(order)
    project.layerTreeRoot().setHasCustomLayerOrder(True)

    # 6. Save Project File (.qgz)
    print("\n[STEP 4/4] Writing QGIS Project File (.qgz)...")
    success = project.write(CONFIG["OUTPUT_PROJECT"])
    if success:
        print(f"  [SUCCESS] Project successfully created and saved to:")
        print(f"            {CONFIG['OUTPUT_PROJECT']}")
    else:
        print(f"  [ERROR] Failed to write project file to: {CONFIG['OUTPUT_PROJECT']}")
        return False

    print("=" * 80)
    print("PROJECT SETUP COMPLETE. Ready for digitization!")
    print("=" * 80)
    return True


if __name__ == "__main__" or "iface" in globals():
    try:
        main()
    finally:
        if IS_STANDALONE and qgs_app:
            qgs_app.exitQgis()
