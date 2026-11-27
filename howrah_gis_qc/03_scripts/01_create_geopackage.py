"""
================================================================================
Project     : Howrah GIS QC & Digitization Portfolio
Script      : 01_create_geopackage.py
Description : Creates and initializes the master GeoPackage (02_data/howrah_digitization.gpkg)
              in EPSG:32645 (WGS 84 / UTM 45N) with:
              1. Spatial layers: aoi, wards, roads, buildings, qc_errors
              2. Aspatial domain lookup tables (Value-Relation tables)
              3. Enforced constraints (NOT NULL, UNIQUE)
              4. Default value expressions (Auto-increment formatted IDs, dynamic lengths/areas, timestamps)
              5. QGIS form widget configurations (ValueRelation dropdowns) saved directly into the GPKG
Run Modes   : 1. QGIS Python Console (Plugins -> Python Console)
              2. Standalone OSGeo4W Python (python-qgis / qgis.core initialized)
================================================================================
"""

import os
import sys
from datetime import datetime

# ==============================================================================
# CONFIGURATION BLOCK
# ==============================================================================
# Determine base project root directory
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

CONFIG = {
    # Path to destination GeoPackage
    "GPKG_PATH": os.path.join(PROJECT_ROOT, "02_data", "howrah_digitization.gpkg"),
    # Directory to store exported QML style backup files
    "STYLES_DIR": os.path.join(PROJECT_ROOT, "04_styles"),
    # Working Coordinate Reference System (UTM Zone 45N)
    "TARGET_CRS": "EPSG:32645",
    # Overwrite GeoPackage if it already exists (True will create a fresh database)
    "OVERWRITE": True,
    # Automatically add created layers to current QGIS project (if running inside QGIS GUI)
    "LOAD_INTO_CANVAS": True,
    # Default auditor/digitizer fallback identity
    "DEFAULT_USER": "GIS_Analyst"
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
        QgsVectorLayer,
        QgsVectorFileWriter,
        QgsField,
        QgsFields,
        QgsWkbTypes,
        QgsDefaultValue,
        QgsFieldConstraints,
        QgsEditorWidgetSetup,
        QgsProject,
        QgsLayerTreeGroup,
        QgsLayerTreeLayer
    )
    from PyQt5.QtCore import QVariant
except ImportError:
    # If running outside QGIS without PyQGIS configured
    print("[ERROR] PyQGIS modules could not be imported.")
    print("Please execute this script inside:")
    print("  1. QGIS Python Console (Ctrl+Alt+P inside QGIS), OR")
    print("  2. OSGeo4W Shell using 'python-qgis 03_scripts/01_create_geopackage.py'")
    sys.exit(1)

# Check if running in QGIS GUI or headless standalone
if "iface" not in globals():
    IS_STANDALONE = True
    print("[INFO] Standalone execution detected. Initializing QgsApplication...")
    # Initialize QgsApplication for standalone PyQGIS
    qgs_app = QgsApplication([], False)
    qgs_app.initQgis()


# ==============================================================================
# SCHEMA DEFINITIONS
# ==============================================================================

# 1. Aspatial Lookup Domain Tables
LOOKUP_TABLES = {
    "lut_road_class": [
        ("Primary", "Primary Arterial / Highway - Major mobility corridors"),
        ("Secondary", "Secondary Road / Major Collector - Inter-neighborhood connectors"),
        ("Tertiary", "Tertiary Road - Local feeder streets"),
        ("Residential", "Residential Street - Access road within residential colonies"),
        ("Lane", "Lane / Narrow Alleyway (Gali) - Restricted vehicular movement"),
        ("Footpath", "Footpath / Pedestrian Walkway - Non-motorized transit only")
    ],
    "lut_surface": [
        ("Paved", "Asphalt / Concrete / Bituminous surface"),
        ("Unpaved", "Earthen / Gravel / Macadam surface"),
        ("Unknown", "Unverified or undetermined surface type")
    ],
    "lut_oneway": [
        ("Yes", "One-way traffic flow in digitizing direction"),
        ("No", "Two-way bidirectional traffic flow"),
        ("Unknown", "Flow regulation undetermined / unverified")
    ],
    "lut_bldg_type": [
        ("Residential", "Independent houses, apartments, residential quarters"),
        ("Commercial", "Shops, malls, markets, business offices, banks"),
        ("Industrial", "Factories, warehouses, workshops, manufacturing units"),
        ("Institutional", "Schools, colleges, universities, hospitals, govt offices"),
        ("Religious", "Temples, mosques, churches, gurdwaras, shrines"),
        ("Mixed", "Ground floor commercial with upper floor residential"),
        ("Other", "Utility structures, sheds, public conveniences, miscellaneous")
    ],
    "lut_qc_status": [
        ("Pending", "Awaiting quality control inspection"),
        ("Verified", "Passed topological and attribute validation checks"),
        ("Needs Correction", "Flagged with topological or attribution errors")
    ],
    "lut_error_severity": [
        ("Critical", "Halts topology validation (e.g., self-intersections, overlapping parcels)"),
        ("High", "Major functional defect (e.g., road network dangles, unclosed rings)"),
        ("Medium", "Attribution defect or minor sliver gap"),
        ("Low", "Formatting inconsistency or minor cosmetic defect")
    ],
    "lut_error_status": [
        ("Open", "Identified and pending correction by digitizer"),
        ("Fixed", "Correction applied, ready for verification"),
        ("Rejected", "False positive or exception waived by QC lead")
    ],
    "lut_error_type": [
        ("Dangle", "Undershoot or overhanging line endpoint not snapped to junction"),
        ("Overshoot", "Line segment crossing junction node unnecessarily"),
        ("Undershoot", "Line segment terminating short of target feature"),
        ("Overlap", "Forbidden intersection or duplicate area coverage"),
        ("Gap", "Unintended void or sliver polygon between adjacent boundaries"),
        ("Duplicate", "Identical geometric duplicate or overlapping identical entity"),
        ("Invalid Geometry", "Self-intersecting ring, unclosed polygon, or null node"),
        ("Attribute Missing", "Mandatory attribute field is NULL or invalid domain code"),
        ("Other", "General defect not matching standard topology rules")
    ],
    "lut_layer_name": [
        ("aoi", "Area of Interest boundary layer"),
        ("wards", "Ward administrative boundaries"),
        ("roads", "Road centerlines network layer"),
        ("buildings", "Building footprint polygon layer"),
        ("qc_errors", "Point defect register layer")
    ]
}

# 2. Spatial Layers Schema Definitions
SPATIAL_LAYERS = {
    "aoi": {
        "geom_type": QgsWkbTypes.Polygon,
        "description": "Project Area of Interest (AOI) boundary",
        "fields": [
            {"name": "aoi_id", "type": QVariant.String, "len": 20, "nullable": False, "unique": True,
             "default": "format('AOI-%02d', coalesce(maximum(to_int(substr(\"aoi_id\", 5))), 0) + 1)", "apply_update": False},
            {"name": "name", "type": QVariant.String, "len": 100, "nullable": False, "unique": False,
             "default": "'Howrah Municipal Corporation Core Zone'", "apply_update": False},
            {"name": "area_sqkm", "type": QVariant.Double, "len": 10, "prec": 4, "nullable": True, "unique": False,
             "default": "round($area / 1000000.0, 4)", "apply_update": True}
        ]
    },
    "wards": {
        "geom_type": QgsWkbTypes.Polygon,
        "description": "Administrative Ward boundaries of Howrah",
        "fields": [
            {"name": "ward_id", "type": QVariant.String, "len": 20, "nullable": False, "unique": True,
             "default": "format('WD-%04d', coalesce(maximum(to_int(substr(\"ward_id\", 4))), 0) + 1)", "apply_update": False},
            {"name": "ward_no", "type": QVariant.Int, "len": 5, "nullable": False, "unique": False,
             "default": None, "apply_update": False},
            {"name": "ward_name", "type": QVariant.String, "len": 100, "nullable": False, "unique": False,
             "default": None, "apply_update": False},
            {"name": "borough", "type": QVariant.String, "len": 50, "nullable": True, "unique": False,
             "default": None, "apply_update": False},
            {"name": "source", "type": QVariant.String, "len": 100, "nullable": True, "unique": False,
             "default": "'HMC Official Ward Map / High-Res Imagery'", "apply_update": False},
            {"name": "digitized_by", "type": QVariant.String, "len": 50, "nullable": True, "unique": False,
             "default": "coalesce(nullif(@user_full_name, ''), @user_account_name, 'GIS_Analyst')", "apply_update": False},
            {"name": "digitized_date", "type": QVariant.DateTime, "nullable": True, "unique": False,
             "default": "now()", "apply_update": False},
            {"name": "qc_status", "type": QVariant.String, "len": 20, "nullable": False, "unique": False,
             "default": "'Pending'", "apply_update": False, "lut": "lut_qc_status"}
        ]
    },
    "roads": {
        "geom_type": QgsWkbTypes.LineString,
        "description": "Road network centerlines and transit corridors",
        "fields": [
            {"name": "road_id", "type": QVariant.String, "len": 20, "nullable": False, "unique": True,
             "default": "format('RD-%04d', coalesce(maximum(to_int(substr(\"road_id\", 4))), 0) + 1)", "apply_update": False},
            {"name": "road_name", "type": QVariant.String, "len": 150, "nullable": True, "unique": False,
             "default": None, "apply_update": False},
            {"name": "road_class", "type": QVariant.String, "len": 30, "nullable": False, "unique": False,
             "default": "'Residential'", "apply_update": False, "lut": "lut_road_class"},
            {"name": "surface", "type": QVariant.String, "len": 20, "nullable": True, "unique": False,
             "default": "'Paved'", "apply_update": False, "lut": "lut_surface"},
            {"name": "lanes", "type": QVariant.Int, "len": 2, "nullable": True, "unique": False,
             "default": "2", "apply_update": False, "widget": "Range", "min": 1, "max": 10},
            {"name": "oneway", "type": QVariant.String, "len": 10, "nullable": True, "unique": False,
             "default": "'No'", "apply_update": False, "lut": "lut_oneway"},
            {"name": "length_m", "type": QVariant.Double, "len": 10, "prec": 2, "nullable": True, "unique": False,
             "default": "round($length, 2)", "apply_update": True},
            {"name": "source", "type": QVariant.String, "len": 100, "nullable": True, "unique": False,
             "default": "'High-Resolution Satellite Imagery'", "apply_update": False},
            {"name": "digitized_by", "type": QVariant.String, "len": 50, "nullable": True, "unique": False,
             "default": "coalesce(nullif(@user_full_name, ''), @user_account_name, 'GIS_Analyst')", "apply_update": False},
            {"name": "digitized_date", "type": QVariant.DateTime, "nullable": True, "unique": False,
             "default": "now()", "apply_update": False},
            {"name": "qc_status", "type": QVariant.String, "len": 20, "nullable": False, "unique": False,
             "default": "'Pending'", "apply_update": False, "lut": "lut_qc_status"}
        ]
    },
    "buildings": {
        "geom_type": QgsWkbTypes.Polygon,
        "description": "Digitized building footprints and structures",
        "fields": [
            {"name": "bldg_id", "type": QVariant.String, "len": 20, "nullable": False, "unique": True,
             "default": "format('BL-%04d', coalesce(maximum(to_int(substr(\"bldg_id\", 4))), 0) + 1)", "apply_update": False},
            {"name": "bldg_type", "type": QVariant.String, "len": 30, "nullable": False, "unique": False,
             "default": "'Residential'", "apply_update": False, "lut": "lut_bldg_type"},
            {"name": "floors", "type": QVariant.Int, "len": 3, "nullable": True, "unique": False,
             "default": None, "apply_update": False, "widget": "Range", "min": 1, "max": 100},
            {"name": "name", "type": QVariant.String, "len": 150, "nullable": True, "unique": False,
             "default": None, "apply_update": False},
            {"name": "area_sqm", "type": QVariant.Double, "len": 10, "prec": 2, "nullable": True, "unique": False,
             "default": "round($area, 2)", "apply_update": True},
            {"name": "source", "type": QVariant.String, "len": 100, "nullable": True, "unique": False,
             "default": "'High-Resolution Satellite Imagery'", "apply_update": False},
            {"name": "digitized_by", "type": QVariant.String, "len": 50, "nullable": True, "unique": False,
             "default": "coalesce(nullif(@user_full_name, ''), @user_account_name, 'GIS_Analyst')", "apply_update": False},
            {"name": "digitized_date", "type": QVariant.DateTime, "nullable": True, "unique": False,
             "default": "now()", "apply_update": False},
            {"name": "qc_status", "type": QVariant.String, "len": 20, "nullable": False, "unique": False,
             "default": "'Pending'", "apply_update": False, "lut": "lut_qc_status"}
        ]
    },
    "qc_errors": {
        "geom_type": QgsWkbTypes.Point,
        "description": "Defect log and topological verification issue tracker",
        "fields": [
            {"name": "err_id", "type": QVariant.String, "len": 20, "nullable": False, "unique": True,
             "default": "format('ERR-%04d', coalesce(maximum(to_int(substr(\"err_id\", 5))), 0) + 1)", "apply_update": False},
            {"name": "layer", "type": QVariant.String, "len": 30, "nullable": False, "unique": False,
             "default": "'roads'", "apply_update": False, "lut": "lut_layer_name"},
            {"name": "feature_id", "type": QVariant.String, "len": 30, "nullable": True, "unique": False,
             "default": None, "apply_update": False},
            {"name": "error_type", "type": QVariant.String, "len": 30, "nullable": False, "unique": False,
             "default": "'Dangle'", "apply_update": False, "lut": "lut_error_type"},
            {"name": "severity", "type": QVariant.String, "len": 20, "nullable": False, "unique": False,
             "default": "'Medium'", "apply_update": False, "lut": "lut_error_severity"},
            {"name": "description", "type": QVariant.String, "len": 255, "nullable": True, "unique": False,
             "default": None, "apply_update": False},
            {"name": "status", "type": QVariant.String, "len": 20, "nullable": False, "unique": False,
             "default": "'Open'", "apply_update": False, "lut": "lut_error_status"},
            {"name": "found_date", "type": QVariant.DateTime, "nullable": True, "unique": False,
             "default": "now()", "apply_update": False},
            {"name": "fixed_date", "type": QVariant.DateTime, "nullable": True, "unique": False,
             "default": None, "apply_update": False}
        ]
    }
}


# ==============================================================================
# HELPER FUNCTIONS
# ==============================================================================

def ensure_directories():
    """Ensure data and style directories exist."""
    data_dir = os.path.dirname(CONFIG["GPKG_PATH"])
    if not os.path.exists(data_dir):
        os.makedirs(data_dir, exist_ok=True)
    if not os.path.exists(CONFIG["STYLES_DIR"]):
        os.makedirs(CONFIG["STYLES_DIR"], exist_ok=True)


def create_lookup_table(gpkg_path, table_name, rows):
    """
    Creates an aspatial lookup table in the GeoPackage populated with code and description.
    """
    fields = QgsFields()
    f_code = QgsField("code", QVariant.String, "text", 50)
    f_desc = QgsField("description", QVariant.String, "text", 255)
    fields.append(f_code)
    fields.append(f_desc)

    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = table_name
    options.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer

    writer = QgsVectorFileWriter.create(
        gpkg_path,
        fields,
        QgsWkbTypes.NoGeometry,
        QgsCoordinateReferenceSystem(),
        QgsCoordinateReferenceSystem(),
        False,
        options
    )

    if writer.hasError() != QgsVectorFileWriter.NoError:
        print(f"  [ERROR] Failed to create lookup table {table_name}: {writer.errorMessage()}")
        return False

    del writer  # Flush and close writer

    # Populate rows
    layer_uri = f"{gpkg_path}|layername={table_name}"
    lut_layer = QgsVectorLayer(layer_uri, table_name, "ogr")
    if not lut_layer.isValid():
        print(f"  [ERROR] Cannot open lookup table {table_name} for population.")
        return False

    lut_layer.startEditing()
    for code, desc in rows:
        feat = lut_layer.dataProvider().fields()
        from qgis.core import QgsFeature
        f = QgsFeature(feat)
        f.setAttribute("code", code)
        f.setAttribute("description", desc)
        lut_layer.addFeature(f)
    lut_layer.commitChanges()
    print(f"  [OK] Lookup Table created: {table_name} ({len(rows)} domain entries)")
    return True


def create_spatial_layer(gpkg_path, layer_name, spec, crs):
    """
    Creates an empty spatial layer with defined schema in the GeoPackage.
    """
    fields = QgsFields()
    for fld in spec["fields"]:
        f_type = fld["type"]
        f_len = fld.get("len", 0)
        f_prec = fld.get("prec", 0)
        typeName = "text"
        if f_type == QVariant.Int:
            typeName = "integer"
        elif f_type == QVariant.Double:
            typeName = "real"
        elif f_type == QVariant.DateTime:
            typeName = "datetime"

        field = QgsField(fld["name"], f_type, typeName, f_len, f_prec)
        fields.append(field)

    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = layer_name
    options.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer

    writer = QgsVectorFileWriter.create(
        gpkg_path,
        fields,
        spec["geom_type"],
        crs,
        crs,
        False,
        options
    )

    if writer.hasError() != QgsVectorFileWriter.NoError:
        print(f"  [ERROR] Failed creating layer {layer_name}: {writer.errorMessage()}")
        return None

    del writer  # Flush file handle
    print(f"  [OK] Spatial Layer created: {layer_name} ({QgsWkbTypes.displayString(spec['geom_type'])})")
    return True


def configure_layer_form_and_rules(layer, spec, gpkg_path):
    """
    Applies QGIS form configurations, constraints, default expressions,
    and value-relation widgets to the layer, then embeds the configuration
    directly inside the GeoPackage.
    """
    layer.startEditing()

    for fld in spec["fields"]:
        idx = layer.fields().indexOf(fld["name"])
        if idx == -1:
            continue

        # 1. Constraints (NOT NULL & UNIQUE)
        if not fld.get("nullable", True):
            layer.setFieldConstraint(idx, QgsFieldConstraints.ConstraintNotNull, QgsFieldConstraints.ConstraintStrengthHard)
        if fld.get("unique", False):
            layer.setFieldConstraint(idx, QgsFieldConstraints.ConstraintUnique, QgsFieldConstraints.ConstraintStrengthHard)

        # 2. Default Values (Sequences, Auto-measurements, Timestamps)
        if fld.get("default"):
            dv = QgsDefaultValue(fld["default"])
            dv.setApplyOnUpdate(fld.get("apply_update", False))
            layer.setDefaultValueDefinition(idx, dv)

        # 3. Editor Widgets: Value-Relation (Dropdown from Lookup Table)
        if fld.get("lut"):
            lut_name = fld["lut"]
            lut_source = f"{gpkg_path}|layername={lut_name}"
            config = {
                "Layer": lut_source,
                "LayerName": lut_name,
                "LayerSource": lut_source,
                "LayerProviderName": "ogr",
                "Key": "code",
                "Value": "code",
                "Description": "description",
                "AllowNull": fld.get("nullable", False),
                "OrderByValue": False,
                "AllowMulti": False,
                "NofColumns": 1,
                "UseCompleter": False
            }
            widget_setup = QgsEditorWidgetSetup("ValueRelation", config)
            layer.setEditorWidgetSetup(idx, widget_setup)

        # 4. Numeric Range Widgets (Lanes, Floors)
        elif fld.get("widget") == "Range":
            config = {
                "Min": fld.get("min", 1),
                "Max": fld.get("max", 100),
                "Step": 1,
                "AllowNull": fld.get("nullable", True)
            }
            widget_setup = QgsEditorWidgetSetup("Range", config)
            layer.setEditorWidgetSetup(idx, widget_setup)

        # 5. DateTime Widget
        elif fld["type"] == QVariant.DateTime:
            config = {
                "display_format": "yyyy-MM-dd HH:mm:ss",
                "field_format": "yyyy-MM-dd HH:mm:ss",
                "calendar_popup": True,
                "allow_null": fld.get("nullable", True)
            }
            widget_setup = QgsEditorWidgetSetup("DateTime", config)
            layer.setEditorWidgetSetup(idx, widget_setup)

    layer.commitChanges()

    # Save Form & Styles directly into GeoPackage database (qgis_layer_styles)
    msg, success = layer.saveStyleToDatabase(
        name="default",
        description="Standard Form, Constraints & Expression Rules",
        isDefault=True,
        uiFileContent=""
    )
    if success:
        print(f"  [OK] Forms, rules and constraints embedded into GPKG for '{layer.name()}'.")
    else:
        print(f"  [WARN] Note on saving style to database for '{layer.name()}': {msg}")

    # Also export backup QML style file
    qml_path = os.path.join(CONFIG["STYLES_DIR"], f"{layer.name()}_form.qml")
    layer.saveNamedStyle(qml_path)


# ==============================================================================
# MAIN EXECUTION ROUTINE
# ==============================================================================

def main():
    print("=" * 80)
    print("HOWRAH GIS QC & DIGITIZATION - MASTER GEOPACKAGE GENERATOR")
    print("=" * 80)
    print(f"Target GeoPackage : {CONFIG['GPKG_PATH']}")
    print(f"Target CRS        : {CONFIG['TARGET_CRS']}")
    print(f"Timestamp         : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("-" * 80)

    ensure_directories()
    crs = QgsCoordinateReferenceSystem(CONFIG["TARGET_CRS"])
    if not crs.isValid():
        print(f"[ERROR] Invalid CRS: {CONFIG['TARGET_CRS']}")
        return False

    gpkg_path = CONFIG["GPKG_PATH"]

    # Remove existing file if overwrite is enabled
    if CONFIG["OVERWRITE"] and os.path.exists(gpkg_path):
        try:
            os.remove(gpkg_path)
            print("[INFO] Existing GeoPackage removed for fresh initialization.")
        except Exception as e:
            print(f"[WARN] Could not remove existing file directly: {e}. Layers will be overwritten.")

    # Step 1: Create all Aspatial Lookup Tables
    print("\n[STEP 1/3] Generating Aspatial Domain Lookup Tables...")
    for lut_name, rows in LOOKUP_TABLES.items():
        create_lookup_table(gpkg_path, lut_name, rows)

    # Step 2: Create all Spatial Layers
    print("\n[STEP 2/3] Generating Spatial Layers...")
    for layer_name, spec in SPATIAL_LAYERS.items():
        create_spatial_layer(gpkg_path, layer_name, spec, crs)

    # Step 3: Configure Layer Properties, Forms, Expressions and Embed into GPKG
    print("\n[STEP 3/3] Configuring Attribute Forms, Value-Relations, and Default Constraints...")
    loaded_layers = {}
    for layer_name, spec in SPATIAL_LAYERS.items():
        uri = f"{gpkg_path}|layername={layer_name}"
        layer = QgsVectorLayer(uri, layer_name, "ogr")
        if not layer.isValid():
            print(f"  [ERROR] Cannot open layer {layer_name} for configuration.")
            continue
        configure_layer_form_and_rules(layer, spec, gpkg_path)
        loaded_layers[layer_name] = layer

    # Step 4: Optional GUI Project Assembly (if running in QGIS Console)
    if not IS_STANDALONE and CONFIG["LOAD_INTO_CANVAS"]:
        print("\n[GUI INTEGRATION] Organizing Layer Tree in current QGIS Project...")
        project = QgsProject.instance()
        root = project.layerTreeRoot()

        # Set project CRS display
        project.setCrs(crs)

        # Create structured groups
        groups = {
            "05_Quality_Control": ["qc_errors"],
            "04_Structures": ["buildings"],
            "03_Infrastructure": ["roads"],
            "02_Administrative": ["wards"],
            "01_Reference": ["aoi"]
        }

        for grp_name, l_names in groups.items():
            grp = root.findGroup(grp_name)
            if not grp:
                grp = root.addGroup(grp_name)
            for l_name in l_names:
                if l_name in loaded_layers:
                    layer = loaded_layers[l_name]
                    project.addMapLayer(layer, False)
                    grp.addLayer(layer)
        print("  [OK] Layers organized into structured groups in QGIS Layer Panel.")

    print("\n" + "=" * 80)
    print("SUCCESS: GeoPackage created and configured successfully!")
    print(f"Database File: {CONFIG['GPKG_PATH']}")
    print("=" * 80)
    return True


if __name__ == "__main__" or "iface" in globals():
    try:
        success = main()
    finally:
        if IS_STANDALONE and qgs_app:
            qgs_app.exitQgis()
