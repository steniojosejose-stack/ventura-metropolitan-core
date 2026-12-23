#!/usr/bin/env python3
"""
VENTURA METROPOLITAN — AUTOMOBILISTICA 1
Etapa 4/8: Compila as texturas CC0 reais (Poly Haven & AmbientCG) em mapas
glTF 2.0 PBR otimizados (BaseColor, NormalGL, MetallicRoughness empacotado G=Rough/B=Metal)
e sintetiza sobreposições AAA de asfalto (faixas de trânsito, faixas de pedestres,
marcas de pneu, remendos, efeito asfalto molhado Ventura Bay), janelas emissivas
e placas neon/comerciais, além do mapa cartográfico 39 km x 39 km.
"""
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path("/home/antigravity/ventura_metropolitan")
PH_DIR = ROOT / "assets" / "textures" / "polyhaven"
ACG_DIR = ROOT / "assets" / "textures" / "ambientcg"
OUT_DIR = ROOT / "assets" / "textures" / "compiled"
PRINTS_DIR = ROOT / "prints"
OUT_DIR.mkdir(parents=True, exist_ok=True)
PRINTS_DIR.mkdir(parents=True, exist_ok=True)

import sys
sys.path.insert(0, str(ROOT / "scripts"))
import importlib.util
spec = importlib.util.spec_from_file_location("geo", str(ROOT / "scripts" / "02_world_geography.py"))
geo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(geo)


def find_first(folder: Path, patterns):
    if not folder.exists():
        return None
    for pat in patterns:
        matches = sorted(folder.glob(pat))
        if matches:
            return matches[0]
    return None


def resize_rgb(path: Path, size: int) -> Image.Image:
    im = Image.open(path).convert("RGB")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return im


def resize_l(path: Path, size: int) -> Image.Image:
    im = Image.open(path).convert("L")
    if im.size != (size, size):
        im = im.resize((size, size), Image.Resampling.LANCZOS)
    return im


def pack_pbr_set(name: str, src_dir: Path, size: int = 1024, metallic_val: int = 0, wet_boost: float = 0.0):
    """Packs CC0 maps into glTF-standard BaseColor, NormalGL, and MR (R=AO, G=Roughness, B=Metalness)."""
    diff = find_first(src_dir, ["*Diffuse*", "*Color*", "*diff*"])
    nrm = find_first(src_dir, ["*nor_gl*", "*NormalGL*"])
    rough = find_first(src_dir, ["*Rough*"])
    ao = find_first(src_dir, ["*AO*", "*AmbientOcclusion*"])
    metal = find_first(src_dir, ["*Metal*"])

    res = {}
    if diff:
        im = resize_rgb(diff, size)
        if wet_boost > 0.0:
            arr = np.asarray(im, dtype=np.float32) * (1.0 - 0.30 * wet_boost)
            im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        out = OUT_DIR / f"{name}_albedo.jpg"
        im.save(out, quality=86, optimize=True)
        res["albedo"] = str(out)

    if nrm:
        im = resize_rgb(nrm, size)
        out = OUT_DIR / f"{name}_normal.jpg"
        im.save(out, quality=84, optimize=True)
        res["normal"] = str(out)

    # Metallic-Roughness packed texture (R=AO, G=Roughness, B=Metallic)
    r_ch = np.asarray(resize_l(ao, size), dtype=np.float32) if ao else np.full((size, size), 255.0, dtype=np.float32)
    g_ch = np.asarray(resize_l(rough, size), dtype=np.float32) if rough else np.full((size, size), 185.0, dtype=np.float32)
    b_ch = np.asarray(resize_l(metal, size), dtype=np.float32) if metal else np.full((size, size), float(metallic_val), dtype=np.float32)

    if wet_boost > 0.0:
        # Ventura Bay wet puddle roughness modulation!
        yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
        puddle = (
            0.5
            + 0.25 * np.sin(xx * 6.28318 * 2.0 + np.cos(yy * 6.28318 * 3.0))
            + 0.25 * np.cos(yy * 6.28318 * 2.0 - np.sin(xx * 6.28318 * 4.0))
        )
        wet_mask = np.clip((puddle - 0.42) * 3.2, 0.0, 1.0) * wet_boost
        # Low roughness in wet puddles (0.06 - 0.14) for crisp Ventura neon reflections
        g_ch = g_ch * (1.0 - wet_mask) + 22.0 * wet_mask

    mr = np.stack([np.clip(r_ch, 0, 255), np.clip(g_ch, 0, 255), np.clip(b_ch, 0, 255)], axis=-1).astype(np.uint8)
    out_mr = OUT_DIR / f"{name}_mr.jpg"
    Image.fromarray(mr).save(out_mr, quality=84, optimize=True)
    res["mr"] = str(out_mr)
    return res


def build_road_asphalt_marked(name: str, src_dir: Path, style: str = "urban_new", size: int = 1024):
    """
    Overlays AAA Ventura Bay road lane markings, double yellow centerlines, dashed white lanes,
    tire rubber tracks, asphalt tar cracks/patches, and wet-asphalt reflection roughness onto
    real CC0 Poly Haven / AmbientCG asphalt!
    UV convention on roads: U in [0, 1] across road width, V repeats every 24 meters along road length.
    """
    base_res = pack_pbr_set(name + "_raw", src_dir, size=size, wet_boost=0.82 if "wet" in style or "urban" in style or "highway" in style else 0.45)
    im = Image.open(base_res["albedo"]).convert("RGB")
    arr = np.asarray(im, dtype=np.float32)

    # Darken slightly for crisp Ventura Bay night wet asphalt contrast
    if style == "urban_new":
        arr *= 0.68
    elif style == "highway":
        arr *= 0.62
    elif style == "urban_wet":
        arr *= 0.56
    elif style == "urban_worn":
        arr *= 0.78
    elif style == "residential":
        arr *= 0.82

    # Tire skid/wear bands in wheel paths
    xs = np.linspace(0.0, 1.0, size, dtype=np.float32)
    tire_centers = [0.18, 0.34, 0.66, 0.82] if style != "residential" else [0.25, 0.75]
    tire_mask = np.zeros(size, dtype=np.float32)
    for tc in tire_centers:
        tire_mask += np.exp(-((xs - tc) / 0.045) ** 2)
    arr *= (1.0 - 0.22 * tire_mask[None, :, None])

    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(im)

    # Asphalt tar repair patches (subtle authentic wear)
    if style in ("urban_worn", "residential", "urban_new"):
        rng = np.random.default_rng(101 if style == "urban_worn" else 202)
        for _ in range(10):
            px = int(rng.integers(int(size * 0.12), int(size * 0.85)))
            py = int(rng.integers(0, size - 90))
            pw = int(rng.integers(45, 130))
            ph = int(rng.integers(55, 140))
            draw.rectangle([px, py, px + pw, py + ph], fill=(32, 34, 38), outline=(18, 19, 22), width=3)

    # Gutter / edge wear lines
    draw.rectangle([0, 0, int(size * 0.025), size], fill=(42, 44, 48))
    draw.rectangle([int(size * 0.975), 0, size, size], fill=(42, 44, 48))

    # White solid edge lines
    edge_l = int(size * 0.045)
    edge_r = int(size * 0.942)
    lw = max(8, int(size * 0.013))
    draw.rectangle([edge_l, 0, edge_l + lw, size], fill=(215, 218, 222))
    draw.rectangle([edge_r, 0, edge_r + lw, size], fill=(215, 218, 222))

    # Double yellow centerline (classic California / Ventura Bay style!)
    if style in ("urban_new", "urban_wet", "urban_worn", "highway"):
        c1 = int(size * 0.483)
        c2 = int(size * 0.506)
        ylw = (232, 178, 36)
        draw.rectangle([c1, 0, c1 + lw, size], fill=ylw)
        draw.rectangle([c2, 0, c2 + lw, size], fill=ylw)

        # Dashed white lane dividers (4-lane & 6-lane look)
        for lane_x in (int(size * 0.26), int(size * 0.73)):
            for dash_y in range(0, size, 128):
                draw.rectangle([lane_x, dash_y + 14, lane_x + lw, min(size, dash_y + 72)], fill=(210, 214, 218))
    else:
        # Single dashed yellow centerline for residential
        c0 = int(size * 0.494)
        for dash_y in range(0, size, 128):
            draw.rectangle([c0, dash_y + 18, c0 + lw, min(size, dash_y + 74)], fill=(218, 170, 42))

    # Subtle noise weathering over painted lines so they never look plastic
    final_arr = np.asarray(im, dtype=np.float32)
    rng2 = np.random.default_rng(77)
    grit = rng2.normal(0.0, 4.5, final_arr.shape).astype(np.float32)
    final_im = Image.fromarray(np.clip(final_arr + grit, 0, 255).astype(np.uint8))

    out_albedo = OUT_DIR / f"{name}_albedo.jpg"
    final_im.save(out_albedo, quality=88, optimize=True)
    return {"albedo": str(out_albedo), "normal": base_res.get("normal"), "mr": base_res.get("mr")}


def build_window_interior_atlas(size: int = 1024):
    """
    Creates rich high-contrast architectural interior window albedo + emissive atlas
    (warm amber apartments, cool cyan/teal offices, golden luxury penthouses, neon accent rooms,
    curtain blinds, furniture silhouettes) for realistic night-city depth behind 3D window mullions.
    """
    rng = np.random.default_rng(4242)
    cols, rows = 8, 8
    cw, ch = size // cols, size // rows

    albedo = Image.new("RGB", (size, size), (14, 18, 26))
    emiss = Image.new("RGB", (size, size), (0, 0, 0))
    da = ImageDraw.Draw(albedo)
    de = ImageDraw.Draw(emiss)

    palettes = [
        (255, 206, 138),  # warm tungsten office/apt
        (255, 178, 92),   # warm amber
        (165, 224, 255),  # crisp corporate cool white/cyan
        (120, 198, 255),  # Ventura blue-teal office
        (248, 232, 208),  # neutral fluorescent
        (255, 136, 196),  # subtle entertainment magenta interior
        (95, 240, 220),   # modern cyber-cyan studio
    ]

    for r in range(rows):
        for c in range(cols):
            x0, y0 = c * cw, r * ch
            x1, y1 = x0 + cw, y0 + ch
            lit = rng.random() < 0.64
            # Window frame border
            da.rectangle([x0, y0, x1 - 1, y1 - 1], fill=(18, 24, 34), outline=(8, 10, 14), width=5)
            if lit:
                col = palettes[int(rng.integers(0, len(palettes)))]
                intensity = float(rng.uniform(0.38, 1.0))
                # Gradient from ceiling fixture downward
                for yy in range(y0 + 7, y1 - 7):
                    t = (yy - y0) / max(ch, 1)
                    shade = intensity * (1.05 - 0.45 * t)
                    # Venetian blind stripes on some rooms
                    if (r + c) % 3 == 0 and (yy % 8 < 3):
                        shade *= 0.45
                    cc = tuple(int(np.clip(v * shade, 0, 255)) for v in col)
                    de.line([(x0 + 7, yy), (x1 - 8, yy)], fill=cc)
                    da.line([(x0 + 7, yy), (x1 - 8, yy)], fill=tuple(int(v * 0.55) for v in cc))
                # Interior vertical wall/pillar silhouette for depth
                if rng.random() < 0.55:
                    sx = x0 + int(cw * rng.uniform(0.28, 0.72))
                    de.rectangle([sx, y0 + int(ch * 0.35), sx + 12, y1 - 7], fill=(10, 12, 16))
            else:
                # Dark reflective glass with faint sky tint
                da.rectangle([x0 + 6, y0 + 6, x1 - 7, y1 - 7], fill=(12, 20, 32))

    emiss = emiss.filter(ImageFilter.GaussianBlur(radius=1.0))
    out_a = OUT_DIR / "window_interior_albedo.jpg"
    out_e = OUT_DIR / "window_interior_emissive.jpg"
    albedo.save(out_a, quality=88)
    emiss.save(out_e, quality=88)

    # Low roughness glass metallic-roughness map
    mr = Image.new("RGB", (256, 256), (255, 28, 220))  # glossy reflective architectural glass
    out_mr = OUT_DIR / "window_glass_mr.jpg"
    mr.save(out_mr, quality=85)
    return {"albedo": str(out_a), "emissive": str(out_e), "mr": str(out_mr)}


def build_neon_sign_atlas(size: int = 1024):
    """Creates vibrant Ventura Bay neon & billboard graphic atlas (original brands for AUTOMOBILISTICA 1)."""
    im = Image.new("RGB", (size, size), (10, 12, 20))
    draw = ImageDraw.Draw(im)

    panels = [
        ((0, 0, 512, 256), (12, 20, 42), (0, 235, 255), "AUTOMOBILISTICA 1", "VENTURA METROPOLIS"),
        ((512, 0, 1024, 256), (38, 10, 32), (255, 45, 165), "PACIFIC HEIGHTS", "MIDNIGHT CLUB"),
        ((0, 256, 512, 512), (40, 18, 8), (255, 145, 20), "VENTURA TURBO", "CUSTOM TUNING GARAGE"),
        ((512, 256, 1024, 512), (8, 34, 30), (45, 255, 175), "BAYVIEW HOTEL", "LUXURY RESORT & MARINA"),
        ((0, 512, 512, 768), (28, 12, 48), (185, 80, 255), "APEX RACING", "DEALERSHIP & SHOWROOM"),
        ((512, 512, 1024, 768), (44, 8, 14), (255, 58, 58), "NITRO FUEL 24H", "EXPRESS SERVICE"),
        ((0, 768, 512, 1024), (10, 24, 48), (65, 175, 255), "VENTURA METRO", "ELEVATED RAIL EXPRESS"),
        ((512, 768, 1024, 1024), (36, 28, 8), (255, 215, 60), "PACIFIC PORT", "LOGISTICS TERMINAL"),
    ]

    try:
        font_lg = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 40)
        font_sm = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24)
    except Exception:
        font_lg = ImageFont.load_default()
        font_sm = ImageFont.load_default()

    for (x0, y0, x1, y1), bg, fg, title, sub in panels:
        draw.rectangle([x0 + 6, y0 + 6, x1 - 6, y1 - 6], fill=bg, outline=fg, width=8)
        draw.rectangle([x0 + 20, y0 + 20, x1 - 20, y1 - 20], outline=tuple(min(255, int(c * 0.7)) for c in fg), width=3)
        draw.text((x0 + 42, y0 + 68), title, fill=fg, font=font_lg)
        draw.text((x0 + 44, y0 + 138), sub, fill=(235, 242, 255), font=font_sm)
        # Decorative neon accent bar
        draw.rectangle([x0 + 42, y0 + 185, x1 - 42, y0 + 196], fill=fg)

    out_path = OUT_DIR / "neon_billboards_emissive.jpg"
    im.save(out_path, quality=90)
    return {"albedo": str(out_path), "emissive": str(out_path)}


def render_master_map_blueprint():
    """Renders a 2048x2048 high-res cartographic map of the 39km x 39km world with districts, highways, bridges & elevated rail."""
    N = 1024
    xs = np.linspace(-geo.HALF_WORLD, geo.HALF_WORLD, N)
    zs = np.linspace(-geo.HALF_WORLD, geo.HALF_WORLD, N)
    XX, ZZ = np.meshgrid(xs, zs)
    H = geo.terrain_height_vec(XX, ZZ)

    district_colors = {
        "downtown":          (46, 134, 222),
        "financial":         (72, 180, 255),
        "entertainment":     (218, 68, 175),
        "commercial":        (240, 148, 54),
        "old_town":          (186, 114, 72),
        "railway":           (145, 110, 210),
        "university":        (82, 178, 128),
        "airport":           (145, 155, 168),
        "residential_hills": (118, 168, 92),
        "pacific_downtown":  (38, 198, 218),
        "luxury":            (238, 196, 84),
        "harbor":            (88, 125, 152),
        "industrial":        (158, 102, 74),
        "pacific_coast":     (224, 198, 134),
        "suburban":          (106, 148, 104),
        "mountain_roads":    (84, 96, 82),
    }

    img = np.zeros((N, N, 3), dtype=np.uint8)
    for j in range(N):
        z_val = float(zs[j])
        for i in range(N):
            h = float(H[j, i])
            if h < 0.0:
                depth = min(1.0, abs(h) / 22.0)
                img[j, i] = (int(12 + 16 * (1 - depth)), int(28 + 38 * (1 - depth)), int(58 + 52 * (1 - depth)))
            else:
                d = geo.classify_district(float(xs[i]), z_val)
                base = np.array(district_colors[d], dtype=np.float32)
                # Hillshade modulation
                shade = 0.72 + 0.35 * min(1.0, h / 260.0)
                img[j, i] = np.clip(base * shade, 0, 255).astype(np.uint8)

    # Upscale cleanly to 2048x2048 for crisp text & lines
    im = Image.fromarray(img).resize((2048, 2048), Image.Resampling.BILINEAR)
    draw = ImageDraw.Draw(im)

    def to_px(wx, wz):
        return (int((wx + geo.HALF_WORLD) / geo.WORLD_SIZE * 2048), int((wz + geo.HALF_WORLD) / geo.WORLD_SIZE * 2048))

    # Draw 10x10 sector grid
    for k in range(1, geo.GRID_N):
        p = int(k * 2048 / geo.GRID_N)
        draw.line([(p, 0), (p, 2048)], fill=(255, 255, 255, 90), width=1)
        draw.line([(0, p), (2048, p)], fill=(255, 255, 255, 90), width=1)

    # Draw highways
    for hz in geo.HIGHWAY_EW_Z:
        pts = []
        for wx in np.linspace(-18500, 18500, 80):
            wz = hz + (1100.0 * math.sin(wx / 4200.0) if hz < -10000 else 0.0)
            pts.append(to_px(wx, wz))
        draw.line(pts, fill=(255, 224, 110), width=5)

    for hx in geo.HIGHWAY_NS_X:
        pts = [to_px(hx, wz) for wz in np.linspace(-15000, 13000, 60)]
        draw.line(pts, fill=(255, 224, 110), width=5)

    # Draw Elevated Railway Loop (Cyan glowing line!)
    rail = geo.sample_elevated_rail_path(80.0)
    rpts = [to_px(float(r[0]), float(r[2])) for r in rail]
    rpts.append(rpts[0])
    draw.line(rpts, fill=(0, 245, 255), width=7)

    # Draw Elevated Stations
    for st in geo.get_elevated_stations():
        px, py = to_px(st["x"], st["z"])
        draw.ellipse([px - 10, py - 10, px + 10, py + 10], fill=(255, 45, 165), outline=(255, 255, 255), width=3)

    try:
        f_title = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
        f_city = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
        f_lbl = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    except Exception:
        f_title = f_city = f_lbl = ImageFont.load_default()

    # Header banner
    draw.rectangle([0, 0, 2048, 84], fill=(10, 14, 24))
    draw.text((28, 26), "VENTURA METROPOLITAN — AUTOMOBILISTICA 1  |  39 KM x 39 KM (1.521 km²)  |  100 SETORES + 21 MODULOS HERO", fill=(245, 248, 255), font=f_title)

    # City titles & district labels
    labels = [
        (-8500, -1400, "CIDADE 1: VENTURA METROPOLIS", f_city, (255, 255, 255)),
        (5200,  -1200, "CIDADE 2: PACIFIC HEIGHTS", f_city, (255, 255, 255)),
        (-6200,  400,  "Downtown", f_lbl, (255, 255, 255)),
        (-3600, -3900, "Financial District", f_lbl, (255, 255, 255)),
        (-9800,  4400, "Entertainment", f_lbl, (255, 255, 255)),
        (-10200, -600, "Commercial Center", f_lbl, (255, 255, 255)),
        (-5400,  5800, "Old Town", f_lbl, (255, 255, 255)),
        (-3100,  1100, "Railway Hub", f_lbl, (255, 255, 255)),
        (-14200, 4200, "University", f_lbl, (255, 255, 255)),
        (-14000, 10200,"Airport District", f_lbl, (255, 255, 255)),
        (-12500, -6800,"Residential Hills", f_lbl, (255, 255, 255)),
        (4600,   600,  "Pacific Downtown", f_lbl, (255, 255, 255)),
        (5600,  -6200, "Luxury District", f_lbl, (255, 255, 255)),
        (4600,   6400, "Harbor District", f_lbl, (255, 255, 255)),
        (12400,  3600, "Industrial District", f_lbl, (255, 255, 255)),
        (12600, 11400, "Pacific Coast", f_lbl, (255, 255, 255)),
        (14000, -5600, "Suburban Area", f_lbl, (255, 255, 255)),
        (-1000, -15500,"MOUNTAIN ROADS & CANYON TUNNELS", f_city, (235, 245, 220)),
        (-1400,  1850, "VENTURA BAY SUSPENSION BRIDGE", f_lbl, (255, 235, 120)),
        (-1200,  7700, "PACIFIC HARBOR CABLE-STAYED BRIDGE", f_lbl, (255, 235, 120)),
    ]
    for wx, wz, txt, fn, col in labels:
        px, py = to_px(wx, wz)
        draw.text((px + 2, py + 2), txt, fill=(0, 0, 0), font=fn)
        draw.text((px, py), txt, fill=col, font=fn)

    out_map = PRINTS_DIR / "00_ventura_master_map_39km.png"
    im.save(out_map, optimize=True)
    print(f"[OK] Saved master blueprint map: {out_map}")


def main():
    catalog = {}
    # 1. AAA Road Asphalt variants (backed by real Poly Haven & AmbientCG CC0 asphalt!)
    catalog["road_urban_new"]   = build_road_asphalt_marked("road_urban_new",   PH_DIR / "asphalt_02", "urban_new", size=1024)
    catalog["road_urban_wet"]   = build_road_asphalt_marked("road_urban_wet",   ACG_DIR / "Asphalt033", "urban_wet", size=1024)
    catalog["road_highway"]     = build_road_asphalt_marked("road_highway",     PH_DIR / "asphalt_track", "highway", size=1024)
    catalog["road_urban_worn"]  = build_road_asphalt_marked("road_urban_worn",  PH_DIR / "asphalt_04", "urban_worn", size=1024)
    catalog["road_residential"] = build_road_asphalt_marked("road_residential", ACG_DIR / "Asphalt031", "residential", size=1024)

    # 2. Sidewalks, Industrial concrete, Cobblestone, Viaduct concrete
    catalog["sidewalk"]         = pack_pbr_set("sidewalk",         PH_DIR / "pavement_02", size=512, wet_boost=0.45)
    catalog["cobblestone"]      = pack_pbr_set("cobblestone",      PH_DIR / "cobblestone_floor_04", size=512, wet_boost=0.55)
    catalog["industrial_floor"] = pack_pbr_set("industrial_floor", PH_DIR / "concrete_floor_worn_001", size=512, wet_boost=0.40)
    catalog["concrete_viaduct"] = pack_pbr_set("concrete_viaduct", PH_DIR / "concrete_layers_02", size=512, wet_boost=0.20)
    catalog["concrete_clean"]   = pack_pbr_set("concrete_clean",   ACG_DIR / "Concrete049", size=512, wet_boost=0.15)

    # 3. Architectural Facades, Brick, Industrial Metal, Roofs
    catalog["facade_modern"]    = pack_pbr_set("facade_modern",    PH_DIR / "concrete_tile_facade", size=512, wet_boost=0.15)
    catalog["facade_cladding"]  = pack_pbr_set("facade_cladding",  PH_DIR / "exterior_wall_cladding_03", size=512, metallic_val=70)
    catalog["facade_tiles"]     = pack_pbr_set("facade_tiles",     PH_DIR / "rectangular_facade_tiles", size=512)
    catalog["facade_glass_acg"] = pack_pbr_set("facade_glass_acg", ACG_DIR / "Facade021A", size=512, metallic_val=160)
    catalog["facade_brick"]     = pack_pbr_set("facade_brick",     PH_DIR / "red_brick_03", size=512)
    catalog["facade_factory"]   = pack_pbr_set("facade_factory",   PH_DIR / "factory_wall", size=512)
    catalog["metal_steel"]      = pack_pbr_set("metal_steel",      PH_DIR / "metal_plate", size=512, metallic_val=230)
    catalog["metal_corrugated"] = pack_pbr_set("metal_corrugated", PH_DIR / "corrugated_iron", size=512, metallic_val=210)
    catalog["metal_rust"]       = pack_pbr_set("metal_rust",       PH_DIR / "rusty_metal_02", size=512, metallic_val=180)
    catalog["roof_slate"]       = pack_pbr_set("roof_slate",       PH_DIR / "grey_roof_01", size=512)

    # 4. Terrain & Coastal textures
    catalog["terrain_grass"]    = pack_pbr_set("terrain_grass",    PH_DIR / "aerial_grass_rock", size=512)
    catalog["terrain_rock"]     = pack_pbr_set("terrain_rock",     PH_DIR / "rock_face_03", size=512)
    catalog["terrain_coast"]    = pack_pbr_set("terrain_coast",    PH_DIR / "coast_sand_rocks_02", size=512)

    # 5. Window Interior & Neon Signage Atlases
    catalog["window_interior"]  = build_window_interior_atlas(1024)
    catalog["neon_billboards"]  = build_neon_sign_atlas(1024)

    (OUT_DIR / "compiled_textures_catalog.json").write_text(json.dumps(catalog, indent=2))
    print(f"[OK] Compiled {len(catalog)} PBR texture packs into {OUT_DIR}")

    render_master_map_blueprint()


if __name__ == "__main__":
    main()
