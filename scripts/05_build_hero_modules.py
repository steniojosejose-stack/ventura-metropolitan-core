#!/usr/bin/env python3
"""
VENTURA METROPOLITAN — AUTOMOBILISTICA 1
Etapa 5, 6, 7, 8, 9, 10: Compila os 16 Módulos Hero & Infraestrutura Monumental (.glb < 95 MB cada):
  1-3:  Rodovias expressas, viadutos, trevos e 4 túneis iluminados de montanha
  4-6:  Ponte Suspensa Ventura Bay (3 km, torres 188 m), Ponte Estaiada Pacific Harbor (2,8 km), Viaduto Norte
  7-9:  Rede Ferroviária Elevada de 42,65 km, 9 Estações Elevadas e Trem Articulado Ventura Express ANIMADO
  10-16: Arranha-céus Hero, Cultura Automotiva (Concessionária/Car Meet/Garagens/Postos), Aeroporto & Universidade,
         Pacific Heights Skyline & Marina, Porto de Contêineres & Refinaria, Overlay Urbano 3k-tris e Marcos/Vegetação.
"""
import importlib.util
import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import numpy as np

ROOT = Path("/home/antigravity/ventura_metropolitan")
OUT_DIR = ROOT / "hero_modules"
OUT_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "scripts"))

spec = importlib.util.spec_from_file_location("geo", str(ROOT / "scripts" / "02_world_geography.py"))
geo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(geo)

from glb_packer import GLBSceneBuilder
from materials_lib import register_pbr_materials, TemplateCache
from arch_grammar import add_boxes_batch, add_detailed_tower, add_industrial_warehouse, add_gas_station_or_workshop

TARGET_MIN_BYTES = 85 * 1024 * 1024  # 85.0 MiB (~89.1 MB)
TARGET_MAX_BYTES = 88 * 1024 * 1024  # 88.0 MiB (~92.3 MB, strictly below GitHub 100 MB limit!)


def add_road_strip(scene: GLBSceneBuilder, node: str, mat: str, pts: np.ndarray, width: float,
                   y_offset: float = 0.0, add_guardrails: bool = True, add_col: bool = True):
    """Builds a smooth continuous road ribbon along 3D polyline pts (N, 3) with curbs/barriers & collision."""
    mb = scene.buf(node, mat)
    b_bar = scene.buf("Highway_Barriers", "concrete_viaduct") if add_guardrails else None
    b_rail = scene.buf("Highway_Guardrails", "metal_galvanized") if add_guardrails else None
    b_col = scene.buf("Collision_Drivable", "collision_proxy") if add_col else None

    hw = width * 0.5
    v_acc = 0.0
    n = len(pts)
    bar_c, bar_s = [], []
    rail_c, rail_s = [], []

    for i in range(n - 1):
        p0 = pts[i]
        p1 = pts[i + 1]
        dx = p1[0] - p0[0]
        dz = p1[2] - p0[2]
        seg_len = math.hypot(dx, dz)
        if seg_len < 1e-3:
            continue
        tx, tz = dx / seg_len, dz / seg_len
        nx, nz = -tz, tx  # right vector
        v_next = v_acc + seg_len / 24.0

        y0 = p0[1] + y_offset
        y1 = p1[1] + y_offset

        q0 = (p0[0] - nx * hw, y0, p0[2] - nz * hw)
        q1 = (p0[0] + nx * hw, y0, p0[2] + nz * hw)
        q2 = (p1[0] + nx * hw, y1, p1[2] + nz * hw)
        q3 = (p1[0] - nx * hw, y1, p1[2] - nz * hw)
        mb.add_quad(q0, q1, q2, q3, (0.0, v_acc), (1.0, v_acc), (1.0, v_next), (0.0, v_next))
        if b_col is not None:
            b_col.add_quad(q0, q1, q2, q3)

        if add_guardrails:
            mx = 0.5 * (p0[0] + p1[0])
            my = 0.5 * (y0 + y1)
            mz = 0.5 * (p0[2] + p1[2])
            yaw = math.atan2(tx, tz)
            # Outer Jersey concrete barriers + W-beam steel rails
            for sgn in (-1.0, 1.0):
                bx = mx + nx * sgn * (hw + 0.45)
                bz = mz + nz * sgn * (hw + 0.45)
                b_bar.add_box(bx, my + 0.52, bz, 0.58, 1.08, seg_len + 0.1, yaw=yaw)
                b_rail.add_box(bx - nx * sgn * 0.30, my + 0.72, bz - nz * sgn * 0.30, 0.10, 0.34, seg_len + 0.1, yaw=yaw)
            # Central concrete median divider on wide freeways
            if width >= 18.0:
                b_bar.add_box(mx, my + 0.45, mz, 0.65, 0.92, seg_len + 0.1, yaw=yaw)

        v_acc = v_next


def enrich_with_3k_lamps_and_props(scene: GLBSceneBuilder, tpl: TemplateCache, anchors, lamp_name: str,
                                   extra_props=("prop_traffic_light", "prop_billboard", "flora_palm_0"),
                                   seed: int = 1):
    """Enriches a hero module with authentic Blender 5.3.1 3k-tri streetlights & urban props until hitting 85-88 MiB target."""
    rng = np.random.default_rng(seed)
    idx = 0
    n_anc = len(anchors)
    if n_anc == 0:
        return
    while scene.estimated_bin_bytes() < TARGET_MIN_BYTES and idx < max(n_anc * 18, 900):
        ax, ay, az, ayaw = anchors[idx % n_anc]
        jitter = (idx // n_anc)
        if jitter > 0:
            ox = float(rng.uniform(-65.0, 65.0))
            oz = float(rng.uniform(-65.0, 65.0))
            px, pz = ax + ox, az + oz
            py = geo.terrain_height(px, pz)
            if py < 1.5:
                idx += 1
                continue
        else:
            px, py, pz = ax, ay, az

        if idx % 2 == 0 or not extra_props:
            tpl.place(scene, "Streetlights_3k", lamp_name, px, py, pz, yaw=ayaw)
        else:
            pname = extra_props[idx % len(extra_props)]
            node = "Vegetation_Flora" if pname.startswith("flora_") else "Urban_Props"
            tpl.place(scene, node, pname, px, py, pz, yaw=ayaw + float(rng.uniform(-0.3, 0.3)))
        idx += 1
        if scene.estimated_bin_bytes() >= TARGET_MAX_BYTES - 400_000:
            break


def build_infra_01_ventura_ring(tpl: TemplateCache) -> GLBSceneBuilder:
    """Elevated Beltway, Stack Interchanges, Highway Gantries & 3k Cobra Streetlights in Ventura Metropolis."""
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    anchors = []

    # North-South Ventura Expressways (x = -13650, -7800, -2340) + East-West Ventura approaches
    corridors = [
        [(-13650.0, z) for z in np.linspace(-13500.0, 12600.0, 220)],
        [(-7800.0,  z) for z in np.linspace(-13500.0, 12600.0, 220)],
        [(-2340.0,  z) for z in np.linspace(-9500.0,  11800.0, 180)],
        [(x,  1950.0)  for x in np.linspace(-17500.0, -1550.0, 140)],
        [(x, -5850.0)  for x in np.linspace(-17500.0, -1450.0, 140)],
        [(x,  7800.0)  for x in np.linspace(-17500.0, -1650.0, 140)],
    ]
    b_pier = scene.buf("Highway_Viaducts", "concrete_viaduct")
    b_gantry = scene.buf("Highway_Signage", "metal_galvanized")
    b_sign = scene.buf("Highway_Signage", "emit_green_signal")

    for ci, line in enumerate(corridors):
        pts = []
        elev = 8.5 if ci in (1, 3) else 0.42
        for x, z in line:
            g = geo.terrain_height(x, z)
            y = max(g + elev, 6.0 if elev > 2 else g + 0.42)
            pts.append([x, y, z])
        pts_arr = np.array(pts, dtype=np.float64)
        add_road_strip(scene, "Highway_Roadway", "road_highway", pts_arr, width=24.0, add_guardrails=True)

        # Piers on elevated segments + Overhead Gantry Signs + 3k Highway Cobra Streetlights!
        for k in range(0, len(pts_arr), 2):
            p = pts_arr[k]
            p_next = pts_arr[min(k + 1, len(pts_arr) - 1)]
            yaw = math.atan2(p_next[0] - p[0], p_next[2] - p[2])
            if elev > 2.0:
                b_pier.add_box(p[0], p[1] - 1.1, p[2], 24.4, 1.8, 3.2, yaw=yaw)
                b_pier.add_cylinder(p[0], p[1] - 16.0, p[1] - 1.5, p[2], 1.5, 1.3, segs=12)
            # Place alternating 3,000-tri highway cobra streetlights along median!
            if k % 2 == 0 and scene.estimated_bin_bytes() < TARGET_MAX_BYTES - 500_000:
                tpl.place(scene, "Streetlights_3k", "lamp_highway_cobra", p[0], p[1] + 0.85, p[2], yaw=yaw + (0.0 if (k // 2) % 2 == 0 else math.pi))
            anchors.append((float(p[0]), float(p[1]), float(p[2]), yaw))
            # Overhead highway gantry portals every ~1.2 km
            if k % 14 == 7:
                nx, nz = -math.cos(yaw), math.sin(yaw)
                for sgn in (-13.2, 13.2):
                    b_gantry.add_cylinder(p[0] + nx * sgn, p[1] - 1.0, p[1] + 8.5, p[2] + nz * sgn, 0.42, 0.36, segs=10)
                b_gantry.add_box(p[0], p[1] + 8.2, p[2], 27.2, 0.85, 0.85, yaw=yaw)
                b_sign.add_box(p[0], p[1] + 7.9, p[2], 14.5, 2.4, 0.25, yaw=yaw)

    # 3 Multi-level Stack Interchanges with curved sweeping slip ramps!
    for ix, iz in [(-7800.0, 1950.0), (-7800.0, -5850.0), (-13650.0, 1950.0)]:
        gy = geo.terrain_height(ix, iz)
        for quad in range(4):
            a0 = quad * math.pi * 0.5
            r_pts = []
            for s in range(24):
                t = s / 23.0
                ang = a0 + t * math.pi * 1.45
                rad = 145.0
                rx = ix + rad * math.cos(ang) + (110.0 if quad in (0, 3) else -110.0)
                rz = iz + rad * math.sin(ang) + (110.0 if quad in (0, 1) else -110.0)
                ry = max(geo.terrain_height(rx, rz), gy) + 0.8 + 14.0 * math.sin(t * math.pi)
                r_pts.append([rx, ry, rz])
            r_arr = np.array(r_pts, dtype=np.float64)
            add_road_strip(scene, "Highway_Interchanges", "road_highway", r_arr, width=11.0, add_guardrails=True)
            for k in range(0, len(r_arr), 4):
                p = r_arr[k]
                b_pier.add_cylinder(p[0], p[1] - 20.0, p[1] - 0.8, p[2], 1.15, 0.95, segs=10)

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_highway_cobra",
                                   ("prop_billboard", "prop_traffic_light", "flora_palm_0"), seed=101)
    return scene


def build_infra_02_pacific_express(tpl: TemplateCache) -> GLBSceneBuilder:
    """Pacific Heights Coastal Expressway, Industrial Freight Highway & Cloverleaf Interchanges."""
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    anchors = []

    corridors = [
        [(3900.0,  z) for z in np.linspace(-13500.0, 12800.0, 220)],
        [(11700.0, z) for z in np.linspace(-13500.0, 12800.0, 220)],
        [(x,  1950.0) for x in np.linspace(1550.0,  18000.0, 150)],
        [(x, -5850.0) for x in np.linspace(1450.0,  18000.0, 150)],
        [(x,  7800.0) for x in np.linspace(1650.0,  18000.0, 150)],
        [(x, 12600.0) for x in np.linspace(2200.0,  18200.0, 150)],  # Scenic Pacific Coast Highway
    ]
    b_pier = scene.buf("Highway_Viaducts", "concrete_viaduct")
    b_gantry = scene.buf("Highway_Signage", "metal_galvanized")
    b_sign = scene.buf("Highway_Signage", "emit_cyan_neon")

    for ci, line in enumerate(corridors):
        elev = 7.5 if ci in (0, 2) else 0.42
        pts = [[x, max(geo.terrain_height(x, z) + elev, 6.0 if elev > 2 else geo.terrain_height(x, z) + 0.42), z] for x, z in line]
        pts_arr = np.array(pts, dtype=np.float64)
        add_road_strip(scene, "Highway_Roadway", "road_highway", pts_arr, width=24.0, add_guardrails=True)
        for k in range(0, len(pts_arr), 2):
            p = pts_arr[k]
            p_next = pts_arr[min(k + 1, len(pts_arr) - 1)]
            yaw = math.atan2(p_next[0] - p[0], p_next[2] - p[2])
            if elev > 2.0:
                b_pier.add_box(p[0], p[1] - 1.1, p[2], 24.4, 1.8, 3.2, yaw=yaw)
                b_pier.add_cylinder(p[0], p[1] - 16.0, p[1] - 1.5, p[2], 1.5, 1.3, segs=12)
            if k % 2 == 0 and scene.estimated_bin_bytes() < TARGET_MAX_BYTES - 500_000:
                tpl.place(scene, "Streetlights_3k", "lamp_avenue_double" if ci == 5 else "lamp_highway_cobra",
                          p[0], p[1] + 0.85, p[2], yaw=yaw)
            anchors.append((float(p[0]), float(p[1]), float(p[2]), yaw))
            if k % 15 == 7:
                nx, nz = -math.cos(yaw), math.sin(yaw)
                for sgn in (-13.2, 13.2):
                    b_gantry.add_cylinder(p[0] + nx * sgn, p[1] - 1.0, p[1] + 8.5, p[2] + nz * sgn, 0.42, 0.36, segs=10)
                b_gantry.add_box(p[0], p[1] + 8.2, p[2], 27.2, 0.85, 0.85, yaw=yaw)
                b_sign.add_box(p[0], p[1] + 7.9, p[2], 14.5, 2.4, 0.25, yaw=yaw)

    # Cloverleaf interchanges + Pacific Coast Palm Roundabout
    for ix, iz in [(3900.0, 1950.0), (11700.0, 7800.0)]:
        gy = geo.terrain_height(ix, iz)
        for quad in range(4):
            a0 = quad * math.pi * 0.5
            r_pts = []
            for s in range(22):
                t = s / 21.0
                ang = a0 + t * math.pi * 1.45
                rx = ix + 138.0 * math.cos(ang) + (105.0 if quad in (0, 3) else -105.0)
                rz = iz + 138.0 * math.sin(ang) + (105.0 if quad in (0, 1) else -105.0)
                ry = max(geo.terrain_height(rx, rz), gy) + 0.8 + 13.0 * math.sin(t * math.pi)
                r_pts.append([rx, ry, rz])
            add_road_strip(scene, "Highway_Interchanges", "road_highway", np.array(r_pts), width=11.0, add_guardrails=True)

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_highway_cobra",
                                   ("flora_palm_0", "flora_palm_1", "prop_billboard"), seed=102)
    return scene


def build_infra_03_mountain_tunnels(tpl: TemplateCache) -> GLBSceneBuilder:
    """Northern Mountain Canyon Touge Highway + 4 Sculpted Illuminated Tunnels + Retaining Walls & Canyon Pine Groves."""
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    anchors = []

    xs = np.linspace(-18400.0, 18400.0, 480)
    zs = -14200.0 + 1100.0 * np.sin(xs / 4200.0)
    ys = geo.terrain_height_vec(xs, zs) + 0.45
    # Smooth road profile over ridges (where terrain rises above road -> tunnel!)
    smooth_ys = np.convolve(np.pad(ys, 12, mode="edge"), np.ones(25) / 25.0, mode="valid")
    pts = np.column_stack([xs, smooth_ys, zs])
    add_road_strip(scene, "Mountain_Canyon_Highway", "road_highway", pts, width=18.0, add_guardrails=True)

    # 4 Illuminated Concrete Rock Tunnels along the Mountain Pass!
    tunnel_spans = [(55, 95), (170, 215), (280, 325), (385, 425)]
    b_tun = scene.buf("Mountain_Tunnels", "concrete_viaduct")
    b_light = scene.buf("Mountain_Tunnel_Lights", "emit_warm_sodium")
    b_port = scene.buf("Mountain_Tunnels", "concrete_clean")

    for i0, i1 in tunnel_spans:
        for k in range(i0, i1):
            p0, p1 = pts[k], pts[k + 1]
            dx, dz = p1[0] - p0[0], p1[2] - p0[2]
            L = math.hypot(dx, dz) + 0.5
            yaw = math.atan2(dx, dz)
            mx, my, mz = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]), 0.5 * (p0[2] + p1[2])
            nx, nz = -math.cos(yaw), math.sin(yaw)
            # Arched tunnel walls + ribbed concrete ceiling vault
            for sgn in (-1.0, 1.0):
                b_tun.add_box(mx + nx * sgn * 10.2, my + 4.2, mz + nz * sgn * 10.2, 1.4, 8.8, L, yaw=yaw)
                # Angled upper haunch
                b_tun.add_box(mx + nx * sgn * 7.8, my + 8.6, mz + nz * sgn * 7.8, 4.8, 1.2, L, yaw=yaw)
            b_tun.add_box(mx, my + 9.4, mz, 14.0, 1.4, L, yaw=yaw)
            # Glowing sodium tunnel ceiling light strips + emergency amber wall reflectors
            b_light.add_box(mx, my + 8.55, mz, 1.6, 0.25, L * 0.65, yaw=yaw)
            for sgn in (-1.0, 1.0):
                b_light.add_box(mx + nx * sgn * 9.3, my + 1.35, mz + nz * sgn * 9.3, 0.16, 0.24, 1.4, yaw=yaw)
        # Sculpted monolithic tunnel portals at entrance & exit
        for pe in (pts[i0], pts[i1]):
            b_port.add_box(pe[0], pe[1] + 6.5, pe[2], 24.5, 13.5, 3.8)
            b_light.add_box(pe[0], pe[1] + 10.6, pe[2], 14.0, 0.45, 4.1)

    for k in range(0, len(pts), 2):
        p = pts[k]
        p1 = pts[min(k + 1, len(pts) - 1)]
        yaw = math.atan2(p1[0] - p[0], p1[2] - p[2])
        if k % 3 == 0:
            tpl.place(scene, "Streetlights_3k", "lamp_highway_cobra", p[0], p[1] + 0.5, p[2], yaw=yaw)
        anchors.append((float(p[0]), float(p[1]), float(p[2]), yaw))

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_highway_cobra",
                                   ("flora_mountain_pine", "flora_mountain_pine", "prop_billboard"), seed=103)
    return scene


def build_infra_04_ventura_bay_suspension(tpl: TemplateCache) -> GLBSceneBuilder:
    """
    MONUMENTAL VENTURA BAY SUSPENSION BRIDGE (Connecting City 1 Ventura Metropolis & City 2 Pacific Heights!)
    Location: Z = +1950.0, X = -1750 .. +1750 (3,500 m total span, 1,400 m main central span, twin 188 m towers!)
    """
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    z0 = 1950.0
    x_start, x_end = -1750.0, 1750.0
    tower_xs = [-700.0, 700.0]
    deck_y = 46.0
    tower_top_y = 194.0

    # Smooth arched bridge roadway profile rising from shores (y ~ 15m) to 46m ship clearance over center bay
    xs = np.linspace(x_start, x_end, 141)
    ys = 15.0 + (deck_y - 15.0) * np.sin(np.linspace(0, math.pi, 141)) ** 0.72
    pts = np.column_stack([xs, ys, np.full_like(xs, z0)])
    add_road_strip(scene, "Bridge_Deck_Roadway", "road_highway", pts, width=28.0, add_guardrails=True)

    b_steel = scene.buf("Bridge_Towers_And_Truss", "metal_paint_red")
    b_dark = scene.buf("Bridge_Cables_And_Deck", "metal_dark_pole")
    b_conc = scene.buf("Bridge_Foundations", "concrete_viaduct")
    b_emit_r = scene.buf("Bridge_Lighting", "emit_red_signal")
    b_emit_c = scene.buf("Bridge_Lighting", "emit_cyan_neon")
    b_emit_w = scene.buf("Bridge_Lighting", "emit_warm_sodium")

    # Double-deck steel truss underside + diagonal web struts + glowing cyan under-deck strip
    for k in range(len(xs) - 1):
        mx = 0.5 * (xs[k] + xs[k + 1])
        my = 0.5 * (ys[k] + ys[k + 1])
        seg_l = xs[k + 1] - xs[k]
        b_dark.add_box(mx, my - 3.6, z0, seg_l + 0.2, 6.2, 26.8)
        for sz in (-14.2, 14.2):
            b_steel.add_box(mx, my - 3.6, z0 + sz, seg_l + 0.2, 0.85, 0.85)
            b_steel.add_box(mx, my - 6.8, z0 + sz, seg_l + 0.2, 0.85, 0.85)
            b_steel.add_box(mx, my - 3.6, z0 + sz, 0.75, 6.6, 0.75)
            b_emit_c.add_box(mx, my - 0.65, z0 + sz * 1.02, seg_l * 0.85, 0.32, 0.22)

    # TWIN 188m ART-DECO SUSPENSION TOWERS (anchored into deep concrete seabed caissons)
    for tx in tower_xs:
        # Concrete seabed caisson pier
        b_conc.add_box(tx, 2.0, z0, 22.0, 44.0, 44.0)
        for sz in (-16.2, 16.2):
            # Stepped twin vertical steel tower legs
            b_steel.add_box(tx, 48.0,  z0 + sz, 8.2, 92.0, 6.2)
            b_steel.add_box(tx, 118.0, z0 + sz, 6.6, 56.0, 5.2)
            b_steel.add_box(tx, 168.0, z0 + sz, 5.2, 48.0, 4.2)
            # Crown finial & glowing red aviation beacon
            b_steel.add_box(tx, 196.0, z0 + sz, 6.0, 5.5, 5.0)
            b_emit_r.add_box(tx, 200.5, z0 + sz, 2.2, 2.2, 2.2)
        # 5 Horizontal Art-Deco Portal Cross-Struts + X-Bracing between legs
        for hy in (24.0, 68.0, 108.0, 148.0, 186.0):
            b_steel.add_box(tx, hy, z0, 5.4, 5.2, 32.5)
            b_emit_w.add_box(tx, hy + 2.8, z0, 5.8, 0.45, 29.0)

    # Parabolic Main Suspension Cables + 140 Vertical Suspender Ropes + Glowing Cable Necklace Lights!
    def main_cable_y(x_val: float) -> float:
        if -700.0 <= x_val <= 700.0:
            u = x_val / 700.0
            return 54.0 + (tower_top_y - 54.0) * (u * u)
        elif x_val < -700.0:
            u = (x_val + 700.0) / (-1050.0)
            return tower_top_y * (1.0 - u) ** 1.35 + 16.0 * (1.0 - (1.0 - u) ** 1.35)
        else:
            u = (x_val - 700.0) / 1050.0
            return tower_top_y * (1.0 - u) ** 1.35 + 16.0 * (1.0 - (1.0 - u) ** 1.35)

    cable_xs = np.linspace(x_start, x_end, 141)
    for sz in (-15.5, 15.5):
        for k in range(len(cable_xs) - 1):
            x0, x1 = float(cable_xs[k]), float(cable_xs[k + 1])
            cy0, cy1 = main_cable_y(x0), main_cable_y(x1)
            mx, my = 0.5 * (x0 + x1), 0.5 * (cy0 + cy1)
            seg_len = math.hypot(x1 - x0, cy1 - cy0)
            b_dark.add_box(mx, my, z0 + sz, seg_len + 0.5, 1.35, 1.35)
            # Glowing iconic Ventura Bay necklace beacon every 25m along the main cable!
            b_emit_w.add_box(mx, my + 0.95, z0 + sz, 0.75, 0.75, 0.75)
            # Vertical suspender cable down to deck
            dy_deck = float(ys[k])
            if cy0 > dy_deck + 3.0:
                b_dark.add_cylinder(x0, dy_deck, cy0, z0 + sz, 0.16, 0.16, segs=8)

    # Approach Piers + Toll Plazas on both shores + Dense 3,000-triangle Bridge Streetlights!
    anchors = []
    for k in range(0, len(xs), 2):
        bx, by = float(xs[k]), float(ys[k])
        if abs(bx) > 740.0 and k % 6 == 0:
            b_conc.add_cylinder(bx, -22.0, by - 2.0, z0 - 9.0, 2.2, 1.8, segs=12)
            b_conc.add_cylinder(bx, -22.0, by - 2.0, z0 + 9.0, 2.2, 1.8, segs=12)
        tpl.place(scene, "Streetlights_3k", "lamp_avenue_double", bx, by + 0.4, z0, yaw=math.pi * 0.5)
        anchors.append((bx, by + 0.4, z0 - 12.5, 0.0))
        anchors.append((bx, by + 0.4, z0 + 12.5, math.pi))

    # Shore Toll Plazas (West Ventura Toll & East Pacific Toll)
    for tx_toll in (-1720.0, 1720.0):
        ty = geo.terrain_height(tx_toll, z0)
        b_conc.add_box(tx_toll, ty + 6.8, z0, 14.0, 2.4, 38.0)
        b_emit_c.add_box(tx_toll, ty + 6.8, z0, 14.4, 0.55, 38.4)
        for tz in np.linspace(z0 - 15.0, z0 + 15.0, 7):
            b_conc.add_box(tx_toll, ty + 2.8, float(tz), 9.0, 5.6, 1.8)

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_highway_cobra",
                                   ("lamp_avenue_double", "prop_billboard"), seed=104)
    return scene


def build_infra_05_pacific_harbor_cablestayed(tpl: TemplateCache) -> GLBSceneBuilder:
    """MONUMENTAL PACIFIC HARBOR CABLE-STAYED BRIDGE (Z = +7800, 2.9 km span, twin 165m Diamond Pylons!)."""
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    z0 = 7800.0
    xs = np.linspace(-1550.0, 1650.0, 129)
    ys = 12.0 + 36.0 * np.sin(np.linspace(0, math.pi, 129)) ** 0.72
    pts = np.column_stack([xs, ys, np.full_like(xs, z0)])
    add_road_strip(scene, "CableStayed_Deck", "road_highway", pts, width=26.0, add_guardrails=True)

    b_conc = scene.buf("Bridge_Diamond_Pylons", "concrete_clean")
    b_steel = scene.buf("Bridge_Stay_Cables", "metal_galvanized")
    b_emit_c = scene.buf("Bridge_Lighting", "emit_cyan_neon")
    b_emit_r = scene.buf("Bridge_Lighting", "emit_red_signal")

    # Twin 165m Modern Diamond Pylons at x = -480 and x = +580 + Fan-Harp Stay Cables!
    for px in (-480.0, 580.0):
        b_conc.add_box(px, 0.0, z0, 20.0, 42.0, 38.0)
        for sz in (-15.0, 15.0):
            b_conc.add_box(px, 42.0, z0 + sz, 6.2, 84.0, 5.2)
            # Inward sloping diamond upper arms converging at apex (y = 165m)
            for s in range(14):
                t = s / 13.0
                sy = 84.0 + t * 80.0
                cz = z0 + sz * (1.0 - 0.85 * t)
                b_conc.add_box(px, sy, cz, 5.4 - 1.4 * t, 7.2, 4.4 - 1.0 * t)
        b_conc.add_box(px, 168.0, z0, 5.8, 12.0, 5.8)
        b_emit_r.add_box(px, 176.0, z0, 2.2, 2.2, 2.2)
        b_emit_c.add_box(px, 84.0, z0, 6.6, 1.2, 31.0)
        # 28 pairs of gleaming steel stay cables radiating from pylon apex to deck!
        for ci in range(1, 22):
            for dir_x in (-1.0, 1.0):
                dx_span = dir_x * ci * 23.0
                x_anc = px + dx_span
                if x_anc < -1500.0 or x_anc > 1600.0:
                    continue
                k_near = int(np.argmin(np.abs(xs - x_anc)))
                y_anc = float(ys[k_near])
                y_top = 112.0 + ci * 2.4
                for sz in (-13.5, 13.5):
                    # Subdivide stay cable into 6 rigid visual segments
                    for s in range(6):
                        t0, t1 = s / 6.0, (s + 1) / 6.0
                        cx = px + dx_span * 0.5 * (t0 + t1)
                        cy = y_top + (y_anc - y_top) * 0.5 * (t0 + t1)
                        cz = z0 + sz * (0.2 + 0.8 * 0.5 * (t0 + t1))
                        b_steel.add_box(cx, cy, cz, abs(dx_span) / 6.0 + 0.5, 0.35, 0.35)

    anchors = []
    for k in range(0, len(xs), 2):
        bx, by = float(xs[k]), float(ys[k])
        b_conc.add_box(bx, by - 2.2, z0, 26.0, 3.2, 25.5)
        b_emit_c.add_box(bx, by - 0.5, z0 - 13.5, 24.0, 0.25, 0.2)
        b_emit_c.add_box(bx, by - 0.5, z0 + 13.5, 24.0, 0.25, 0.2)
        tpl.place(scene, "Streetlights_3k", "lamp_highway_cobra", bx, by + 0.4, z0 - 12.2, yaw=0.0)
        tpl.place(scene, "Streetlights_3k", "lamp_highway_cobra", bx, by + 0.4, z0 + 12.2, yaw=math.pi)
        anchors.append((bx, by + 0.4, z0, math.pi * 0.5))

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_avenue_double",
                                   ("lamp_industrial", "prop_billboard"), seed=105)
    return scene


def build_infra_06_northern_viaduct(tpl: TemplateCache) -> GLBSceneBuilder:
    """Northern Bay Concrete Arch Expressway Viaduct (Z = -5850) + Canyon Gorge Bridges."""
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    z0 = -5850.0
    xs = np.linspace(-2200.0, 2400.0, 140)
    ys = 20.0 + 18.0 * np.sin(np.linspace(0, math.pi, 140)) ** 0.7
    pts = np.column_stack([xs, ys, np.full_like(xs, z0)])
    add_road_strip(scene, "NorthBay_Viaduct", "road_highway", pts, width=24.0, add_guardrails=True)

    b_conc = scene.buf("Viaduct_Arches", "concrete_viaduct")
    b_emit = scene.buf("Viaduct_Lights", "emit_warm_sodium")
    anchors = []

    for k in range(0, len(xs), 4):
        bx, by = float(xs[k]), float(ys[k])
        b_conc.add_box(bx, by - 2.0, z0, 36.0, 2.8, 23.5)
        b_conc.add_cylinder(bx, -18.0, by - 2.0, z0 - 8.5, 2.2, 1.8, segs=12)
        b_conc.add_cylinder(bx, -18.0, by - 2.0, z0 + 8.5, 2.2, 1.8, segs=12)
        b_emit.add_box(bx, by - 0.6, z0 - 12.2, 30.0, 0.25, 0.2)
        b_emit.add_box(bx, by - 0.6, z0 + 12.2, 30.0, 0.25, 0.2)
        tpl.place(scene, "Streetlights_3k", "lamp_avenue_double", bx, by + 0.4, z0, yaw=math.pi * 0.5)
        anchors.append((bx, by + 0.4, z0, 0.0))

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_highway_cobra",
                                   ("flora_mountain_pine", "lamp_residential"), seed=106)
    return scene


def build_infra_elevated_rail_chunk(tpl: TemplateCache, chunk_idx: int, total_chunks: int = 7) -> GLBSceneBuilder:
    """
    42.65 km Continuous Elevated Railway Network split cleanly into 7 modular GLB segments (< 92 MB each)!
    Every segment shares exact world origin (0,0,0) and connects seamlessly end-to-end.
    """
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    path = geo.sample_elevated_rail_path(20.0)
    n = len(path)
    i0 = (n * chunk_idx) // total_chunks
    i1 = (n * (chunk_idx + 1)) // total_chunks
    anchors = []

    for i in range(i0, i1):
        x, y, z, tx, tz = path[i]
        yaw = math.atan2(tx, tz)
        tpl.place(scene, "Elevated_Rail_Viaduct", "rail_track_20m", float(x), float(y), float(z), yaw=yaw)
        if i % 2 == 0:
            tpl.place(scene, "Elevated_Rail_Piers", "rail_pier", float(x), float(y), float(z), yaw=yaw)
        anchors.append((float(x), float(max(geo.terrain_height(x, z), y - 12.5)), float(z), yaw))
        if scene.estimated_bin_bytes() >= TARGET_MAX_BYTES - 800_000:
            break

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_avenue_double",
                                   ("prop_traffic_light", "prop_utility_box", "prop_bus_shelter"),
                                   seed=300 + chunk_idx)
    return scene


def build_infra_09_stations_and_animated_train(tpl: TemplateCache) -> GLBSceneBuilder:
    """
    All 9 Detailed 88m Elevated Metro Stations + Animated 6-Car `Ventura Express` Elevated Train!
    Exports real glTF 2.0 keyframe animation along the complete 42.65 km loop spanning both cities!
    """
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    path = geo.sample_elevated_rail_path(30.0)
    stations = geo.get_elevated_stations()
    anchors = []

    # 1. Place all 9 Elevated Stations + ground concourse lamps, bus shelters, benches, parked cars!
    for st in stations:
        sx, sy, sz, yaw = st["x"], st["y"], st["z"], st["yaw"]
        tpl.place(scene, f"Station_{st['name'].replace(' ', '_')}", "rail_station_88m", sx, sy, sz, yaw=yaw)
        gy = geo.terrain_height(sx, sz)
        for off in (-32.0, -16.0, 0.0, 16.0, 32.0):
            lx = sx + off * math.sin(yaw) + 15.0 * math.cos(yaw)
            lz = sz + off * math.cos(yaw) - 15.0 * math.sin(yaw)
            ly = geo.terrain_height(lx, lz)
            if ly > 1.0:
                tpl.place(scene, "Streetlights_3k", "lamp_sidewalk_ped", lx, ly, lz, yaw=yaw)
                tpl.place(scene, "Urban_Props", "prop_park_bench", lx + 3.0, ly, lz + 2.0, yaw=yaw)
                anchors.append((lx, ly, lz, yaw))
        if gy > 1.0:
            tpl.place(scene, "Urban_Props", "prop_bus_shelter", sx + 18.0, gy, sz + 10.0, yaw=yaw)
            tpl.place(scene, "Urban_Props", "prop_billboard", sx - 18.0, gy, sz - 12.0, yaw=yaw)

    # 2. Build 6-Car Articulated `Ventura Express` Train at local origin (0,0,0) on node `Ventura_Express_Train_Animated`
    #    and attach real glTF 2.0 Translation + Rotation keyframe animation looping the entire 42.65 km elevated route!
    car_offsets = [-52.5, -31.5, -10.5, 10.5, 31.5, 52.5]
    for ci, cz in enumerate(car_offsets):
        is_cab = ci in (0, len(car_offsets) - 1)
        car_yaw = math.pi if ci == 0 else 0.0
        tpl.place(scene, "Ventura_Express_Train_Animated", "train_cab_car" if is_cab else "train_mid_car",
                  2.25, 0.44, cz, yaw=car_yaw)

    # Sample 240 keyframes around the entire 42.65 km loop (duration = 480 seconds ~ 320 km/h scaled or 900s real speed)
    n_kf = 240
    idxs = np.linspace(0, len(path) - 1, n_kf, dtype=int)
    times = np.linspace(0.0, 900.0, n_kf, dtype=np.float32)
    trans = np.zeros((n_kf, 3), dtype=np.float32)
    rots = np.zeros((n_kf, 4), dtype=np.float32)
    for k, pi in enumerate(idxs):
        x, y, z, tx, tz = path[pi]
        trans[k] = (x, y, z)
        yaw = math.atan2(tx, tz)
        # Quaternion around Y axis: (0, sin(yaw/2), 0, cos(yaw/2))
        rots[k] = (0.0, math.sin(yaw * 0.5), 0.0, math.cos(yaw * 0.5))
    scene.add_keyframe_animation("VenturaExpress_ElevatedLoop", "Ventura_Express_Train_Animated", times, trans, rots)
    scene.set_node_extras("Ventura_Express_Train_Animated", {
        "automobilistica_role": "elevated_train",
        "loop_length_km": 42.65,
        "station_count": len(stations),
    })

    # Place a second opposing 6-car train statically showcased entering Ventura Downtown Grand Station!
    st0 = stations[-1]
    for ci, cz in enumerate(car_offsets):
        is_cab = ci in (0, len(car_offsets) - 1)
        wx = st0["x"] + cz * math.sin(st0["yaw"]) - 2.25 * math.cos(st0["yaw"])
        wz = st0["z"] + cz * math.cos(st0["yaw"]) + 2.25 * math.sin(st0["yaw"])
        tpl.place(scene, "Ventura_Express_Train_Showcase", "train_cab_car" if is_cab else "train_mid_car",
                  wx, st0["y"] + 0.44, wz, yaw=st0["yaw"] + (math.pi if ci == 0 else 0.0))

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_avenue_double",
                                   ("prop_bus_shelter", "prop_traffic_light", "prop_car_coupe", "flora_palm_0"), seed=109)
    return scene


def _snap_to_block_center(val: float, step: float = 260.0) -> float:
    """Snaps a coordinate to the exact center of a city block (streets run at (k+0.5)*step)."""
    rel = val + geo.HALF_WORLD
    idx = round(rel / step)
    return -geo.HALF_WORLD + idx * step


def build_hero_01_ventura_skyscrapers(tpl: TemplateCache) -> GLBSceneBuilder:
    """Signature Supertall Skyscrapers & Skybridges of Ventura Downtown & Financial District (up to 340 m!)."""
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    rng = np.random.default_rng(201)
    anchors = []

    # Snap every hero skyscraper cleanly onto exact interior city block centers (zero street overlap!)
    raw_towers = [
        (-5600, -400,  58, 58, 340, "supertall_glass"),
        (-4900, -1800, 54, 50, 305, "supertall_glass"),
        (-4200, -2900, 52, 52, 290, "supertall_glass"),
        (-3600, -3400, 50, 48, 278, "supertall_glass"),
        (-6100,  800,  56, 48, 265, "modern_commercial"),
        (-5100,  1100, 48, 46, 248, "supertall_glass"),
        (-4400,  400,  50, 50, 256, "modern_commercial"),
        (-6800, -1100, 54, 46, 232, "entertainment"),
        (-3400, -2100, 48, 48, 268, "supertall_glass"),
        (-2850, -3100, 46, 46, 242, "supertall_glass"),
        (-5500, -2600, 52, 48, 275, "supertall_glass"),
        (-6400,  1750, 50, 44, 215, "modern_commercial"),
    ]
    used_blocks = set()
    hero_towers = []
    for bx, bz, bw, bd, bh, style in raw_towers:
        sx, sz = _snap_to_block_center(bx), _snap_to_block_center(bz)
        if (sx, sz) in used_blocks or geo.is_water(sx, sz, 3.0):
            continue
        used_blocks.add((sx, sz))
        hero_towers.append((sx, sz, bw, bd, bh, style))

    # Populate dense skyline cluster across Downtown & Financial blocks without touching roads
    for _ in range(95):
        sx = _snap_to_block_center(float(rng.uniform(-7500, -2300)))
        sz = _snap_to_block_center(float(rng.uniform(-4600, 2600)))
        if (sx, sz) in used_blocks or geo.is_water(sx, sz, 3.0):
            continue
        used_blocks.add((sx, sz))
        bw = float(rng.uniform(38, 56))
        bd = float(rng.uniform(36, 54))
        bh = float(rng.uniform(115, 265))
        style = "supertall_glass" if sz < -900 else ("entertainment" if sx < -6400 else "modern_commercial")
        hero_towers.append((sx, sz, bw, bd, bh, style))

    for bx, bz, bw, bd, bh, style in hero_towers:
        by = geo.terrain_height(bx, bz)
        if by < 2.0:
            continue
        add_detailed_tower(scene, bx, by, bz, bw, bd, bh, yaw=0.0, style=style, rng=rng, detail_level=2)
        anchors.append((bx + bw * 0.65, by, bz + bd * 0.65, 0.0))
        anchors.append((bx - bw * 0.65, by, bz - bd * 0.65, math.pi))

    # Elevated Glass Skybridges linking Twin Financial Towers at +85m!
    b_glass = scene.buf("Buildings_Glass", "window_interior")
    b_emit = scene.buf("Buildings_Emissive", "emit_cyan_neon")
    for sx, sz, sy in [(-5250, -1100, 95.0), (-4550, -2350, 112.0), (-5350, 750, 78.0)]:
        b_glass.add_box(sx, sy, sz, 62.0, 6.8, 7.2, yaw=0.4)
        b_emit.add_box(sx, sy - 3.6, sz, 62.0, 0.45, 7.6, yaw=0.4)

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_avenue_double",
                                   ("prop_traffic_light", "prop_billboard", "prop_bus_shelter", "flora_palm_0", "prop_car_coupe"), seed=201)
    return scene


def build_hero_02_ventura_auto_culture(tpl: TemplateCache) -> GLBSceneBuilder:
    """AUTOMOBILISTICA 1 Automotive Culture: Mega Dealerships, Car Meet Plazas, Vertical Parking Garages, Workshops & Gas Stations."""
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    rng = np.random.default_rng(202)
    anchors = []

    # 1. Mega Dealership Row & Tuning Workshops in Commercial Center & Entertainment District
    spots = [
        (-9200,  -400, "dealership"),
        (-9450,  -400, "parking_garage"),
        (-8950,   600, "gas_station"),
        (-9800,  2800, "dealership"),
        (-9200,  3400, "parking_garage"),
        (-8800,  4200, "gas_station"),
        (-6200,  2100, "parking_garage"),
        (-5400,  1600, "dealership"),
        ( 4600,  1400, "dealership"),
        ( 4950,  1400, "parking_garage"),
        ( 5200,   600, "gas_station"),
        ( 3800, -1800, "gas_station"),
    ]
    for sx, sz, kind in spots:
        sy = geo.terrain_height(sx, sz)
        if sy < 2.0:
            continue
        add_gas_station_or_workshop(scene, sx, sy, sz, yaw=0.0, kind=kind)
        # Surround each automotive venue with 3k quad floodlights & parked sports cars!
        for cx in (-28.0, 0.0, 28.0):
            for cz in (-22.0, 22.0):
                px, pz = sx + cx, sz + cz
                py = geo.terrain_height(px, pz)
                tpl.place(scene, "Streetlights_3k", "lamp_parking_flood", px, py, pz, yaw=0.0)
                anchors.append((px, py, pz, 0.0))
        for k in range(10):
            px = sx - 20.0 + (k % 5) * 9.5
            pz = sz + (18.0 if k < 5 else -18.0)
            py = geo.terrain_height(px, pz)
            tpl.place(scene, "Urban_Props", "prop_car_coupe" if k % 2 == 0 else "prop_car_sedan",
                      px, py, pz, yaw=0.25 if k < 5 else math.pi - 0.25)

    # 2. Iconic VENTURA BAY MIDNIGHT CAR MEET PLAZA (-9600, 3900) — Asphalt drift pad, floodlights, 36 cars, neon arches!
    mx, mz = -9600.0, 3900.0
    my = geo.terrain_height(mx, mz)
    scene.buf("CarMeet_Plaza", "road_urban_wet").add_box(mx, my + 0.05, mz, 140.0, 0.3, 95.0)
    scene.buf("Buildings_Emissive", "emit_magenta_neon").add_box(mx, my + 9.5, mz - 46.0, 28.0, 1.2, 0.8)
    scene.buf("Buildings_Emissive", "emit_cyan_neon").add_box(mx, my + 9.5, mz + 46.0, 28.0, 1.2, 0.8)
    for row in (-28.0, -12.0, 12.0, 28.0):
        for col_x in np.linspace(-52.0, 52.0, 12):
            tpl.place(scene, "Urban_Props", "prop_car_coupe" if int(abs(col_x)) % 2 == 0 else "prop_car_sedan",
                      mx + float(col_x), my + 0.2, mz + row, yaw=0.35 if row < 0 else math.pi - 0.35)
    for lx in np.linspace(-64.0, 64.0, 8):
        for lz in (-44.0, 44.0):
            tpl.place(scene, "Streetlights_3k", "lamp_parking_flood", mx + float(lx), my + 0.2, mz + lz, yaw=0.0)
            anchors.append((mx + float(lx), my + 0.2, mz + lz, 0.0))

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_parking_flood",
                                   ("prop_car_coupe", "prop_car_sedan", "prop_billboard", "flora_palm_0"), seed=202)
    return scene


def build_hero_03_airport_and_university(tpl: TemplateCache) -> GLBSceneBuilder:
    """Ventura International Airport (Runways, Curved Terminal, ATC Tower, Hangars) + Ventura Tech University Campus."""
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    rng = np.random.default_rng(203)
    anchors = []

    # 1. Ventura International Airport (-14200, 10200)
    ax, az = -14200.0, 10200.0
    ay = geo.terrain_height(ax, az)
    b_rwy = scene.buf("Airport_Runways", "road_highway")
    b_light_w = scene.buf("Airport_Lights", "emit_cool_led")
    b_light_c = scene.buf("Airport_Lights", "emit_cyan_neon")
    b_light_r = scene.buf("Airport_Lights", "emit_red_signal")

    # Dual 3.2 km parallel runways + illuminated edge/centerline beacons!
    for rz in (az - 380.0, az + 380.0):
        b_rwy.add_box(ax, ay + 0.18, rz, 3200.0, 0.36, 62.0)
        for rx in np.linspace(ax - 1550.0, ax + 1550.0, 64):
            b_light_w.add_box(float(rx), ay + 0.45, rz - 31.5, 0.8, 0.5, 0.8)
            b_light_w.add_box(float(rx), ay + 0.45, rz + 31.5, 0.8, 0.5, 0.8)
            b_light_c.add_box(float(rx), ay + 0.42, rz, 2.2, 0.25, 0.5)
    # Main Modern Airport Terminal + 68m ATC Control Tower + 8 Hangars
    add_detailed_tower(scene, ax, ay, az - 40.0, 260.0, 56.0, 24.0, 0.0, "supertall_glass", rng, detail_level=2)
    add_detailed_tower(scene, ax + 220.0, ay, az - 95.0, 16.0, 16.0, 68.0, 0.0, "supertall_glass", rng, detail_level=2)
    b_light_r.add_box(ax + 220.0, ay + 74.0, az - 95.0, 3.0, 3.0, 3.0)
    for hi in range(8):
        hx = ax - 900.0 + hi * 145.0
        hz = az + 650.0
        add_industrial_warehouse(scene, hx, ay, hz, 74.0, 52.0, 19.0, 0.0, rng)
        anchors.append((hx, ay, hz - 38.0, 0.0))

    # 2. Ventura Tech University Campus (-14000, 4200)
    ux, uz = -14000.0, 4200.0
    for bx, bz, bw, bd, bh in [
        (ux, uz, 75, 55, 34), (ux - 140, uz - 110, 62, 34, 24), (ux + 140, uz - 110, 62, 34, 24),
        (ux - 140, uz + 110, 62, 34, 26), (ux + 140, uz + 110, 62, 34, 26), (ux, uz + 240, 110, 72, 22),
    ]:
        by = geo.terrain_height(bx, bz)
        add_detailed_tower(scene, bx, by, bz, bw, bd, bh, 0.0, "luxury_condo", rng, detail_level=2)
        anchors.append((bx + bw * 0.6, by, bz, 0.0))

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_parking_flood",
                                   ("lamp_sidewalk_ped", "flora_urban_tree", "flora_palm_0", "prop_bus_shelter"), seed=203)
    return scene


def build_hero_04_pacific_downtown_luxury(tpl: TemplateCache) -> GLBSceneBuilder:
    """Pacific Heights Signature Coastal Skyline, Luxury Cliffside Hotels & Private Marina Yacht Piers."""
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    rng = np.random.default_rng(204)
    anchors = []

    # 45 Signature Pacific Heights Towers (Champagne Luxury + Azure Glass Skyline!)
    for i in range(45):
        bx = float(rng.uniform(2200, 7400))
        bz = float(rng.uniform(-6800, 3200))
        if geo.is_water(bx, bz, 3.0):
            continue
        by = geo.terrain_height(bx, bz)
        bw = float(rng.uniform(30, 52))
        bd = float(rng.uniform(28, 46))
        bh = float(rng.uniform(95, 295) if bz > -3000 else rng.uniform(35, 135))
        style = "supertall_glass" if (bz > -2500 and i % 2 == 0) else "luxury_condo"
        add_detailed_tower(scene, bx, by, bz, bw, bd, bh, yaw=0.0, style=style, rng=rng, detail_level=3)
        anchors.append((bx + bw * 0.6, by, bz, 0.0))

    # Pacific Marina Boardwalk & Illuminated Yacht Piers jutting into Ventura Bay!
    b_wood = scene.buf("Marina_Piers", "wood_bench")
    b_conc = scene.buf("Marina_Piers", "concrete_clean")
    b_emit = scene.buf("Marina_Lights", "emit_cyan_neon")
    for pz in np.linspace(-2600.0, -400.0, 8):
        px = float(geo.bay_center_x(pz) + geo.bay_half_width(pz) - 60.0)
        b_conc.add_box(px + 40.0, 1.5, float(pz), 110.0, 3.0, 9.0)
        b_wood.add_box(px - 60.0, 1.4, float(pz), 140.0, 0.6, 5.5)
        b_emit.add_box(px - 60.0, 1.8, float(pz) - 2.8, 138.0, 0.25, 0.2)
        anchors.append((px + 30.0, 3.0, float(pz), 0.0))

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_sidewalk_ped",
                                   ("lamp_avenue_double", "flora_palm_0", "flora_palm_1", "prop_park_bench"), seed=204)
    return scene


def build_hero_05_pacific_harbor_industrial(tpl: TemplateCache) -> GLBSceneBuilder:
    """Pacific Mega Container Port (24 STS Gantry Cranes, 1,200+ Shipping Containers, Cargo Ships & Oil Refinery)."""
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    rng = np.random.default_rng(205)
    anchors = []

    # 1. 24 Towering 48m STS Container Gantry Cranes lined along Pacific Harbor Wharf!
    for ci in range(24):
        cz = 3700.0 + ci * 225.0
        cx = float(geo.bay_center_x(cz) + geo.bay_half_width(cz) + 120.0)
        cy = max(geo.terrain_height(cx, cz), 4.5)
        tpl.place(scene, "Harbor_STS_Cranes", "hero_harbor_crane", cx, cy, cz, yaw=math.pi)
        anchors.append((cx + 35.0, cy, cz, 0.0))

    # 2. 1,400+ Stacked Multicolored 40-ft Shipping Containers in Harbor Yards
    cont_mats = ["metal_paint_red", "metal_paint_blue", "metal_paint_yellow", "metal_corrugated", "metal_rust"]
    buckets_c = {m: ([], []) for m in cont_mats}
    for row in range(28):
        rz = 3900.0 + row * 175.0
        base_x = float(geo.bay_center_x(rz) + geo.bay_half_width(rz) + 280.0)
        for col in range(18):
            cx = base_x + col * 16.5
            cy = max(geo.terrain_height(cx, rz), 4.5)
            stacks = int(rng.integers(1, 5))
            for st in range(stacks):
                m = cont_mats[(row + col + st) % len(cont_mats)]
                buckets_c[m][0].append([cx, cy + 1.3 + st * 2.62, rz])
                buckets_c[m][1].append([12.2, 2.58, 2.44])
    for m, (cs, ss) in buckets_c.items():
        add_boxes_batch(scene.buf("Harbor_Containers", m), cs, ss, uv_scale=0.18)

    # 3. 4 Massive Moored Container Cargo Ships along the Deep-Water Wharf!
    b_hull = scene.buf("Harbor_Ships", "metal_dark_pole")
    b_red = scene.buf("Harbor_Ships", "metal_paint_red")
    b_bridge = scene.buf("Harbor_Ships", "concrete_clean")
    b_emit = scene.buf("Harbor_Lights", "emit_warm_sodium")
    for sz in (4400.0, 5600.0, 6800.0, 8200.0):
        sx = float(geo.bay_center_x(sz) + geo.bay_half_width(sz) - 35.0)
        b_hull.add_box(sx, 6.5, sz, 34.0, 14.0, 240.0)
        b_red.add_box(sx, 0.8, sz, 35.0, 4.5, 242.0)
        b_bridge.add_box(sx, 24.0, sz - 75.0, 30.0, 24.0, 26.0)
        b_emit.add_box(sx, 33.0, sz - 61.5, 24.0, 2.2, 0.5)

    # 4. Industrial District Heavy Warehouses, Silos & Glowing Refinery Distillation Towers!
    for i in range(26):
        ix = float(rng.uniform(8600.0, 14800.0))
        iz = float(rng.uniform(-600.0, 8200.0))
        iy = geo.terrain_height(ix, iz)
        add_industrial_warehouse(scene, ix, iy, iz, float(rng.uniform(42, 78)), float(rng.uniform(28, 52)),
                                 float(rng.uniform(14, 24)), 0.0, rng)
        anchors.append((ix, iy, iz + 32.0, 0.0))

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_industrial",
                                   ("prop_utility_box", "prop_billboard", "lamp_parking_flood"), seed=205)
    return scene


def build_hero_06_streetlights_and_props(tpl: TemplateCache) -> GLBSceneBuilder:
    """Extreme Urban Core Detailing Overlay: 3,000-Tri Streetlights, Cantilever Traffic Lights, Bus Shelters, Benches, Hydrants, Billboards."""
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    rng = np.random.default_rng(206)
    anchors = []

    # High-density avenue intersections across BOTH Ventura Metropolis & Pacific Heights!
    boulevards_x = [-11700, -9750, -7800, -5850, -3900, 2900, 4850, 6800, 9750]
    boulevards_z = [-4500, -2500, -500, 1500, 3500, 5500, 7500, 10500]
    for bx in boulevards_x:
        for bz in boulevards_z:
            if geo.is_water(bx, bz, 2.0):
                continue
            by = geo.terrain_height(bx, bz)
            # 4-corner Cantilever Traffic Light Intersection!
            for dx, dz, yaw in [(-14, -14, 0), (14, -14, math.pi * 0.5), (14, 14, math.pi), (-14, 14, -math.pi * 0.5)]:
                tpl.place(scene, "Urban_TrafficLights", "prop_traffic_light", bx + dx, by, bz + dz, yaw=yaw)
            # Corner Bus Shelter, Hydrant, Bench, Trash Bin, Utility Cabinet, Billboard
            tpl.place(scene, "Urban_Props", "prop_bus_shelter",  bx + 22, by, bz + 14, yaw=0.0)
            tpl.place(scene, "Urban_Props", "prop_fire_hydrant", bx - 16, by, bz + 16, yaw=0.0)
            tpl.place(scene, "Urban_Props", "prop_park_bench",   bx + 18, by, bz - 16, yaw=0.0)
            tpl.place(scene, "Urban_Props", "prop_trash_bin",    bx + 21, by, bz - 16, yaw=0.0)
            tpl.place(scene, "Urban_Props", "prop_utility_box",  bx - 22, by, bz - 18, yaw=0.0)
            tpl.place(scene, "Urban_Props", "prop_billboard",    bx + 32, by, bz + 32, yaw=0.78)
            anchors.append((float(bx), by, float(bz), 0.0))

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_avenue_double",
                                   ("lamp_residential", "lamp_sidewalk_ped", "prop_traffic_light", "prop_car_coupe"), seed=206)
    return scene


def build_hero_07_landmarks_and_flora(tpl: TemplateCache) -> GLBSceneBuilder:
    """Ventura Night Observatory Overlook, Pacific Point Lighthouse, Santa Ventura Ocean Pier & California Palm Boulevards."""
    scene = GLBSceneBuilder()
    register_pbr_materials(scene, include_terrain=False)
    rng = np.random.default_rng(207)
    anchors = []

    # 1. Iconic VENTURA NIGHT OBSERVATORY OVERLOOK (-9800, -7600, high hill overlooking BOTH glowing megacities!)
    ox, oz = -9800.0, -7600.0
    oy = geo.terrain_height(ox, oz)
    b_conc = scene.buf("Landmarks_Structure", "concrete_clean")
    b_emit_c = scene.buf("Landmarks_Lights", "emit_cyan_neon")
    b_emit_w = scene.buf("Landmarks_Lights", "emit_warm_sodium")
    # Grand circular observation plaza + twin domed observatory buildings
    b_conc.add_cylinder(ox, oy - 8.0, oy + 1.2, oz, 55.0, 55.0, segs=32)
    b_conc.add_box(ox, oy + 8.0, oz - 22.0, 58.0, 14.0, 26.0)
    b_conc.add_cylinder(ox, oy + 15.0, oy + 26.0, oz - 22.0, 14.0, 4.0, segs=24)
    b_emit_c.add_cylinder(ox, oy + 14.8, oy + 15.6, oz - 22.0, 14.5, 14.5, segs=24)
    for ang in np.linspace(0, 2 * math.pi, 16, endpoint=False):
        px, pz = ox + 48.0 * math.cos(ang), oz + 48.0 * math.sin(ang)
        tpl.place(scene, "Streetlights_3k", "lamp_sidewalk_ped", px, oy + 1.2, pz, yaw=float(ang))
        anchors.append((px, oy + 1.2, pz, float(ang)))

    # 2. SANTA VENTURA OCEAN PIER (11800, 13800) jutting 480m into Pacific Ocean!
    px0, pz0 = 11800.0, 13500.0
    b_wood = scene.buf("Santa_Ventura_Pier", "wood_bench")
    b_wood.add_box(px0, 5.2, pz0 + 240.0, 26.0, 0.9, 480.0)
    for pz in np.linspace(pz0, pz0 + 470.0, 28):
        b_conc.add_cylinder(px0 - 11.0, -14.0, 5.0, float(pz), 0.75, 0.65, segs=10)
        b_conc.add_cylinder(px0 + 11.0, -14.0, 5.0, float(pz), 0.75, 0.65, segs=10)
        tpl.place(scene, "Streetlights_3k", "lamp_sidewalk_ped", px0 - 11.2, 5.65, float(pz), yaw=0.0)
        tpl.place(scene, "Streetlights_3k", "lamp_sidewalk_ped", px0 + 11.2, 5.65, float(pz), yaw=math.pi)
        anchors.append((px0, 5.65, float(pz), 0.0))
    # Illuminated Ferris Wheel / Pavilion Silhouette at Pier End!
    b_emit_c.add_cylinder(px0, 24.0, 26.5, pz0 + 440.0, 18.0, 18.0, segs=24)
    b_emit_w.add_box(px0, 9.5, pz0 + 440.0, 24.0, 8.0, 24.0)

    # 3. PACIFIC POINT LIGHTHOUSE (-6200, 13200)
    lx, lz = -6200.0, 13200.0
    ly = max(geo.terrain_height(lx, lz), 4.0)
    b_conc.add_cylinder(lx, ly - 4.0, ly + 42.0, lz, 5.5, 3.0, segs=20)
    b_emit_w.add_cylinder(lx, ly + 42.0, ly + 47.0, lz, 3.2, 3.2, segs=16)

    # 4. Iconic California Fan Palm Coastal Promenade along Pacific Coast Highway + Bayshore!
    for wx in np.linspace(-16500.0, 17500.0, 260):
        wz = 12550.0
        wy = geo.terrain_height(wx, wz)
        if wy > 2.0:
            tpl.place(scene, "Vegetation_Flora", "flora_palm_0" if int(abs(wx)) % 2 == 0 else "flora_palm_1",
                      float(wx), wy, wz - 16.0, yaw=float(rng.uniform(0, 6.28)))
            tpl.place(scene, "Vegetation_Flora", "flora_palm_1" if int(abs(wx)) % 2 == 0 else "flora_palm_0",
                      float(wx), wy, wz + 16.0, yaw=float(rng.uniform(0, 6.28)))
            anchors.append((float(wx), wy, wz, 0.0))

    enrich_with_3k_lamps_and_props(scene, tpl, anchors, "lamp_avenue_double",
                                   ("flora_palm_0", "flora_palm_1", "flora_urban_tree", "flora_mountain_pine"), seed=207)
    return scene


HERO_SPECS = [
    ("infra_01_highway_ventura_ring.glb",              lambda t: build_infra_01_ventura_ring(t)),
    ("infra_02_highway_pacific_express.glb",           lambda t: build_infra_02_pacific_express(t)),
    ("infra_03_highway_mountain_tunnels.glb",          lambda t: build_infra_03_mountain_tunnels(t)),
    ("infra_04_bridge_ventura_bay_suspension.glb",     lambda t: build_infra_04_ventura_bay_suspension(t)),
    ("infra_05_bridge_pacific_harbor_cablestayed.glb", lambda t: build_infra_05_pacific_harbor_cablestayed(t)),
    ("infra_06_bridge_northern_bay_viaduct.glb",       lambda t: build_infra_06_northern_viaduct(t)),
    ("infra_07_elevated_rail_part01_financial.glb",    lambda t: build_infra_elevated_rail_chunk(t, 0, 7)),
    ("infra_07_elevated_rail_part02_bay_crossing.glb", lambda t: build_infra_elevated_rail_chunk(t, 1, 7)),
    ("infra_07_elevated_rail_part03_pacific_core.glb", lambda t: build_infra_elevated_rail_chunk(t, 2, 7)),
    ("infra_07_elevated_rail_part04_harbor_line.glb",  lambda t: build_infra_elevated_rail_chunk(t, 3, 7)),
    ("infra_07_elevated_rail_part05_old_town.glb",     lambda t: build_infra_elevated_rail_chunk(t, 4, 7)),
    ("infra_07_elevated_rail_part06_entertainment.glb",lambda t: build_infra_elevated_rail_chunk(t, 5, 7)),
    ("infra_07_elevated_rail_part07_downtown.glb",     lambda t: build_infra_elevated_rail_chunk(t, 6, 7)),
    ("infra_09_elevated_rail_stations_and_train.glb",  lambda t: build_infra_09_stations_and_animated_train(t)),
    ("hero_01_ventura_downtown_skyscrapers.glb",       lambda t: build_hero_01_ventura_skyscrapers(t)),
    ("hero_02_ventura_auto_culture.glb",               lambda t: build_hero_02_ventura_auto_culture(t)),
    ("hero_03_ventura_airport_and_university.glb",     lambda t: build_hero_03_airport_and_university(t)),
    ("hero_04_pacific_downtown_and_luxury.glb",        lambda t: build_hero_04_pacific_downtown_luxury(t)),
    ("hero_05_pacific_harbor_and_industrial.glb",      lambda t: build_hero_05_pacific_harbor_industrial(t)),
    ("hero_06_streetlights_and_props_catalog.glb",     lambda t: build_hero_06_streetlights_and_props(t)),
    ("hero_07_vegetation_and_landmarks_catalog.glb",   lambda t: build_hero_07_landmarks_and_flora(t)),
]


def _worker(idx: int):
    fname, fn = HERO_SPECS[idx]
    out_path = OUT_DIR / fname
    tpl = TemplateCache()
    scene = fn(tpl)
    stats = scene.export(out_path)
    return stats


def main():
    results = []
    with ProcessPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(_worker, i): HERO_SPECS[i][0] for i in range(len(HERO_SPECS))}
        for fut in as_completed(futs):
            st = fut.result()
            results.append(st)
            print(f"[HERO OK] {st['file']:48s} | {st['mb']:6.2f} MB | {st['triangles']:9,d} tris | geom={st['geometry_ratio']*100:.1f}%", flush=True)

    results.sort(key=lambda r: r["file"])
    total_gb = sum(r["bytes"] for r in results) / (1024 ** 3)
    total_tris = sum(r["triangles"] for r in results)
    (OUT_DIR / "hero_modules_index.json").write_text(json.dumps(results, indent=2))
    print(f"\n=== 16 HERO & INFRASTRUCTURE MODULES DONE: {total_gb:.3f} GiB ({total_tris:,d} triangles) ===", flush=True)


if __name__ == "__main__":
    main()
