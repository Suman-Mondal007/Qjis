# Area of Interest (AOI) Selection & Digitization Feasibility Study
**Project:** Digitization and QC of Roads, Buildings and Wards, Howrah, West Bengal  
**CRS:** EPSG:32645 (WGS 84 / UTM Zone 45N) | Display/Reference: EPSG:3857  
**Author:** GIS Project Assistant  
**Date:** November 2026  

---

## 1. Executive Summary

This feasibility study evaluates three candidate Areas of Interest (AOIs) within the **Howrah Municipal Corporation (HMC)** urban core to establish an industry-grade GIS production portfolio. 

The primary objective is to select a bounded footprint between **1.0 and 2.0 $\text{km}^2$** that balances:
1. **Network & Structural Diversity:** A comprehensive cross-section of road classes (Primary highway to pedestrian lanes), structural typologies (commercial, residential, institutional, industrial, religious), and administrative ward boundaries.
2. **Topological Challenge:** Real-world geometric complexity (adjacent building blocks, road intersections, dangles, overshoots) suitable for demonstrating rigorous automated and manual QC workflows.
3. **Feasibility:** A manageable production scope achievable within an **8 to 12-hour high-precision digitization cycle** by an individual GIS analyst.

---

## 2. Candidate AOI Evaluations

```
                     +---------------------------------------+
                     |    CANDIDATE 3: Salkia North          |
                     |    (Haraganj Bazar & Chowrasta)       |
                     +---------------------------------------+
                                        | (GT Road North)
                     +---------------------------------------+
    Hooghly River    |    CANDIDATE 1: Howrah Station North  | <--- RECOMMENDED
    ================>|    (Golabari & Bandhaghat Waterfront) |      (1.25 sq km)
                     +---------------------------------------+
                                        | (GT Road South)
                     +---------------------------------------+
                     |    CANDIDATE 2: Shibpur Central       |
                     |    (Mandirtala & Administrative Zone) |
                     +---------------------------------------+
```

---

### Candidate 1: Howrah Station North – Golabari & Bandhaghat Waterfront
- **Geographic Extent:** Hooghly River western riverbank stretching from the northern approaches of Howrah Railway Station northwards through Golabari police station area to Bandhaghat Ghat, bounded westward by Grand Trunk Road (North).
- **Target Footprint:** $\approx \mathbf{1.25\ \text{km}^2}$
- **Administrative Coverage:** HMC **Ward 1** (majority) with contiguous border overlaps into **Ward 8** and **Ward 2**.
- **Approximate Bounding Coordinates (EPSG:4326):**
  - Min: `88.3410° E, 22.5875° N`
  - Max: `88.3565° E, 22.6010° N`
- **Approximate Bounding Coordinates (EPSG:32645):**
  - Min: `637,850 m E, 2,498,700 m N`
  - Max: `639,450 m E, 2,500,200 m N`

| Evaluation Criteria | Assessment | Details |
| :--- | :--- | :--- |
| **Building Density** | Medium–High | $\approx 850 - 1,100$ structures. Highly rich typological variation: historic riverfront warehouses/godowns, commercial markets (Golabari/Howrah wholesale), institutional schools/police compounds, religious temples/ghat shrines, and dense residential clusters. |
| **Road Variety** | Exceptional | Complete hierarchical ladder: **Primary** (Grand Trunk Road North), **Secondary** (Dr. Abani Dutta Road, Buckland Bridge connector), **Tertiary** (Jelia Para Lane, riverfront access roads), **Residential streets**, **Lanes/Galis**, and **Footpaths** leading directly to river ghats. |
| **Ward Demarcation** | Clean & Natural | Ward boundary coincides with physical linear infrastructure (GT Road and major thoroughfares) and the natural shoreline of the Hooghly River. |
| **Pros** | High Visual Impact | Riverfront water boundary offers stunning visual appeal on final cartographic portfolio plates; excellent contrast between wide arterial corridors and ultra-dense historic lanes. |
| **Cons** | Complex Rail Throat | Southern boundary must be clipped north of the railway tracks to avoid spending excessive hours tracing complex railway yard sidings. |

---

### Candidate 2: Shibpur Central – Mandirtala & HMC Administrative Zone
- **Geographic Extent:** Southern Howrah urban corridor centered along Grand Trunk Road South, Shibpur Bazar, and the Mandirtala access junction leading towards the Vidyasagar Setu (Second Hooghly Bridge) approach.
- **Target Footprint:** $\approx \mathbf{1.30\ \text{km}^2}$
- **Administrative Coverage:** HMC **Wards 31 and 32**, with peripheral boundary sharing with **Ward 30**.
- **Approximate Bounding Coordinates (EPSG:4326):**
  - Min: `88.3180° E, 22.5620° N`
  - Max: `88.3320° E, 22.5740° N`

| Evaluation Criteria | Assessment | Details |
| :--- | :--- | :--- |
| **Building Density** | Moderate–High | $\approx 950 - 1,200$ structures. Clear rectilinear modern institutional buildings (administrative complexes near Nabanna corridor), street-fronting multi-story commercial shop-houses, and uniform residential tenements. |
| **Road Variety** | High | GT Road South (Primary), Shibpur Road / College Road (Secondary), established residential networks, and internal access corridors. |
| **Ward Demarcation** | Regularized | Wards are well demarcated following administrative centerlines; very straightforward topology snapping. |
| **Pros** | Crisp Ortho-visibility | Modern concrete roofs have sharp, well-defined parapets on satellite imagery, minimizing shadow interpretation errors. |
| **Cons** | Monotonous Fabric | Lacks the dramatic riverfront interface and wide variation in footprint geometry found near the historic ghats. |

---

### Candidate 3: Salkia North – Haraganj Bazar & Salkia Chowrasta
- **Geographic Extent:** Dense trading and manufacturing quarter north of Pilkhana, bounded by GT Road North and Salkia School Road across Haraganj.
- **Target Footprint:** $\approx \mathbf{1.65\ \text{km}^2}$
- **Administrative Coverage:** HMC **Wards 4 and 5**.
- **Approximate Bounding Coordinates (EPSG:4326):**
  - Min: `88.3450° E, 22.6020° N`
  - Max: `88.3610° E, 22.6160° N`

| Evaluation Criteria | Assessment | Details |
| :--- | :--- | :--- |
| **Building Density** | Extremely High | $\approx 1,500 - 1,900$ structures. Highly fragmented micro-parcels, shared party walls, inner courtyard tenements, and small industrial iron/foundry workshops. |
| **Road Variety** | Medium–High | Dominated by very narrow residential lanes ($< 3.5\ \text{m}$ width) and pedestrian alleyways; fewer wide secondary collectors. |
| **Ward Demarcation** | Complex | Intricate boundary lines cutting through dense settlement blocks. |
| **Pros** | Maximum QC Challenge | Excellent stress test for topology rules (shared boundaries, slivers, building-road clearances). |
| **Cons** | Production Bottleneck | Tracing 1,600+ micro-footprints with high precision will exceed the target 12-hour timeframe without downsampling. |

---

## 3. Final Recommendation & Production Feasibility

### Selected Zone: **Candidate 1 (Howrah Station North – Golabari & Bandhaghat Waterfront)**
- **Recommended AOI Size:** **$1.25\ \text{km}^2$**
- **Rationale:** Candidate 1 delivers the strongest portfolio presentation value. It captures the authentic urban geography of Howrah—the transition from the maritime Hooghly riverfront and historic ghats through dense wholesale commercial quarters to the primary transport spine of Grand Trunk Road.

```
+-----------------------------------------------------------------------------------------+
|                  PRODUCTION TIME ESTIMATION TABLE (TOTAL: 8.5 - 11.5 HOURS)              |
+-----------------------------------------------------------------------------------------+
| Task Component         | Scope / Quantity               | Rate / Benchmark  | Est. Time |
+------------------------+--------------------------------+-------------------+-----------+
| 1. AOI & Wards Delineation| 1 AOI + 2 Wards (Wards 1 & 8)  | Snapped to imagery| 0.5 Hours |
| 2. Road Network Digitize| 32 - 40 km centerlines         | 10 - 12 km/hr     | 3.0 Hours |
| 3. Building Footprints  | 850 - 1,000 structures         | 150 - 180 bldg/hr | 5.5 Hours |
| 4. Topology & QC Fixes | Dangles, overlaps, auto-fields | Automated + Manual| 1.5 Hours |
| 5. Final Attribution QC| NOT NULL & domain check        | PyQGIS script run | 0.5 Hours |
+------------------------+--------------------------------+-------------------+-----------+
| TOTAL PRODUCTION BUDGET                                                      | 11.0 Hours|
+-----------------------------------------------------------------------------------------+
```

---

## 4. Basemap Attribution & Regulatory Requirements

When publishing portfolio maps, reports, or web applications derived from background imagery or open datasets, proper legal attribution must be cited in the map layout margins or credits block:

### 1. Esri World Imagery (Satellite)
- **Mandatory Attribution String:**  
  `"Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community"`
- **Terms of Use:** Permitted for academic, personal portfolio, research, and non-commercial internal evaluation purposes. In high-resolution exports, keep the dynamic attribution text visible on the bottom right corner of the canvas.

### 2. OpenStreetMap (OSM Standard Basemap)
- **Mandatory Attribution String:**  
  `"© OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright)"`
- **Terms of Use:** OSM vector and raster tiles are open data licensed under the Open Database License (ODbL). Any derivative works or cartographic overlays using OSM as a base must visibly credit OpenStreetMap contributors.

### 3. Survey of India / Local Governance Data Compliance
- For Indian territory mapping, administrative boundaries (e.g., Howrah Municipal Corporation ward boundaries) depicted for portfolio purposes must be clearly designated as **"Indicative / Digitized from High-Resolution Satellite Imagery for Academic & Portfolio Demonstration Only"** and not cited as certified cadastral revenue boundaries.
