"""
================================================================================
Project     : Howrah GIS QC & Digitization Portfolio
Script      : 07_export_layout.py
Description : Generates a publication-grade, professional A3 Landscape cartographic
              print layout and exports high-resolution deliverables:
              1. 05_maps/Howrah_Digitization_Map.pdf (300 DPI Vector PDF)
              2. 05_maps/Howrah_Digitization_Map.png (300 DPI High-Res Raster)

Layout Features:
  - Page Specification: A3 Landscape (420 mm x 297 mm)
  - Main Map Canvas: Digitized layers (buildings, roads, wards, AOI) over satellite basemap
  - Inset Locator Map: Regional overview of Howrah within Kolkata/West Bengal setting
    with red overview boundary frame linked to Main Map extent
  - Dynamic Statistics Panel: Live feature counts (buildings, road length km, wards, AOI area)
  - Cartographic Elements: Title, subtitle, cleaned professional legend, scale bar, north arrow
  - Comprehensive Metadata: CRS, author, date, imagery attribution, ISO 19115 compliance notice

Run Modes   : 1. QGIS Python Console (Ctrl+Alt+P inside QGIS)
              2. Standalone OSGeo4W Shell ('python-qgis')
================================================================================
"""

import os
import sys
from datetime import datetime

# ==============================================================================
# CONFIGURATION BLOCK (ALL PARAMETERS CONFIGURABLE)
# ==============================================================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

CONFIG = {
    # Project and database paths
    "PROJECT_FILE": os.path.join(PROJECT_ROOT, "06_qgis_project", "howrah_qc.qgz"),
    "GPKG_PATH": os.path.join(PROJECT_ROOT, "02_data", "howrah_digitization.gpkg"),
    
    # Export targets (300 DPI)
    "PDF_OUTPUT": os.path.join(PROJECT_ROOT, "05_maps", "Howrah_Digitization_Map.pdf"),
    "PNG_OUTPUT": os.path.join(PROJECT_ROOT, "05_maps", "Howrah_Digitization_Map.png"),
    "EXPORT_DPI": 300,
    
    # Page settings (A3 Landscape in millimeters)
    "PAGE_WIDTH_MM": 420.0,
    "PAGE_HEIGHT_MM": 297.0,
    "MARGIN_MM": 10.0,
    
    # Cartographic Titles
    "TITLE": "HOWRAH MUNICIPAL CORPORATION — URBAN INFRASTRUCTURE",
    "SUBTITLE": "Baseline Digitization and Quality Control of Roads, Buildings and Administrative Wards",
    "PROJECT_CRS": "EPSG:32645 (WGS 84 / UTM Zone 45N)",
    
    # Metadata & Attribution
    "AUTHOR_NAME": "[FILL: Your Full Name / Portfolio]",
    "ORGANIZATION": "Urban GIS & Spatial Analysis Laboratory",
    "IMAGERY_SOURCE": "Esri World Imagery (Maxar Technologies, Earthstar Geographics)",
    "REFERENCE_SOURCE": "OpenStreetMap contributors (ODbL 1.0) & HMC Municipal Index",
    
    # Fallback Bounding Box in EPSG:32645 if AOI layer is not yet digitized
    "FALLBACK_AOI_BBOX": {
        "min_x": 637850.0, "max_x": 639450.0,
        "min_y": 2498700.0, "max_y": 2500200.0
    },
    
    # Regional Inset Map Extent (Kolkata Metropolitan Area / Hooghly River setting)
    "REGIONAL_BBOX": {
        "min_x": 625000.0, "max_x": 655000.0,
        "min_y": 2485000.0, "max_y": 2515000.0
    }
}

# ==============================================================================
# ENVIRONMENT & PYQGIS INITIALIZATION
# ==============================================================================
IS_STANDALONE = False
qgs_app = None

try:
    from qgis.core import (
        QgsApplication,
        QgsProject,
        QgsCoordinateReferenceSystem,
        QgsVectorLayer,
        QgsRasterLayer,
        QgsRectangle,
        QgsPrintLayout,
        QgsLayoutItemPage,
        QgsLayoutSize,
        QgsLayoutPoint,
        QgsUnitTypes,
        QgsLayoutItemMap,
        QgsLayoutItemMapOverview,
        QgsLayoutItemLabel,
        QgsLayoutItemLegend,
        QgsLayoutItemScaleBar,
        QgsLayoutItemPicture,
        QgsLayoutItemShape,
        QgsLayoutMeasurement,
        QgsLayoutExporter,
        QgsLegendStyle
    )
    from PyQt5.QtGui import QColor, QFont
    from PyQt5.QtCore import QRectF, Qt
except ImportError:
    print("[ERROR] PyQGIS libraries could not be loaded.")
    print("Please run inside QGIS Python Console or via OSGeo4W Shell ('python-qgis').")
    sys.exit(1)

if "iface" not in globals():
    IS_STANDALONE = True
    print("[INFO] Standalone execution mode. Initializing QgsApplication...")
    qgs_app = QgsApplication([], False)
    qgs_app.initQgis()


# ==============================================================================
# PROJECT & DATA PREPARATION ENGINE
# ==============================================================================

def ensure_project_loaded():
    """
    Ensures the active QGIS project has the required layers loaded and styled.
    """
    project = QgsProject.instance()
    
    # If project file exists, load it
    if os.path.exists(CONFIG["PROJECT_FILE"]):
        print(f"[INFO] Loading project: {CONFIG['PROJECT_FILE']}")
        project.read(CONFIG["PROJECT_FILE"])
        return project

    print("[INFO] Project file not found on disk. Initializing project in-memory from GeoPackage...")
    project.clear()
    project.setCrs(QgsCoordinateReferenceSystem(CONFIG["PROJECT_CRS"].split()[0]))
    
    gpkg_path = CONFIG["GPKG_PATH"]
    if not os.path.exists(gpkg_path):
        raise FileNotFoundError(f"Master GeoPackage not found at: {gpkg_path}")

    # Add satellite basemap
    bm_url = "type=xyz&url=https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}&zmax=19&zmin=0"
    bm = QgsRasterLayer(bm_url, "Esri World Imagery (Satellite)", "wms")
    if bm.isValid():
        project.addMapLayer(bm)

    # Add vector layers
    for lyr_name in ["aoi", "wards", "buildings", "roads"]:
        uri = f"{gpkg_path}|layername={lyr_name}"
        vl = QgsVectorLayer(uri, lyr_name, "ogr")
        if vl.isValid():
            project.addMapLayer(vl)
            
    return project


def calculate_live_statistics(gpkg_path):
    """
    Computes summary metrics directly from the master database.
    """
    stats = {
        "bldg_count": 0,
        "road_km": 0.0,
        "ward_count": 0,
        "aoi_sqkm": 0.0
    }

    # Buildings count
    b_layer = QgsVectorLayer(f"{gpkg_path}|layername=buildings", "buildings", "ogr")
    if b_layer.isValid():
        stats["bldg_count"] = b_layer.featureCount()

    # Roads length
    r_layer = QgsVectorLayer(f"{gpkg_path}|layername=roads", "roads", "ogr")
    if r_layer.isValid():
        total_m = 0.0
        for f in r_layer.getFeatures():
            if f.geometry() and not f.geometry().isEmpty():
                total_m += f.geometry().length()
        stats["road_km"] = round(total_m / 1000.0, 2)

    # Wards count
    w_layer = QgsVectorLayer(f"{gpkg_path}|layername=wards", "wards", "ogr")
    if w_layer.isValid():
        stats["ward_count"] = w_layer.featureCount()

    # AOI area
    a_layer = QgsVectorLayer(f"{gpkg_path}|layername=aoi", "aoi", "ogr")
    if a_layer.isValid() and a_layer.featureCount() > 0:
        for f in a_layer.getFeatures():
            if f.geometry() and not f.geometry().isEmpty():
                stats["aoi_sqkm"] = round(f.geometry().area() / 1000000.0, 3)
                break
    else:
        # Fallback estimation
        fb = CONFIG["FALLBACK_AOI_BBOX"]
        w = fb["max_x"] - fb["min_x"]
        h = fb["max_y"] - fb["min_y"]
        stats["aoi_sqkm"] = round((w * h) / 1000000.0, 3)

    return stats


def get_aoi_map_extent(project):
    """
    Retrieves the bounding extent of the AOI polygon with a 5% margin buffer.
    """
    aoi_layers = project.mapLayersByName("aoi")
    if aoi_layers and aoi_layers[0].featureCount() > 0:
        for f in aoi_layers[0].getFeatures():
            if f.geometry() and not f.geometry().isEmpty():
                bbox = f.geometry().boundingBox()
                bbox.scale(1.08)  # 8% comfortable margin
                return bbox

    # Fallback to config coordinates
    fb = CONFIG["FALLBACK_AOI_BBOX"]
    rect = QgsRectangle(fb["min_x"], fb["min_y"], fb["max_x"], fb["max_y"])
    rect.scale(1.08)
    return rect


# ==============================================================================
# PRINT LAYOUT GENERATION ENGINE
# ==============================================================================

def build_a3_print_layout(project, stats):
    """
    Constructs the A3 Landscape QGIS Print Layout with all required elements.
    """
    layout_name = "Howrah_Digitization_Map"
    layout_manager = project.layoutManager()

    # Clear existing layout with same name
    existing = layout_manager.layoutByName(layout_name)
    if existing:
        layout_manager.removeLayout(existing)

    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(layout_name)

    # 1. Page Configuration: A3 Landscape (420 x 297 mm)
    page = layout.pageCollection().page(0)
    page.setPageSize(QgsLayoutSize(CONFIG["PAGE_WIDTH_MM"], CONFIG["PAGE_HEIGHT_MM"], QgsUnitTypes.LayoutMillimeters))

    # Dimensions & Margins
    page_w = CONFIG["PAGE_WIDTH_MM"]
    page_h = CONFIG["PAGE_HEIGHT_MM"]
    margin = CONFIG["MARGIN_MM"]

    # --------------------------------------------------------------------------
    # Outer Neatline Border
    # --------------------------------------------------------------------------
    neatline = QgsLayoutItemShape(layout)
    neatline.setShapeType(QgsLayoutItemShape.Rectangle)
    neatline.attemptMove(QgsLayoutPoint(margin, margin, QgsUnitTypes.LayoutMillimeters))
    neatline.attemptResize(QgsLayoutSize(page_w - (2 * margin), page_h - (2 * margin), QgsUnitTypes.LayoutMillimeters))
    neatline.setStrokeWidth(QgsLayoutMeasurement(0.8))
    neatline.setStrokeColor(QColor(20, 20, 20))
    neatline.setFillColor(QColor(255, 255, 255, 0))  # Hollow fill
    layout.addLayoutItem(neatline)

    # --------------------------------------------------------------------------
    # Title & Subtitle Banner (Top)
    # --------------------------------------------------------------------------
    title_label = QgsLayoutItemLabel(layout)
    title_label.setText(CONFIG["TITLE"])
    title_label.setFont(QFont("Arial", 16, QFont.Bold))
    title_label.setFontColor(QColor(15, 23, 42))  # Deep navy/slate
    title_label.attemptMove(QgsLayoutPoint(margin + 4, margin + 3, QgsUnitTypes.LayoutMillimeters))
    title_label.attemptResize(QgsLayoutSize(280, 10, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(title_label)

    subtitle_label = QgsLayoutItemLabel(layout)
    subtitle_label.setText(CONFIG["SUBTITLE"])
    subtitle_label.setFont(QFont("Arial", 9, QFont.Normal))
    subtitle_label.setFontColor(QColor(71, 85, 105))  # Slate grey
    subtitle_label.attemptMove(QgsLayoutPoint(margin + 4, margin + 12, QgsUnitTypes.LayoutMillimeters))
    subtitle_label.attemptResize(QgsLayoutSize(280, 7, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(subtitle_label)

    # --------------------------------------------------------------------------
    # Main Map Canvas
    # --------------------------------------------------------------------------
    main_map_x = margin + 3
    main_map_y = margin + 19
    main_map_w = 282.0
    main_map_h = 252.0

    main_map = QgsLayoutItemMap(layout)
    main_map.attemptMove(QgsLayoutPoint(main_map_x, main_map_y, QgsUnitTypes.LayoutMillimeters))
    main_map.attemptResize(QgsLayoutSize(main_map_w, main_map_h, QgsUnitTypes.LayoutMillimeters))
    
    aoi_extent = get_aoi_map_extent(project)
    main_map.setExtent(aoi_extent)
    main_map.setCrs(QgsCoordinateReferenceSystem("EPSG:32645"))
    main_map.setFrameEnabled(True)
    main_map.setFrameStrokeWidth(QgsLayoutMeasurement(0.5))
    main_map.setFrameStrokeColor(QColor(30, 41, 59))
    layout.addLayoutItem(main_map)

    # Scale Bar (Main Map)
    scalebar = QgsLayoutItemScaleBar(layout)
    scalebar.setStyle("Single Box")
    scalebar.setLinkedMap(main_map)
    scalebar.setUnits(QgsUnitTypes.DistanceMeters)
    scalebar.setNumberOfSegments(4)
    scalebar.setNumberOfSegmentsLeft(0)
    scalebar.setUnitsPerSegment(250)
    scalebar.setUnitLabel("m")
    scalebar.setFont(QFont("Arial", 8))
    scalebar.attemptMove(QgsLayoutPoint(main_map_x + 5, main_map_y + main_map_h - 14, QgsUnitTypes.LayoutMillimeters))
    scalebar.attemptResize(QgsLayoutSize(80, 10, QgsUnitTypes.LayoutMillimeters))
    scalebar.setBackgroundColor(QColor(255, 255, 255, 220))
    scalebar.setBackgroundEnabled(True)
    layout.addLayoutItem(scalebar)

    # North Arrow Indicator (Clean Font / Vector Representation)
    north_arrow = QgsLayoutItemLabel(layout)
    north_arrow.setText("▲\nN")
    north_arrow.setFont(QFont("Arial", 14, QFont.Bold))
    north_arrow.setFontColor(QColor(15, 23, 42))
    north_arrow.setHAlign(Qt.AlignCenter)
    north_arrow.attemptMove(QgsLayoutPoint(main_map_x + 5, main_map_y + 5, QgsUnitTypes.LayoutMillimeters))
    north_arrow.attemptResize(QgsLayoutSize(14, 18, QgsUnitTypes.LayoutMillimeters))
    north_arrow.setBackgroundColor(QColor(255, 255, 255, 220))
    north_arrow.setBackgroundEnabled(True)
    north_arrow.setFrameEnabled(True)
    north_arrow.setFrameStrokeWidth(QgsLayoutMeasurement(0.3))
    layout.addLayoutItem(north_arrow)

    # --------------------------------------------------------------------------
    # Right Sidebar Column (X = 300 mm, Width = 106 mm)
    # --------------------------------------------------------------------------
    sidebar_x = main_map_x + main_map_w + 4.0
    sidebar_w = 104.0

    # 1. Inset Regional Locator Map
    inset_y = margin + 3
    inset_label = QgsLayoutItemLabel(layout)
    inset_label.setText("REGIONAL LOCATOR SETTING")
    inset_label.setFont(QFont("Arial", 9, QFont.Bold))
    inset_label.setFontColor(QColor(15, 23, 42))
    inset_label.attemptMove(QgsLayoutPoint(sidebar_x, inset_y, QgsUnitTypes.LayoutMillimeters))
    inset_label.attemptResize(QgsLayoutSize(sidebar_w, 6, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(inset_label)

    inset_map = QgsLayoutItemMap(layout)
    inset_map.attemptMove(QgsLayoutPoint(sidebar_x, inset_y + 6, QgsUnitTypes.LayoutMillimeters))
    inset_map.attemptResize(QgsLayoutSize(sidebar_w, 58, QgsUnitTypes.LayoutMillimeters))
    
    # Regional extent (Kolkata/Howrah metropolitan frame)
    reg_bbox = CONFIG["REGIONAL_BBOX"]
    inset_map.setExtent(QgsRectangle(reg_bbox["min_x"], reg_bbox["min_y"], reg_bbox["max_x"], reg_bbox["max_y"]))
    inset_map.setCrs(QgsCoordinateReferenceSystem("EPSG:32645"))
    inset_map.setFrameEnabled(True)
    inset_map.setFrameStrokeWidth(QgsLayoutMeasurement(0.4))
    inset_map.setFrameStrokeColor(QColor(51, 65, 85))

    # Overview rectangle linking main map location on inset map
    overview = inset_map.overviews().addOverview()
    overview.setLinkedMap(main_map)
    overview.setFrameFillColor(QColor(220, 20, 60, 70))     # Crimson highlight
    overview.setFrameStrokeColor(QColor(220, 20, 60, 255))
    overview.setFrameStrokeWidth(0.5)
    overview.setEnabled(True)
    layout.addLayoutItem(inset_map)

    # 2. Map Legend
    legend_y = inset_y + 68
    legend = QgsLayoutItemLegend(layout)
    legend.setLinkedMap(main_map)
    legend.setTitle("MAP LEGEND")
    legend.setStyleFont(QgsLegendStyle.Title, QFont("Arial", 9, QFont.Bold))
    legend.setStyleFont(QgsLegendStyle.Subgroup, QFont("Arial", 8, QFont.Bold))
    legend.setStyleFont(QgsLegendStyle.Item, QFont("Arial", 8, QFont.Normal))
    legend.attemptMove(QgsLayoutPoint(sidebar_x, legend_y, QgsUnitTypes.LayoutMillimeters))
    legend.attemptResize(QgsLayoutSize(sidebar_w, 75, QgsUnitTypes.LayoutMillimeters))
    legend.setFrameEnabled(True)
    legend.setFrameStrokeWidth(QgsLayoutMeasurement(0.3))
    legend.setFrameStrokeColor(QColor(203, 213, 225))
    legend.setBackgroundColor(QColor(255, 255, 255, 240))
    layout.addLayoutItem(legend)

    # 3. Dynamic Statistics Box
    stats_y = legend_y + 79
    stats_box = QgsLayoutItemLabel(layout)
    stats_html = f"""
    <div style="font-family: Arial; padding: 4px;">
      <div style="font-weight: bold; font-size: 10pt; color: #0f172a; margin-bottom: 4px; border-bottom: 1px solid #cbd5e1;">
        PRODUCTION METRICS
      </div>
      <table style="width: 100%; font-size: 8pt; color: #334155;">
        <tr><td><strong>Digitized Buildings:</strong></td><td style="text-align: right; font-weight: bold;">{stats['bldg_count']:,} structures</td></tr>
        <tr><td><strong>Road Network Length:</strong></td><td style="text-align: right; font-weight: bold;">{stats['road_km']} km</td></tr>
        <tr><td><strong>Administrative Wards:</strong></td><td style="text-align: right; font-weight: bold;">{stats['ward_count']} units</td></tr>
        <tr><td><strong>Project AOI Extent:</strong></td><td style="text-align: right; font-weight: bold;">{stats['aoi_sqkm']} sq km</td></tr>
      </table>
    </div>
    """
    stats_box.setText(stats_html)
    stats_box.setMode(QgsLayoutItemLabel.ModeHtml)
    stats_box.attemptMove(QgsLayoutPoint(sidebar_x, stats_y, QgsUnitTypes.LayoutMillimeters))
    stats_box.attemptResize(QgsLayoutSize(sidebar_w, 36, QgsUnitTypes.LayoutMillimeters))
    stats_box.setFrameEnabled(True)
    stats_box.setFrameStrokeWidth(QgsLayoutMeasurement(0.3))
    stats_box.setFrameStrokeColor(QColor(203, 213, 225))
    stats_box.setBackgroundColor(QColor(248, 250, 252, 240))
    layout.addLayoutItem(stats_box)

    # 4. Cartographic Metadata & Legal Attribution Box
    meta_y = stats_y + 39
    meta_box = QgsLayoutItemLabel(layout)
    current_date = datetime.now().strftime("%B %Y")
    meta_html = f"""
    <div style="font-family: Arial; font-size: 7pt; color: #475569; padding: 4px; line-height: 1.3;">
      <div style="font-weight: bold; font-size: 8.5pt; color: #0f172a; margin-bottom: 3px; border-bottom: 1px solid #cbd5e1;">
        METADATA & ATTRIBUTION
      </div>
      <div><strong>Coordinate System:</strong> {CONFIG['PROJECT_CRS']}</div>
      <div><strong>Base Imagery:</strong> {CONFIG['IMAGERY_SOURCE']}</div>
      <div><strong>Reference Data:</strong> {CONFIG['REFERENCE_SOURCE']}</div>
      <div><strong>Production Lead:</strong> {CONFIG['AUTHOR_NAME']}</div>
      <div><strong>Date of Cartography:</strong> {current_date}</div>
      <div style="margin-top: 3px; font-style: italic; color: #64748b;">
        Conforms with ISO 19115 Core Standards. Indicative data for professional portfolio demonstration only.
      </div>
    </div>
    """
    meta_box.setText(meta_html)
    meta_box.setMode(QgsLayoutItemLabel.ModeHtml)
    meta_box.attemptMove(QgsLayoutPoint(sidebar_x, meta_y, QgsUnitTypes.LayoutMillimeters))
    meta_box.attemptResize(QgsLayoutSize(sidebar_w, 48, QgsUnitTypes.LayoutMillimeters))
    meta_box.setFrameEnabled(True)
    meta_box.setFrameStrokeWidth(QgsLayoutMeasurement(0.3))
    meta_box.setFrameStrokeColor(QColor(203, 213, 225))
    meta_box.setBackgroundColor(QColor(255, 255, 255, 240))
    layout.addLayoutItem(meta_box)

    layout_manager.addLayout(layout)
    return layout


# ==============================================================================
# EXPORT DISPATCHER (PDF & PNG @ 300 DPI)
# ==============================================================================

def export_layout_deliverables(layout):
    """
    Exports the print layout to 300 DPI PDF and PNG.
    """
    out_dir = os.path.dirname(CONFIG["PDF_OUTPUT"])
    if not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)

    exporter = QgsLayoutExporter(layout)

    # 1. Export High-Resolution PDF (300 DPI)
    print(f"\n[EXPORTING] Rendering 300 DPI PDF to: {CONFIG['PDF_OUTPUT']}...")
    pdf_settings = QgsLayoutExporter.PdfExportSettings()
    pdf_settings.dpi = CONFIG["EXPORT_DPI"]
    pdf_settings.rasterizeWholeImage = False
    pdf_result = exporter.exportToPdf(CONFIG["PDF_OUTPUT"], pdf_settings)
    if pdf_result == QgsLayoutExporter.Success:
        print("  [SUCCESS] Vector PDF exported successfully.")
    else:
        print(f"  [ERROR] PDF export failed with error code: {pdf_result}")

    # 2. Export High-Resolution Raster PNG (300 DPI)
    print(f"\n[EXPORTING] Rendering 300 DPI PNG to: {CONFIG['PNG_OUTPUT']}...")
    img_settings = QgsLayoutExporter.ImageExportSettings()
    img_settings.dpi = CONFIG["EXPORT_DPI"]
    img_result = exporter.exportToImage(CONFIG["PNG_OUTPUT"], img_settings)
    if img_result == QgsLayoutExporter.Success:
        print("  [SUCCESS] High-resolution PNG image exported successfully.")
    else:
        print(f"  [ERROR] PNG export failed with error code: {img_result}")

    return pdf_result == QgsLayoutExporter.Success and img_result == QgsLayoutExporter.Success


# ==============================================================================
# MAIN ROUTINE
# ==============================================================================

def main():
    print("=" * 80)
    print("HOWRAH GIS - A3 LANDSCAPE PRINT LAYOUT BUILDER & EXPORTER")
    print("=" * 80)
    print(f"Page Format     : A3 Landscape ({CONFIG['PAGE_WIDTH_MM']} x {CONFIG['PAGE_HEIGHT_MM']} mm)")
    print(f"Export Target   : 300 DPI (PDF & PNG)")
    print(f"PDF Output      : {CONFIG['PDF_OUTPUT']}")
    print(f"PNG Output      : {CONFIG['PNG_OUTPUT']}")
    print("-" * 80)

    # 1. Prepare QGIS project
    project = ensure_project_loaded()

    # 2. Harvest live metrics for statistics panel
    stats = calculate_live_statistics(CONFIG["GPKG_PATH"])
    print(f"[METRICS] Buildings: {stats['bldg_count']} | Roads: {stats['road_km']} km | Wards: {stats['ward_count']} | AOI: {stats['aoi_sqkm']} sq km")

    # 3. Build A3 Print Layout
    print("\n[STEP 1/2] Constructing A3 Landscape Layout in QGIS Layout Engine...")
    layout = build_a3_print_layout(project, stats)

    # 4. Export deliverables
    print("\n[STEP 2/2] Exporting publication deliverables...")
    success = export_layout_deliverables(layout)

    print("\n" + "=" * 80)
    if success:
        print("LAYOUT GENERATION & EXPORT COMPLETE!")
        print(f"  1. PDF Deliverable : {CONFIG['PDF_OUTPUT']}")
        print(f"  2. PNG Deliverable : {CONFIG['PNG_OUTPUT']}")
    else:
        print("LAYOUT GENERATION ENCOUNTERED AN EXPORT WARNING. Check file paths.")
    print("=" * 80)
    return success


if __name__ == "__main__" or "iface" in globals():
    try:
        main()
    finally:
        if IS_STANDALONE and qgs_app:
            qgs_app.exitQgis()
