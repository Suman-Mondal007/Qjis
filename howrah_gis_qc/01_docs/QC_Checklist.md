# Quality Control (QC) & Acceptance Criteria Checklist
**Project:** Digitization and QC of Roads, Buildings and Wards, Howrah, West Bengal  
**Target Database:** `02_data/howrah_digitization.gpkg`  
**CRS:** `EPSG:32645` (WGS 84 / UTM Zone 45N) | **Contract Tolerance:** Level-3 Urban Baseline  
**Document Code:** QC-CHK-HW-001 | **Version:** 1.0 | **Effective Date:** November 2026  

---

## 1. Acceptance Quality Limit (AQL) Framework

Every feature digitized into the master GeoPackage must satisfy the quantitative Quality Acceptance Limits detailed below. Defects are categorized into four severity tiers:

- **Critical:** Halts delivery immediately. Tolerance: **$0.0\%$ (Zero Defects Allowed)**.
- **High:** Major functional or topological flaw. Tolerance: **$0.0\%$ (Zero Defects Allowed)**.
- **Medium:** Minor attribution drift, cosmetic node, or small sliver. Tolerance: **$\le 0.5\%$ of feature count**.
- **Low:** Aesthetic formatting or minor note inconsistency. Tolerance: **$\le 1.0\%$ of feature count**.

---

## 2. Comprehensive Quality Control Verification Checklist

### Group 1: Geometric Integrity
*Verification Method: `03_run_topology_qc.py` (GEOS Validation Engine)*

| Status | Verification Item | Target Layers | Pass Criteria / Tolerance | Severity |
| :---: | :--- | :--- | :--- | :---: |
| [ ] | **No Invalid Geometries** | All Layers | **0 invalid features** (`isGeosValid() == True`). Zero self-intersections, bow-ties, or unclosed rings. | **Critical** |
| [ ] | **No Null or Empty Geometries** | All Layers | **0 null/empty features** (`geom.isEmpty() == False`). | **Critical** |
| [ ] | **No Duplicate Geometries** | All Layers | **0 identical features** (100% unique vertex geometry). | **High** |
| [ ] | **No Multipart Entities** | `roads`, `buildings` | **0 multi-geometries** (strictly single-part LineString and Polygon). | **Medium** |
| [ ] | **No Sliver Polygons** | `buildings`, `wards` | **0 slivers** (Area $\ge 2.0\ \text{m}^2$; compactness ratio $> 0.05$). | **Medium** |
| [ ] | **Building Minimum Area** | `buildings` | **100% compliant** ($\text{Area} \ge 6.0\ \text{m}^2$ threshold). | **Low** |
| [ ] | **Road Segment Length** | `roads` | **$< 0.5\%$ micro-segments** ($\text{Length} \ge 3.0\ \text{m}$, excluding cul-de-sac stubs). | **Low** |

---

### Group 2: Topological Consistency
*Verification Method: `03_run_topology_qc.py` + Snapping Analysis*

| Status | Verification Item | Target Layers | Pass Criteria / Tolerance | Severity |
| :---: | :--- | :--- | :--- | :---: |
| [ ] | **Zero Building Overlaps** | `buildings` | **0 overlaps** ($\text{Overlap Area} \le 0.05\ \text{m}^2$). No overlapping structures. | **Critical** |
| [ ] | **Zero Ward Overlaps** | `wards` | **0 overlaps** ($\text{Overlap Area} \le 0.05\ \text{m}^2$). Administrative domains are mutually exclusive. | **Critical** |
| [ ] | **Zero Ward Gaps (Coverage)** | `wards` $\leftrightarrow$ `aoi` | **0 gaps / voids** ($100.0\%$ contiguous coverage within the AOI boundary). | **High** |
| [ ] | **Zero Internal Road Dangles** | `roads` | **0 internal dangles**. Every road endpoint connects to another road segment (except at AOI border within $2.5\ \text{m}$). | **High** |
| [ ] | **Planar Road Crossings** | `roads` | **0 unsplit crossings**. All at-grade road intersections must be split at a common node. | **High** |
| [ ] | **No Road-Building Encroachment** | `buildings` $\leftrightarrow$ `roads` | **0 intersections** ($> 0.20\ \text{m}$ line crossing through building footprint). | **High** |
| [ ] | **Shared Boundary Snapping** | `wards` $\leftrightarrow$ `roads` | **100% coincident vertices** where ward boundaries follow road centerlines or shorelines. | **Medium** |
| [ ] | **Contained within AOI** | All Layers | **0 features outside AOI** (all features clipped or contained within AOI). | **High** |

---

### Group 3: Attribute Accuracy & Schema Conformance
*Verification Method: `04_run_attribute_qc.py`*

| Status | Verification Item | Target Layers | Pass Criteria / Tolerance | Severity |
| :---: | :--- | :--- | :--- | :---: |
| [ ] | **Mandatory Field Completeness** | All Layers | **0 NULL / empty values** in required fields (`*_id`, `name`, `*_class`, `qc_status`). | **Critical** |
| [ ] | **Unique Primary Keys** | All Layers | **0 duplicate IDs** (`aoi_id`, `ward_id`, `road_id`, `bldg_id`, `err_id`). | **Critical** |
| [ ] | **Domain Compliance** | All Layers | **0 invalid codes** (100% conformant with `lut_*` value-relation tables). | **High** |
| [ ] | **Case & String Formatting** | All Layers | **0 trailing/leading spaces**; proper Title Case in class fields. | **Low** |
| [ ] | **Plausibility (Floors)** | `buildings` | **100% compliant** (`floors` is `NULL` or integer in $[1, 60]$). | **High** |
| [ ] | **Plausibility (Lanes)** | `roads` | **100% compliant** (`lanes` is integer in $[1, 8]$). | **High** |
| [ ] | **Dynamic Measure Accuracy** | `roads`, `buildings` | **$< 1.0\%$ discrepancy** between recorded `length_m`/`area_sqm` and true geometry. | **Medium** |
| [ ] | **QC Status Audit Workflow** | All Layers | All verified features transitioned from `'Pending'` to `'Checked'` or `'Approved'`. | **Medium** |

---

### Group 4: Completeness (Against High-Resolution Satellite Imagery)
*Verification Method: Stratified Random Spot-Check Sampling (30 Points)*

| Status | Verification Item | Target Layers | Pass Criteria / Tolerance | Severity |
| :---: | :--- | :--- | :--- | :---: |
| [ ] | **Building Footprint Completeness** | `buildings` | **$\ge 98.0\%$ extraction rate** (less than 2 omissions per 100 visible structures). | **High** |
| [ ] | **Road Network Completeness** | `roads` | **$100.0\%$ motorable network captured**; $\ge 95.0\%$ narrow lanes/galis captured. | **High** |
| [ ] | **Zero Phantom Features (Commission)** | All Layers | **$\le 0.5\%$ commission error** (no digitized features where no ground entity exists). | **High** |
| [ ] | **Random Sample Spot-Check** | AOI Sampling | **$\ge 29$ of 30 sample points** verified correct against base imagery ($96.7\%$). | **High** |

---

### Group 5: Positional & Delineation Accuracy
*Verification Method: High-Resolution Ortho-overlay & Ground Base Alignment*

| Status | Verification Item | Target Layers | Pass Criteria / Tolerance | Severity |
| :---: | :--- | :--- | :--- | :---: |
| [ ] | **Horizontal Positional Accuracy** | All Layers | **$\text{RMSE} \le 1.0\ \text{m}$** relative to reference orthoimagery. | **High** |
| [ ] | **Building Ground Base Alignment** | `buildings` | Traced to **ground foundation base**, corrected for off-nadir roof displacement/shadows. | **High** |
| [ ] | **Building Orthogonality** | `buildings` | Right-angled structures regularized to **$90^\circ \pm 2^\circ$** corners. | **Medium** |
| [ ] | **Road Centerline Alignment** | `roads` | Centered within **$\pm 0.5\ \text{m}$ of physical pavement median**. | **Medium** |

---

### Group 6: Spatial Reference & Metadata
*Verification Method: GeoPackage Metadata Tables & Project Settings*

| Status | Verification Item | Target Layers | Pass Criteria / Tolerance | Severity |
| :---: | :--- | :--- | :--- | :---: |
| [ ] | **CRS Compliance** | All Layers | Strictly **`EPSG:32645` (WGS 84 / UTM Zone 45N)**. No undefined/project-on-the-fly CRS. | **Critical** |
| [ ] | **GeoPackage Specification** | Master Database | Fully compliant with **OGC GeoPackage Standard v1.2+** (`gpkg_contents`, `gpkg_spatial_ref_sys`). | **Critical** |
| [ ] | **Audit Lineage Populated** | All Layers | `digitized_by`, `digitized_date`, `source` 100% populated with valid audit data. | **Medium** |
| [ ] | **Legal Basemap Attributions** | Map / Reports | Esri World Imagery & OpenStreetMap contributor notices cited verbatim. | **High** |

---

### Group 7: Final Deliverables & Package Integrity
*Verification Method: Directory & File System Audit*

| Status | Verification Item | Deliverable File | Pass Criteria / Tolerance | Severity |
| :---: | :--- | :--- | :--- | :---: |
| [ ] | **Master GeoPackage** | `02_data/howrah_digitization.gpkg` | File opens without locks or corruption; all 5 spatial + 9 lookup tables exist. | **Critical** |
| [ ] | **Master QGIS Project** | `06_qgis_project/howrah_qc.qgz` | Loads all layers with organized groups, verified styles, and active basemaps. | **High** |
| [ ] | **Embedded GPKG Styles** | `layer_styles` table | Embedded default styles load automatically upon drag-and-drop into empty QGIS canvas. | **Medium** |
| [ ] | **Standalone QML Fallbacks** | `04_styles/*.qml` | Backup styling files present for all spatial layers. | **Low** |
| [ ] | **Automated QC Reports** | `04_qc_output/` | `QC_Report.html`, `QC_Report.md`, and `attribute_qc_log.csv` generated. | **High** |
| [ ] | **Timestamped Daily Backup** | `02_data/backups/` | Latest clean working state archived in compressed zip format. | **Medium** |

---

## 3. Overall Acceptance Verdict Thresholds

To achieve formal sign-off and transition the project from **In-Production** to **Accepted**:

```
+---------------------------------------------------------------------------------+
|                         FINAL PROJECT ACCEPTANCE FORMULA                        |
+---------------------------------------------------------------------------------+
|  1. Critical Unresolved Defects  == 0                                           |
|  2. High Unresolved Defects      == 0                                           |
|  3. Medium Defects               <= 0.5% of total layer feature count           |
|  4. Low Defects                  <= 1.0% of total layer feature count           |
|  5. 30-Point Spot Check Score    >= 29 / 30 Passed (>= 96.7%)                   |
|  6. Composite Quality Index (CQI) >= 98.0%                                      |
+---------------------------------------------------------------------------------+
|  VERDICT: [  ] PASSED (Ready for Delivery)    [  ] REJECTED (Correct Defects)  |
+---------------------------------------------------------------------------------+
```
