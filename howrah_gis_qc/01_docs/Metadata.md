# ISO 19115 Core Metadata Specification
**Project:** Digitization and QC of Roads, Buildings and Wards, Howrah, West Bengal  
**Master GeoPackage:** `02_data/howrah_digitization.gpkg`  
**Spatial Reference System:** `EPSG:32645` (WGS 84 / UTM Zone 45N)  
**Standard:** ISO 19115:2003 / ISO 19139 XML Geographic Information Metadata  
**Metadata Date:** November 2026 | **Version:** 1.0.0  

---

## 1. Dataset Identification

- **Dataset Title:** Urban Infrastructure, Road Centerlines, Building Footprints, and Administrative Ward Boundaries - Howrah, West Bengal
- **Alternate Title:** Howrah Municipal Corporation (HMC) Core Zone GIS Production & QC Dataset
- **Date of Creation:** 2026-11-28
- **Dataset Language:** English (`en`)
- **Character Set:** UTF-8
- **Topic Categories (ISO 19115):**
  - `planningCadastre` (Ward administrative boundaries, parcel envelopes)
  - `transportation` (Road centerlines, hierarchy, directional flow)
  - `structure` (Building footprints, structural typologies)
  - `location` (Project AOI and quality control spatial defect registers)
- **Descriptive Keywords:**  
  *Place:* India, West Bengal, Howrah, Kolkata Metropolitan Area, Hooghly River  
  *Theme:* GIS, Digitization, Quality Control, Topology Validation, Road Hierarchy, Building Footprints, Ward Boundaries, Urban Cadastre, GeoPackage, PyQGIS  
- **Dataset Abstract:**  
  This spatial dataset comprises high-precision vector features representing the urban landscape of Howrah, West Bengal, covering administrative wards, road centerlines, building footprints, and the designated Area of Interest (AOI). Digitized strictly from high-resolution orthorectified satellite imagery at a 1:1,000 operational capture scale, the dataset enforces rigorous topological connectivity, planar network splitting, ground-foundation building delineation, and attribute domain compliance against standardized GeoPackage lookup tables. A spatial defect tracking layer (`qc_errors`) and a 30-point stratified random spot-check layer (`qc_sample_points`) are integrated to provide full auditability and compliance with Level-3 Urban GIS production standards.
- **Purpose:**  
  Developed as an industry-standard GIS data production and Quality Control (QC) portfolio project demonstrating end-to-end spatial data capture, automated topology and attribute verification scripts, schema design in OGC GeoPackage, and ISO-compliant cartographic metadata management.

---

## 2. Spatial Extent & Reference System

### 2.1. Geographic Bounding Coordinates (WGS 84 / EPSG:4326)
- **West Bounding Longitude:** `88.3410° E` [FILL: Adjust if custom AOI chosen]
- **East Bounding Longitude:** `88.3565° E` [FILL: Adjust if custom AOI chosen]
- **South Bounding Latitude:** `22.5875° N` [FILL: Adjust if custom AOI chosen]
- **North Bounding Latitude:** `22.6010° N` [FILL: Adjust if custom AOI chosen]

### 2.2. Projected Bounding Coordinates (EPSG:32645 / UTM Zone 45N)
- **Minimum Easting (X):** `637,850.00 m E`
- **Maximum Easting (X):** `639,450.00 m E`
- **Minimum Northing (Y):** `2,498,700.00 m N`
- **Maximum Northing (Y):** `2,500,200.00 m N`
- **Total AOI Extent:** $\approx 1.25 - 1.50\ \text{km}^2$

### 2.3. Spatial Reference System
- **Coordinate Reference System Name:** WGS 84 / UTM zone 45N
- **EPSG Authority Code:** `EPSG:32645`
- **Projection:** Transverse Mercator
- **Central Meridian:** $87^\circ 00' 00''\ \text{E}$
- **False Easting / Northing:** $500,000\ \text{m} \ / \ 0\ \text{m}$
- **Linear Unit:** Meter ($\text{m}$)
- **Reference Ellipsoid:** WGS 84 (Semi-major axis: 6,378,137.0 m; Flattening: 1/298.257223563)

---

## 3. Lineage & Production Methodology

```
+-----------------------------------------------------------------------------------+
|                              DATA PRODUCTION LINEAGE                              |
+-----------------------------------------------------------------------------------+
|  1. Imagery Base   : Esri World Imagery / Maxar High-Res Satellite Ortho          |
|  2. Acquisition    : [FILL: e.g. 2024-03-15 / Recent High-Res Snapshot]           |
|  3. Resolution     : ~0.30 - 0.50 m Ground Sample Distance (GSD)                  |
|  4. Digitization   : Heads-up manual vector capture at 1:800 - 1:1,200 scale      |
|  5. Snapping Rules : 10 px vertex/segment snapping, Avoid Overlap, Topology ON    |
|  6. Quality Audits : PyQGIS automated validation (03_run_topology_qc.py &         |
|                      04_run_attribute_qc.py) with 100% defect remediation         |
|  7. Software Stack : QGIS 3.34 LTR+, PyQGIS, GDAL/OGR 3.x, SQLite 3 / GeoPackage |
+-----------------------------------------------------------------------------------+
```

- **Source Imagery:** Esri World Imagery tile service powered by Maxar Technologies and Earthstar Geographics.
- **Imagery Acquisition Date:** `[FILL: Imagery Capture Date e.g., 2024-02-18]`
- **Imagery Resolution:** Sub-meter spatial resolution ($0.30 - 0.50\ \text{m}$ GSD).
- **Secondary Reference:** Published Howrah Municipal Corporation (HMC) administrative ward index maps and OpenStreetMap ground vectors.
- **Vector Capture Rules:**
  - *Buildings:* Traced strictly at visible ground foundation lines (correcting for sensor tilt and shadow displacement); right-angled regularization applied ($90^\circ$ orthogonal corners); minimum mapping unit $6.0\ \text{m}^2$.
  - *Roads:* Centerlines digitized with planar splitting at all at-grade intersections; zero internal dangles; classified under a 6-tier functional hierarchy.
  - *Wards:* Administrative boundaries snapped coincident with road centerlines and river shorelines; 100% gap-free coverage.
- **Production Software:** QGIS Desktop 3.34 LTR+, PyQGIS scripting engine, GDAL/OGR spatial library, and SQLite3 GeoPackage database engine.

---

## 4. Comprehensive Feature & Attribute Dictionary

### 4.1. Layer: `aoi` (Project Area of Interest)
*Geometry:* Polygon | *Storage:* GeoPackage Spatial Table

| Field Name | Type | Length/Prec | Domain / Allowed Values | Nullable | Description |
| :--- | :--- | :---: | :--- | :---: | :--- |
| `aoi_id` | String | 20 | Format: `AOI-XX` | **No** | Primary Key. Unique identifier for the AOI boundary polygon. |
| `name` | String | 100 | Free Text | **No** | Descriptive title of the project boundary area. |
| `area_sqkm`| Double | 10, 4 | $\ge 0.0001$ | Yes | Total area of AOI in square kilometers (auto-calculated from geometry). |

---

### 4.2. Layer: `wards` (Administrative Ward Boundaries)
*Geometry:* Polygon | *Storage:* GeoPackage Spatial Table

| Field Name | Type | Length/Prec | Domain / Allowed Values | Nullable | Description |
| :--- | :--- | :---: | :--- | :---: | :--- |
| `ward_id` | String | 20 | Format: `WD-XXXX` | **No** | Primary Key. Unique identifier for the ward boundary. |
| `ward_no` | Integer| 5 | Range: $1 - 100$ | **No** | Official municipal ward number designated by HMC. |
| `ward_name`| String | 100 | Free Text | **No** | Name of the ward or principal locality. |
| `borough` | String | 50 | Free Text | Yes | Municipal borough or administrative sub-zone. |
| `source` | String | 100 | Free Text | Yes | Data source used for boundary demarcation. |
| `digitized_by`| String| 50 | Free Text | Yes | Username or ID of the digitizing analyst. |
| `digitized_date`| DateTime| - | ISO Date / Timestamp | Yes | Timestamp feature was created. |
| `qc_status`| String | 20 | `lut_qc_status` (`Pending`, `Verified`, `Needs Correction`) | **No** | Quality control audit verification status. |

---

### 4.3. Layer: `roads` (Road Network Centerlines)
*Geometry:* LineString | *Storage:* GeoPackage Spatial Table

| Field Name | Type | Length/Prec | Domain / Allowed Values | Nullable | Description |
| :--- | :--- | :---: | :--- | :---: | :--- |
| `road_id` | String | 20 | Format: `RD-XXXX` | **No** | Primary Key. Unique road segment identifier. |
| `road_name`| String | 150 | Free Text / Title Case | Yes | Official or colloquial name of the street/thoroughfare. |
| `road_class`| String| 30 | `lut_road_class` (`Primary`, `Secondary`, `Tertiary`, `Residential`, `Lane`, `Footpath`) | **No** | Functional hierarchy classification of the road segment. |
| `surface` | String | 20 | `lut_surface` (`Paved`, `Unpaved`, `Unknown`) | Yes | Pavement surface material type. |
| `lanes` | Integer| 2 | Range: $1 - 8$ | Yes | Number of dedicated vehicular traffic lanes. |
| `oneway` | String | 10 | `lut_oneway` (`Yes`, `No`, `Unknown`) | Yes | Directionality of vehicular movement. |
| `length_m` | Double | 10, 2 | $\ge 0.01$ | Yes | Road centerline length in meters (auto-calculated from geometry). |
| `source` | String | 100 | Free Text | Yes | Imagery or reference map source used for capture. |
| `digitized_by`| String| 50 | Free Text | Yes | Analyst responsible for feature capture. |
| `digitized_date`| DateTime| - | ISO Date / Timestamp | Yes | Feature capture timestamp. |
| `qc_status`| String | 20 | `lut_qc_status` (`Pending`, `Verified`, `Needs Correction`) | **No** | Quality control verification state. |

---

### 4.4. Layer: `buildings` (Building Footprints)
*Geometry:* Polygon | *Storage:* GeoPackage Spatial Table

| Field Name | Type | Length/Prec | Domain / Allowed Values | Nullable | Description |
| :--- | :--- | :---: | :--- | :---: | :--- |
| `bldg_id` | String | 20 | Format: `BL-XXXX` | **No** | Primary Key. Unique building footprint identifier. |
| `bldg_type`| String | 30 | `lut_bldg_type` (`Residential`, `Commercial`, `Industrial`, `Institutional`, `Religious`, `Mixed`, `Other`) | **No** | Principal structural occupancy or land-use typology. |
| `floors` | Integer| 3 | Range: $1 - 60$ | Yes | Number of above-ground storeys (nullable if unverified). |
| `name` | String | 150 | Free Text | Yes | Specific building name, school, hospital, or temple name. |
| `area_sqm` | Double | 10, 2 | $\ge 6.00$ | Yes | Building footprint ground area in square meters (auto-calculated). |
| `source` | String | 100 | Free Text | Yes | Imagery source used for feature digitization. |
| `digitized_by`| String| 50 | Free Text | Yes | Analyst responsible for capture. |
| `digitized_date`| DateTime| - | ISO Date / Timestamp | Yes | Capture timestamp. |
| `qc_status`| String | 20 | `lut_qc_status` (`Pending`, `Verified`, `Needs Correction`) | **No** | Quality control verification status. |

---

### 4.5. Layer: `qc_errors` (Defect Register)
*Geometry:* Point | *Storage:* GeoPackage Spatial Table

| Field Name | Type | Length/Prec | Domain / Allowed Values | Nullable | Description |
| :--- | :--- | :---: | :--- | :---: | :--- |
| `err_id` | String | 20 | Format: `ERR-XXXX` | **No** | Primary Key. Unique defect incident identifier. |
| `layer` | String | 30 | `lut_layer_name` (`aoi`, `wards`, `roads`, `buildings`) | **No** | Target vector layer where the defect was detected. |
| `feature_id`| String | 30 | Feature ID string | Yes | Offending feature ID (e.g. `RD-0012`, `BL-0450`). |
| `error_type`| String | 30 | `lut_error_type` (`Dangle`, `Overshoot`, `Undershoot`, `Overlap`, `Gap`, `Duplicate`, `Invalid Geometry`, `Attribute Missing`, `Other`) | **No** | Topological or attribution defect classification. |
| `severity` | String | 20 | `lut_error_severity` (`Critical`, `High`, `Medium`, `Low`) | **No** | Risk severity tier determining delivery blocking status. |
| `description`| String | 255 | Free Text | Yes | Specific technical diagnostic message explaining defect. |
| `status` | String | 20 | `lut_error_status` (`Open`, `Fixed`, `Rejected`) | **No** | Remediation workflow lifecycle state. |
| `found_date`| DateTime| - | ISO Date / Timestamp | Yes | Timestamp defect was flagged by audit script. |
| `fixed_date`| DateTime| - | ISO Date / Timestamp | Yes | Timestamp defect was resolved or waived. |

---

### 4.6. Layer: `qc_sample_points` (Completeness Spot-Check Register)
*Geometry:* Point | *Storage:* GeoPackage Spatial Table

| Field Name | Type | Length/Prec | Domain / Allowed Values | Nullable | Description |
| :--- | :--- | :---: | :--- | :---: | :--- |
| `sample_id` | String | 20 | Format: `SMP-XX` | **No** | Primary Key. Audit sample point identifier ($1 - 30$). |
| `easting` | Double | 12, 2 | Projected UTM X | **No** | Easting coordinate in meters (EPSG:32645). |
| `northing` | Double | 12, 2 | Projected UTM Y | **No** | Northing coordinate in meters (EPSG:32645). |
| `target_class`| String| 60 | Free Text | **No** | Ground entity expected or classified at sample location. |
| `feature_id` | String | 30 | Feature ID or 'N/A' | Yes | Overlapping digitized feature identifier if present. |
| `status` | String | 40 | Free Text | **No** | Ground-truth verification match verdict. |
| `notes` | String | 255 | Free Text | Yes | Auditor observations and verification comments. |

---

## 5. Data Quality & Accuracy Statements

1. **Positional Accuracy:**
   - *Horizontal Accuracy:* $\text{RMSE} \le 1.0\ \text{m}$ relative to the orthorectified base satellite imagery.
   - *Delineation Precision:* Building footprints are delineated at ground foundation lines, correcting for off-nadir tilt and shadow displacements. Right angles are regularized to $90^\circ \pm 2^\circ$.
2. **Topological Consistency:**
   - Clean planar graph topology enforced across road centerlines (0 unsplit intersections, 0 internal dangles).
   - Zero structural overlaps ($\text{overlap area} \le 0.05\ \text{m}^2$).
   - Administrative wards form a complete, continuous polygonal partition without internal voids or shared overlaps.
3. **Attribute Accuracy:**
   - 100% conformance against standardized lookup domains (`lut_*`).
   - Primary keys are 100% unique and conform to standard sequential expressions (`RD-XXXX`, `BL-XXXX`, `WD-XXXX`).
   - Dynamic length and area attributes match true geometry within $< 1.0\%$ tolerance.
4. **Completeness:**
   - $\ge 98.0\%$ extraction rate for permanent building footprints.
   - 100% capture of all motorable roads and principal pedestrian ghat access corridors.
   - Verified via 30 stratified random ground-truth sample points ($\ge 96.7\%$ match rate).

---

## 6. Access, Use Constraints & Licensing

- **Licensing:** Distributed under the **Creative Commons Attribution 4.0 International (CC BY 4.0)** license.
- **Access Constraints:** Open access for academic evaluation, professional portfolio review, and municipal planning benchmarking.
- **Use Constraints:** This dataset is an indicative representation digitized for professional GIS demonstration purposes. It does not constitute a legally certified revenue cadastre or official municipal boundary survey.
- **Mandatory Attribution Citations:**
  - *Satellite Imagery:* `"Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community"`
  - *Reference Data:* `"© OpenStreetMap contributors, ODbL 1.0"`
  - *Dataset Citation:* `[FILL: Your Name]`, "Digitization and QC of Roads, Buildings and Wards, Howrah, West Bengal", 2026.

---

## 7. Metadata Contact & Maintenance

- **Primary Contact / Author:** `[FILL: Your Full Name]`
- **Organization / Institution:** `[FILL: Organization / University / Portfolio Name]`
- **Role:** GIS Data Production Lead & QC Analyst
- **Contact Email:** `[FILL: your.email@domain.com]`
- **Maintenance & Update Frequency:** As needed (Version 1.0.0 represents the baseline production delivery).
- **Metadata Conformance:** ISO 19115:2003 / ISO 19139 Core Metadata Standard.
