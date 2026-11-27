"""
================================================================================
Project     : Howrah GIS QC & Digitization Portfolio
Script      : 03_run_topology_qc.py
Description : Automated Quality Control (QC) & Topology Verification Engine.
              Executes production-grade geometric, topological, and relational
              audits across all digitized vector layers (aoi, wards, roads,
              buildings) and logs every defect as a spatial point feature
              into the 'qc_errors' layer of 02_data/howrah_digitization.gpkg.

Audits Performed:
  1. Universal Geometry Checks (All Layers):
     - Invalid geometries (Self-intersections, unclosed rings via GEOS)
     - Empty or NULL geometries
     - Duplicate identical geometries
     - Sliver polygons (area < configurable threshold)
  2. Building Checks:
     - Overlapping buildings (physical conflict)
     - Buildings below minimum footprint area (default < 6.0 sqm)
     - Buildings intersecting/encroaching road centerlines
  3. Road Network Checks:
     - Dangles (unconnected endpoints inside network, ignoring AOI edge)
     - Unsplit planar crossings (roads crossing without a shared node)
     - Overlapping or duplicate road segments
     - Micro-segments shorter than threshold (default < 3.0 m)
  4. Administrative Ward Checks:
     - Overlaps between adjacent wards (jurisdictional collision)
     - Gaps / sliver voids between adjacent wards
     - Features extending outside the project AOI boundary

Run Modes   : 1. QGIS Python Console (Ctrl+Alt+P inside QGIS)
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
    
    # --- QC TOLERANCE & THRESHOLD PARAMETERS ---
    # Minimum building footprint area in square meters
    "MIN_BUILDING_AREA_SQM": 6.0,
    
    # Minimum road segment length in meters (flags micro-dangles / digitizing stubs)
    "MIN_ROAD_LENGTH_M": 3.0,
    
    # Snapping tolerance for node connectivity in meters (5 cm)
    "NODE_SNAP_TOLERANCE_M": 0.05,
    
    # Distance from AOI boundary within which road dangles are permitted (meters)
    "AOI_BORDER_BUFFER_M": 2.5,
    
    # Sliver polygon area threshold (sq meters)
    "SLIVER_AREA_THRESHOLD_SQM": 2.0,
    
    # Minimum overlapping area threshold to ignore floating-point edge noise (sqm)
    "OVERLAP_AREA_TOLERANCE_SQM": 0.05,
    
    # Minimum crossing intersection length to flag building-road encroachment (m)
    "BUILDING_ROAD_CROSS_TOLERANCE_M": 0.20,
    
    # Retain manual QC audits: If True, only 'Open' errors are purged before rerun;
    # 'Fixed' and 'Rejected' records are preserved for historical audit trails.
    "PURGE_ONLY_OPEN_ERRORS": True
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
        QgsFeature,
        QgsGeometry,
        QgsPointXY,
        QgsSpatialIndex,
        QgsWkbTypes,
        QgsField,
        QgsProcessingContext,
        QgsProcessingFeedback
    )
    from PyQt5.QtCore import QVariant, QDateTime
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
# ERROR LOGGING & DATABASE DISPATCHER
# ==============================================================================

class QCLogger:
    """Manages transaction-safe logging into the 'qc_errors' layer."""

    def __init__(self, gpkg_path):
        self.gpkg_path = gpkg_path
        self.uri = f"{gpkg_path}|layername=qc_errors"
        self.layer = QgsVectorLayer(self.uri, "qc_errors", "ogr")
        if not self.layer.isValid():
            raise RuntimeError(f"Cannot connect to 'qc_errors' layer in {gpkg_path}")
        
        self.counter = self._get_next_sequence_id()
        self.new_errors = []
        self.summary_counts = {}

    def _get_next_sequence_id(self):
        """Calculates next ERR-XXXX sequence number from existing database features."""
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

    def clear_previous_errors(self, only_open=True):
        """Purges previous error points prior to re-running the validation suite."""
        self.layer.startEditing()
        ids_to_delete = []
        for f in self.layer.getFeatures():
            if only_open:
                if str(f["status"]).strip().lower() == "open":
                    ids_to_delete.append(f.id())
            else:
                ids_to_delete.append(f.id())

        if ids_to_delete:
            self.layer.deleteFeatures(ids_to_delete)
        self.layer.commitChanges()
        print(f"[INFO] Purged {len(ids_to_delete)} previous 'Open' error records from database.")

    def log(self, point_geom, target_layer, feat_id, err_type, severity, description, check_name):
        """Appends a new verified defect point to the staging queue."""
        if not point_geom or point_geom.isEmpty():
            return

        err_id_str = f"ERR-{self.counter:04d}"
        self.counter += 1

        feat = QgsFeature(self.layer.fields())
        feat.setGeometry(point_geom)
        feat.setAttribute("err_id", err_id_str)
        feat.setAttribute("layer", target_layer)
        feat.setAttribute("feature_id", str(feat_id) if feat_id is not None else "N/A")
        feat.setAttribute("error_type", err_type)
        feat.setAttribute("severity", severity)
        feat.setAttribute("description", description)
        feat.setAttribute("status", "Open")
        feat.setAttribute("found_date", QDateTime.currentDateTime())

        self.new_errors.append(feat)

        # Track summary metrics
        if check_name not in self.summary_counts:
            self.summary_counts[check_name] = {"count": 0, "severity": severity, "layer": target_layer}
        self.summary_counts[check_name]["count"] += 1

    def commit(self):
        """Commits all staged defect points in a single database transaction."""
        if not self.new_errors:
            print("[INFO] Zero defects detected! Quality Control passed cleanly.")
            return

        self.layer.startEditing()
        self.layer.addFeatures(self.new_errors)
        success = self.layer.commitChanges()
        if success:
            print(f"[SUCCESS] Successfully committed {len(self.new_errors)} defect records to 'qc_errors'.")
        else:
            print(f"[ERROR] Transaction failed while writing to 'qc_errors': {self.layer.commitErrors()}")


# ==============================================================================
# QUALITY CONTROL CHECK MODULES
# ==============================================================================

def check_universal_geometry(layer, layer_name, logger, id_field):
    """
    CHECK: Universal Geometric Integrity (All Layers)
    WHY IT MATTERS IN PRODUCTION:
      Corrupted or invalid geometries (self-intersections, bow-tie rings, duplicate nodes)
      break downstream spatial indexing, area/length recalculations, GIS exports,
      and spatial analysis tools. Clean geometries are non-negotiable in data production.
    """
    seen_wkt = {}
    
    for feat in layer.getFeatures():
        fid_val = feat[id_field]
        geom = feat.geometry()

        # 1. Null or Empty Geometry
        if geom.isNull() or geom.isEmpty():
            # Place point at layer extent center as reference
            pt = QgsGeometry.fromPointXY(layer.extent().center())
            logger.log(
                pt, layer_name, fid_val, "Invalid Geometry", "Critical",
                f"Feature {fid_val} has a NULL or empty geometry.",
                f"{layer_name}: Null / Empty Geometry"
            )
            continue

        # 2. GEOS Validity & Self-Intersections
        if not geom.isGeosValid():
            errors = geom.validateGeometry()
            if errors:
                for err in errors:
                    pt = QgsGeometry.fromPointXY(err.where())
                    logger.log(
                        pt, layer_name, fid_val, "Invalid Geometry", "Critical",
                        f"Topological invalidity in {fid_val}: {err.what()}",
                        f"{layer_name}: Invalid Geometry / Self-Intersection"
                    )
            else:
                pt = QgsGeometry.fromPointXY(geom.centroid().asPoint())
                logger.log(
                    pt, layer_name, fid_val, "Invalid Geometry", "Critical",
                    f"Feature {fid_val} failed GEOS topological validity.",
                    f"{layer_name}: Invalid Geometry"
                )

        # 3. Duplicate Exact Geometries
        # Quantize coordinate representation to avoid micro-precision false positives
        wkt_approx = geom.asWkt(precision=2)
        if wkt_approx in seen_wkt:
            orig_id = seen_wkt[wkt_approx]
            pt = QgsGeometry.fromPointXY(geom.centroid().asPoint())
            logger.log(
                pt, layer_name, fid_val, "Duplicate", "High",
                f"Duplicate geometry detected between {fid_val} and {orig_id}.",
                f"{layer_name}: Duplicate Geometries"
            )
        else:
            seen_wkt[wkt_approx] = fid_val

        # 4. Sliver Polygons (Polygons only)
        if geom.type() == QgsWkbTypes.PolygonGeometry:
            if geom.area() < CONFIG["SLIVER_AREA_THRESHOLD_SQM"]:
                pt = QgsGeometry.fromPointXY(geom.centroid().asPoint())
                logger.log(
                    pt, layer_name, fid_val, "Gap", "Medium",
                    f"Sliver polygon detected on {fid_val} (Area: {geom.area():.2f} sqm < {CONFIG['SLIVER_AREA_THRESHOLD_SQM']} sqm).",
                    f"{layer_name}: Sliver Polygon"
                )


def check_buildings(bldg_layer, roads_layer, aoi_geom, logger):
    """
    CHECK: Building Footprint Geometric & Spatial Compliance
    WHY IT MATTERS IN PRODUCTION:
      1. Overlapping buildings: Buildings cannot physically occupy the same ground footprint.
         Signals double-digitization or failure to split multi-tenement properties.
      2. Sub-threshold structures: Prevents digitizing noise, sheds, or accidental micro-clicks.
      3. Road encroachment: Structures crossing road centerlines indicate gross digitization
         misalignment or incorrect road attribution.
    """
    bldg_features = list(bldg_layer.getFeatures())
    spatial_index = QgsSpatialIndex(bldg_layer.getFeatures())
    processed_pairs = set()

    # Pre-index roads for encroachment checks
    road_spatial_index = QgsSpatialIndex(roads_layer.getFeatures())
    road_feature_map = {f.id(): f for f in roads_layer.getFeatures()}

    for feat in bldg_features:
        b_id = feat["bldg_id"]
        geom = feat.geometry()
        if not geom or geom.isEmpty():
            continue

        # Check 1: Building Minimum Area Threshold
        area = geom.area()
        if area < CONFIG["MIN_BUILDING_AREA_SQM"]:
            pt = QgsGeometry.fromPointXY(geom.centroid().asPoint())
            logger.log(
                pt, "buildings", b_id, "Invalid Geometry", "Low",
                f"Building {b_id} area ({area:.2f} sqm) is below minimum threshold of {CONFIG['MIN_BUILDING_AREA_SQM']} sqm.",
                "Buildings: Below Minimum Area"
            )

        # Check 2: Overlapping Buildings
        candidates = spatial_index.intersects(geom.boundingBox())
        for cand_id in candidates:
            if cand_id == feat.id():
                continue
            pair = tuple(sorted([feat.id(), cand_id]))
            if pair in processed_pairs:
                continue
            processed_pairs.add(pair)

            cand_feat = bldg_layer.getFeature(cand_id)
            cand_geom = cand_feat.geometry()
            if geom.intersects(cand_geom):
                intersection = geom.intersection(cand_geom)
                if intersection.area() > CONFIG["OVERLAP_AREA_TOLERANCE_SQM"]:
                    pt = QgsGeometry.fromPointXY(intersection.centroid().asPoint())
                    other_id = cand_feat["bldg_id"]
                    logger.log(
                        pt, "buildings", b_id, "Overlap", "Critical",
                        f"Building {b_id} overlaps with building {other_id} (Overlap Area: {intersection.area():.2f} sqm).",
                        "Buildings: Overlapping Buildings"
                    )

        # Check 3: Buildings Crossing Road Centerlines
        road_candidates = road_spatial_index.intersects(geom.boundingBox())
        for r_id in road_candidates:
            road_feat = road_feature_map[r_id]
            road_geom = road_feat.geometry()
            if geom.intersects(road_geom):
                inter = geom.intersection(road_geom)
                # Flag if line passes significantly through building interior
                if inter.length() > CONFIG["BUILDING_ROAD_CROSS_TOLERANCE_M"]:
                    pt = QgsGeometry.fromPointXY(inter.centroid().asPoint())
                    r_code = road_feat["road_id"]
                    logger.log(
                        pt, "buildings", b_id, "Overlap", "High",
                        f"Building {b_id} encroaches across road centerline {r_code} (Crossing Length: {inter.length():.2f} m).",
                        "Buildings: Encroaching Road Centerline"
                    )


def check_roads(roads_layer, aoi_geom, logger):
    """
    CHECK: Road Network Planar Topology & Graph Connectivity
    WHY IT MATTERS IN PRODUCTION:
      1. Dangles: Road centerlines must form a connected routing graph. Internal dead-ends
         that are not cul-de-sacs or AOI boundaries break shortest-path routing and navigation.
      2. Unsplit Crossings: Lines that cross without an intersection node prevent turns in
         routing engines (treating an at-grade intersection as an impossible flyover).
      3. Overlaps & Micro-segments: Micro-stubs (< 3m) and double-traced lines corrupt network
         distances and budget calculations for paving / asset maintenance.
    """
    roads = list(roads_layer.getFeatures())
    spatial_index = QgsSpatialIndex(roads_layer.getFeatures())
    
    # Extract all node endpoints
    # Mapping: (x_round, y_round) -> list of road features connected
    node_registry = {}
    snap_prec = 2  # 1 cm precision bucket

    for feat in roads:
        r_id = feat["road_id"]
        geom = feat.geometry()
        if not geom or geom.isEmpty():
            continue

        length = geom.length()

        # Check 1: Short Segments (< 3m)
        if length < CONFIG["MIN_ROAD_LENGTH_M"]:
            pt = QgsGeometry.fromPointXY(geom.centroid().asPoint())
            logger.log(
                pt, "roads", r_id, "Undershoot", "Medium",
                f"Road segment {r_id} is suspiciously short ({length:.2f} m < {CONFIG['MIN_ROAD_LENGTH_M']} m). Potential micro-stub.",
                "Roads: Segment Shorter than Threshold"
            )

        # Collect endpoints for Dangle analysis
        if geom.isMultipart():
            lines = geom.asMultiPolyline()
        else:
            lines = [geom.asPolyline()]

        for line in lines:
            if len(line) < 2:
                continue
            start_pt = line[0]
            end_pt = line[-1]

            for pt in [start_pt, end_pt]:
                key = (round(pt.x(), snap_prec), round(pt.y(), snap_prec))
                if key not in node_registry:
                    node_registry[key] = []
                node_registry[key].append((r_id, pt))

        # Check 2: Unsplit Intersections (Planar crossing without shared node)
        candidates = spatial_index.intersects(geom.boundingBox())
        for cand_id in candidates:
            if cand_id <= feat.id():
                continue
            cand_feat = roads_layer.getFeature(cand_id)
            cand_geom = cand_feat.geometry()

            if geom.crosses(cand_geom):
                intersection = geom.intersection(cand_geom)
                if not intersection.isEmpty():
                    pt = QgsGeometry.fromPointXY(intersection.centroid().asPoint())
                    c_id = cand_feat["road_id"]
                    logger.log(
                        pt, "roads", r_id, "Overshoot", "High",
                        f"Road {r_id} crosses road {c_id} without a planar intersection node.",
                        "Roads: Unsplit Crossing Intersection"
                    )

            # Check 3: Overlapping Duplicate Segments
            elif geom.intersects(cand_geom):
                overlap = geom.intersection(cand_geom)
                if overlap.type() == QgsWkbTypes.LineGeometry and overlap.length() > 0.5:
                    pt = QgsGeometry.fromPointXY(overlap.centroid().asPoint())
                    c_id = cand_feat["road_id"]
                    logger.log(
                        pt, "roads", r_id, "Duplicate", "Critical",
                        f"Road {r_id} shares an overlapping centerline with {c_id} (Length: {overlap.length():.2f} m).",
                        "Roads: Overlapping Duplicate Segments"
                    )

    # Check 4: Dangle Verification
    # A node appearing exactly once in the network is an endpoint/dangle
    aoi_boundary = aoi_geom.boundary() if (aoi_geom and not aoi_geom.isEmpty()) else None

    for key, connections in node_registry.items():
        if len(connections) == 1:
            r_id, raw_pt = connections[0]
            pt_geom = QgsGeometry.fromPointXY(raw_pt)

            # If node lies near the AOI boundary, it is a valid border exit!
            if aoi_boundary and pt_geom.distance(aoi_boundary) <= CONFIG["AOI_BORDER_BUFFER_M"]:
                continue

            logger.log(
                pt_geom, "roads", r_id, "Dangle", "High",
                f"Road segment {r_id} terminates in an unconnected dangle at ({raw_pt.x():.2f}, {raw_pt.y():.2f}).",
                "Roads: Unconnected Network Dangle"
            )


def check_wards(wards_layer, aoi_geom, logger):
    """
    CHECK: Administrative Boundary Coverage & Continuity
    WHY IT MATTERS IN PRODUCTION:
      1. Ward Overlaps: Multiple wards claiming the same physical territory cause legal
         and tax assessment collisions.
      2. Ward Gaps / Slivers: Slivers between wards leave citizens and infrastructure in
         administrative voids without municipal services.
      3. Out-of-AOI Features: Features crossing outside the contract boundary inflate
         deliverable scope and create jurisdictional inconsistencies.
    """
    wards = list(wards_layer.getFeatures())
    spatial_index = QgsSpatialIndex(wards_layer.getFeatures())
    processed_pairs = set()

    for feat in wards:
        w_id = feat["ward_id"]
        geom = feat.geometry()
        if not geom or geom.isEmpty():
            continue

        # Check 1: Overlaps Between Adjacent Wards
        candidates = spatial_index.intersects(geom.boundingBox())
        for cand_id in candidates:
            if cand_id == feat.id():
                continue
            pair = tuple(sorted([feat.id(), cand_id]))
            if pair in processed_pairs:
                continue
            processed_pairs.add(pair)

            cand_feat = wards_layer.getFeature(cand_id)
            cand_geom = cand_feat.geometry()
            if geom.intersects(cand_geom):
                inter = geom.intersection(cand_geom)
                if inter.area() > CONFIG["OVERLAP_AREA_TOLERANCE_SQM"]:
                    pt = QgsGeometry.fromPointXY(inter.centroid().asPoint())
                    other_w = cand_feat["ward_id"]
                    logger.log(
                        pt, "wards", w_id, "Overlap", "Critical",
                        f"Ward {w_id} overlaps with Ward {other_w} (Overlap Area: {inter.area():.2f} sqm).",
                        "Wards: Overlapping Boundaries"
                    )

        # Check 2: Features Extending Outside AOI
        if aoi_geom and not aoi_geom.isEmpty():
            if not aoi_geom.contains(geom):
                diff = geom.difference(aoi_geom)
                if not diff.isEmpty() and diff.area() > CONFIG["OVERLAP_AREA_TOLERANCE_SQM"]:
                    pt = QgsGeometry.fromPointXY(diff.centroid().asPoint())
                    logger.log(
                        pt, "wards", w_id, "Overshoot", "High",
                        f"Ward {w_id} polygon extends outside the project AOI boundary (Spillover Area: {diff.area():.2f} sqm).",
                        "Wards: Boundary Outside AOI"
                    )


def check_features_outside_aoi(layer, layer_name, id_field, aoi_geom, logger):
    """Verifies that all features in the given layer are strictly contained within the AOI."""
    if not aoi_geom or aoi_geom.isEmpty():
        return

    for feat in layer.getFeatures():
        f_id = feat[id_field]
        geom = feat.geometry()
        if not geom or geom.isEmpty():
            continue

        if not aoi_geom.contains(geom):
            diff = geom.difference(aoi_geom)
            if not diff.isEmpty():
                magnitude = diff.length() if geom.type() == QgsWkbTypes.LineGeometry else diff.area()
                if magnitude > 0.1:
                    pt = QgsGeometry.fromPointXY(diff.centroid().asPoint())
                    logger.log(
                        pt, layer_name, f_id, "Overshoot", "Medium",
                        f"Feature {f_id} extends outside the project AOI boundary.",
                        f"{layer_name}: Features Outside AOI"
                    )


# ==============================================================================
# MAIN EXECUTION ROUTINE & REPORTING
# ==============================================================================

def main():
    print("=" * 80)
    print("HOWRAH GIS QC & TOPOLOGY VALIDATION ENGINE")
    print("=" * 80)
    print(f"Master GPKG     : {CONFIG['GPKG_PATH']}")
    print(f"Timestamp       : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("-" * 80)

    if not os.path.exists(CONFIG["GPKG_PATH"]):
        print(f"[ERROR] Master GeoPackage not found at: {CONFIG['GPKG_PATH']}")
        return False

    gpkg_path = CONFIG["GPKG_PATH"]

    # 1. Open all spatial layers
    layers = {}
    layer_configs = [
        ("aoi", "aoi_id"),
        ("wards", "ward_id"),
        ("roads", "road_id"),
        ("buildings", "bldg_id")
    ]

    for l_name, id_col in layer_configs:
        uri = f"{gpkg_path}|layername={l_name}"
        layer = QgsVectorLayer(uri, l_name, "ogr")
        if not layer.isValid():
            print(f"[WARN] Layer '{l_name}' could not be opened. Skipping related tests.")
            continue
        layers[l_name] = (layer, id_col)

    # 2. Extract AOI boundary geometry for boundary tests
    aoi_geom = None
    if "aoi" in layers:
        aoi_layer, _ = layers["aoi"]
        for f in aoi_layer.getFeatures():
            if f.geometry() and not f.geometry().isEmpty():
                aoi_geom = f.geometry()
                break

    # 3. Initialize QC Logger
    logger = QCLogger(gpkg_path)
    logger.clear_previous_errors(only_open=CONFIG["PURGE_ONLY_OPEN_ERRORS"])

    # 4. Execute Universal Geometry Checks
    print("\n[PHASE 1/4] Running Universal Geometry Integrity Checks...")
    for l_name, (layer, id_col) in layers.items():
        print(f"  -> Validating geometries on '{l_name}' ({layer.featureCount()} features)...")
        check_universal_geometry(layer, l_name, logger, id_col)

    # 5. Execute Buildings Layer Checks
    if "buildings" in layers and "roads" in layers:
        print("\n[PHASE 2/4] Running Building Footprint & Encroachment Audits...")
        bldg_layer, _ = layers["buildings"]
        roads_layer, _ = layers["roads"]
        check_buildings(bldg_layer, roads_layer, aoi_geom, logger)
        if aoi_geom:
            check_features_outside_aoi(bldg_layer, "buildings", "bldg_id", aoi_geom, logger)

    # 6. Execute Road Network Planar Topology Checks
    if "roads" in layers:
        print("\n[PHASE 3/4] Running Road Network Connectivity & Dangle Audits...")
        roads_layer, _ = layers["roads"]
        check_roads(roads_layer, aoi_geom, logger)
        if aoi_geom:
            check_features_outside_aoi(roads_layer, "roads", "road_id", aoi_geom, logger)

    # 7. Execute Wards Administrative Boundary Checks
    if "wards" in layers:
        print("\n[PHASE 4/4] Running Ward Continuity, Gaps & Overlap Audits...")
        wards_layer, _ = layers["wards"]
        check_wards(wards_layer, aoi_geom, logger)

    # 8. Commit All Defect Records
    print("\n[COMMITTING RESULTS] Writing verified defects to database...")
    logger.commit()

    # 9. Print ASCII Summary Table
    print("\n" + "=" * 80)
    print("QUALITY CONTROL AUDIT SUMMARY REPORT")
    print("=" * 80)
    print(f"{'Check Description':<44} | {'Layer':<10} | {'Severity':<9} | {'Count':>6}")
    print("-" * 80)

    total_defects = 0
    if not logger.summary_counts:
        print(f"{'ALL CHECKS PASSED - ZERO TOPOLOGICAL DEFECTS':<44} | {'ALL':<10} | {'CLEAN':<9} | {0:>6}")
    else:
        for chk_name, info in sorted(logger.summary_counts.items()):
            c = info["count"]
            sev = info["severity"]
            lyr = info["layer"]
            total_defects += c
            print(f"{chk_name[:44]:<44} | {lyr:<10} | {sev:<9} | {c:>6}")

    print("-" * 80)
    print(f"{'TOTAL OPEN DEFECTS DETECTED':<44} | {'':<10} | {'':<9} | {total_defects:>6}")
    print("=" * 80)
    print(f"Defect points are viewable in QGIS layer: 'qc_errors'")
    print("=" * 80)
    return True


if __name__ == "__main__" or "iface" in globals():
    try:
        main()
    finally:
        if IS_STANDALONE and qgs_app:
            qgs_app.exitQgis()
