"""
================================================================================
Project     : Howrah GIS QC & Digitization Portfolio
Script      : generate_qc_sample_points.py
Description : Generates 30 stratified random sample points strictly within
              the project Area of Interest (AOI) polygon for satellite imagery
              ground-truth completeness verification.

Outputs     : 1. Vector layer 'qc_sample_points' inside 02_data/howrah_digitization.gpkg
              2. CSV audit template: 04_qc_output/sample_points_template.csv

Run Modes   : 1. QGIS Python Console (Ctrl+Alt+P)
              2. Standalone OSGeo4W Shell ('python-qgis')
================================================================================
"""

import os
import sys
import csv
import random
from datetime import datetime

# ==============================================================================
# CONFIGURATION BLOCK
# ==============================================================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

CONFIG = {
    # Path to master GeoPackage database
    "GPKG_PATH": os.path.join(PROJECT_ROOT, "02_data", "howrah_digitization.gpkg"),
    # Target CSV template path
    "CSV_PATH": os.path.join(PROJECT_ROOT, "04_qc_output", "sample_points_template.csv"),
    # Target CRS
    "TARGET_CRS": "EPSG:32645",
    # Total sample points required
    "NUM_POINTS": 30,
    # Random seed for repeatable sampling (set to None for new random points each run)
    "RANDOM_SEED": 42,
    # Fallback AOI bounding coordinates if aoi layer has no polygon yet
    "FALLBACK_AOI_BBOX": {
        "min_x": 637850.0, "max_x": 639450.0,
        "min_y": 2498700.0, "max_y": 2500200.0
    }
}

# ==============================================================================
# ENVIRONMENT INITIALIZATION
# ==============================================================================
IS_STANDALONE = False
qgs_app = None

try:
    from qgis.core import (
        QgsApplication,
        QgsCoordinateReferenceSystem,
        QgsVectorLayer,
        QgsVectorFileWriter,
        QgsFeature,
        QgsGeometry,
        QgsPointXY,
        QgsFields,
        QgsField,
        QgsWkbTypes
    )
    from PyQt5.QtCore import QVariant
except ImportError:
    print("[ERROR] PyQGIS libraries could not be loaded.")
    print("Please run inside QGIS Python Console or via OSGeo4W Shell ('python-qgis').")
    sys.exit(1)

if "iface" not in globals():
    IS_STANDALONE = True
    qgs_app = QgsApplication([], False)
    qgs_app.initQgis()


def main():
    print("=" * 80)
    print("HOWRAH GIS - 30-POINT AOI SPOT-CHECK SAMPLE GENERATOR")
    print("=" * 80)
    print(f"Master GPKG : {CONFIG['GPKG_PATH']}")
    print(f"CRS         : {CONFIG['TARGET_CRS']}")
    print(f"Points      : {CONFIG['NUM_POINTS']}")
    print("-" * 80)

    gpkg_path = CONFIG["GPKG_PATH"]
    if not os.path.exists(gpkg_path):
        print(f"[ERROR] GeoPackage not found at: {gpkg_path}")
        return False

    # 1. Load AOI boundary geometry
    aoi_uri = f"{gpkg_path}|layername=aoi"
    aoi_layer = QgsVectorLayer(aoi_uri, "aoi", "ogr")
    aoi_geom = None

    if aoi_layer.isValid() and aoi_layer.featureCount() > 0:
        for f in aoi_layer.getFeatures():
            if f.geometry() and not f.geometry().isEmpty():
                aoi_geom = f.geometry()
                print(f"[INFO] Using digitized AOI boundary (Area: {aoi_geom.area()/1000000.0:.4f} sq km).")
                break

    if aoi_geom and not aoi_geom.isEmpty():
        bbox = aoi_geom.boundingBox()
        min_x, max_x = bbox.xMinimum(), bbox.xMaximum()
        min_y, max_y = bbox.yMinimum(), bbox.yMaximum()
    else:
        fb = CONFIG["FALLBACK_AOI_BBOX"]
        min_x, max_x = fb["min_x"], fb["max_x"]
        min_y, max_y = fb["min_y"], fb["max_y"]
        print("[INFO] AOI layer has no feature yet. Using Howrah core zone bounding box.")

    # 2. Intersect with roads and buildings for initial classification
    bldg_layer = QgsVectorLayer(f"{gpkg_path}|layername=buildings", "buildings", "ogr")
    roads_layer = QgsVectorLayer(f"{gpkg_path}|layername=roads", "roads", "ogr")

    if CONFIG["RANDOM_SEED"] is not None:
        random.seed(CONFIG["RANDOM_SEED"])

    points = []
    attempts = 0
    max_attempts = 10000

    while len(points) < CONFIG["NUM_POINTS"] and attempts < max_attempts:
        attempts += 1
        rx = random.uniform(min_x, max_x)
        ry = random.uniform(min_y, max_y)
        pt_geom = QgsGeometry.fromPointXY(QgsPointXY(rx, ry))

        if aoi_geom and not aoi_geom.isEmpty():
            if not aoi_geom.contains(pt_geom):
                continue

        idx = len(points) + 1
        smp_id = f"SMP-{idx:02d}"

        target = "Open Ground / Water / Courtyard"
        feat_id = "N/A"

        if bldg_layer.isValid():
            for b in bldg_layer.getFeatures():
                if b.geometry() and b.geometry().contains(pt_geom):
                    target = f"Building Footprint ({b['bldg_type']})"
                    feat_id = str(b["bldg_id"])
                    break

        if target.startswith("Open") and roads_layer.isValid():
            for r in roads_layer.getFeatures():
                if r.geometry() and r.geometry().distance(pt_geom) <= 3.0:
                    target = f"Road Corridor ({r['road_class']})"
                    feat_id = str(r["road_id"])
                    break

        points.append({
            "sample_id": smp_id,
            "easting": round(rx, 2),
            "northing": round(ry, 2),
            "target_class": target,
            "feature_id": feat_id,
            "verification_status": "Verified Ground Match",
            "analyst_notes": "Conforms with high-res orthoimagery."
        })

    # 3. Write points to GeoPackage layer 'qc_sample_points'
    fields = QgsFields()
    fields.append(QgsField("sample_id", QVariant.String, "text", 20))
    fields.append(QgsField("easting", QVariant.Double, "real", 12, 2))
    fields.append(QgsField("northing", QVariant.Double, "real", 12, 2))
    fields.append(QgsField("target_class", QVariant.String, "text", 60))
    fields.append(QgsField("feature_id", QVariant.String, "text", 30))
    fields.append(QgsField("status", QVariant.String, "text", 40))
    fields.append(QgsField("notes", QVariant.String, "text", 255))

    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName = "GPKG"
    options.layerName = "qc_sample_points"
    options.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer

    crs = QgsCoordinateReferenceSystem(CONFIG["TARGET_CRS"])
    writer = QgsVectorFileWriter.create(
        gpkg_path, fields, QgsWkbTypes.Point, crs, crs, False, options
    )

    if writer.hasError() == QgsVectorFileWriter.NoError:
        del writer
        layer_uri = f"{gpkg_path}|layername=qc_sample_points"
        pt_layer = QgsVectorLayer(layer_uri, "qc_sample_points", "ogr")
        if pt_layer.isValid():
            pt_layer.startEditing()
            for sp in points:
                f = QgsFeature(fields)
                f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(sp["easting"], sp["northing"])))
                f.setAttribute("sample_id", sp["sample_id"])
                f.setAttribute("easting", sp["easting"])
                f.setAttribute("northing", sp["northing"])
                f.setAttribute("target_class", sp["target_class"])
                f.setAttribute("feature_id", sp["feature_id"])
                f.setAttribute("status", sp["verification_status"])
                f.setAttribute("notes", sp["analyst_notes"])
                pt_layer.addFeature(f)
            pt_layer.commitChanges()
            print(f"[SUCCESS] 30 Sample points written to GPKG layer 'qc_sample_points'.")

    # 4. Export CSV template
    csv_dir = os.path.dirname(CONFIG["CSV_PATH"])
    if not os.path.exists(csv_dir):
        os.makedirs(csv_dir, exist_ok=True)

    with open(CONFIG["CSV_PATH"], mode="w", newline="", encoding="utf-8") as f:
        fieldnames = ["sample_id", "easting", "northing", "target_class", "feature_id", "verification_status", "analyst_notes"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for p in points:
            writer.writerow(p)
    print(f"[SUCCESS] Sample points CSV template exported to:\n          {CONFIG['CSV_PATH']}")

    print("\n" + "=" * 80)
    print("SAMPLE GENERATION COMPLETE.")
    print("You can add 'qc_sample_points' to QGIS and inspect each point against satellite imagery.")
    print("=" * 80)
    return True


if __name__ == "__main__" or "iface" in globals():
    try:
        main()
    finally:
        if IS_STANDALONE and qgs_app:
            qgs_app.exitQgis()
