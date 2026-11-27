"""
================================================================================
Project     : Howrah GIS QC & Digitization Portfolio
Script      : 06_write_layer_metadata.py
Description : Injects ISO 19115 compliant metadata (QgsLayerMetadata) into each
              vector layer of 02_data/howrah_digitization.gpkg and exports
              standardized QGIS Metadata XML (.qmd) files to 00_docs/.

Target Layers:
  - aoi              -> 00_docs/aoi.qmd
  - wards            -> 00_docs/wards.qmd
  - roads            -> 00_docs/roads.qmd
  - buildings        -> 00_docs/buildings.qmd
  - qc_errors        -> 00_docs/qc_errors.qmd
  - qc_sample_points -> 00_docs/qc_sample_points.qmd

Placeholders:
  Items requiring user-specific or organization-specific inputs are marked
  with '[FILL: ...]' placeholders for straightforward completion.

Run Modes   : 1. QGIS Python Console (Ctrl+Alt+P)
              2. Standalone OSGeo4W Shell ('python-qgis')
================================================================================
"""

import os
import sys
from datetime import datetime

# ==============================================================================
# CONFIGURATION BLOCK
# ==============================================================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

CONFIG = {
    # Path to master GeoPackage database
    "GPKG_PATH": os.path.join(PROJECT_ROOT, "02_data", "howrah_digitization.gpkg"),
    
    # Destination directory for exported .qmd metadata files
    "OUTPUT_QMD_DIR": os.path.join(PROJECT_ROOT, "00_docs"),
    
    # Common ISO 19115 Metadata Elements (with [FILL] placeholders)
    "COMMON_METADATA": {
        "dataset_parent": "howrah_gis_qc_master_package",
        "author_name": "[FILL: Your Full Name]",
        "organization": "[FILL: Your Organization / Portfolio]",
        "position": "GIS Data Production & QC Analyst",
        "email": "[FILL: your.email@domain.com]",
        "imagery_source": "Esri World Imagery (Maxar Technologies / Earthstar Geographics)",
        "imagery_date": "[FILL: Imagery Capture Date e.g., 2024-02-18]",
        "license": "Creative Commons Attribution 4.0 International (CC BY 4.0)",
        "rights": "Indicative vector data for professional GIS demonstration and portfolio evaluation.",
        "crs_authid": "EPSG:32645"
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
        QgsCoordinateReferenceSystem,
        QgsVectorLayer,
        QgsLayerMetadata,
        QgsBox3d,
        QgsRectangle
    )
    from PyQt5.QtXml import QDomDocument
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
# LAYER-SPECIFIC METADATA DICTIONARIES
# ==============================================================================

METADATA_REGISTRY = {
    "aoi": {
        "title": "Area of Interest (AOI) Project Boundary - Howrah, West Bengal",
        "abstract": (
            "Bounding polygon delineating the operational project boundary for the urban digitization "
            "and quality control portfolio in Howrah, West Bengal. Extends across ~1.25 to 1.50 sq km "
            "in the Howrah Municipal Corporation core urban corridor."
        ),
        "categories": ["planningCadastre", "boundaries"],
        "keywords": ["Howrah", "West Bengal", "AOI", "Project Boundary", "UTM 45N"]
    },
    "wards": {
        "title": "Administrative Ward Boundaries - Howrah Municipal Corporation",
        "abstract": (
            "Administrative municipal ward polygons for the project core in Howrah, West Bengal. "
            "Digitized to form a continuous, gap-free polygonal partition coincident with road centerlines "
            "and river shorelines, enforcing zero overlaps and 100% AOI coverage."
        ),
        "categories": ["planningCadastre", "boundaries"],
        "keywords": ["Howrah", "HMC", "Municipal Wards", "Administrative Units", "West Bengal"]
    },
    "roads": {
        "title": "Road Network Centerlines - Howrah, West Bengal",
        "abstract": (
            "Comprehensive road network centerlines across the Howrah urban core, categorized under a 6-tier "
            "functional hierarchy (Primary, Secondary, Tertiary, Residential, Lane, Footpath). Features strict "
            "planar graph topology with all at-grade intersections split at common nodes and zero internal dangles."
        ),
        "categories": ["transportation"],
        "keywords": ["Howrah", "Roads", "Highways", "Centerlines", "Transit Corridors", "Lanes"]
    },
    "buildings": {
        "title": "Building Footprint Polygons - Howrah, West Bengal",
        "abstract": (
            "Building footprints and structures delineated strictly at visible ground foundation lines from "
            "sub-meter satellite imagery, corrected for sensor tilt and shadows. Features 90-degree orthogonalized "
            "corners, domain-controlled typologies, and minimum mapping threshold enforcement (>= 6.0 sqm)."
        ),
        "categories": ["structure", "planningCadastre"],
        "keywords": ["Howrah", "Building Footprints", "Cadastre", "Structures", "Urban Morphology"]
    },
    "qc_errors": {
        "title": "Quality Control Defect Register (Point Errors) - Howrah GIS",
        "abstract": (
            "Point feature log capturing all geometric, topological, and attribution defects identified during "
            "automated and manual QC audits. Features structured severity tiers (Critical, High, Medium, Low) "
            "and remediation status tracking (Open, Fixed, Rejected)."
        ),
        "categories": ["location", "utilitiesCommunication"],
        "keywords": ["Howrah", "Quality Control", "Defect Log", "Topology Errors", "Audit Trail"]
    },
    "qc_sample_points": {
        "title": "30-Point Stratified Random Spot-Check Register - Howrah GIS",
        "abstract": (
            "Register of 30 stratified random audit points distributed within the AOI boundary to evaluate "
            "feature extraction completeness and ground-truth alignment against reference orthoimagery."
        ),
        "categories": ["location"],
        "keywords": ["Howrah", "Spot-Check", "Completeness Audit", "Random Sampling", "Ground Truth"]
    }
}


# ==============================================================================
# METADATA INJECTION & EXPORT ENGINE
# ==============================================================================

def build_qgs_layer_metadata(layer, layer_name, spec, common_meta):
    """
    Constructs a fully populated QgsLayerMetadata object following ISO 19115 Core.
    """
    meta = QgsLayerMetadata()
    
    # 1. Identification
    meta.setIdentifier(f"howrah_digitization_{layer_name}")
    meta.setParentIdentifier(common_meta["dataset_parent"])
    meta.setTitle(spec["title"])
    meta.setType("dataset")
    meta.setLanguage("en")
    meta.setAbstract(spec["abstract"])

    # 2. Keywords & Topic Categories
    keywords_dict = {
        "gmd:topicCategory": spec["categories"],
        "Theme": spec["keywords"],
        "Place": ["India", "West Bengal", "Howrah", "Hooghly River"]
    }
    meta.setKeywords(keywords_dict)

    # 3. Lineage / History
    meta.setHistory([
        f"Base Imagery: {common_meta['imagery_source']} captured on {common_meta['imagery_date']}.",
        "Digitization Methodology: Heads-up vector capture at 1:800 to 1:1,200 scale using QGIS 3.34 LTR.",
        "Quality Assurance: Automated PyQGIS topology audits (03_run_topology_qc.py) and attribute audits (04_run_attribute_qc.py).",
        "Specification: ISO 19115 Core Geographic Information Metadata Profile."
    ])

    # 4. Coordinate Reference System
    crs = QgsCoordinateReferenceSystem(common_meta["crs_authid"])
    meta.setCrs(crs)

    # 5. Spatial Extent
    spatial_extent = QgsLayerMetadata.SpatialExtentDetails()
    spatial_extent.bounds = QgsBox3d(layer.extent())
    spatial_extent.crs = crs
    extent = QgsLayerMetadata.Extent()
    extent.setSpatialExtents([spatial_extent])
    meta.setExtent(extent)

    # 6. Contact Information
    contact = QgsLayerMetadata.Contact()
    contact.name = common_meta["author_name"]
    contact.organization = common_meta["organization"]
    contact.position = common_meta["position"]
    contact.email = common_meta["email"]
    contact.role = "author"
    meta.setContacts([contact])

    # 7. Licensing & Constraints
    lic_constraint = QgsLayerMetadata.Constraint()
    lic_constraint.type = "license"
    lic_constraint.constraint = common_meta["license"]
    
    use_constraint = QgsLayerMetadata.Constraint()
    use_constraint.type = "rights"
    use_constraint.constraint = common_meta["rights"]
    
    meta.setConstraints([lic_constraint, use_constraint])
    meta.setFees("None (Open Academic & Portfolio Access)")

    return meta


def export_qmd_file(meta, layer, qmd_path):
    """
    Exports the QgsLayerMetadata object to a standard QGIS .qmd XML file.
    """
    # Method 1: Use QGIS layer's native saveNamedMetadata
    msg, success = layer.saveNamedMetadata(qmd_path)
    if success and os.path.exists(qmd_path):
        return True

    # Method 2: Direct QDomDocument XML serialisation fallback
    try:
        doc = QDomDocument("qgis")
        root = doc.createElement("qgis")
        root.setAttribute("version", "3.34.0")
        doc.appendChild(root)
        meta.writeMetadataXml(root, doc)

        with open(qmd_path, "w", encoding="utf-8") as f:
            f.write(doc.toString(2))
        return True
    except Exception as e:
        print(f"  [ERROR] Failed to export QMD via XML serializer: {e}")
        return False


# ==============================================================================
# MAIN ROUTINE
# ==============================================================================

def main():
    print("=" * 80)
    print("HOWRAH GIS - ISO 19115 LAYER METADATA INJECTION & QMD EXPORTER")
    print("=" * 80)
    print(f"Master GPKG     : {CONFIG['GPKG_PATH']}")
    print(f"Output QMD Dir  : {CONFIG['OUTPUT_QMD_DIR']}")
    print(f"Timestamp       : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("-" * 80)

    if not os.path.exists(CONFIG["GPKG_PATH"]):
        print(f"[ERROR] Master GeoPackage not found at: {CONFIG['GPKG_PATH']}")
        return False

    os.makedirs(CONFIG["OUTPUT_QMD_DIR"], exist_ok=True)
    gpkg_path = CONFIG["GPKG_PATH"]
    common_meta = CONFIG["COMMON_METADATA"]

    success_count = 0

    for layer_name, spec in METADATA_REGISTRY.items():
        uri = f"{gpkg_path}|layername={layer_name}"
        layer = QgsVectorLayer(uri, layer_name, "ogr")
        if not layer.isValid():
            print(f"[WARN] Layer '{layer_name}' not found in GeoPackage. Skipping.")
            continue

        print(f"\n[PROCESSING] Building ISO 19115 Metadata for '{layer_name}'...")
        meta = build_qgs_layer_metadata(layer, layer_name, spec, common_meta)

        # 1. Inject into layer instance
        layer.setMetadata(meta)

        # 2. Export .qmd file to 00_docs/
        qmd_filename = f"{layer_name}.qmd"
        qmd_path = os.path.join(CONFIG["OUTPUT_QMD_DIR"], qmd_filename)
        ok = export_qmd_file(meta, layer, qmd_path)

        if ok:
            print(f"  [OK] Exported QMD: {qmd_filename}")
            success_count += 1
        else:
            print(f"  [WARN] Issue writing QMD file for '{layer_name}'.")

    print("\n" + "=" * 80)
    print(f"METADATA PROCESSING COMPLETE: {success_count} / {len(METADATA_REGISTRY)} .qmd files generated.")
    print(f"Destination Directory: {CONFIG['OUTPUT_QMD_DIR']}")
    print("=" * 80)
    return True


if __name__ == "__main__" or "iface" in globals():
    try:
        main()
    finally:
        if IS_STANDALONE and qgs_app:
            qgs_app.exitQgis()
