#!/usr/bin/env python3
"""
VENTURA METROPOLITAN — AUTOMOBILISTICA 1
Etapa 2 & 3: Geografia determinística de 39 km x 39 km (1.521 km²),
topografia contínua (zero emendas entre setores), divisão de 2 megacidades
em 15 regiões temáticas, malha rodoviária/pontes/túneis e rota ferroviária elevada.

Sistema de coordenadas (glTF 2.0 Y-up, 1 unidade = 1 metro, compatível com AUTOMOBILISTICA 1):
  X: -19500 (Oeste / Ventura Metropolis) -> +19500 (Leste / Pacific Heights)
  Y: Elevação em metros (0.0 = Nível do Mar / Baía de Ventura / Oceano Pacífico)
  Z: -19500 (Norte / Montanhas)          -> +19500 (Sul / Costa do Pacífico)
"""
import math
import numpy as np

WORLD_SIZE = 39000.0
HALF_WORLD = 19500.0
GRID_N = 10
SECTOR_SIZE = WORLD_SIZE / GRID_N  # 3900.0 m exact

# 15 regiões oficiais solicitadas
DISTRICTS = {
    "downtown":          {"city": "Ventura Metropolis", "name": "Ventura Downtown",       "height_range": (65, 290),  "density": 0.95, "asphalt": "urban_new",   "lamp": "avenue_double", "neon": 0.90},
    "financial":         {"city": "Ventura Metropolis", "name": "Financial District",     "height_range": (110, 340), "density": 0.95, "asphalt": "urban_new",   "lamp": "avenue_double", "neon": 0.70},
    "entertainment":     {"city": "Ventura Metropolis", "name": "Entertainment District", "height_range": (38, 155),  "density": 0.90, "asphalt": "urban_wet",   "lamp": "avenue_double", "neon": 1.00},
    "commercial":        {"city": "Ventura Metropolis", "name": "Commercial Center",      "height_range": (24, 95),   "density": 0.85, "asphalt": "urban_worn",  "lamp": "avenue_double", "neon": 0.85},
    "old_town":          {"city": "Ventura Metropolis", "name": "Old Town",               "height_range": (16, 48),   "density": 0.88, "asphalt": "cobblestone", "lamp": "sidewalk_ped",  "neon": 0.45},
    "railway":           {"city": "Ventura Metropolis", "name": "Railway District",       "height_range": (30, 120),  "density": 0.82, "asphalt": "urban_worn",  "lamp": "industrial",    "neon": 0.65},
    "university":        {"city": "Ventura Metropolis", "name": "University District",    "height_range": (18, 56),   "density": 0.68, "asphalt": "urban_new",   "lamp": "sidewalk_ped",  "neon": 0.35},
    "airport":           {"city": "Ventura Metropolis", "name": "Airport District",       "height_range": (12, 42),   "density": 0.32, "asphalt": "highway",     "lamp": "parking_flood", "neon": 0.50},
    "residential_hills": {"city": "Ventura Metropolis", "name": "Residential Hills",      "height_range": (9, 26),    "density": 0.52, "asphalt": "residential", "lamp": "residential",   "neon": 0.25},
    "pacific_downtown":  {"city": "Pacific Heights",    "name": "Pacific Heights Core",   "height_range": (55, 255),  "density": 0.92, "asphalt": "urban_new",   "lamp": "avenue_double", "neon": 0.85},
    "luxury":            {"city": "Pacific Heights",    "name": "Luxury District",        "height_range": (22, 130),  "density": 0.72, "asphalt": "urban_new",   "lamp": "sidewalk_ped",  "neon": 0.60},
    "harbor":            {"city": "Pacific Heights",    "name": "Harbor District",        "height_range": (14, 52),   "density": 0.78, "asphalt": "industrial",  "lamp": "industrial",    "neon": 0.55},
    "industrial":        {"city": "Pacific Heights",    "name": "Industrial District",    "height_range": (12, 46),   "density": 0.76, "asphalt": "industrial",  "lamp": "industrial",    "neon": 0.45},
    "pacific_coast":     {"city": "Pacific Heights",    "name": "Pacific Coast",          "height_range": (12, 68),   "density": 0.58, "asphalt": "highway",     "lamp": "avenue_double", "neon": 0.65},
    "suburban":          {"city": "Pacific Heights",    "name": "Suburban Area",          "height_range": (7, 18),    "density": 0.62, "asphalt": "residential", "lamp": "residential",   "neon": 0.20},
    "mountain_roads":    {"city": "Ventura Mountains",  "name": "Mountain Roads",         "height_range": (7, 16),    "density": 0.14, "asphalt": "highway",     "lamp": "highway_cobra", "neon": 0.15},
}


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def bay_center_x(z):
    """Curving N-S centerline of Ventura Bay Strait separating the 2 megacities."""
    return 650.0 * np.sin(z / 4200.0) - 250.0 * np.cos(z / 7500.0)


def bay_half_width(z):
    """Width of the strait: widest at Ventura Bay Basin (z ~ +2000), tapering north, opening to Pacific south."""
    base = 1280.0 + 480.0 * np.exp(-((z - 2200.0) / 3800.0) ** 2)
    north_taper = 1.0 - smoothstep(-9800.0, -7200.0, -z)  # wait: we want taper for z < -7200
    # Correct taper: 1.0 when z > -6500, drops smoothly to 0.0 by z = -10200
    north_open = smoothstep(-10200.0, -6500.0, z)
    south_flare = 1.0 + 2.8 * smoothstep(10500.0, 15200.0, z)
    return base * north_open * south_flare


def ocean_coast_z(x):
    """Southern Pacific Ocean shoreline Z(x). Water exists for z > ocean_coast_z(x)."""
    return (
        13900.0
        + 720.0 * np.sin(x / 5200.0)
        - 420.0 * np.cos(x / 2900.0)
        + 300.0 * np.sin(x / 1600.0)
    )


def terrain_height_vec(x: np.ndarray, z: np.ndarray) -> np.ndarray:
    """
    Vectorized deterministic elevation Y(x, z) in meters across 39km x 39km.
    Guaranteed continuous across all sector boundaries (zero cracks).
    """
    x = np.asarray(x, dtype=np.float64)
    z = np.asarray(z, dtype=np.float64)

    # 1. Base coastal shelf elevation (urban driving bench ~ 10m - 22m)
    shelf = (
        11.5
        + 3.2 * np.sin(x / 6800.0) * np.cos(z / 6400.0)
        + 1.8 * np.sin((x + z) / 4100.0)
    )

    # 2. Residential Hills (NW Ventura Metropolis: x in [-17500, -6200], z in [-10800, -3200])
    rh_mask = smoothstep(-5800.0, -8200.0, x) * smoothstep(-2800.0, -5200.0, z) * smoothstep(-13200.0, -10000.0, z)
    rh_hills = (
        62.0
        + 34.0 * np.sin(x / 1850.0) * np.cos(z / 1650.0)
        + 18.0 * np.cos((x - z) / 1100.0)
    ) * rh_mask

    # 3. Luxury Coastal Hills (NE Pacific Heights: x in [3200, 12000], z in [-9800, -3200])
    lux_mask = smoothstep(2400.0, 4600.0, x) * smoothstep(13800.0, 10200.0, x) * smoothstep(-2600.0, -4800.0, z) * smoothstep(-12500.0, -9500.0, z)
    lux_hills = (
        46.0
        + 24.0 * np.sin(x / 2100.0 + 1.1) * np.cos(z / 1900.0)
        + 12.0 * np.sin((x + z) / 1300.0)
    ) * lux_mask

    # 4. Northern Ventura Mountain Canyon Range (z < -9500 across full 39km width)
    mtn_mask = smoothstep(-9200.0, -13800.0, z)
    ridge1 = 195.0 * (0.55 + 0.45 * np.sin(x / 3400.0 + 0.5) * np.cos(z / 2600.0))
    ridge2 = 95.0 * (0.5 + 0.5 * np.sin(x / 1550.0 - z / 1700.0))
    ridge3 = 42.0 * np.cos(x / 780.0) * np.sin(z / 820.0)
    # Carve a drivable scenic mountain pass corridor around z = -14200 + 1100*sin(x/4200)
    pass_z = -14200.0 + 1100.0 * np.sin(x / 4200.0)
    pass_carve = np.exp(-((z - pass_z) / 520.0) ** 2)
    mtn = mtn_mask * (ridge1 + ridge2 + ridge3) * (1.0 - 0.52 * pass_carve) + mtn_mask * 75.0 * pass_carve

    # 5. Flatten Harbor & Airport aprons nicely to 4.5m / 9.0m
    airport_mask = (
        smoothstep(-17800.0, -16500.0, x) * smoothstep(-9200.0, -10400.0, x)
        * smoothstep(7200.0, 8200.0, z) * smoothstep(13400.0, 12400.0, z)
    )
    harbor_mask = (
        smoothstep(1400.0, 2300.0, x) * smoothstep(8600.0, 7400.0, x)
        * smoothstep(3400.0, 4400.0, z) * smoothstep(10800.0, 9600.0, z)
    )

    h = shelf + rh_hills + lux_hills + mtn
    h = h * (1.0 - 0.85 * airport_mask) + 9.5 * (0.85 * airport_mask)
    h = h * (1.0 - 0.85 * harbor_mask) + 4.8 * (0.85 * harbor_mask)

    # 6. Carve Ventura Bay Strait underwater bathymetry (below Y = 0)
    bc = bay_center_x(z)
    bw = bay_half_width(z)
    dist_bay = np.abs(x - bc)
    # Smooth seawall / shoreline transition (220m transition band)
    bay_water = np.where(bw > 60.0, 1.0 - smoothstep(np.maximum(bw - 240.0, 10.0), bw + 260.0, dist_bay), 0.0)

    # 7. Carve Southern Pacific Ocean (z > ocean_coast_z(x))
    cz = ocean_coast_z(x)
    ocean_water = smoothstep(cz - 280.0, cz + 260.0, z)

    water_factor = np.maximum(bay_water, ocean_water)
    seabed = -14.0 - 8.0 * np.sin(x / 3000.0) * np.cos(z / 3000.0)
    h = h * (1.0 - water_factor) + seabed * water_factor

    return h


def terrain_height(x: float, z: float) -> float:
    return float(terrain_height_vec(np.array([x]), np.array([z]))[0])


def is_water(x: float, z: float, margin: float = 0.8) -> bool:
    return terrain_height(x, z) < margin


def classify_district(x: float, z: float) -> str:
    """Deterministic classification of every (x, z) meter into the 15 official districts."""
    if z < -9800.0:
        return "mountain_roads"

    bc = bay_center_x(z)
    west = x < bc

    if west:
        # CITY 1 — VENTURA METROPOLIS
        if z > 7200.0 and -17800.0 <= x <= -9400.0:
            return "airport"
        if z > 8400.0:
            return "pacific_coast"
        if z < -3400.0 and x < -6200.0:
            return "residential_hills"
        if z < -1600.0 and x >= -6200.0:
            return "financial"
        if -4600.0 <= x and -2000.0 <= z <= 4200.0:
            return "railway"
        if -8400.0 <= x < -4200.0 and -2400.0 <= z <= 3200.0:
            return "downtown"
        if -8000.0 <= x and 3200.0 < z <= 8400.0:
            return "old_town"
        if -12200.0 <= x < -7800.0 and -3400.0 <= z <= 2200.0:
            return "commercial"
        if -11800.0 <= x < -7600.0 and 2200.0 < z <= 7200.0:
            return "entertainment"
        if -16400.0 <= x < -11800.0 and 1200.0 <= z <= 7200.0:
            return "university"
        return "suburban"
    else:
        # CITY 2 — PACIFIC HEIGHTS
        if z > 9200.0:
            return "pacific_coast"
        if z < -3200.0 and x < 10200.0:
            return "luxury"
        if x < 7800.0 and -3200.0 <= z <= 3600.0:
            return "pacific_downtown"
        if x < 8400.0 and 3600.0 < z <= 9200.0:
            return "harbor"
        if x >= 8400.0 and -1400.0 <= z <= 9200.0:
            return "industrial"
        return "suburban"


def sector_bounds(sx: int, sz: int):
    x0 = -HALF_WORLD + sx * SECTOR_SIZE
    z0 = -HALF_WORLD + sz * SECTOR_SIZE
    return x0, x0 + SECTOR_SIZE, z0, z0 + SECTOR_SIZE


def sector_primary_district(sx: int, sz: int) -> str:
    x0, x1, z0, z1 = sector_bounds(sx, sz)
    return classify_district(0.5 * (x0 + x1), 0.5 * (z0 + z1))


# Canonical Highway & Bridge Corridors (shared by both Sectors and Hero Infrastructure)
HIGHWAY_EW_Z = [
    -14200.0,  # Northern Mountain Canyon Expressway (follows curve pass_z)
    -5850.0,   # Northern Bay Viaduct Expressway (links Financial/Hills <-> Luxury/Suburbs)
    1950.0,    # VENTURA BAY SUSPENSION BRIDGE Express Corridor (Downtown <-> Pacific Downtown)
    7800.0,    # PACIFIC HARBOR CABLE-STAYED BRIDGE Express Corridor (Old Town/Airport <-> Harbor/Industrial)
    12600.0,   # Southern Pacific Coast Scenic Highway
]

HIGHWAY_NS_X = [
    -13650.0,  # Ventura West Orbital Freeway
    -7800.0,   # Ventura Central Expressway
    -2340.0,   # Ventura Bayshore Boulevard
    3900.0,    # Pacific Heights Grand Expressway
    11700.0,   # Pacific Industrial & Suburban Beltway
]

# Elevated Railway Closed Loop Waypoints (34+ km loop spanning BOTH megacities & bay crossing)
# Each tuple: (x, z, station_name_or_None)
ELEVATED_RAIL_WAYPOINTS = [
    (-5800.0, -3900.0, "Financial Plaza Station"),
    (-2600.0, -3900.0, None),
    (-2100.0, -1950.0, "Ventura Bayfront Rail Hub"),
    (2100.0,  -1950.0, "Pacific Marina Station"),
    (4800.0,  -1950.0, None),
    (5200.0,   1200.0, "Pacific Heights Central"),
    (5200.0,   5400.0, "Harbor Terminal Station"),
    (1800.0,   5400.0, None),
    (-2400.0,  5400.0, "Old Town Elevated Station"),
    (-6200.0,  5400.0, None),
    (-8600.0,  3600.0, "Entertainment Neon Station"),
    (-8600.0,   200.0, "Commercial Auto Center"),
    (-6200.0,  -400.0, "Ventura Downtown Grand"),
    (-5800.0, -3900.0, None),  # Closes loop
]


def sample_elevated_rail_path(step_m: float = 30.0):
    """
    Returns smooth Catmull-Rom / rounded polyline points (x, y, z, tx, tz) along the
    full elevated railway loop connecting Ventura Metropolis and Pacific Heights.
    """
    raw = [(p[0], p[1]) for p in ELEVATED_RAIL_WAYPOINTS[:-1]]
    n = len(raw)
    # Corner-round vertices so the elevated train turns smoothly
    rounded = []
    corner_r = 260.0
    for i in range(n):
        p_prev = np.array(raw[(i - 1) % n], dtype=np.float64)
        p_curr = np.array(raw[i], dtype=np.float64)
        p_next = np.array(raw[(i + 1) % n], dtype=np.float64)
        v1 = p_prev - p_curr
        v2 = p_next - p_curr
        d1 = np.linalg.norm(v1)
        d2 = np.linalg.norm(v2)
        r = min(corner_r, 0.3 * d1, 0.3 * d2)
        a = p_curr + (v1 / d1) * r
        b = p_curr + (v2 / d2) * r
        for k in range(9):
            t = k / 8.0
            pt = (1 - t) ** 2 * a + 2 * (1 - t) * t * p_curr + t ** 2 * b
            rounded.append(pt)

    # Resample uniformly at step_m
    pts = [rounded[0]]
    for i in range(len(rounded)):
        p0 = rounded[i]
        p1 = rounded[(i + 1) % len(rounded)]
        seg = p1 - p0
        dist = float(np.linalg.norm(seg))
        if dist < 1e-3:
            continue
        steps = max(1, int(round(dist / step_m)))
        for s in range(1, steps + 1):
            pts.append(p0 + seg * (s / steps))

    pts_arr = np.array(pts[:-1], dtype=np.float64)
    m = len(pts_arr)
    xs = pts_arr[:, 0]
    zs = pts_arr[:, 1]
    ground = terrain_height_vec(xs, zs)
    # Smooth elevated deck height: at least +24m over water (ship clearance) and ground + 12.5m over land
    target_y = np.maximum(ground + 12.5, 24.0)
    # Moving average smoothing so grades are rail-realistic (< 3%)
    kernel = np.ones(15) / 15.0
    pad = np.concatenate([target_y[-7:], target_y, target_y[:7]])
    ys = np.convolve(pad, kernel, mode="valid")

    tangents = np.roll(pts_arr, -1, axis=0) - np.roll(pts_arr, 1, axis=0)
    norms = np.linalg.norm(tangents, axis=1, keepdims=True) + 1e-9
    tangents /= norms
    return np.column_stack([xs, ys, zs, tangents[:, 0], tangents[:, 1]])


def get_elevated_stations():
    """Returns list of dicts with station name, x, y, z, yaw."""
    path = sample_elevated_rail_path(25.0)
    stations = []
    for wx, wz, name in ELEVATED_RAIL_WAYPOINTS[:-1]:
        if not name:
            continue
        d2 = (path[:, 0] - wx) ** 2 + (path[:, 2] - wz) ** 2
        idx = int(np.argmin(d2))
        x, y, z, tx, tz = path[idx]
        yaw = math.atan2(tx, tz)
        stations.append({"name": name, "x": float(x), "y": float(y), "z": float(z), "yaw": float(yaw), "path_index": idx})
    return stations


if __name__ == "__main__":
    print(f"World: {WORLD_SIZE/1000:.0f} km x {WORLD_SIZE/1000:.0f} km = {(WORLD_SIZE/1000)**2:.0f} km² ({GRID_N}x{GRID_N} sectors of {SECTOR_SIZE:.0f}m)")
    path = sample_elevated_rail_path(30.0)
    diffs = np.diff(path[:, :3], axis=0)
    rail_len_km = float(np.sum(np.linalg.norm(diffs, axis=1))) / 1000.0
    print(f"Elevated rail loop: {len(path)} segments, total length = {rail_len_km:.2f} km")
    for st in get_elevated_stations():
        print(f"  Station: {st['name']:28s} @ ({st['x']:7.1f}, {st['y']:5.1f}, {st['z']:7.1f})")
    counts = {}
    for sz in range(GRID_N):
        for sx in range(GRID_N):
            d = sector_primary_district(sx, sz)
            counts[d] = counts.get(d, 0) + 1
    print("Sector distribution across districts:", counts)
