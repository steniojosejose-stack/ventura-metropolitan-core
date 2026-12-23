#!/usr/bin/env python3
"""
VENTURA METROPOLITAN — AUTOMOBILISTICA 1
Etapa 1 & 2: Download verificado de texturas PBR CC0 (Poly Haven + AmbientCG),
HDRIs noturnos/crepusculares CC0 e modelos 3D CC0 (vegetação e props industriais).
Todos os arquivos baixados possuem licença 100% CC0 (Public Domain, uso comercial liberado).
"""
import json
import os
import sys
import urllib.request
import urllib.parse
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

BASE = Path("/home/antigravity/ventura_metropolitan/assets")
PH_TEX_DIR = BASE / "textures" / "polyhaven"
ACG_TEX_DIR = BASE / "textures" / "ambientcg"
HDRI_DIR = BASE / "hdri"
MOD_DIR = BASE / "models_cc0"
DOCS_DIR = Path("/home/antigravity/ventura_metropolitan/docs")

for d in (PH_TEX_DIR, ACG_TEX_DIR, HDRI_DIR, MOD_DIR, DOCS_DIR):
    d.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "VenturaMetropolitanAuto1/1.0 (CC0 Asset Pipeline)"}

POLYHAVEN_TEXTURES = [
    # Asphalt & Roads
    "asphalt_02",
    "asphalt_01",
    "asphalt_04",
    "asphalt_track",
    "asphalt_pit_lane",
    # Concrete & Sidewalks & Cobble
    "concrete_floor_worn_001",
    "concrete_floor_02",
    "concrete_layers_02",
    "cracked_concrete_wall",
    "pavement_02",
    "pavement_03",
    "cobblestone_floor_04",
    # Facades & Masonry & Industrial
    "concrete_tile_facade",
    "exterior_wall_cladding_03",
    "rectangular_facade_tiles",
    "red_brick_03",
    "factory_wall",
    "corrugated_iron",
    "corrugated_iron_02",
    "metal_plate",
    "rusty_metal_02",
    "grey_roof_01",
    # Terrain & Coast
    "rock_face_03",
    "coast_sand_rocks_02",
    "leafy_grass",
    "aerial_grass_rock",
]

POLYHAVEN_HDRIS = [
    "dikhololo_night",
    "satara_night",
    "kloppenheim_02",
    "the_sky_is_on_fire",
    "spruit_sunrise",
    "canary_wharf",
]

POLYHAVEN_MODELS = [
    "jacaranda_tree",
    "tree_small_02",
    "island_tree_01",
    "pine_tree_01",
    "fir_tree_01",
    "fern_02",
    "boulder_01",
    "power_box_01",
    "Barrel_01",
    "covered_car",
]

AMBIENTCG_MATERIALS = [
    "Asphalt033",
    "Asphalt031",
    "Road012A",
    "Road007",
    "Concrete049",
    "Concrete034",
    "Facade021A",
    "Facade022A",
    "Facade023A",
    "Facade024A",
    "Bricks108A",
    "Metal049A",
    "CorrugatedSteel009",
]


def http_json(url: str):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def download_file(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 1024:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(131072)
            if not chunk:
                break
            f.write(chunk)
    tmp.replace(dest)
    return True


def fetch_polyhaven_texture(asset_id: str):
    out_dir = PH_TEX_DIR / asset_id
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = http_json(f"https://api.polyhaven.com/files/{asset_id}")
    downloaded = []
    # Prefer 2k jpg/png maps for crisp PBR quality without bloating GLB texture payload
    for map_key in ("Diffuse", "nor_gl", "Rough", "AO", "Metal", "Displacement"):
        if map_key not in meta:
            continue
        res_dict = meta[map_key]
        chosen_res = "2k" if "2k" in res_dict else ("1k" if "1k" in res_dict else next(iter(res_dict)))
        fmt_dict = res_dict[chosen_res]
        chosen_fmt = "jpg" if "jpg" in fmt_dict else ("png" if "png" in fmt_dict else next(iter(fmt_dict)))
        url = fmt_dict[chosen_fmt]["url"]
        ext = chosen_fmt
        dest = out_dir / f"{asset_id}_{map_key}_{chosen_res}.{ext}"
        download_file(url, dest)
        downloaded.append(dest.name)
    return {"source": "Poly Haven", "id": asset_id, "license": "CC0 1.0", "files": downloaded}


def fetch_polyhaven_hdri(asset_id: str):
    meta = http_json(f"https://api.polyhaven.com/files/{asset_id}")
    hdri = meta.get("hdri", {})
    chosen_res = "2k" if "2k" in hdri else ("1k" if "1k" in hdri else next(iter(hdri)))
    fmt_dict = hdri[chosen_res]
    chosen_fmt = "hdr" if "hdr" in fmt_dict else ("exr" if "exr" in fmt_dict else next(iter(fmt_dict)))
    url = fmt_dict[chosen_fmt]["url"]
    dest = HDRI_DIR / f"{asset_id}_{chosen_res}.{chosen_fmt}"
    download_file(url, dest)
    return {"source": "Poly Haven", "id": asset_id, "license": "CC0 1.0", "file": dest.name}


def fetch_polyhaven_model(asset_id: str):
    out_dir = MOD_DIR / asset_id
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = http_json(f"https://api.polyhaven.com/files/{asset_id}")
    gltf = meta.get("gltf", {})
    if not gltf:
        return {"source": "Poly Haven", "id": asset_id, "license": "CC0 1.0", "status": "no_gltf"}
    chosen_res = "1k" if "1k" in gltf else ("2k" if "2k" in gltf else next(iter(gltf)))
    entry = gltf[chosen_res]["gltf"]
    main_url = entry["url"]
    main_dest = out_dir / Path(urllib.parse.urlparse(main_url).path).name
    download_file(main_url, main_dest)
    files = [main_dest.name]
    for rel_path, inc in entry.get("include", {}).items():
        inc_dest = out_dir / rel_path
        download_file(inc["url"], inc_dest)
        files.append(rel_path)
    return {"source": "Poly Haven", "id": asset_id, "license": "CC0 1.0", "gltf": str(main_dest), "files_count": len(files)}


def fetch_ambientcg_material(asset_id: str):
    out_dir = ACG_TEX_DIR / asset_id
    out_dir.mkdir(parents=True, exist_ok=True)
    # Check if already extracted
    existing = list(out_dir.glob("*.jpg")) + list(out_dir.glob("*.png"))
    if len(existing) >= 2:
        return {"source": "AmbientCG", "id": asset_id, "license": "CC0 1.0", "files": [p.name for p in existing]}
    meta = http_json(f"https://ambientcg.com/api/v2/full_json?id={asset_id}&include=downloadData")
    assets = meta.get("foundAssets", [])
    if not assets:
        return {"source": "AmbientCG", "id": asset_id, "status": "not_found"}
    dls = assets[0].get("downloadFolders", {}).get("default", {}).get("downloadFiletypeCategories", {}).get("zip", {}).get("downloads", [])
    chosen = None
    for pref in ("2K-JPG", "1K-JPG", "2K-PNG", "1K-PNG"):
        for d in dls:
            if d.get("attribute") == pref:
                chosen = d
                break
        if chosen:
            break
    if not chosen and dls:
        chosen = dls[0]
    if not chosen:
        return {"source": "AmbientCG", "id": asset_id, "status": "no_zip"}
    zpath = out_dir / f"{asset_id}.zip"
    download_file(chosen["downloadLink"], zpath)
    extracted = []
    with zipfile.ZipFile(zpath, "r") as zf:
        for name in zf.namelist():
            if name.lower().endswith((".jpg", ".png")) and any(
                k in name for k in ("Color", "NormalGL", "Roughness", "Metalness", "AmbientOcclusion", "Emission")
            ):
                zf.extract(name, out_dir)
                extracted.append(name)
    zpath.unlink(missing_ok=True)
    return {"source": "AmbientCG", "id": asset_id, "license": "CC0 1.0", "files": extracted}


def main():
    report = {"polyhaven_textures": [], "polyhaven_hdris": [], "polyhaven_models": [], "ambientcg_materials": [], "errors": []}
    tasks = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for t in POLYHAVEN_TEXTURES:
            tasks.append(("polyhaven_textures", t, ex.submit(fetch_polyhaven_texture, t)))
        for h in POLYHAVEN_HDRIS:
            tasks.append(("polyhaven_hdris", h, ex.submit(fetch_polyhaven_hdri, h)))
        for m in POLYHAVEN_MODELS:
            tasks.append(("polyhaven_models", m, ex.submit(fetch_polyhaven_model, m)))
        for a in AMBIENTCG_MATERIALS:
            tasks.append(("ambientcg_materials", a, ex.submit(fetch_ambientcg_material, a)))

        for cat, aid, fut in tasks:
            try:
                res = fut.result()
                report[cat].append(res)
                print(f"[OK] {cat}: {aid}", flush=True)
            except Exception as e:
                report["errors"].append({"category": cat, "id": aid, "error": str(e)})
                print(f"[WARN] {cat}: {aid} -> {e}", flush=True)

    out_json = DOCS_DIR / "cc0_assets_manifest.json"
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nDONE! Saved manifest to {out_json} | errors={len(report['errors'])}")


if __name__ == "__main__":
    main()
