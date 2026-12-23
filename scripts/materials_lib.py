#!/usr/bin/env python3
"""
VENTURA METROPOLITAN — AUTOMOBILISTICA 1
Biblioteca compartilhada de Materiais PBR glTF 2.0 / WebGPU e carregador de Templates do Blender 5.3.1.
"""
import json
from pathlib import Path
from typing import Dict
import numpy as np
from glb_packer import GLBSceneBuilder

ROOT = Path("/home/antigravity/ventura_metropolitan")
TEX_DIR = ROOT / "assets" / "textures" / "compiled"
TPL_DIR = ROOT / "assets" / "blender_templates"

_TEX_CATALOG = None


def get_tex_catalog() -> dict:
    global _TEX_CATALOG
    if _TEX_CATALOG is None:
        cat_path = TEX_DIR / "compiled_textures_catalog.json"
        _TEX_CATALOG = json.loads(cat_path.read_text()) if cat_path.exists() else {}
    return _TEX_CATALOG


def register_pbr_materials(scene: GLBSceneBuilder, include_roads=True, include_terrain=True,
                           include_buildings=True, include_props=True):
    """Registers PBR glTF 2.0 materials backed by real CC0 Poly Haven + AmbientCG textures."""
    cat = get_tex_catalog()

    def tpath(key, sub):
        entry = cat.get(key, {})
        p = entry.get(sub)
        return Path(p) if p and Path(p).exists() else None

    # 1. AAA Road & Pavement PBR Materials
    if include_roads:
        for rk, rough in [
            ("road_urban_new",   0.72),
            ("road_urban_wet",   0.52),
            ("road_highway",     0.65),
            ("road_urban_worn",  0.82),
            ("road_residential", 0.85),
            ("sidewalk",         0.78),
            ("cobblestone",      0.75),
            ("industrial_floor", 0.80),
        ]:
            scene.add_material(
                rk,
                base_color=(1.0, 1.0, 1.0, 1.0),
                metallic=0.0,
                roughness=rough,
                base_tex=tpath(rk, "albedo"),
                normal_tex=tpath(rk, "normal"),
                mr_tex=tpath(rk, "mr"),
            )

    # 2. Terrain & Water PBR Materials
    if include_terrain:
        for tk in ("terrain_grass", "terrain_rock", "terrain_coast"):
            scene.add_material(
                tk,
                base_color=(1.0, 1.0, 1.0, 1.0),
                metallic=0.0,
                roughness=0.92,
                base_tex=tpath(tk, "albedo"),
                normal_tex=tpath(tk, "normal"),
                mr_tex=tpath(tk, "mr"),
            )
        # Deep Ventura Bay & Pacific Ocean reflective night water
        scene.add_material(
            "water_bay",
            base_color=(0.03, 0.08, 0.14, 0.94),
            metallic=0.18,
            roughness=0.09,
            normal_tex=tpath("terrain_coast", "normal"),
            alpha_mode="BLEND",
            double_sided=True,
        )

    # 3. Architectural Facade, Concrete, Metal & Emissive Window Materials
    if include_buildings:
        for fk, met, rough in [
            ("facade_modern",    0.10, 0.65),
            ("facade_cladding",  0.42, 0.38),
            ("facade_tiles",     0.12, 0.55),
            ("facade_glass_acg", 0.65, 0.18),
            ("facade_brick",     0.00, 0.84),
            ("facade_factory",   0.15, 0.78),
            ("concrete_viaduct", 0.00, 0.84),
            ("concrete_clean",   0.00, 0.72),
            ("concrete_sleeper", 0.00, 0.88),
            ("metal_steel",      0.88, 0.32),
            ("metal_corrugated", 0.76, 0.44),
            ("metal_rust",       0.62, 0.64),
            ("roof_slate",       0.05, 0.82),
        ]:
            scene.add_material(
                fk,
                base_color=(1.0, 1.0, 1.0, 1.0),
                metallic=met,
                roughness=rough,
                base_tex=tpath(fk, "albedo"),
                normal_tex=tpath(fk, "normal"),
                mr_tex=tpath(fk, "mr"),
            )

        # Illuminated Architectural Windows (reflective dark glass + warm/cool interior atlas)
        scene.add_material(
            "window_interior",
            base_color=(0.85, 0.92, 1.0, 1.0),
            metallic=0.72,
            roughness=0.12,
            base_tex=tpath("window_interior", "albedo"),
            mr_tex=tpath("window_interior", "mr"),
            emissive_tex=tpath("window_interior", "emissive"),
            emissive_factor=(1.0, 1.0, 1.0),
            emissive_strength=2.6,
        )
        scene.add_material(
            "billboard_neon",
            base_color=(1.0, 1.0, 1.0, 1.0),
            metallic=0.05,
            roughness=0.25,
            base_tex=tpath("neon_billboards", "albedo"),
            emissive_tex=tpath("neon_billboards", "emissive"),
            emissive_factor=(1.0, 1.0, 1.0),
            emissive_strength=4.2,
        )

    # 4. Blender Asset Library Shared Materials (Streetlights, Rail, Train, Props, Flora)
    if include_props:
        scene.add_material("metal_dark_pole",    (0.11, 0.12, 0.14, 1.0), metallic=0.88, roughness=0.34)
        scene.add_material("metal_galvanized",   (0.50, 0.53, 0.56, 1.0), metallic=0.90, roughness=0.30)
        scene.add_material("metal_rail_steel",   (0.38, 0.36, 0.34, 1.0), metallic=0.92, roughness=0.26)
        scene.add_material("metal_paint_red",    (0.76, 0.09, 0.08, 1.0), metallic=0.45, roughness=0.25)
        scene.add_material("metal_paint_yellow", (0.88, 0.65, 0.06, 1.0), metallic=0.35, roughness=0.32)
        scene.add_material("metal_paint_blue",   (0.08, 0.32, 0.68, 1.0), metallic=0.68, roughness=0.20)
        scene.add_material("metal_paint_silver", (0.76, 0.79, 0.84, 1.0), metallic=0.86, roughness=0.18)
        scene.add_material("wood_bench",         (0.35, 0.21, 0.11, 1.0), metallic=0.0,  roughness=0.65)
        scene.add_material("glass_clear",        (0.60, 0.82, 0.92, 0.55), metallic=0.15, roughness=0.06, alpha_mode="BLEND")
        scene.add_material("glass_tinted",       (0.06, 0.12, 0.18, 1.0), metallic=0.25, roughness=0.06)
        scene.add_material("rubber_dark",        (0.05, 0.05, 0.06, 1.0), metallic=0.0,  roughness=0.84)
        # Ventura Bay Night Emissive Lighting Palette!
        scene.add_material("emit_warm_sodium",   (1.0,  0.76, 0.38, 1.0), metallic=0.0, roughness=0.18, emissive_factor=(1.0, 0.68, 0.25), emissive_strength=10.0)
        scene.add_material("emit_cool_led",      (0.86, 0.95, 1.0,  1.0), metallic=0.0, roughness=0.15, emissive_factor=(0.75, 0.92, 1.0), emissive_strength=10.0)
        scene.add_material("emit_cyan_neon",     (0.10, 0.92, 1.0,  1.0), metallic=0.0, roughness=0.15, emissive_factor=(0.05, 0.92, 1.0), emissive_strength=8.5)
        scene.add_material("emit_magenta_neon",  (1.0,  0.18, 0.65, 1.0), metallic=0.0, roughness=0.15, emissive_factor=(1.0, 0.14, 0.62), emissive_strength=8.5)
        scene.add_material("emit_red_signal",    (1.0,  0.10, 0.08, 1.0), metallic=0.0, roughness=0.15, emissive_factor=(1.0, 0.08, 0.05), emissive_strength=9.0)
        scene.add_material("emit_amber_signal",  (1.0,  0.65, 0.05, 1.0), metallic=0.0, roughness=0.15, emissive_factor=(1.0, 0.60, 0.02), emissive_strength=8.0)
        scene.add_material("emit_green_signal",  (0.10, 1.0,  0.35, 1.0), metallic=0.0, roughness=0.15, emissive_factor=(0.08, 1.0, 0.32), emissive_strength=9.0)
        # Vegetation
        scene.add_material("palm_bark",          (0.32, 0.25, 0.19, 1.0), metallic=0.0, roughness=0.90)
        scene.add_material("foliage_palm",       (0.13, 0.31, 0.12, 1.0), metallic=0.0, roughness=0.62, double_sided=True)
        scene.add_material("foliage_pine",       (0.08, 0.21, 0.10, 1.0), metallic=0.0, roughness=0.72, double_sided=True)
        scene.add_material("foliage_urban",      (0.14, 0.29, 0.11, 1.0), metallic=0.0, roughness=0.68, double_sided=True)

    # Invisible/simplified physics collision material (convention: Collision_* nodes hidden at render time)
    scene.add_material("collision_proxy", (0.2, 0.8, 0.2, 0.01), metallic=0.0, roughness=1.0, alpha_mode="BLEND")


class TemplateCache:
    """Loads Blender 5.3.1 .npz geometry templates once per worker process for ultra-fast instanced baking."""

    def __init__(self):
        self._cache: Dict[str, list] = {}

    def get(self, name: str):
        if name not in self._cache:
            path = TPL_DIR / f"{name}.npz"
            data = np.load(path, allow_pickle=False)
            mat_names = [str(m) for m in data["mat_names"]]
            parts = []
            for i, mn in enumerate(mat_names):
                parts.append((mn, data[f"pos_{i}"], data[f"nrm_{i}"], data[f"uv_{i}"], data[f"idx_{i}"]))
            self._cache[name] = parts
        return self._cache[name]

    def place(self, scene: GLBSceneBuilder, node_name: str, tpl_name: str,
              x: float, y: float, z: float, yaw: float = 0.0,
              sx: float = 1.0, sy: float = 1.0, sz: float = 1.0):
        for mn, pos, nrm, uv, idx in self.get(tpl_name):
            scene.buf(node_name, mn).add_transformed(pos, nrm, uv, idx, x, y, z, yaw=yaw, sx=sx, sy=sy, sz=sz)
