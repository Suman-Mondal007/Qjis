# Standard Operating Procedure (SOP): Urban Feature Digitization & Quality Control
**Project:** Howrah GIS Digitization & QC Portfolio  
**Target GeoPackage:** `02_data/howrah_digitization.gpkg`  
**Working CRS:** `EPSG:32645` (WGS 84 / UTM Zone 45N) | **Base Imagery:** Esri World Imagery / High-Res Ortho  
**Document Code:** SOP-HW-DIG-001 | **Version:** 1.0 | **Effective Date:** November 2026  

---

## 1. Scope & Objective
This SOP establishes mandatory standards for vector data capture, topological consistency, and attribute population across the Howrah urban core. All digitized features must represent verifiable ground realities without geometric fabrication or unresolved topological defects.

---

## 2. Digitizing Environment & Scale Guidelines

Digitizing at improper zoom levels introduces coordinate jitter or generalized feature geometry. Operators must lock their map canvas to the prescribed scale ranges before vector capture:

| Layer Name | Feature Type | Capture Scale | Inspection Scale | Vertex Spacing / Tolerance |
| :--- | :--- | :--- | :--- | :--- |
| **`aoi`** | Project Boundary | **1:5,000 – 1:10,000** | 1:2,500 | Follow natural or administrative limits |
| **`wards`** | Administrative Border | **1:2,500 – 1:5,000** | 1:1,000 | Snap to road centerlines / river banks |
| **`roads`** | Centerlines | **1:1,500 – 1:2,500** | 1:800 | 5–15 m on curves, straight on tangents |
| **`buildings`** | Footprint Polygons | **1:800 – 1:1,200** | 1:500 | Strict orthogonal vertices ($90^\circ$) |

---

## 3. Mandatory QGIS Environment Configuration

Before editing, verify that the **Snapping Toolbar** (`Project -> Snapping Options...`) is configured as follows:

```
[X] Enable Snapping (S)    Mode: All Layers    Type: Vertex and Segment
Tolerance: 10 pixels       Units: pixels       [X] Enable Topological Editing
[X] Avoid Overlap on Active Layer              [X] Enable Tracing (T)
```

1. **Snapping Tolerance:** Set to **10 pixels** (or **0.50 meters** in map units).
2. **Topological Editing:** Must remain **ON** at all times. When a shared boundary node is moved, adjacent features update dynamically without creating sliver gaps.
3. **Avoid Overlap:** Enable on the active layer (`buildings`, `wards`) to enforce seamless boundaries.
4. **Advanced Digitizing Panel:** Keep enabled (`View -> Panels -> Advanced Digitizing Panel`). Utilize for locking $90^\circ$ right angles, fixed parallel distances, and deflection angles.

---

## 4. Layer-Specific Digitizing Standards

### 4.1. Buildings (`buildings`)
- **Structure Granularity:** Digitize one polygon per distinct freestanding structure. Continuous row-houses with distinct rooflines or structural breaks must be digitized as adjacent parcels snapped via *Avoid Overlap* or shared nodes.
- **Orthogonality:** Right-angled masonry structures must be digitized using the **Shape Digitizing Toolbar** (*Add Rectangle from 3 Points*) or regularized immediately using the **Orthogonalize** tool (`Processing -> Vector geometry -> Orthogonalize` or plugin shortcut `Alt+Shift+O`).
- **Minimum Area Threshold:** Any structure smaller than **$10.0\ \text{m}^2$** (e.g., temporary tin kiosks, sunshades, portable sentry boxes) shall **not** be digitized unless designated as a permanent utility structure.
- **Courtyards & Internal Voids:** Multi-wing structures enclosing courtyards must have interior voids cut using the **Add Ring** tool (`Edit -> Add Ring`).

### 4.2. Road Centerlines (`roads`)
- **Centerline Representation:** Trace true road medians / centerlines. For dual-carriageway divided boulevards with physical barriers $> 2\ \text{m}$ width, digitize dual one-way centerlines.
- **Planar Intersections:** All roads intersecting at grade **must be split at the intersection vertex**. Lines crossing without an intersecting vertex are considered topological defects (Cross-overs / Unconnected Nodes).
- **Dangles Policy:** Zero dangles permitted inside the network. Every road must connect node-to-node with another road segment. Dangles are strictly permitted only at the **AOI border** where the network exits the project area.
- **Classification Hierarchy:**
  - `Primary`: Major arterial corridors (Grand Trunk Road, highway connectors).
  - `Secondary`: Commercial collectors connecting distinct municipal sectors ($> 8\ \text{m}$ width).
  - `Tertiary`: Local feeder streets circulating through neighborhood centers ($5 - 8\ \text{m}$).
  - `Residential`: Internal access streets servicing residential communities ($3.5 - 5\ \text{m}$).
  - `Lane`: Narrow inner galis and non-car passages ($< 3.5\ \text{m}$).
  - `Footpath`: Dedicated pedestrian pathways and steps leading to river ghats.
- **Directionality (`oneway`):** Populate `'Yes'` only if confirmed by road signboards, physical channelizers, or municipal records. Default to `'No'` for standard two-way flow, or `'Unknown'`.

### 4.3. Wards (`wards`) & AOI (`aoi`)
- **Source Alignment:** Align ward delineations with published HMC municipal ward maps.
- **Boundary Snapping:** Where a ward boundary runs along a road or river, the boundary vertices **must snap precisely** to the road centerline or shoreline vertex. No independent divergent lines permitted.
- **Boundary Completeness:** Ward boundaries must form contiguous, gap-free polygons covering 100% of the internal AOI area without overlaps.

---

## 5. Edge-Case Resolution Protocols

```
  CHALLENGE: TREE CANOPY                 CHALLENGE: SHADOWS / OFF-NADIR
  +-----------------------+              +-----------------------+
  |   Road / Building     |              |     Sun Angle \       |
  |        Hidden         |              |        v              |
  |  [Tree]      [Tree]   |              |  +------------+       |
  |    \           /      |              |  | Roof Parapet|      |
  |  ...Interpolate...   |              |  +------------+ -----+
  +-----------------------+              |  | Ground Base|Shadow|
  ACTION: Linear interpolation           +--+------------+------+
  between visible clearings.             ACTION: Trace true ground base,
                                         NOT the elevated roof edge.
```

1. **Dense Tree Canopy / Vegetative Obstruction:**
   - *Roads:* Do not terminate lines at tree canopies. Interpolate the centerline linearly between the last visible clearing before and after the canopy.
   - *Buildings:* If a corner is partially obscured by foliage, use the Advanced Digitizing Panel to project orthogonal tangent lines from the visible walls to infer the hidden vertex.
2. **Off-Nadir Sensor Angle & Tall Building Shadows:**
   - Satellite imagery with off-nadir angles depicts building walls leaning away from the sensor.
   - **Mandatory Rule:** Always trace the **ground-level footprint** (foundation line), *not* the projected roof parapet. Use the shadowed base line on the illuminated side to locate true ground coordinates.
3. **Under-Construction Structures:**
   - Digitize only if foundation walls or completed ground concrete slabs are visible. Set `bldg_type = 'Other'`, `floors = NULL`, and append `"Under construction (slab level)"` in the feature name/notes.

---

## 6. Attribute Entry Standards & QC Status Lifecycle

### 6.1. Attribute Conventions
- **Identifiers:** Primary keys (`RD-XXXX`, `BL-XXXX`, `WD-XXXX`) are auto-populated via GeoPackage sequence expressions. **Never overwrite auto-IDs manually**.
- **Measurements:** `length_m` and `area_sqm` calculate automatically upon feature geometry completion.
- **Case & Naming:** Use Title Case for proper names (`Grand Trunk Road North`, `Golabari Ghat`). Unnamed roads/structures remain `NULL` (never type `"N/A"`, `"none"`, or `"-"`).

### 6.2. QC Status Lifecycle States

```
                +-------------------+
                |      PENDING      | <--- Initial Digitized State (Default)
                +-------------------+
                          |
              [Run Automated QC Scripts]
                          |
                 +--------+--------+
                 |                 |
                 v                 v
        [Passes Topology]   [Topology / Attribute Defect]
                 |                 |
                 v                 v
        +----------------+  +----------------+
        |    CHECKED     |  |    REJECTED    | (Logs in `qc_errors`)
        +----------------+  +----------------+
                 |                 |
           [Lead Review]    [Digitizer Rectifies]
                 |                 |
                 v                 +-----> Re-evaluates to `PENDING`
        +----------------+
        |    APPROVED    |
        +----------------+
```

1. **`Pending`:** Default status assigned by the database upon initial feature creation.
2. **`Checked`:** Automated PyQGIS topology, geometry, and attribute validations have executed with 0 defects reported.
3. **`Rejected`:** Flagged with errors (dangles, overlaps, null constraints). A corresponding record is written to `qc_errors`.
4. **`Approved`:** Final sign-off by the Senior QC Lead. Feature is locked for final cartographic publication.

---

## 7. Daily Production Workflow & Backup Protocol

```
+-----------------------------------------------------------------------------------+
|                            DAILY OPERATIONAL TIMELINE                             |
+---------------------+-------------------------------------------------------------+
| Morning (09:00)     | Pull latest master GPKG -> Verify CRS -> Enable Snapping    |
| Production (Midday) | Digitize in 60-min cycles -> Save layer edits (`Ctrl+S`)    |
| Evening (17:30)     | Run topology scripts -> Resolve `qc_errors` -> Export Backup|
+---------------------+-------------------------------------------------------------+
```

1. **Edit Session Discipline:**
   - Never leave edit sessions uncommitted for $> 30$ minutes. Save layer edits frequently (`Ctrl+S`).
   - Before ending a digitizing session, run **Validate Geometries** (`Processing -> Vector geometry -> Check validity`).
2. **Automated Archive & Snapshot Procedure:**
   - At the conclusion of every working day, create a dated timestamp archive in `02_data/backups/`:
     ```
     02_data/backups/howrah_digitization_YYYYMMDD_HHMM.gpkg.zip
     ```
   - Retain a rolling window of the last 7 daily archives. Never overwrite the previous day's snapshot until the new snapshot integrity is verified.
