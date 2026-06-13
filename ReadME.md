# Fuel Route Planner — Loom Presentation Script


A **Django REST API** that plans long-haul trucking routes with optimal fuel stops:
- Input: start & finish locations
- Output: route distance, cheapest fuel stops with gallons & cost
- Truck spec: **500-mile range, 10 MPG**

---


### Working Route: Dallas → Chicago

```
GET http://localhost:8000/api/route/?start=Dallas, TX&finish=Chicago, IL
```

**Response:**
```json
{
  "start_location": "Dallas, TX",
  "finish_location": "Chicago, IL",
  "total_distance_miles": 966.45,
  "total_fuel_cost": 134.64,
  "optimal_fuel_stops": [
    { "station": "CADOO MILLS (Caddo Mills, TX)", "gallons": 4.07, "cost": 11.41 },
    { "station": "EXTRA MILE TRUCK STOP (Hooks, TX)", "gallons": 12.33, "cost": 34.73 },
    { "station": "RACETRAC #2641 (Texarkana, TX)", "gallons": 1.17, "cost": 3.34 },
    { "station": "HUCKS FOOD & FUEL #379 (Marion, IL)", "gallons": 29.08, "cost": 85.16 }
  ]
}
```

**Show variations:**
| Route | Distance | Cost | Stops |
|-------|----------|------|-------|
| Chicago → Atlanta | 684 mi | $51.97 | 2 |
| Kansas City → Nashville | 554 mi | $15.79 | 1 |
| Dallas → Memphis | 452 mi | $0 | 0 |

> **Note:** Routes under 500 miles = $0 cost (one tank is enough)

---


### Project Structure

```
spotter/
├── api/
│   ├── views.py          # 1 endpoint: GET /api/route/
│   ├── services.py       # Core logic (all the smarts)
│   ├── urls.py           # Route: /api/route/ → RouteView
│   └── models.py         # Empty (no DB needed)
├── route_planner/
│   ├── settings.py       # Django config + DRF
│   └── urls.py           # Root URL → includes api/urls.py
├── fuel_stops.json       # 7,500+ US truck stops with lat/lng/price
└── manage.py
```

---

### Step 1: Geocoding (`services.py:9-17`)

```
"Los Angeles, CA"  ──[Nominatim/OpenStreetMap]──→  (34.05, -118.24)
```

- Uses **Nominatim** (free OpenStreetMap geocoder)
- Converts human-readable address → latitude/longitude
- Handles errors gracefully (returns `None, None`)

---

### Step 2: Route Calculation (`services.py:19-31`)

```
(32.78, -96.80) ──[OSRM Routing API]──→ GeoJSON geometry + distance
(41.88, -87.62)
```

- Calls **OSRM** (Open Source Routing Machine) — free, public API
- Returns:
  - `distance`: total route length in meters
  - `geometry`: full driving path as GeoJSON LineString (thousands of lat/lng points)
- We convert meters → miles

---

### Step 3: Finding Nearby Fuel Stops (`services.py:48-127`)

**Problem:** 7,500+ fuel stations across US. Checking each against every route point is too slow.

**Solution — Spatial Hashing:**

1. **Load** all stations from `fuel_stops.json`
2. **Grid the route:** Divide the map into 0.1° × 0.1° cells (~6 miles)
3. **Assign** each route segment to the grid cells it passes through
4. **For each station:** only check its cell + 8 adjacent cells

```
Route ──→ [cell][cell][cell][cell]...
                ↓
Fuel stop ──→ check only nearby cells → O(n) instead of O(n×m)
```

5. **Project** each candidate station onto the route path to get its exact distance from start
6. **Filter:** keep stations within 0.05° (~3 miles) of the route

---

### Step 4: Minimum Cost Fuel Algorithm (`services.py:129-212`)

**State:** Start with 500 miles of fuel, $0 spent.

**At each stop, the algorithm asks:**

```
┌─ Can I reach a cheaper station within range? ──→ Buy just enough fuel to get there
│
└─ No cheaper station reachable?
       ├─ Can I reach the destination? ──→ Buy only what's needed → DONE
       └─ Too far → Fill up to 500mi, go to cheapest reachable station
```

**Walk through Dallas → Chicago (966 mi, 4 stops):**

| Stop | Location | Price | Action | Fuel Bought |
|------|----------|-------|--------|-------------|
| Start | Dallas (0 mi) | — | Fill up to 500mi | — |
| 1 | Caddo Mills, TX (41 mi) | **$2.80** | Fill up (cheapest ahead) | 4.07 gal |
| 2 | Hooks, TX (164 mi) | $2.82 | Fill up (no cheaper in range) | 12.33 gal |
| 3 | Texarkana, TX (176 mi) | $2.86 | Fill up (no cheaper in range) | 1.17 gal |
| 4 | Marion, IL (650 mi) | $2.93 | Buy to reach destination | 29.08 gal |

**Total: 966 mi, $134.64 — optimal greedy strategy.**

---

### Why This Works

- **Greedy algorithm** is optimal for this problem: with known fuel prices and unlimited capacity, buying just enough to reach the next cheaper station minimizes cost
- **Spatial hashing** makes it fast — instead of checking 7,500 stations × 10,000 route points, we check a handful per station
- **No database** — all data lives in `fuel_stops.json` (built from the assessment CSV)

---

## Part 3: Error Handling 

```
GET /api/route/?start=Dallas, TX
→ { "error": "Please provide both start and finish locations." }

GET /api/route/?start=Atlanits&finish=Chicago
→ { "error": "Could not geocode start location: Atlanits" }

GET /api/route/?start=NYC&finish=London
→ { "error": "Cannot reach destination. Distance between reachable fuel stops exceeds max range of 500 miles." }
```

---

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Framework | Django + Django REST Framework |
| Routing | OSRM (Open Source Routing Machine) |
| Geocoding | Nominatim (OpenStreetMap) |
| Distance | geopy (Vincenty/geodesic) |
| Data | 7,500+ fuel stops from CSV → JSON |
