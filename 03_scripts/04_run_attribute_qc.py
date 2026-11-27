"""
================================================================================
Project     : Howrah GIS QC & Digitization Portfolio
Script      : 04_run_attribute_qc.py
Description : Quality Control (QC) & Attribute Integrity Audit Engine.
              Audits all digitized vector layers (aoi, wards, roads, buildings)
              for attribute completeness, domain compliance, and schema integrity.

Audits Performed:
  1. Mandatory Field Completeness (NOT NULL / non-empty checks)
  2. Domain Compliance against GeoPackage lookup tables (lut_*)
  3. Unique Identifier Verification (Duplicate PK detection)
  4. String Consistency (Leading/trailing whitespaces, improper casing)
  5. Value Plausibility & Logical Range Audits:
     - Buildings: floors in [1, 60], or NULL (flags <= 0 or > 60)
     - Roads    : lanes in [1, 8] (flags <= 0 or > 8)
  6. Dynamic Measurement Recalculation & Discrepancy Audits (> 1% drift):
     - roads.length_m vs actual geometric length
     - buildings.area_sqm vs actual geometric area
     - aoi.area_sqkm vs actual geometric area / 1,000,000

Auto-Fix Mode (--fix flag or CONFIG['AUTO_FIX'] = True):
  - Safely trims leading/trailing whitespaces from text fields
  - Safely recalculates out-of-sync geometric measurements (length_m, area_sqm)
  - NEVER alters classification values (road_class, bldg_type, qc_status)

Outputs:
  - Spatial point errors logged into 'qc_errors' layer in master GeoPackage
  - Detailed CSV defect register exported to 04_qc_output/attribute_qc_log.csv
  - Clean formatted console summary report

Run Modes:
  1. QGIS Python Console (Ctrl+Alt+P inside QGIS)
  2. Standalone OSGeo4W Shell:
       python-qgis 03_scripts/04_run_attribute_qc.py
       python-qgis 03_scripts/04_run_attribute_qc.py --fix
================================================================================
"""

import os
import sys
import csv
from datetime import datetime

# ==============================================================================
# CONFIGURATION BLOCK
# ==============================================================================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

CONFIG = {
    # Path to master GeoPackage
    "GPKG_PATH": os.path.join(PROJECT_ROOT, "02_data", "howrah_digitization.gpkg"),
    
    # Path to output audit CSV log
    "CSV_LOG_PATH": os.path.join(PROJECT_ROOT, "04_qc_output", "attribute_qc_log.csv"),
    
    # Enable safe auto-fixes (can also be enabled via CLI flag --fix)
    # Safe fixes ONLY trim whitespace and recalculate geometric measures.
    # Classification fields are NEVER modified automatically.
    "AUTO_FIX": False,
    
    # Measurement tolerance percentage before flagging a mismatch
    "MEASURE_TOLERANCE_PCT": 1.0,
    
    # Plausibility limits
    "MAX_FLOORS": 60,
    "MIN_FLOORS": 1,
    "MAX_LANES": 8,
    "MIN_LANES": 1,
    
    # Retain manual QC audits: Purge only 'Open' attribute errors in qc_errors
    "PURGE_ONLY_OPEN_ERRORS": True
}

# Override AUTO_FIX if CLI argument passed
if "--fix" in sys.argv:
    CONFIG["AUTO_FIX"] = True

# ==============================================================================
# ENVIRONMENT & PYQGIS INITIALIZATION
# ==============================================================================
IS_STANDALONE = False
qgs_app = None

try:
    from qgis.core import (
        QgsApplication,
        QgsVectorLayer,
        QgsFeature,
        QgsGeometry,
        QgsPointXY,
        QgsWkbTypes
    )
    from PyQt5.QtCore import QDateTime
except ImportError:
    print("[ERROR] PyQGIS libraries could not be loaded.")
    print("Please run this script inside QGIS Python Console or via OSGeo4W Shell ('python-qgis').")
    sys.exit(1)

if "iface" not in globals():
    IS_STANDALONE = True
    print("[INFO] Standalone execution mode. Initializing QgsApplication...")
    qgs_app = QgsApplication([], False)
    qgs_app.initQgis()


# ==============================================================================
# LOOKUP TABLE DOMAIN LOADER
# ==============================================================================

def load_domains_from_gpkg(gpkg_path):
    """Loads domain codes from GeoPackage lookup tables with fallback defaults."""
    domains = {
        "road_class": ["Primary", "Secondary", "Tertiary", "Residential", "Lane", "Footpath"],
        "surface": ["Paved", "Unpaved", "Unknown"],
        "oneway": ["Yes", "No", "Unknown"],
        "bldg_type": ["Residential", "Commercial", "Industrial", "Institutional", "Religious", "Mixed", "Other"],
        "qc_status": ["Pending", "Verified", "Needs Correction"]
    }
    
    lut_mapping = {
        "road_class": "lut_road_class",
        "surface": "lut_surface",
        "oneway": "lut_oneway",
        "bldg_type": "lut_bldg_type",
        "qc_status": "lut_qc_status"
    }

    for key, lut_table in lut_mapping.items():
        uri = f"{gpkg_path}|layername={lut_table}"
        layer = QgsVectorLayer(uri, lut_table, "ogr")
        if layer.isValid():
            codes = []
            for feat in layer.getFeatures():
                c = feat["code"]
                if c is not None:
                    codes.append(str(c).strip())
            if codes:
                domains[key] = codes
    return domains


# ==============================================================================
# DEFECT LOGGING & CSV EXPORT MANAGER
# ==============================================================================

class AttributeQCLogger:
    """Dispatches attribute defects to both qc_errors layer and a CSV export."""

    def __init__(self, gpkg_path, csv_path):
        self.gpkg_path = gpkg_path
        self.csv_path = csv_path
        self.uri = f"{gpkg_path}|layername=qc_errors"
        self.layer = QgsVectorLayer(self.uri, "qc_errors", "ogr")
        if not self.layer.isValid():
            raise RuntimeError(f"Cannot connect to 'qc_errors' in {gpkg_path}")
        
        self.counter = self._get_next_sequence_id()
        self.staged_points = []
        self.csv_records = []
        self.summary = {}
        self.fixes_applied = 0

    def _get_next_sequence_id(self):
        max_id = 0
        for f in self.layer.getFeatures():
            val = f["err_id"]
            if val and str(val).startswith("ERR-"):
                try:
                    num = int(str(val).split("-")[1])
                    if num > max_id:
                        max_id = num
                except (IndexError, ValueError):
                    pass
        return max_id + 1

    def clear_previous_attribute_errors(self, only_open=True):
        """Purges previous attribute defect points from qc_errors."""
        self.layer.startEditing()
        ids_to_delete = []
        for f in self.layer.getFeatures():
            # Target attribute-related defects
            err_type = str(f["error_type"]).strip().lower()
            if err_type in ["attribute missing", "other", "duplicate"]:
                if only_open:
                    if str(f["status"]).strip().lower() == "open":
                        ids_to_delete.append(f.id())
                else:
                    ids_to_delete.append(f.id())

        if ids_to_delete:
            self.layer.deleteFeatures(ids_to_delete)
        self.layer.commitChanges()
        print(f"[INFO] Cleared {len(ids_to_delete)} previous attribute error points from 'qc_errors'.")

    def log(self, geom, target_layer, feat_id, field_name, err_type, severity,
            rec_val, exp_val, description, check_name, auto_fixed=False):
        """Records a defect into the staging queue and CSV log."""
        err_id_str = f"ERR-{self.counter:04d}"
        self.counter += 1

        # Point geometry fallback
        pt_geom = None
        if geom and not geom.isEmpty():
            if geom.type() == QgsWkbTypes.PointGeometry:
                pt_geom = geom
            elif geom.type() == QgsWkbTypes.LineGeometry:
                # Midpoint of line
                pt_geom = QgsGeometry.fromPointXY(geom.interpolate(geom.length() / 2.0).asPoint())
            else:
                # Centroid of polygon
                pt_geom = QgsGeometry.fromPointXY(geom.centroid().asPoint())

        status_str = "Fixed" if auto_fixed else "Open"

        # 1. Stage point feature for qc_errors layer
        if pt_geom and not auto_fixed:
            feat = QgsFeature(self.layer.fields())
            feat.setGeometry(pt_geom)
            feat.setAttribute("err_id", err_id_str)
            feat.setAttribute("layer", target_layer)
            feat.setAttribute("feature_id", str(feat_id) if feat_id is not None else "N/A")
            feat.setAttribute("error_type", err_type)
            feat.setAttribute("severity", severity)
            feat.setAttribute("description", f"[{field_name}] {description}")
            feat.setAttribute("status", status_str)
            feat.setAttribute("found_date", QDateTime.currentDateTime())
            if auto_fixed:
                feat.setAttribute("fixed_date", QDateTime.currentDateTime())
            self.staged_points.append(feat)

        # 2. Stage row for CSV export
        self.csv_records.append({
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "err_id": err_id_str,
            "layer": target_layer,
            "feature_id": str(feat_id) if feat_id is not None else "N/A",
            "field_name": field_name,
            "error_type": err_type,
            "severity": severity,
            "recorded_value": str(rec_val) if rec_val is not None else "NULL",
            "expected_value": str(exp_val) if exp_val is not None else "N/A",
            "description": description,
            "auto_fixed": "YES" if auto_fixed else "NO"
        })

        # Summary tracking
        if check_name not in self.summary:
            self.summary[check_name] = {"layer": target_layer, "severity": severity, "defects": 0, "fixed": 0}
        self.summary[check_name]["defects"] += 1
        if auto_fixed:
            self.summary[check_name]["fixed"] += 1
            self.fixes_applied += 1

    def commit_database(self):
        """Commits staged defect points to qc_errors in the GeoPackage."""
        if not self.staged_points:
            print("[INFO] No unresolvable attribute defects to log into 'qc_errors'.")
            return

        self.layer.startEditing()
        self.layer.addFeatures(self.staged_points)
        success = self.layer.commitChanges()
        if success:
            print(f"[SUCCESS] Committed {len(self.staged_points)} attribute defect points to 'qc_errors'.")
        else:
            print(f"[ERROR] Failed writing to 'qc_errors': {self.layer.commitErrors()}")

    def export_csv(self):
        """Writes comprehensive audit report to CSV."""
        out_dir = os.path.dirname(self.csv_path)
        if not os.path.exists(out_dir):
            os.makedirs(out_dir, exist_ok=True)

        fieldnames = [
            "timestamp", "err_id", "layer", "feature_id", "field_name",
            "error_type", "severity", "recorded_value", "expected_value",
            "description", "auto_fixed"
        ]

        try:
            with open(self.csv_path, mode="w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                for rec in self.csv_records:
                    writer.writerow(rec)
            print(f"[SUCCESS] Attribute audit log exported to:\n          {self.csv_path}")
        except Exception as e:
            print(f"[ERROR] Failed writing CSV log: {e}")


# ==============================================================================
# AUDIT EXECUTION ENGINE
# ==============================================================================

def audit_layer_attributes(layer, layer_name, schema_rules, domains, logger, auto_fix):
    """
    Executes comprehensive attribute audits and optional safe auto-fixes on a single layer.
    """
    id_field = schema_rules["id_field"]
    mandatory_fields = schema_rules["mandatory"]
    domain_fields = schema_rules.get("domains", {})
    numeric_rules = schema_rules.get("numeric_rules", {})
    geom_calc_field = schema_rules.get("geom_calc_field")

    seen_ids = set()
    updates = {}  # fid -> {field_idx: new_val}

    for feat in layer.getFeatures():
        fid = feat.id()
        f_id_val = feat[id_field]
        geom = feat.geometry()
        feat_updates = {}

        # ----------------------------------------------------------------------
        # Check 1: Unique Identifier Integrity (Duplicate IDs)
        # ----------------------------------------------------------------------
        if f_id_val is None or str(f_id_val).strip() == "":
            logger.log(
                geom, layer_name, fid, id_field, "Attribute Missing", "Critical",
                None, "Valid Sequence ID", f"Primary key {id_field} is NULL or empty.",
                f"{layer_name}: Missing Primary Key"
            )
        else:
            id_clean = str(f_id_val).strip()
            if id_clean in seen_ids:
                logger.log(
                    geom, layer_name, id_clean, id_field, "Duplicate", "Critical",
                    id_clean, "Unique ID", f"Duplicate primary key '{id_clean}' detected.",
                    f"{layer_name}: Duplicate Primary Key"
                )
            else:
                seen_ids.add(id_clean)

        # ----------------------------------------------------------------------
        # Check 2: Mandatory NOT NULL / Non-Empty Fields
        # ----------------------------------------------------------------------
        for req_fld in mandatory_fields:
            val = feat[req_fld]
            if val is None or str(val).strip() == "":
                # High severity for classification fields, Critical for IDs
                sev = "Critical" if req_fld == id_field else "High"
                logger.log(
                    geom, layer_name, f_id_val, req_fld, "Attribute Missing", sev,
                    val, "NOT NULL", f"Mandatory field '{req_fld}' is NULL or whitespace.",
                    f"{layer_name}: Mandatory Field NULL"
                )

        # ----------------------------------------------------------------------
        # Check 3: Text Consistency (Leading/Trailing Spaces & Mixed Casing)
        # ----------------------------------------------------------------------
        for field in layer.fields():
            f_name = field.name()
            val = feat[f_name]
            if val is not None and isinstance(val, str):
                # 3a. Whitespace padding
                if val != val.strip():
                    if auto_fix:
                        feat_updates[layer.fields().indexOf(f_name)] = val.strip()
                        logger.log(
                            geom, layer_name, f_id_val, f_name, "Other", "Low",
                            repr(val), repr(val.strip()),
                            f"Whitespace trimmed automatically in '{f_name}'.",
                            f"{layer_name}: Whitespace Trimmed", auto_fixed=True
                        )
                    else:
                        logger.log(
                            geom, layer_name, f_id_val, f_name, "Other", "Low",
                            repr(val), repr(val.strip()),
                            f"Leading or trailing whitespace found in '{f_name}'.",
                            f"{layer_name}: Whitespace Inconsistency"
                        )

        # ----------------------------------------------------------------------
        # Check 4: Domain Value Conformance
        # ----------------------------------------------------------------------
        for dom_field, domain_key in domain_fields.items():
            val = feat[dom_field]
            allowed = domains.get(domain_key, [])
            if val is not None and str(val).strip() != "":
                val_str = str(val).strip()
                # Case-insensitive comparison check
                lower_map = {d.lower(): d for d in allowed}
                if val_str not in allowed:
                    if val_str.lower() in lower_map:
                        proper_casing = lower_map[val_str.lower()]
                        logger.log(
                            geom, layer_name, f_id_val, dom_field, "Attribute Missing", "Medium",
                            val_str, proper_casing,
                            f"Invalid casing '{val_str}' in '{dom_field}'. Expected '{proper_casing}'.",
                            f"{layer_name}: Domain Casing Mismatch"
                        )
                    else:
                        logger.log(
                            geom, layer_name, f_id_val, dom_field, "Attribute Missing", "High",
                            val_str, ", ".join(allowed),
                            f"Value '{val_str}' in '{dom_field}' is outside allowed domain values.",
                            f"{layer_name}: Invalid Domain Value"
                        )

        # ----------------------------------------------------------------------
        # Check 5: Illogical / Plausibility Numeric Audits
        # ----------------------------------------------------------------------
        for num_fld, limits in numeric_rules.items():
            val = feat[num_fld]
            if val is not None and val != "":
                try:
                    num_val = float(val)
                    min_val = limits.get("min")
                    max_val = limits.get("max")
                    if min_val is not None and num_val < min_val:
                        logger.log(
                            geom, layer_name, f_id_val, num_fld, "Other", "High",
                            num_val, f">= {min_val}",
                            f"Value {num_val} in '{num_fld}' is below plausible minimum of {min_val}.",
                            f"{layer_name}: Value Out of Plausible Range"
                        )
                    elif max_val is not None and num_val > max_val:
                        logger.log(
                            geom, layer_name, f_id_val, num_fld, "Other", "High",
                            num_val, f"<= {max_val}",
                            f"Value {num_val} in '{num_fld}' exceeds plausible maximum of {max_val}.",
                            f"{layer_name}: Value Out of Plausible Range"
                        )
                except (ValueError, TypeError):
                    logger.log(
                        geom, layer_name, f_id_val, num_fld, "Other", "High",
                        val, "Numeric", f"Non-numeric value '{val}' in integer field '{num_fld}'.",
                        f"{layer_name}: Non-Numeric Value"
                    )

        # ----------------------------------------------------------------------
        # Check 6: Dynamic Geometric Measurement Verification (> 1% drift)
        # ----------------------------------------------------------------------
        if geom_calc_field and geom and not geom.isEmpty():
            calc_fld = geom_calc_field["name"]
            is_sqkm = geom_calc_field.get("scale") == "sqkm"
            is_length = geom_calc_field.get("type") == "length"

            if is_length:
                actual_measure = round(geom.length(), 2)
            elif is_sqkm:
                actual_measure = round(geom.area() / 1000000.0, 4)
            else:
                actual_measure = round(geom.area(), 2)

            recorded_measure = feat[calc_fld]

            needs_recalc = False
            if recorded_measure is None or recorded_measure == "":
                needs_recalc = True
                pct_diff = 100.0
            else:
                try:
                    rec_float = float(recorded_measure)
                    if actual_measure > 0:
                        pct_diff = abs(rec_float - actual_measure) / actual_measure * 100.0
                        if pct_diff > CONFIG["MEASURE_TOLERANCE_PCT"]:
                            needs_recalc = True
                except (ValueError, TypeError):
                    needs_recalc = True
                    pct_diff = 100.0

            if needs_recalc:
                unit_str = "sqkm" if is_sqkm else ("m" if is_length else "sqm")
                if auto_fix:
                    feat_updates[layer.fields().indexOf(calc_fld)] = actual_measure
                    logger.log(
                        geom, layer_name, f_id_val, calc_fld, "Other", "Low",
                        recorded_measure, f"{actual_measure} {unit_str}",
                        f"Measurement out of sync ({pct_diff:.1f}% drift). Recalculated to {actual_measure} {unit_str}.",
                        f"{layer_name}: Measurement Recalculated", auto_fixed=True
                    )
                else:
                    logger.log(
                        geom, layer_name, f_id_val, calc_fld, "Other", "Medium",
                        recorded_measure, f"{actual_measure} {unit_str}",
                        f"Recorded {calc_fld} ({recorded_measure}) drifts {pct_diff:.1f}% from true geometry ({actual_measure} {unit_str}).",
                        f"{layer_name}: Measurement Out of Sync"
                    )

        if feat_updates:
            updates[fid] = feat_updates

    # --------------------------------------------------------------------------
    # Commit Safe Auto-Fixes to Layer
    # --------------------------------------------------------------------------
    if auto_fix and updates:
        layer.startEditing()
        for fid, field_dict in updates.items():
            for f_idx, val in field_dict.items():
                layer.changeAttributeValue(fid, f_idx, val)
        success = layer.commitChanges()
        if success:
            print(f"  [AUTO-FIX] Applied {sum(len(v) for v in updates.values())} safe field updates to '{layer_name}'.")
        else:
            print(f"  [AUTO-FIX ERROR] Failed updating '{layer_name}': {layer.commitErrors()}")


# ==============================================================================
# MAIN EXECUTION ROUTINE
# ==============================================================================

def main():
    print("=" * 80)
    print("HOWRAH GIS ATTRIBUTE QC & SCHEMA AUDIT ENGINE")
    print("=" * 80)
    print(f"Master GPKG     : {CONFIG['GPKG_PATH']}")
    print(f"CSV Output Log  : {CONFIG['CSV_LOG_PATH']}")
    print(f"Auto-Fix Mode   : {'ENABLED (--fix)' if CONFIG['AUTO_FIX'] else 'DISABLED (Audit Only)'}")
    print(f"Timestamp       : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("-" * 80)

    if not os.path.exists(CONFIG["GPKG_PATH"]):
        print(f"[ERROR] Master GeoPackage not found at: {CONFIG['GPKG_PATH']}")
        return False

    gpkg_path = CONFIG["GPKG_PATH"]

    # 1. Load domain lookup sets
    domains = load_domains_from_gpkg(gpkg_path)

    # 2. Define Layer Schemas & Audit Rules
    LAYER_RULES = {
        "aoi": {
            "id_field": "aoi_id",
            "mandatory": ["aoi_id", "name"],
            "geom_calc_field": {"name": "area_sqkm", "type": "area", "scale": "sqkm"}
        },
        "wards": {
            "id_field": "ward_id",
            "mandatory": ["ward_id", "ward_no", "ward_name", "qc_status"],
            "domains": {"qc_status": "qc_status"},
            "numeric_rules": {"ward_no": {"min": 1, "max": 100}}
        },
        "roads": {
            "id_field": "road_id",
            "mandatory": ["road_id", "road_class", "qc_status"],
            "domains": {
                "road_class": "road_class",
                "surface": "surface",
                "oneway": "oneway",
                "qc_status": "qc_status"
            },
            "numeric_rules": {"lanes": {"min": CONFIG["MIN_LANES"], "max": CONFIG["MAX_LANES"]}},
            "geom_calc_field": {"name": "length_m", "type": "length", "scale": "m"}
        },
        "buildings": {
            "id_field": "bldg_id",
            "mandatory": ["bldg_id", "bldg_type", "qc_status"],
            "domains": {
                "bldg_type": "bldg_type",
                "qc_status": "qc_status"
            },
            "numeric_rules": {"floors": {"min": CONFIG["MIN_FLOORS"], "max": CONFIG["MAX_FLOORS"]}},
            "geom_calc_field": {"name": "area_sqm", "type": "area", "scale": "sqm"}
        }
    }

    # 3. Initialize Logger
    logger = AttributeQCLogger(gpkg_path, CONFIG["CSV_LOG_PATH"])
    logger.clear_previous_attribute_errors(only_open=CONFIG["PURGE_ONLY_OPEN_ERRORS"])

    # 4. Audit each layer
    for layer_name, schema_rules in LAYER_RULES.items():
        uri = f"{gpkg_path}|layername={layer_name}"
        layer = QgsVectorLayer(uri, layer_name, "ogr")
        if not layer.isValid():
            print(f"[WARN] Layer '{layer_name}' could not be loaded. Skipping.")
            continue

        print(f"\n[AUDITING] Layer '{layer_name}' ({layer.featureCount()} features)...")
        audit_layer_attributes(layer, layer_name, schema_rules, domains, logger, CONFIG["AUTO_FIX"])

    # 5. Commit database defects and export CSV
    print("\n[COMMITTING RESULTS] Writing defect points and exporting CSV...")
    logger.commit_database()
    logger.export_csv()

    # 6. Print Summary Report Table
    print("\n" + "=" * 80)
    print("ATTRIBUTE QUALITY CONTROL AUDIT SUMMARY")
    print("=" * 80)
    print(f"{'Check / Description':<40} | {'Layer':<10} | {'Severity':<8} | {'Total':>6} | {'Fixed':>6}")
    print("-" * 80)

    total_defects = 0
    total_fixed = 0

    if not logger.summary:
        print(f"{'ALL ATTRIBUTES CLEAN - ZERO DEFECTS FOUND':<40} | {'ALL':<10} | {'CLEAN':<8} | {0:>6} | {0:>6}")
    else:
        for chk_name, info in sorted(logger.summary.items()):
            lyr = info["layer"]
            sev = info["severity"]
            c = info["defects"]
            f = info["fixed"]
            total_defects += c
            total_fixed += f
            print(f"{chk_name[:40]:<40} | {lyr:<10} | {sev:<8} | {c:>6} | {f:>6}")

    print("-" * 80)
    print(f"{'TOTAL ATTRIBUTE ISSUES DETECTED':<40} | {'':<10} | {'':<8} | {total_defects:>6} | {total_fixed:>6}")
    print("=" * 80)
    print(f"Remaining Open Defects requiring digitizer review: {total_defects - total_fixed}")
    print("=" * 80)
    return True


if __name__ == "__main__" or "iface" in globals():
    try:
        main()
    finally:
        if IS_STANDALONE and qgs_app:
            qgs_app.exitQgis()
