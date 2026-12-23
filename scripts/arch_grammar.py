#!/usr/bin/env python3
"""
VENTURA METROPOLITAN — AUTOMOBILISTICA 1
Etapa 4 & 5: Gramática Arquitetônica 3D Vetorizada (Zero caixas planas!).
Gera edifícios detalhados com geometria real em 3D:
  - Fachadas com pilastras/montantes (mullions), frisos horizontais (spandrels),
    janelas recuadas com profundidade, peitoris, molduras e vidro reflexivo + interior iluminado.
  - Sacadas 3D com lajes em balanço e guarda-corpos.
  - Entradas comerciais com colunas, marquises (awnings), vitrines iluminadas e letreiros neon.
  - Telhados com platibandas, unidades de ar-condicionado (HVAC), dutos metálicos,
    caixas d'água, helipontos e antenas de comunicação.
  - Tipologias completas: Arranha-céus corporativos de vidro, torres comerciais escalonadas,
    condomínios luxuosos com sacadas, prédios históricos de tijolo (Old Town), complexos neon,
    estacionamentos verticais, concessionárias automotivas, oficinas, postos 24h, galpões
    industriais, refinarias/silos e vilas costeiras/residenciais.
"""
import math
import numpy as np
from glb_packer import GLBSceneBuilder, MeshBuffer

# Unit cube template (24 verts, 36 indices) for blazingly fast vectorized multi-box batching
_UNIT_P = np.array([
    [-0.5, -0.5,  0.5], [ 0.5, -0.5,  0.5], [ 0.5,  0.5,  0.5], [-0.5,  0.5,  0.5],
    [ 0.5, -0.5, -0.5], [-0.5, -0.5, -0.5], [-0.5,  0.5, -0.5], [ 0.5,  0.5, -0.5],
    [ 0.5, -0.5,  0.5], [ 0.5, -0.5, -0.5], [ 0.5,  0.5, -0.5], [ 0.5,  0.5,  0.5],
    [-0.5, -0.5, -0.5], [-0.5, -0.5,  0.5], [-0.5,  0.5,  0.5], [-0.5,  0.5, -0.5],
    [-0.5,  0.5,  0.5], [ 0.5,  0.5,  0.5], [ 0.5,  0.5, -0.5], [-0.5,  0.5, -0.5],
    [-0.5, -0.5, -0.5], [ 0.5, -0.5, -0.5], [ 0.5, -0.5,  0.5], [-0.5, -0.5,  0.5],
], dtype=np.float32)

_UNIT_N = np.array([
    [0, 0, 1]] * 4 + [[0, 0, -1]] * 4 +
    [[1, 0, 0]] * 4 + [[-1, 0, 0]] * 4 +
    [[0, 1, 0]] * 4 + [[0, -1, 0]] * 4,
    dtype=np.float32,
)

_UNIT_IDX = np.array([
    0, 1, 2, 0, 2, 3,
    4, 5, 6, 4, 6, 7,
    8, 9, 10, 8, 10, 11,
    12, 13, 14, 12, 14, 15,
    16, 17, 18, 16, 18, 19,
    20, 21, 22, 20, 22, 23,
], dtype=np.uint32)


def add_boxes_batch(mb: MeshBuffer, centers: np.ndarray, sizes: np.ndarray, yaw: float = 0.0,
                    origin_x: float = 0.0, origin_y: float = 0.0, origin_z: float = 0.0,
                    uv_scale: float = 0.12):
    """
    Vectorized batch insertion of N local boxes rotated by `yaw` around Y and shifted to (origin_x, origin_y, origin_z).
    Generates 12 triangles * N in a single vectorized NumPy operation!
    """
    n = len(centers)
    if n == 0:
        return
    c_arr = np.asarray(centers, dtype=np.float32)
    s_arr = np.asarray(sizes, dtype=np.float32)

    # (N, 24, 3)
    pts = _UNIT_P[None, :, :] * s_arr[:, None, :] + c_arr[:, None, :]
    nrm = np.broadcast_to(_UNIT_N[None, :, :], (n, 24, 3)).copy()

    # World-proportioned UVs per face
    sx = s_arr[:, 0:1] * uv_scale
    sy = s_arr[:, 1:2] * uv_scale
    sz = s_arr[:, 2:3] * uv_scale
    uv = np.zeros((n, 24, 2), dtype=np.float32)
    # +Z and -Z faces (w=sx, h=sy)
    for base in (0, 4):
        uv[:, base + 1, 0] = sx[:, 0]
        uv[:, base + 2, 0] = sx[:, 0]
        uv[:, base + 2, 1] = sy[:, 0]
        uv[:, base + 3, 1] = sy[:, 0]
    # +X and -X faces (w=sz, h=sy)
    for base in (8, 12):
        uv[:, base + 1, 0] = sz[:, 0]
        uv[:, base + 2, 0] = sz[:, 0]
        uv[:, base + 2, 1] = sy[:, 0]
        uv[:, base + 3, 1] = sy[:, 0]
    # +Y and -Y faces (w=sx, h=sz)
    for base in (16, 20):
        uv[:, base + 1, 0] = sx[:, 0]
        uv[:, base + 2, 0] = sx[:, 0]
        uv[:, base + 2, 1] = sz[:, 0]
        uv[:, base + 3, 1] = sz[:, 0]

    if yaw != 0.0:
        cs = np.float32(math.cos(yaw))
        sn = np.float32(math.sin(yaw))
        px = pts[:, :, 0] * cs + pts[:, :, 2] * sn
        pz = -pts[:, :, 0] * sn + pts[:, :, 2] * cs
        pts[:, :, 0] = px
        pts[:, :, 2] = pz
        nx = nrm[:, :, 0] * cs + nrm[:, :, 2] * sn
        nz = -nrm[:, :, 0] * sn + nrm[:, :, 2] * cs
        nrm[:, :, 0] = nx
        nrm[:, :, 2] = nz

    pts[:, :, 0] += np.float32(origin_x)
    pts[:, :, 1] += np.float32(origin_y)
    pts[:, :, 2] += np.float32(origin_z)

    offsets = (np.arange(n, dtype=np.uint32) * 24)[:, None]
    idx = (_UNIT_IDX[None, :] + offsets).reshape(-1)
    mb.add(pts.reshape(-1, 3), nrm.reshape(-1, 3), uv.reshape(-1, 2), idx)


def add_detailed_tower(
    scene: GLBSceneBuilder,
    x: float, y: float, z: float,
    w: float, d: float, h: float,
    yaw: float,
    style: str,
    rng: np.random.Generator,
    node_struct: str = "Buildings_Structure",
    node_glass: str = "Buildings_Glass",
    node_emit: str = "Buildings_Emissive",
    node_col: str = "Collision_Buildings",
    detail_level: int = 2,
):
    """
    Constructs a true multi-layered 3D architectural building with:
      - Podium / storefront colonnade / entrance canopy / awnings
      - Recessed window bays with real 3D mullions, vertical fins, and horizontal spandrel ledges
      - Cantilevered balconies with handrails on residential/luxury/hotel towers
      - Stepped setbacks & crown on mid-rise and supertall skyscrapers
      - Rooftop parapet, HVAC chillers, exhaust ducts, elevator penthouse, antennas/spire
      - Neon / architectural accent strips & illuminated interior window surfaces
      - Simplified collision box in `Collision_Buildings`
    """
    # Select material palette by architectural style
    if style == "supertall_glass":
        mat_wall = "facade_cladding"
        mat_trim = "metal_dark_pole"
        mat_accent = "emit_cyan_neon" if rng.random() < 0.65 else "emit_cool_led"
    elif style == "modern_commercial":
        mat_wall = "facade_modern" if rng.random() < 0.55 else "facade_tiles"
        mat_trim = "concrete_clean"
        mat_accent = "emit_cyan_neon" if rng.random() < 0.5 else "emit_warm_sodium"
    elif style == "luxury_condo":
        mat_wall = "concrete_clean"
        mat_trim = "facade_tiles"
        mat_accent = "emit_warm_sodium"
    elif style == "old_town":
        mat_wall = "facade_brick"
        mat_trim = "concrete_viaduct"
        mat_accent = "emit_warm_sodium"
    elif style == "entertainment":
        mat_wall = "facade_cladding"
        mat_trim = "metal_dark_pole"
        mat_accent = "emit_magenta_neon" if rng.random() < 0.55 else "emit_cyan_neon"
    elif style == "industrial":
        mat_wall = "metal_corrugated" if rng.random() < 0.55 else "facade_factory"
        mat_trim = "metal_rust"
        mat_accent = "emit_amber_signal"
    else:  # suburban / coastal villa / university
        mat_wall = "concrete_clean" if rng.random() < 0.6 else "facade_modern"
        mat_trim = "roof_slate"
        mat_accent = "emit_warm_sodium"

    b_wall = scene.buf(node_struct, mat_wall)
    b_trim = scene.buf(node_struct, mat_trim)
    b_metal = scene.buf(node_struct, "metal_galvanized")
    b_glass = scene.buf(node_glass, "window_interior")
    b_emit = scene.buf(node_emit, mat_accent)
    b_neon = scene.buf(node_emit, "billboard_neon")
    b_col = scene.buf(node_col, "collision_proxy")

    # Foundation skirt extending 4m below ground so buildings NEVER float on sloped hills!
    wall_c, wall_s = [], []
    trim_c, trim_s = [], []
    metal_c, metal_s = [], []
    glass_c, glass_s = [], []
    emit_c, emit_s = [], []
    neon_c, neon_s = [], []

    wall_c.append([0.0, -2.0, 0.0])
    wall_s.append([w + 0.6, 4.0, d + 0.6])

    # Collision proxy (clean simplified AABB envelope)
    b_col.add_box(x, y + h * 0.5, z, w, h, d, yaw=yaw)

    # Determine tiers (podium + main shaft + optional setback crown)
    floor_h = 3.8 if h > 40 else 3.3
    tiers = []
    if h >= 95.0:
        h1 = min(14.0, h * 0.12)
        h2 = h * 0.66
        h3 = h
        tiers = [
            (0.0, h1, w, d, True),
            (h1, h2, w * 0.86, d * 0.86, False),
            (h2, h3, w * 0.64, d * 0.64, False),
        ]
    elif h >= 42.0:
        h1 = min(9.5, h * 0.18)
        h2 = h * 0.82
        tiers = [
            (0.0, h1, w, d, True),
            (h1, h2, w * 0.90, d * 0.90, False),
            (h2, h,  w * 0.74, d * 0.74, False),
        ]
    else:
        tiers = [(0.0, h, w, d, True)]

    has_balconies = style in ("luxury_condo", "old_town", "suburban") or (style == "modern_commercial" and rng.random() < 0.35)

    for t_idx, (y0, y1, tw, td, is_podium) in enumerate(tiers):
        th = y1 - y0
        if th < 2.5:
            continue
        yc = 0.5 * (y0 + y1)

        # 1. Recessed glazed interior core (windows sit 0.42m INSET behind the outer architectural grid!)
        glass_c.append([0.0, yc, 0.0])
        glass_s.append([max(tw - 0.65, 1.5), th - 0.3, max(td - 0.65, 1.5)])

        # 2. Corner structural piers (thick solid architectural corners)
        corner_w = min(2.4, tw * 0.14)
        corner_d = min(2.4, td * 0.14)
        for sx in (-1.0, 1.0):
            for sz in (-1.0, 1.0):
                wall_c.append([sx * (tw * 0.5 - corner_w * 0.5), yc, sz * (td * 0.5 - corner_d * 0.5)])
                wall_s.append([corner_w, th, corner_d])

        # 3. Real 3D Horizontal Floor Slabs / Spandrel Ledges & Window Sills
        n_floors = max(1, int(round(th / floor_h)))
        # Limit density cleanly on ultra-tall towers while keeping EVERY floor articulated in detail_level >= 2
        step_f = 1 if (detail_level >= 2 or n_floors <= 18) else 2
        for fi in range(0, n_floors + 1, step_f):
            fy = y0 + (fi / max(n_floors, 1)) * th
            ledge_h = 0.88 if fi in (0, n_floors) else 0.62
            proj = 0.32 if fi == n_floors else 0.14
            # Front/Back & Left/Right horizontal spandrel beams framing the recessed glass!
            wall_c.append([0.0, fy,  td * 0.5 + proj * 0.3])
            wall_s.append([tw + proj, ledge_h, 0.58 + proj])
            wall_c.append([0.0, fy, -td * 0.5 - proj * 0.3])
            wall_s.append([tw + proj, ledge_h, 0.58 + proj])
            wall_c.append([ tw * 0.5 + proj * 0.3, fy, 0.0])
            wall_s.append([0.58 + proj, ledge_h, td + proj])
            wall_c.append([-tw * 0.5 - proj * 0.3, fy, 0.0])
            wall_s.append([0.58 + proj, ledge_h, td + proj])

            # Real 3D Cantilevered Balconies + Guard Railings on residential / luxury / hotel floors
            if has_balconies and fi > 0 and fi < n_floors and (fi % 2 == 1 or style == "luxury_condo"):
                bal_depth = 1.45 if style == "luxury_condo" else 1.05
                # Front & Back balconies
                for sz in (-1.0, 1.0):
                    bz = sz * (td * 0.5 + bal_depth * 0.45)
                    trim_c.append([0.0, fy - 0.12, bz])
                    trim_s.append([tw * 0.72, 0.24, bal_depth])
                    # Balcony top handrail + side posts
                    metal_c.append([0.0, fy + 0.92, sz * (td * 0.5 + bal_depth * 0.90)])
                    metal_s.append([tw * 0.72, 0.09, 0.09])
                    for px in np.linspace(-tw * 0.34, tw * 0.34, 5):
                        metal_c.append([float(px), fy + 0.45, sz * (td * 0.5 + bal_depth * 0.90)])
                        metal_s.append([0.07, 0.96, 0.07])

        # 4. Real 3D Vertical Mullions / Pilasters (creates genuine shadow-casting facade relief!)
        bay_w = 3.6 if style != "old_town" else 3.0
        nx = max(2, min(14, int(round(tw / bay_w))))
        nz = max(2, min(14, int(round(td / bay_w))))
        for ix in range(1, nx):
            mx = -tw * 0.5 + tw * (ix / nx)
            for sz in (-1.0, 1.0):
                trim_c.append([mx, yc, sz * (td * 0.5 - 0.06)])
                trim_s.append([0.46, th, 0.52])
        for iz in range(1, nz):
            mz = -td * 0.5 + td * (iz / nz)
            for sx in (-1.0, 1.0):
                trim_c.append([sx * (tw * 0.5 - 0.06), yc, mz])
                trim_s.append([0.52, th, 0.46])

        # 5. Ground-Floor Entrance Canopy, Storefront Awnings, Columns & Neon Signage
        if is_podium:
            canopy_y = min(4.6, th * 0.55)
            for sz in (-1.0, 1.0):
                # Cantilevered entrance awning/marquise
                trim_c.append([0.0, canopy_y, sz * (td * 0.5 + 1.35)])
                trim_s.append([tw * 0.62, 0.36, 2.75])
                # Entrance columns
                for cx in (-tw * 0.28, tw * 0.28):
                    metal_c.append([cx, canopy_y * 0.5, sz * (td * 0.5 + 2.35)])
                    metal_s.append([0.38, canopy_y, 0.38])
                # Glowing neon shopfront sign strip on awning fascia
                emit_c.append([0.0, canopy_y + 0.32, sz * (td * 0.5 + 2.68)])
                emit_s.append([tw * 0.54, 0.28, 0.14])

        # 6. Top Parapet Wall around every tier roof + Glowing Architectural Crown Rib
        par_h = 1.45 if h > 40 else 0.95
        wall_c.append([0.0, y1 + par_h * 0.5,  td * 0.5 - 0.25])
        wall_s.append([tw, par_h, 0.50])
        wall_c.append([0.0, y1 + par_h * 0.5, -td * 0.5 + 0.25])
        wall_s.append([tw, par_h, 0.50])
        wall_c.append([ tw * 0.5 - 0.25, y1 + par_h * 0.5, 0.0])
        wall_s.append([0.50, par_h, td])
        wall_c.append([-tw * 0.5 + 0.25, y1 + par_h * 0.5, 0.0])
        wall_s.append([0.50, par_h, td])
        # Roof cap slab
        trim_c.append([0.0, y1 - 0.15, 0.0])
        trim_s.append([tw - 0.2, 0.35, td - 0.2])

        # Architectural night crown accent line (Ventura Bay signature skyline look!)
        if h >= 35.0 and (t_idx == len(tiers) - 1 or style in ("supertall_glass", "entertainment")):
            for sz in (-1.0, 1.0):
                emit_c.append([0.0, y1 + par_h + 0.12, sz * (td * 0.5 + 0.08)])
                emit_s.append([tw * 0.96, 0.32, 0.18])
            for sx in (-1.0, 1.0):
                emit_c.append([sx * (tw * 0.5 + 0.08), y1 + par_h + 0.12, 0.0])
                emit_s.append([0.18, 0.32, td * 0.96])

    # 7. Rooftop Mechanical Penthouse, HVAC Chiller Units, Ducts, Antennas / Spire & Billboards
    top_w, top_d = tiers[-1][2], tiers[-1][3]
    # Elevator bulkhead / mechanical room
    ph_w, ph_d, ph_h = top_w * 0.36, top_d * 0.36, min(6.5, max(2.8, h * 0.055))
    wall_c.append([0.0, h + ph_h * 0.5, 0.0])
    wall_s.append([ph_w, ph_h, ph_d])
    # 3-5 External HVAC units + ventilation ducts on roof
    for hi in range(4):
        hx = float(rng.uniform(-top_w * 0.32, top_w * 0.32))
        hz = float(rng.uniform(-top_d * 0.32, top_d * 0.32))
        metal_c.append([hx, h + 0.85, hz])
        metal_s.append([2.2, 1.5, 1.6])
        metal_c.append([hx + 1.3, h + 0.65, hz])
        metal_s.append([1.4, 0.55, 0.55])
    # Spire / communication mast + red aviation beacon on towers > 55m
    if h >= 55.0:
        spire_h = min(38.0, h * 0.18)
        metal_c.append([0.0, h + ph_h + spire_h * 0.5, 0.0])
        metal_s.append([0.65, spire_h, 0.65])
        metal_c.append([0.0, h + ph_h + spire_h * 0.75, 0.0])
        metal_s.append([3.2, 0.25, 0.25])
        scene.buf(node_emit, "emit_red_signal").add_box(
            x, y + h + ph_h + spire_h + 0.6, z, 0.95, 0.95, 0.95, yaw=yaw
        )
    # Neon Digital Billboard mounted on Entertainment / Commercial / Downtown facades
    if style in ("entertainment", "modern_commercial") and h >= 24.0 and rng.random() < 0.55:
        by = min(h * 0.45, 22.0)
        neon_c.append([0.0, by, td * 0.5 + 0.55])
        neon_s.append([min(tw * 0.68, 12.0), min(th * 0.28, 5.5), 0.28])

    # Commit all batches vectorized!
    add_boxes_batch(b_wall, wall_c, wall_s, yaw, x, y, z, uv_scale=0.14)
    add_boxes_batch(b_trim, trim_c, trim_s, yaw, x, y, z, uv_scale=0.18)
    add_boxes_batch(b_metal, metal_c, metal_s, yaw, x, y, z, uv_scale=0.25)
    add_boxes_batch(b_glass, glass_c, glass_s, yaw, x, y, z, uv_scale=0.055)
    add_boxes_batch(b_emit, emit_c, emit_s, yaw, x, y, z, uv_scale=0.25)
    if neon_c:
        add_boxes_batch(b_neon, neon_c, neon_s, yaw, x, y, z, uv_scale=0.08)


def add_industrial_warehouse(
    scene: GLBSceneBuilder,
    x: float, y: float, z: float,
    w: float, d: float, h: float,
    yaw: float,
    rng: np.random.Generator,
):
    """Detailed industrial warehouse / refinery hall with steel buttresses, loading bays, rooftop ducts & silos."""
    b_corr = scene.buf("Buildings_Structure", "metal_corrugated")
    b_conc = scene.buf("Buildings_Structure", "concrete_viaduct")
    b_rust = scene.buf("Buildings_Structure", "metal_rust")
    b_emit = scene.buf("Buildings_Emissive", "emit_warm_sodium")
    b_col = scene.buf("Collision_Buildings", "collision_proxy")

    b_col.add_box(x, y + h * 0.5, z, w, h, d, yaw=yaw)

    corr_c, corr_s = [[0.0, h * 0.5, 0.0]], [[w, h, d]]
    conc_c, conc_s = [[0.0, 1.2, 0.0]], [[w + 0.6, 4.4, d + 0.6]]
    rust_c, rust_s = [], []
    emit_c, emit_s = [], []

    # Sawtooth roof bays
    n_bays = max(2, int(w // 12))
    bw = w / n_bays
    for bi in range(n_bays):
        bx = -w * 0.5 + (bi + 0.5) * bw
        corr_c.append([bx, h + 1.8, 0.0])
        corr_s.append([bw * 0.86, 3.2, d * 0.98])
        # External steel buttress columns
        for sz in (-1.0, 1.0):
            rust_c.append([bx, h * 0.5, sz * (d * 0.5 + 0.35)])
            rust_s.append([0.55, h + 0.4, 0.65])
        # Loading dock canopy + glowing yellow safety light above dock
        conc_c.append([bx, 4.2, d * 0.5 + 1.4])
        conc_s.append([bw * 0.62, 0.45, 2.6])
        emit_c.append([bx, 4.65, d * 0.5 + 2.55])
        emit_s.append([1.6, 0.28, 0.18])

    # Overhead external ventilation pipes
    for pz in (-d * 0.25, d * 0.25):
        rust_c.append([0.0, h + 3.8, pz])
        rust_s.append([w * 0.85, 0.85, 0.85])

    add_boxes_batch(b_corr, corr_c, corr_s, yaw, x, y, z, uv_scale=0.12)
    add_boxes_batch(b_conc, conc_c, conc_s, yaw, x, y, z, uv_scale=0.14)
    add_boxes_batch(b_rust, rust_c, rust_s, yaw, x, y, z, uv_scale=0.18)
    add_boxes_batch(b_emit, emit_c, emit_s, yaw, x, y, z, uv_scale=0.25)

    # Optional cylindrical refinery storage silos next to warehouse
    if rng.random() < 0.55:
        for si in range(2):
            sx = x + (w * 0.5 + 5.2 + si * 7.2) * math.cos(yaw)
            sz = z - (w * 0.5 + 5.2 + si * 7.2) * math.sin(yaw)
            b_rust.add_cylinder(sx, y - 1.5, y + h * 1.15, sz, 3.1, 3.1, segs=16)


def add_gas_station_or_workshop(
    scene: GLBSceneBuilder,
    x: float, y: float, z: float,
    yaw: float,
    kind: str = "gas_station",
):
    """Ventura Bay automotive landmark: 24h Neon Gas Station, Tuning Workshop, or Vertical Parking Garage."""
    b_struct = scene.buf("Buildings_Structure", "concrete_clean")
    b_metal = scene.buf("Buildings_Structure", "metal_dark_pole")
    b_glass = scene.buf("Buildings_Glass", "window_interior")
    b_emit_c = scene.buf("Buildings_Emissive", "emit_cyan_neon")
    b_emit_r = scene.buf("Buildings_Emissive", "emit_magenta_neon")
    b_emit_w = scene.buf("Buildings_Emissive", "emit_cool_led")
    b_col = scene.buf("Collision_Buildings", "collision_proxy")

    if kind == "gas_station":
        # Concrete forecourt pad
        b_struct.add_box(x, y - 0.1, z, 32.0, 0.6, 24.0, yaw=yaw)
        # Canopy roof with bright neon fascia band (Ventura NITRO FUEL 24H)
        sc, ss = [[0.0, 5.8, -3.0]], [[22.0, 1.35, 11.5]]
        ec, es = [[0.0, 5.8, -8.85], [0.0, 5.8, 2.85]], [[22.2, 0.52, 0.18], [22.2, 0.52, 0.18]]
        wc, ws = [[0.0, 5.08, -3.0]], [[19.0, 0.14, 8.5]]
        mc, ms = [], []
        # 4 steel canopy columns + 4 fuel pump islands
        for px in (-6.5, 0.0, 6.5):
            mc.append([px, 2.9, -3.0])
            ms.append([0.65, 5.8, 0.65])
            sc.append([px, 0.25, -3.0])
            ss.append([1.8, 0.5, 6.5])
            mc.append([px, 1.45, -4.8])
            ms.append([0.95, 2.1, 0.65])
            mc.append([px, 1.45, -1.2])
            ms.append([0.95, 2.1, 0.65])
        # Convenience store / mechanic bay behind forecourt
        sc.append([0.0, 2.6, 7.5])
        ss.append([22.0, 5.2, 7.5])
        add_boxes_batch(b_struct, sc, ss, yaw, x, y, z)
        add_boxes_batch(b_metal, mc, ms, yaw, x, y, z)
        add_boxes_batch(b_glass, [[0.0, 2.4, 3.65]], [[18.5, 3.6, 0.3]], yaw, x, y, z, uv_scale=0.08)
        add_boxes_batch(b_emit_r, ec, es, yaw, x, y, z)
        add_boxes_batch(b_emit_w, wc, ws, yaw, x, y, z)
        b_col.add_box(x, y + 2.8, z, 22.0, 5.6, 18.0, yaw=yaw)

    elif kind == "parking_garage":
        # 6-Story Vertical Open-Deck Concrete Parking Garage with glowing ceiling strips & corner glass stair shaft
        w, d, floors = 38.0, 26.0, 6
        fh = 3.4
        sc, ss = [], []
        wc, ws = [], []
        mc, ms = [], []
        for fi in range(floors + 1):
            fy = fi * fh
            sc.append([0.0, fy, 0.0])
            ss.append([w, 0.48, d])
            # Low concrete perimeter guard walls (leaving open-air driving decks!)
            for sz in (-1.0, 1.0):
                sc.append([0.0, fy + 0.68, sz * (d * 0.5 - 0.2)])
                ss.append([w, 1.15, 0.36])
            for sx in (-1.0, 1.0):
                sc.append([sx * (w * 0.5 - 0.2), fy + 0.68, 0.0])
                ss.append([0.36, 1.15, d])
            if fi < floors:
                # Structural perimeter columns + interior ceiling LED light strips
                for cx in np.linspace(-w * 0.45, w * 0.45, 6):
                    for cz in (-d * 0.46, 0.0, d * 0.46):
                        sc.append([float(cx), fy + fh * 0.5, cz])
                        ss.append([0.75, fh, 0.75])
                wc.append([0.0, fy + fh - 0.32, 0.0])
                ws.append([w * 0.78, 0.14, 0.35])
        # Corner illuminated glass elevator/stair tower
        add_boxes_batch(b_glass, [[w * 0.5 + 1.8, floors * fh * 0.55, d * 0.32]], [[4.4, floors * fh * 1.12, 5.6]], yaw, x, y, z, uv_scale=0.08)
        add_boxes_batch(b_emit_c, [[w * 0.5 + 4.1, floors * fh * 0.92, d * 0.32]], [[0.22, 2.2, 4.8]], yaw, x, y, z)
        add_boxes_batch(b_struct, sc, ss, yaw, x, y, z)
        add_boxes_batch(b_emit_w, wc, ws, yaw, x, y, z)
        b_col.add_box(x, y + floors * fh * 0.5, z, w, floors * fh, d, yaw=yaw)

    elif kind == "dealership":
        # AUTOMOBILISTICA 1 Mega Glass Car Dealership & Showroom!
        w, d, h = 44.0, 28.0, 13.5
        add_boxes_batch(b_struct, [[0.0, 0.2, 0.0], [0.0, h - 0.5, 0.0], [0.0, h * 0.5, 0.0]],
                        [[w + 2.0, 0.8, d + 2.0], [w + 2.4, 1.2, d + 2.4], [w * 0.94, 0.45, d * 0.94]], yaw, x, y, z)
        add_boxes_batch(b_glass, [[0.0, h * 0.5, 0.0]], [[w - 0.5, h - 1.2, d - 0.5]], yaw, x, y, z, uv_scale=0.05)
        # Exterior steel portal fins + glowing cyan showroom roofline + rooftop AUTOMOBILISTICA sign
        mc, ms = [], []
        for fx in np.linspace(-w * 0.48, w * 0.48, 9):
            mc.append([float(fx), h * 0.5,  d * 0.5 + 0.15])
            ms.append([0.45, h, 0.65])
            mc.append([float(fx), h * 0.5, -d * 0.5 - 0.15])
            ms.append([0.45, h, 0.65])
        add_boxes_batch(b_metal, mc, ms, yaw, x, y, z)
        add_boxes_batch(b_emit_c, [[0.0, h + 0.35, d * 0.5 + 1.1], [0.0, h + 0.35, -d * 0.5 - 1.1]],
                        [[w + 2.2, 0.38, 0.22], [w + 2.2, 0.38, 0.22]], yaw, x, y, z)
        add_boxes_batch(scene.buf("Buildings_Emissive", "billboard_neon"), [[0.0, h + 3.2, d * 0.5]], [[18.0, 4.4, 0.45]], yaw, x, y, z, uv_scale=0.06)
        b_col.add_box(x, y + h * 0.5, z, w, h, d, yaw=yaw)
