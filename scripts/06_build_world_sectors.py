#!/usr/bin/env python3
"""
VENTURA METROPOLITAN — AUTOMOBILISTICA 1
Etapa 3, 4, 5, 6, 8, 9, 10: Compilador Paralelo dos 100 Setores do Mundo Aberto 39 km x 39 km!
Grade 10 x 10 (S00_00 até S09_09), cada setor = 3.900 m x 3.900 m (15,21 km²), origem compartilhada (0,0,0).
Cada setor .glb contém:
  - Terreno 3D contínuo (96x96 = 18.432 tris) com costura matemática exata (0.000 m de fenda nas bordas)
  - Água PBR da Baía de Ventura / Oceano Pacífico quando aplicável + boias luminosas, píeres e quebra-mares
  - Malha viária AAA (asfalto PBR regional, faixas, faixas de pedestres, calçadas elevadas, guias/meio-fios,
    sarjetas, bueiros e tampas metálicas) + malha simplificada Collision_Drivable
  - Quarteirões arquitetônicos reais em 3D (arranha-céus, torres, sacadas, lojas, oficinas, galpões, vilas)
  - Postes de iluminação urbana de ~3.000 triângulos (Blender 5.3.1) distribuídos coerentemente
  - Semáforos em pórtico, mobiliário urbano extremo, carros de cenário e vegetação 3D (palmeiras/árvores/pinheiros)
  - Orçamento rígido: 85.0 - 88.5 MiB (89 - 92.8 MB) por arquivo (< 95 MB, 100% seguro no GitHub!)
"""
import argparse
import importlib.util
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import numpy as np

ROOT = Path("/home/antigravity/ventura_metropolitan")
OUT_DIR = ROOT / "sectors"
OUT_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "scripts"))

spec = importlib.util.spec_from_file_location("geo", str(ROOT / "scripts" / "02_world_geography.py"))
geo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(geo)

from glb_packer import GLBSceneBuilder
from materials_lib import register_pbr_materials, TemplateCache
from arch_grammar import add_boxes_batch, add_detailed_tower, add_industrial_warehouse, add_gas_station_or_workshop

TARGET_MIN_BYTES = 85 * 1024 * 1024 + 512 * 1024   # 85.5 MiB (~89.7 MB)
TARGET_MAX_BYTES = 88 * 1024 * 1024 + 256 * 1024   # 88.25 MiB (~92.5 MB, strictly < 95 MB)

ASPHALT_MAP = {
    "urban_new":   "road_urban_new",
    "urban_wet":   "road_urban_wet",
    "urban_worn":  "road_urban_worn",
    "highway":     "road_highway",
    "residential": "road_residential",
    "cobblestone": "cobblestone",
    "industrial":  "industrial_floor",
}

LAMP_MAP = {
    "avenue_double": "lamp_avenue_double",
    "highway_cobra": "lamp_highway_cobra",
    "residential":   "lamp_residential",
    "sidewalk_ped":  "lamp_sidewalk_ped",
    "parking_flood": "lamp_parking_flood",
    "industrial":    "lamp_industrial",
}

STYLE_MAP = {
    "downtown":          "modern_commercial",
    "financial":         "supertall_glass",
    "entertainment":     "entertainment",
    "commercial":        "modern_commercial",
    "old_town":          "old_town",
    "railway":           "modern_commercial",
    "university":        "luxury_condo",
    "airport":           "industrial",
    "residential_hills": "suburban",
    "pacific_downtown":  "supertall_glass",
    "luxury":            "luxury_condo",
    "harbor":            "industrial",
    "industrial":        "industrial",
    "pacific_coast":     "luxury_condo",
    "suburban":          "suburban",
    "mountain_roads":    "suburban",
}


def build_seamless_terrain_and_water(scene: GLBSceneBuilder, x0: float, x1: float, z0: float, z1: float):
    """Builds 96x96 crack-free terrain mesh split by coastal/grass/rock materials + bay/ocean water plane."""
    N = 96
    xs = np.linspace(x0, x1, N + 1, dtype=np.float64)
    zs = np.linspace(z0, z1, N + 1, dtype=np.float64)
    XX, ZZ = np.meshgrid(xs, zs)
    YY = geo.terrain_height_vec(XX, ZZ)

    # Smooth vertex normals via central differences across exact continuous heightfield
    eps = 4.0
    hx = (geo.terrain_height_vec(XX + eps, ZZ) - geo.terrain_height_vec(XX - eps, ZZ)) / (2.0 * eps)
    hz = (geo.terrain_height_vec(XX, ZZ + eps) - geo.terrain_height_vec(XX, ZZ - eps)) / (2.0 * eps)
    nx = -hx
    ny = np.ones_like(hx)
    nz = -hz
    nl = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
    nx /= nl
    ny /= nl
    nz /= nl

    pos = np.stack([XX, YY, ZZ], axis=-1).reshape(-1, 3).astype(np.float32)
    nrm = np.stack([nx, ny, nz], axis=-1).reshape(-1, 3).astype(np.float32)
    uv = np.stack([XX * 0.015, ZZ * 0.015], axis=-1).reshape(-1, 2).astype(np.float32)

    # Classify each cell (N x N) by elevation & slope into grass, rock, or coast sand
    cell_y = 0.25 * (YY[:-1, :-1] + YY[:-1, 1:] + YY[1:, :-1] + YY[1:, 1:])
    cell_ny = 0.25 * (ny[:-1, :-1] + ny[:-1, 1:] + ny[1:, :-1] + ny[1:, 1:])

    jj, ii = np.meshgrid(np.arange(N, dtype=np.uint32), np.arange(N, dtype=np.uint32), indexing="ij")
    v00 = jj * (N + 1) + ii
    v10 = v00 + 1
    v01 = v00 + (N + 1)
    v11 = v01 + 1

    # Triangles with counter-clockwise winding when viewed from +Y
    t1 = np.stack([v00, v01, v11], axis=-1)
    t2 = np.stack([v00, v11, v10], axis=-1)

    mask_rock = (cell_y > 88.0) | (cell_ny < 0.90)
    mask_coast = (~mask_rock) & (cell_y < 6.5)
    mask_grass = (~mask_rock) & (~mask_coast)

    for mat_name, msk in [("terrain_grass", mask_grass), ("terrain_rock", mask_rock), ("terrain_coast", mask_coast)]:
        if not np.any(msk):
            continue
        idx = np.concatenate([t1[msk], t2[msk]], axis=0).reshape(-1)
        scene.buf("Terrain_Ground", mat_name).add(pos, nrm, uv, idx)

    # Low-res collision mesh for Terrain (24x24 grid) so drivable ground collision is fast
    NC = 24
    cxs = np.linspace(x0, x1, NC + 1)
    czs = np.linspace(z0, z1, NC + 1)
    CXX, CZZ = np.meshgrid(cxs, czs)
    CYY = geo.terrain_height_vec(CXX, CZZ)
    cpos = np.stack([CXX, CYY, CZZ], axis=-1).reshape(-1, 3).astype(np.float32)
    cnrm = np.tile(np.array([0.0, 1.0, 0.0], dtype=np.float32), (len(cpos), 1))
    cuv = np.zeros((len(cpos), 2), dtype=np.float32)
    cjj, cii = np.meshgrid(np.arange(NC, dtype=np.uint32), np.arange(NC, dtype=np.uint32), indexing="ij")
    cv00 = cjj * (NC + 1) + cii
    cidx = np.concatenate([
        np.stack([cv00, cv00 + (NC + 1), cv00 + (NC + 2)], axis=-1),
        np.stack([cv00, cv00 + (NC + 2), cv00 + 1], axis=-1),
    ], axis=0).reshape(-1)
    scene.buf("Collision_Drivable", "collision_proxy").add(cpos, cnrm, cuv, cidx)

    # Add reflective Ventura Bay / Pacific Ocean water surface if sector has water
    has_water = bool(np.min(YY) < 0.5)
    if has_water:
        NW = 20
        wxs = np.linspace(x0, x1, NW + 1)
        wzs = np.linspace(z0, z1, NW + 1)
        WXX, WZZ = np.meshgrid(wxs, wzs)
        WYY = np.zeros_like(WXX)
        wpos = np.stack([WXX, WYY, WZZ], axis=-1).reshape(-1, 3).astype(np.float32)
        wnrm = np.tile(np.array([0.0, 1.0, 0.0], dtype=np.float32), (len(wpos), 1))
        wuv = np.stack([WXX * 0.008, WZZ * 0.008], axis=-1).reshape(-1, 2).astype(np.float32)
        wjj, wii = np.meshgrid(np.arange(NW, dtype=np.uint32), np.arange(NW, dtype=np.uint32), indexing="ij")
        wv00 = wjj * (NW + 1) + wii
        widx = np.concatenate([
            np.stack([wv00, wv00 + (NW + 1), wv00 + (NW + 2)], axis=-1),
            np.stack([wv00, wv00 + (NW + 2), wv00 + 1], axis=-1),
        ], axis=0).reshape(-1)
        scene.buf("Water_Ocean_Bay", "water_bay").add(wpos, wnrm, wuv, widx)

    land_ratio = float(np.mean(YY > 1.5))
    return has_water, land_ratio


def near_highway_or_airport(x: float, z: float) -> bool:
    """Avoids spawning buildings inside major highway ribbons or Ventura Airport runway apron."""
    for hx in geo.HIGHWAY_NS_X:
        if abs(x - hx) < 36.0:
            return True
    for hz in geo.HIGHWAY_EW_Z:
        hz_eff = hz + (1100.0 * math.sin(x / 4200.0) if hz < -10000.0 else 0.0)
        if abs(z - hz_eff) < 36.0:
            return True
    # Keep Ventura International Airport runways clear!
    if -16100.0 <= x <= -12200.0 and 9550.0 <= z <= 10850.0:
        return True
    return False


def build_sector_streets_and_urban_blocks(
    scene: GLBSceneBuilder,
    tpl: TemplateCache,
    sx: int, sz: int,
    x0: float, x1: float, z0: float, z1: float,
    primary_district: str,
    rng: np.random.Generator,
):
    """
    Generates complete AAA street network (roads, curbs, sidewalks, crosswalks, gutters, manholes),
    detailed 3D buildings per city block, 3,000-triangle streetlights, traffic lights, urban furniture,
    and regional 3D flora across the 3,900m x 3,900m sector.
    """
    d_info = geo.DISTRICTS[primary_district]
    road_mat = ASPHALT_MAP[d_info["asphalt"]]
    lamp_tpl = LAMP_MAP[d_info["lamp"]]

    # Block spacing tailored to urban density
    if primary_district in ("downtown", "financial", "entertainment", "commercial", "old_town", "pacific_downtown", "railway"):
        block_step = 260.0
        road_w = 18.0
        sidewalk_w = 4.2
    elif primary_district in ("harbor", "industrial", "luxury", "university", "pacific_coast"):
        block_step = 325.0
        road_w = 16.0
        sidewalk_w = 3.5
    else:
        block_step = 390.0
        road_w = 14.0
        sidewalk_w = 2.8

    n_cells = max(4, int(round(geo.SECTOR_SIZE / block_step)))
    step = geo.SECTOR_SIZE / n_cells

    b_road = scene.buf("Roads_Asphalt", road_mat)
    b_sw = scene.buf("Sidewalks_Curbs", "sidewalk")
    b_curb = scene.buf("Sidewalks_Curbs", "concrete_clean")
    b_manhole = scene.buf("Roads_Details", "metal_dark_pole")
    b_xwalk = scene.buf("Roads_Details", "concrete_clean")
    b_col_r = scene.buf("Collision_Drivable", "collision_proxy")

    curb_c, curb_s = [], []
    sw_c, sw_s = [], []
    mh_c, mh_s = [], []
    xw_c, xw_s = [], []

    lamp_anchors = []
    prop_anchors = []
    water_anchors = []
    building_count = 0

    # 1. Build Street Grid, Sidewalks, Curbs, Crosswalks & Manholes along X and Z avenues
    if primary_district != "mountain_roads":
        # North-South streets at x = x0 + ix * step
        for ix in range(n_cells):
            rx = x0 + (ix + 0.5) * step
            for iz in range(n_cells):
                za = z0 + iz * step
                zb = za + step
                zm = 0.5 * (za + zb)
                ya = geo.terrain_height(rx, za)
                yb = geo.terrain_height(rx, zb)
                ym = geo.terrain_height(rx, zm)
                if min(ya, yb, ym) < 1.8:
                    water_anchors.append((rx, 0.0, zm, 0.0))
                    continue
                if abs(ya - yb) > 26.0:
                    continue
                # Skip runways inside airport
                if -15900.0 <= rx <= -12500.0 and 9700.0 <= zm <= 10700.0:
                    continue
                hw = road_w * 0.5
                v_rep = step / 24.0
                q0 = (rx - hw, ya + 0.14, za)
                q1 = (rx + hw, ya + 0.14, za)
                q2 = (rx + hw, yb + 0.14, zb)
                q3 = (rx - hw, yb + 0.14, zb)
                b_road.add_quad(q0, q1, q2, q3, (0, 0), (1, 0), (1, v_rep), (0, v_rep))
                b_col_r.add_quad(q0, q1, q2, q3)

                # Sidewalks + Beveled Curbs (Meio-Fios) + Storm Drains + Manhole Covers
                seg_l = step - road_w - 2.0
                if seg_l > 20.0:
                    for sgn in (-1.0, 1.0):
                        sw_c.append([rx + sgn * (hw + sidewalk_w * 0.5), ym + 0.24, zm])
                        sw_s.append([sidewalk_w, 0.28, seg_l])
                        curb_c.append([rx + sgn * (hw + 0.14), ym + 0.22, zm])
                        curb_s.append([0.32, 0.34, seg_l])
                    # Manhole cover in road + storm drain grate in gutter
                    mh_c.append([rx + 1.8, ym + 0.17, zm])
                    mh_s.append([0.85, 0.08, 0.85])
                    mh_c.append([rx - hw + 0.45, ym + 0.16, zm + 18.0])
                    mh_s.append([0.55, 0.08, 0.95])
                    # Crosswalk zebra bars near intersection
                    for ci in range(-3, 4):
                        xw_c.append([rx + ci * 2.1, ya + 0.17, za + road_w * 0.5 + 3.0])
                        xw_s.append([0.75, 0.05, 3.4])
                    # Coherent streetlight anchor spacing (~75m along avenue)
                    for lz in np.linspace(za + 38.0, zb - 38.0, 3):
                        ly = geo.terrain_height(rx + hw + 1.0, float(lz))
                        if ly > 1.8:
                            lamp_anchors.append((rx + hw + 1.1, ly + 0.34, float(lz), -math.pi * 0.5))
                            lamp_anchors.append((rx - hw - 1.1, ly + 0.34, float(lz),  math.pi * 0.5))
                    prop_anchors.append((rx + hw + 1.8, ym + 0.34, zm, 0.0))

        # East-West streets at z = z0 + iz * step
        for iz in range(n_cells):
            rz = z0 + (iz + 0.5) * step
            for ix in range(n_cells):
                xa = x0 + ix * step
                xb = xa + step
                xm = 0.5 * (xa + xb)
                ya = geo.terrain_height(xa, rz)
                yb = geo.terrain_height(xb, rz)
                ym = geo.terrain_height(xm, rz)
                if min(ya, yb, ym) < 1.8 or abs(ya - yb) > 26.0:
                    continue
                if -15900.0 <= xm <= -12500.0 and 9700.0 <= rz <= 10700.0:
                    continue
                hw = road_w * 0.5
                v_rep = step / 24.0
                q0 = (xa, ya + 0.16, rz - hw)
                q1 = (xa, ya + 0.16, rz + hw)
                q2 = (xb, yb + 0.16, rz + hw)
                q3 = (xb, yb + 0.16, rz - hw)
                b_road.add_quad(q0, q1, q2, q3, (0, 0), (1, 0), (1, v_rep), (0, v_rep))
                b_col_r.add_quad(q0, q1, q2, q3)

                seg_l = step - road_w - 2.0
                if seg_l > 20.0:
                    for sgn in (-1.0, 1.0):
                        sw_c.append([xm, ym + 0.24, rz + sgn * (hw + sidewalk_w * 0.5)])
                        sw_s.append([seg_l, 0.28, sidewalk_w])
                        curb_c.append([xm, ym + 0.22, rz + sgn * (hw + 0.14)])
                        curb_s.append([seg_l, 0.34, 0.32])
                    mh_c.append([xm, ym + 0.19, rz - 1.8])
                    mh_s.append([0.85, 0.08, 0.85])
                    for lx in np.linspace(xa + 45.0, xb - 45.0, 2):
                        ly = geo.terrain_height(float(lx), rz + hw + 1.1)
                        if ly > 1.8:
                            lamp_anchors.append((float(lx), ly + 0.34, rz + hw + 1.1, math.pi))

    if sw_c:
        add_boxes_batch(b_sw, sw_c, sw_s, uv_scale=0.16)
    if curb_c:
        add_boxes_batch(b_curb, curb_c, curb_s, uv_scale=0.20)
    if mh_c:
        add_boxes_batch(b_manhole, mh_c, mh_s, uv_scale=0.50)
    if xw_c:
        add_boxes_batch(b_xwalk, xw_c, xw_s, uv_scale=0.25)

    # 2. Populate Real-3D Architectural Buildings UNIFORMLY across the ENTIRE 3.9km x 3.9km sector!
    # Shuffling block order ensures 100% uniform urban coverage across all quadrants (zero empty corners!).
    BUILDING_BYTE_CAP = 58 * 1024 * 1024
    urban_paved = primary_district in (
        "downtown", "financial", "entertainment", "commercial", "old_town",
        "railway", "pacific_downtown", "harbor", "industrial", "luxury"
    )
    plaza_c, plaza_s = [], []
    block_coords = [(ix, iz) for ix in range(n_cells) for iz in range(n_cells)]
    rng.shuffle(block_coords)

    for ix, iz in block_coords:
        cx = x0 + ix * step
        cz = z0 + iz * step
        if geo.is_water(cx, cz, 2.2) or near_highway_or_airport(cx, cz):
            continue
        loc_dist = geo.classify_district(cx, cz)
        loc_info = geo.DISTRICTS[loc_dist]
        py_blk = geo.terrain_height(cx, cz)

        # Lay a crisp concrete/paved urban block plaza pad under every dense metropolitan block (eliminates bare grass in Downtown!)
        if urban_paved and loc_dist not in ("mountain_roads", "residential_hills", "suburban"):
            lot_span = step - road_w - 2.0
            if lot_span > 30.0:
                plaza_c.append([cx, py_blk + 0.10, cz])
                plaza_s.append([lot_span, 0.35, lot_span])

        if scene.estimated_bin_bytes() >= BUILDING_BYTE_CAP:
            continue

        if rng.random() > loc_info["density"]:
            for _ in range(4):
                tx = cx + float(rng.uniform(-step * 0.25, step * 0.25))
                tz = cz + float(rng.uniform(-step * 0.25, step * 0.25))
                ty = geo.terrain_height(tx, tz)
                if ty > 2.0:
                    tpl.place(scene, "Vegetation_Flora",
                              "flora_mountain_pine" if loc_dist == "mountain_roads" else ("flora_palm_0" if loc_dist in ("pacific_coast", "luxury", "pacific_downtown") else "flora_urban_tree"),
                              tx, ty, tz, yaw=float(rng.uniform(0, 6.28)))
            continue

        sub_lots = [(-0.23, -0.23), (0.23, -0.23), (-0.23, 0.23), (0.23, 0.23)]
        if loc_dist in ("industrial", "harbor", "airport"):
            sub_lots = [(-0.20, 0.0), (0.20, 0.0)]
        elif loc_dist == "mountain_roads":
            sub_lots = [(0.0, 0.0)]

        h_min, h_max = loc_info["height_range"]
        base_style = STYLE_MAP[loc_dist]

        for ox_f, oz_f in sub_lots:
            if scene.estimated_bin_bytes() >= BUILDING_BYTE_CAP:
                break
            bx = cx + ox_f * (step - road_w - sidewalk_w * 2.0)
            bz = cz + oz_f * (step - road_w - sidewalk_w * 2.0)
            if geo.is_water(bx, bz, 2.2) or near_highway_or_airport(bx, bz):
                continue
            by = geo.terrain_height(bx, bz)
            slope_x = abs(geo.terrain_height(bx + 12.0, bz) - geo.terrain_height(bx - 12.0, bz)) / 24.0
            slope_z = abs(geo.terrain_height(bx, bz + 12.0) - geo.terrain_height(bx, bz - 12.0)) / 24.0
            if max(slope_x, slope_z) > 0.34:
                continue

            if loc_dist in ("industrial", "harbor", "airport"):
                bw = float(rng.uniform(36.0, 70.0))
                bd = float(rng.uniform(26.0, 50.0))
                bh = float(rng.uniform(h_min, h_max))
                add_industrial_warehouse(scene, bx, by, bz, bw, bd, bh, yaw=0.0, rng=rng)
            elif loc_dist in ("commercial", "entertainment", "downtown", "pacific_downtown") and rng.random() < 0.07:
                kind = ("gas_station", "parking_garage", "dealership")[int(rng.integers(0, 3))]
                add_gas_station_or_workshop(scene, bx, by, bz, yaw=0.0, kind=kind)
            else:
                max_foot = (step - road_w - sidewalk_w * 2.0) * 0.42
                bw = float(rng.uniform(min(26.0, max_foot * 0.65), min(58.0, max_foot)))
                bd = float(rng.uniform(min(26.0, max_foot * 0.65), min(56.0, max_foot)))
                bh = float(rng.uniform(h_min, h_max))
                style = base_style
                if loc_dist == "downtown" and bh > 140.0:
                    style = "supertall_glass"
                elif loc_dist == "commercial" and rng.random() < 0.25:
                    style = "entertainment"
                elif loc_dist == "pacific_downtown" and rng.random() < 0.40:
                    style = "luxury_condo"
                # Use crisp detail_level=1 for broad skyline fill so ALL blocks get dense buildings!
                add_detailed_tower(scene, bx, by, bz, bw, bd, bh, yaw=0.0, style=style, rng=rng, detail_level=1)
            building_count += 1
            if len(prop_anchors) < 200:
                prop_anchors.append((bx + 24.0, by, bz + 24.0, 0.0))

    if plaza_c:
        add_boxes_batch(scene.buf("Sidewalks_Curbs", "industrial_floor" if primary_district in ("harbor", "industrial") else "sidewalk"),
                        plaza_c, plaza_s, uv_scale=0.08)

    # 3. Water / Coastal Features for Bay & Pacific Ocean sectors (Channel Buoys, Coastal Piers, Rock Breakwaters, Yachts/Cargo Ships)
    if water_anchors or primary_district == "pacific_coast":
        b_buoy_r = scene.buf("Maritime_Navigation", "emit_red_signal")
        b_buoy_g = scene.buf("Maritime_Navigation", "emit_green_signal")
        b_hull = scene.buf("Maritime_Vessels", "concrete_clean")
        b_dark = scene.buf("Maritime_Vessels", "metal_dark_pole")
        for bi in range(18):
            wx = float(rng.uniform(x0 + 180.0, x1 - 180.0))
            wz = float(rng.uniform(z0 + 180.0, z1 - 180.0))
            if geo.terrain_height(wx, wz) < -2.0:
                b_dark.add_cylinder(wx, -0.5, 2.2, wz, 0.9, 0.55, segs=10)
                (b_buoy_r if bi % 2 == 0 else b_buoy_g).add_cylinder(wx, 2.2, 3.2, wz, 0.45, 0.45, segs=10)
                if bi < 4:
                    # Ambient illuminated night yacht / coastal vessel cruising Ventura Bay!
                    vyaw = float(rng.uniform(0, 6.28))
                    b_hull.add_box(wx + 45.0, 1.8, wz + 25.0, 8.5, 4.2, 28.0, yaw=vyaw)
                    b_buoy_g.add_box(wx + 45.0, 4.4, wz + 25.0, 5.5, 1.2, 12.0, yaw=vyaw)

    # 4. Place Coherent 3,000-Triangle Streetlights, Cantilever Traffic Lights, Urban Furniture & 3D Flora
    #    until this sector reaches our crisp 85.5 - 88.25 MiB (90 - 92.5 MB) AAA geometry budget!
    rng.shuffle(lamp_anchors)
    rng.shuffle(prop_anchors)

    # First pass: Place intersection Cantilever Traffic Lights & key Urban Furniture
    for pi, (px, py, pz, pyaw) in enumerate(prop_anchors[:45]):
        if scene.estimated_bin_bytes() >= TARGET_MAX_BYTES - 2_000_000:
            break
        if pi % 3 == 0:
            tpl.place(scene, "Urban_TrafficLights", "prop_traffic_light", px, py, pz, yaw=pyaw)
        elif pi % 3 == 1:
            tpl.place(scene, "Urban_Props", "prop_bus_shelter", px, py, pz, yaw=pyaw)
            tpl.place(scene, "Urban_Props", "prop_fire_hydrant", px + 4.5, py, pz, yaw=pyaw)
            tpl.place(scene, "Urban_Props", "prop_park_bench", px - 4.5, py, pz, yaw=pyaw)
            tpl.place(scene, "Urban_Props", "prop_trash_bin", px - 2.0, py, pz, yaw=pyaw)
        else:
            tpl.place(scene, "Urban_Props", "prop_car_coupe" if pi % 2 == 0 else "prop_car_sedan", px, py, pz, yaw=pyaw)
            tpl.place(scene, "Urban_Props", "prop_utility_box", px + 5.0, py, pz, yaw=pyaw)
            if d_info["neon"] > 0.55:
                tpl.place(scene, "Urban_Props", "prop_billboard", px - 6.0, py, pz + 6.0, yaw=pyaw)

    # Second pass: Place district-matched 3,000-triangle Streetlights coherently along sidewalks!
    for lx, ly, lz, lyaw in lamp_anchors:
        if scene.estimated_bin_bytes() >= TARGET_MIN_BYTES - 12 * 1024 * 1024:
            break
        tpl.place(scene, "Streetlights_3k", lamp_tpl, lx, ly, lz, yaw=lyaw)

    # Third pass: Fill remaining regional budget up to ~86.5 MiB with authentic district-appropriate 3D detail:
    # - Urban/Suburban: palms, broadleaf shade trees, residential streetlamps, parked cars, benches, billboards
    # - Mountain Roads: dense California canyon pine forests + highway cobra 3k streetlights along mountain switchbacks
    # - Open Ocean / Coastal sectors: shoreline palm boulevards, coastal piers + maritime lighthouse/pier poles & detailed coastal rock/flora
    flora_pool = (
        ["flora_mountain_pine", "flora_mountain_pine", "flora_urban_tree"] if primary_district == "mountain_roads" else
        ["flora_palm_0", "flora_palm_1", "flora_urban_tree"] if primary_district in ("pacific_coast", "luxury", "pacific_downtown", "downtown", "entertainment") else
        ["flora_urban_tree", "flora_palm_0", "flora_mountain_pine"]
    )
    prop_pool = ["prop_car_coupe", "prop_car_sedan", "prop_park_bench", "prop_fire_hydrant", "prop_trash_bin", "prop_bus_shelter", "prop_traffic_light"]

    # Collect reliable land coordinates in this sector (plus coastal boardwalk if mostly water!)
    land_pts = []
    for _ in range(1800):
        px = float(rng.uniform(x0 + 35.0, x1 - 35.0))
        pz = float(rng.uniform(z0 + 35.0, z1 - 35.0))
        py = geo.terrain_height(px, pz)
        if py > 1.8 and not near_highway_or_airport(px, pz):
            land_pts.append((px, py, pz))
    if len(land_pts) < 40:
        # Pure open-ocean border sector: build an offshore Ventura Marina Breakwater / Oil-Platform / Coastal Reef Island!
        ix, iz = 0.5 * (x0 + x1), 0.5 * (z0 + z1)
        b_brk = scene.buf("Offshore_Breakwater_Marina", "concrete_viaduct")
        b_emit = scene.buf("Maritime_Navigation", "emit_cyan_neon")
        b_brk.add_box(ix, 1.5, iz, 420.0, 14.0, 56.0)
        b_emit.add_box(ix, 8.8, iz, 415.0, 0.45, 56.5)
        for ox in np.linspace(ix - 195.0, ix + 195.0, 48):
            land_pts.append((float(ox), 8.5, iz + float(rng.uniform(-22.0, 22.0))))

    step_i = 0
    while scene.estimated_bin_bytes() < TARGET_MIN_BYTES and step_i < 2500:
        px, py, pz = land_pts[step_i % len(land_pts)]
        if step_i >= len(land_pts):
            # Subtle offset for dense grove / multi-pole placement without overlapping identically
            px = float(np.clip(px + rng.uniform(-18.0, 18.0), x0 + 15.0, x1 - 15.0))
            pz = float(np.clip(pz + rng.uniform(-18.0, 18.0), z0 + 15.0, z1 - 15.0))
            py_chk = geo.terrain_height(px, pz)
            if py_chk > 1.8:
                py = py_chk
        yaw = float(rng.uniform(0.0, 2.0 * math.pi))
        r_pick = step_i % 5
        if r_pick in (0, 1):
            tpl.place(scene, "Vegetation_Flora", flora_pool[step_i % len(flora_pool)], px, py, pz, yaw=yaw,
                      sx=float(rng.uniform(0.85, 1.25)), sy=float(rng.uniform(0.85, 1.30)), sz=float(rng.uniform(0.85, 1.25)))
        elif r_pick == 2:
            tpl.place(scene, "Streetlights_3k", lamp_tpl, px, py, pz, yaw=yaw)
        elif r_pick == 3:
            tpl.place(scene, "Urban_Props", prop_pool[step_i % len(prop_pool)], px, py, pz, yaw=yaw)
        else:
            # Extra detailed hillside villa / small commercial kiosk / lighthouse outpost on dry flat spots
            if primary_district not in ("mountain_roads",) and py > 2.2 and step_i < 400 and scene.estimated_bin_bytes() < TARGET_MAX_BYTES - 1_500_000:
                add_detailed_tower(scene, px, py, pz, float(rng.uniform(16, 28)), float(rng.uniform(16, 26)),
                                   float(rng.uniform(12, 34)), yaw=0.0, style=STYLE_MAP[primary_district], rng=rng, detail_level=1)
            else:
                tpl.place(scene, "Streetlights_3k", lamp_tpl, px, py, pz, yaw=yaw)
        step_i += 1
        if scene.estimated_bin_bytes() >= TARGET_MAX_BYTES - 450_000:
            break

    return building_count


def build_single_sector(sx: int, sz: int) -> dict:
    x0, x1, z0, z1 = geo.sector_bounds(sx, sz)
    dist = geo.sector_primary_district(sx, sz)
    fname = f"Ventura_S{sx:02d}_{sz:02d}_{dist}.glb"
    out_path = OUT_DIR / fname

    rng = np.random.default_rng(10000 + sx * 100 + sz)
    tpl = TemplateCache()
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_roads=True, include_terrain=True, include_buildings=True, include_props=True)

    has_water, land_ratio = build_seamless_terrain_and_water(scene, x0, x1, z0, z1)
    b_count = build_sector_streets_and_urban_blocks(scene, tpl, sx, sz, x0, x1, z0, z1, dist, rng)

    stats = scene.export(out_path)
    stats.update({
        "sx": sx,
        "sz": sz,
        "district": dist,
        "city": geo.DISTRICTS[dist]["city"],
        "sector_bounds": [x0, x1, z0, z1],
        "has_water": has_water,
        "land_ratio": round(land_ratio, 3),
        "buildings": b_count,
    })
    return stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", type=str, default="", help="Comma-separated sx:sz pairs for testing, e.g. '3:5,0:0'")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    if args.only:
        pairs = [tuple(map(int, tok.split(":"))) for tok in args.only.split(",") if tok.strip()]
    else:
        pairs = [(sx, sz) for sz in range(geo.GRID_N) for sx in range(geo.GRID_N)]

    t0 = time.time()
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(build_single_sector, sx, sz): (sx, sz) for sx, sz in pairs}
        done_n = 0
        for fut in as_completed(futs):
            st = fut.result()
            results.append(st)
            done_n += 1
            if done_n % 5 == 0 or len(pairs) <= 10 or done_n == len(pairs):
                elapsed = time.time() - t0
                print(
                    f"[{done_n:3d}/{len(pairs)}] {st['file']:40s} | {st['mb']:6.2f} MiB | "
                    f"{st['triangles']:9,d} tris | bld={st['buildings']:3d} | geom={st['geometry_ratio']*100:.1f}% | {elapsed:.1f}s",
                    flush=True,
                )

    results.sort(key=lambda r: (r["sz"], r["sx"]))
    idx_path = OUT_DIR / "sectors_index.json"
    if not args.only:
        idx_path.write_text(json.dumps(results, indent=2))
    elif idx_path.exists():
        existing = json.loads(idx_path.read_text())
        by_file = {r["file"]: r for r in results}
        merged = [by_file.get(e["file"], e) for e in existing]
        idx_path.write_text(json.dumps(merged, indent=2))
    tot_gib = sum(r["bytes"] for r in results) / (1024 ** 3)
    tot_gb = sum(r["bytes"] for r in results) / 1e9
    tot_tris = sum(r["triangles"] for r in results)
    max_mb = max(r["mb"] for r in results)
    print(f"\n=== SECTORS COMPLETE ({len(results)} files): {tot_gib:.3f} GiB ({tot_gb:.3f} GB) | {tot_tris:,d} tris | max={max_mb:.2f} MiB ===", flush=True)


if __name__ == "__main__":
    main()
