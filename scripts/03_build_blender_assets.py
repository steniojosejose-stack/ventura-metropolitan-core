#!/usr/bin/env python3
"""
VENTURA METROPOLITAN — AUTOMOBILISTICA 1
Etapa 4, 6, 7, 9, 11: Modelagem em BLENDER 5.3.1 (bpy + bmesh) da Biblioteca Mestre:
  - 6 modelos variados de Postes de Iluminação Urbana auditados em ~3.000 triângulos CADA!
  - Sistema Ferroviário Elevado (trilhos perfil I, dormentes, fixações metálicas, viaduto, pilares,
    estação elevada completa e Trem Articulado Ventura Express com faróis e interior iluminado).
  - Mobiliário Urbano Extremo (semáforos em pórtico, hidrantes, bancos, lixeiras, abrigos de ônibus,
    quiosques, outdoors neon, caixas de energia, câmeras CCTV, balizadores, carros de cenário).
  - Estruturas Portuárias (Guindaste STS de Contêineres) e Vegetação 3D (Palmeiras da Califórnia,
    Árvores Urbanas, Pinheiros Serranos + importação de modelos CC0 Poly Haven).

Salva o arquivo nativo: blender/ventura_asset_library.blend
Exporta templates auditados em: assets/blender_templates/*.npz e *.json
"""
import json
import math
import os
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector, Euler
import numpy as np

ROOT = Path("/home/antigravity/ventura_metropolitan")
TPL_DIR = ROOT / "assets" / "blender_templates"
BLEND_DIR = ROOT / "blender"
TEX_DIR = ROOT / "assets" / "textures" / "compiled"
CC0_MOD_DIR = ROOT / "assets" / "models_cc0"
DOCS_DIR = ROOT / "docs"

for d in (TPL_DIR, BLEND_DIR, DOCS_DIR):
    d.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name: str):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def make_pbr_material(name: str, base_color=(0.7, 0.7, 0.7, 1.0), metallic=0.0, roughness=0.5,
                      emissive=(0.0, 0.0, 0.0), emissive_strength=0.0, tex_prefix=None):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emissive_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (emissive[0], emissive[1], emissive[2], 1.0)
            bsdf.inputs["Emission Strength"].default_value = emissive_strength
    if tex_prefix:
        alb = TEX_DIR / f"{tex_prefix}_albedo.jpg"
        nrm = TEX_DIR / f"{tex_prefix}_normal.jpg"
        if alb.exists():
            img_node = nt.nodes.new("ShaderNodeTexImage")
            img_node.image = bpy.data.images.load(str(alb), check_existing=True)
            nt.links.new(img_node.outputs["Color"], bsdf.inputs["Base Color"])
        if nrm.exists():
            n_img = nt.nodes.new("ShaderNodeTexImage")
            n_img.image = bpy.data.images.load(str(nrm), check_existing=True)
            n_img.image.colorspace_settings.name = "Non-Color"
            n_map = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(n_img.outputs["Color"], n_map.inputs["Color"])
            nt.links.new(n_map.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def setup_materials():
    mats = {
        "metal_dark_pole":    make_pbr_material("metal_dark_pole",    (0.11, 0.12, 0.14, 1.0), metallic=0.88, roughness=0.34, tex_prefix="metal_steel"),
        "metal_galvanized":   make_pbr_material("metal_galvanized",   (0.46, 0.49, 0.52, 1.0), metallic=0.90, roughness=0.32, tex_prefix="metal_steel"),
        "metal_rail_steel":   make_pbr_material("metal_rail_steel",   (0.36, 0.34, 0.32, 1.0), metallic=0.92, roughness=0.28, tex_prefix="metal_rust"),
        "metal_paint_red":    make_pbr_material("metal_paint_red",    (0.72, 0.09, 0.08, 1.0), metallic=0.35, roughness=0.28),
        "metal_paint_yellow": make_pbr_material("metal_paint_yellow", (0.85, 0.62, 0.06, 1.0), metallic=0.30, roughness=0.35),
        "metal_paint_blue":   make_pbr_material("metal_paint_blue",   (0.08, 0.32, 0.62, 1.0), metallic=0.65, roughness=0.22),
        "metal_paint_silver": make_pbr_material("metal_paint_silver", (0.72, 0.75, 0.80, 1.0), metallic=0.85, roughness=0.20),
        "concrete_viaduct":   make_pbr_material("concrete_viaduct",   (0.42, 0.43, 0.44, 1.0), metallic=0.0,  roughness=0.82, tex_prefix="concrete_viaduct"),
        "concrete_sleeper":   make_pbr_material("concrete_sleeper",   (0.34, 0.33, 0.31, 1.0), metallic=0.0,  roughness=0.88, tex_prefix="concrete_clean"),
        "wood_bench":         make_pbr_material("wood_bench",         (0.34, 0.20, 0.10, 1.0), metallic=0.0,  roughness=0.65),
        "glass_clear":        make_pbr_material("glass_clear",        (0.55, 0.78, 0.88, 1.0), metallic=0.15, roughness=0.08),
        "glass_tinted":       make_pbr_material("glass_tinted",       (0.06, 0.12, 0.18, 1.0), metallic=0.20, roughness=0.06),
        "rubber_dark":        make_pbr_material("rubber_dark",        (0.05, 0.05, 0.06, 1.0), metallic=0.0,  roughness=0.82),
        "emit_warm_sodium":   make_pbr_material("emit_warm_sodium",   (1.0,  0.76, 0.38, 1.0), metallic=0.0,  roughness=0.20, emissive=(1.0, 0.68, 0.25), emissive_strength=14.0),
        "emit_cool_led":      make_pbr_material("emit_cool_led",      (0.84, 0.95, 1.0,  1.0), metallic=0.0,  roughness=0.15, emissive=(0.75, 0.92, 1.0), emissive_strength=14.0),
        "emit_cyan_neon":     make_pbr_material("emit_cyan_neon",     (0.10, 0.92, 1.0,  1.0), metallic=0.0,  roughness=0.15, emissive=(0.05, 0.90, 1.0), emissive_strength=10.0),
        "emit_magenta_neon":  make_pbr_material("emit_magenta_neon",  (1.0,  0.18, 0.65, 1.0), metallic=0.0,  roughness=0.15, emissive=(1.0, 0.14, 0.62), emissive_strength=10.0),
        "emit_red_signal":    make_pbr_material("emit_red_signal",    (1.0,  0.10, 0.08, 1.0), metallic=0.0,  roughness=0.15, emissive=(1.0, 0.08, 0.05), emissive_strength=12.0),
        "emit_amber_signal":  make_pbr_material("emit_amber_signal",  (1.0,  0.65, 0.05, 1.0), metallic=0.0,  roughness=0.15, emissive=(1.0, 0.60, 0.02), emissive_strength=10.0),
        "emit_green_signal":  make_pbr_material("emit_green_signal",  (0.10, 1.0,  0.35, 1.0), metallic=0.0,  roughness=0.15, emissive=(0.08, 1.0, 0.32), emissive_strength=12.0),
        "billboard_neon":     make_pbr_material("billboard_neon",     (1.0,  1.0,  1.0,  1.0), metallic=0.0,  roughness=0.25, emissive=(0.8, 0.9, 1.0), emissive_strength=4.5),
        "palm_bark":          make_pbr_material("palm_bark",          (0.32, 0.25, 0.19, 1.0), metallic=0.0,  roughness=0.90),
        "foliage_palm":       make_pbr_material("foliage_palm",       (0.13, 0.30, 0.12, 1.0), metallic=0.0,  roughness=0.62),
        "foliage_pine":       make_pbr_material("foliage_pine",       (0.08, 0.20, 0.10, 1.0), metallic=0.0,  roughness=0.72),
        "foliage_urban":      make_pbr_material("foliage_urban",      (0.14, 0.28, 0.11, 1.0), metallic=0.0,  roughness=0.68),
    }
    return mats


# ---------------- BMESH GEOMETRY HELPERS (Blender Z-up during modeling -> converted to glTF Y-up on NPZ export) ----------------

def bm_add_cylinder(bm, center, r0, r1, h, segs=16, mat_idx=0, cap_ends=True, rot=None):
    """Adds a tapered cylinder centered at `center` along local Z from -h/2 to +h/2."""
    ret = bmesh.ops.create_cone(
        bm,
        cap_ends=cap_ends,
        cap_tris=True,
        segments=segs,
        radius1=r0,
        radius2=r1,
        depth=h,
    )
    verts = ret["verts"]
    mat = Matrix.Translation(Vector(center))
    if rot is not None:
        mat = mat @ rot.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=mat, verts=verts)
    for f in set(f for v in verts for f in v.link_faces):
        f.material_index = mat_idx
    return verts


def bm_add_box(bm, center, size, mat_idx=0, rot=None, bevel_width=0.0, bevel_segs=1):
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    scale_m = Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    bmesh.ops.transform(bm, matrix=scale_m, verts=verts)
    if bevel_width > 0.0:
        edges = list(set(e for v in verts for e in v.link_edges))
        res = bmesh.ops.bevel(bm, geom=edges, offset=bevel_width, segments=bevel_segs, affect="EDGES", clamp_overlap=True)
        verts = [v for v in (set(verts) | set(res.get("verts", []))) if v.is_valid]
    mat = Matrix.Translation(Vector(center))
    if rot is not None:
        mat = mat @ rot.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=mat, verts=verts)
    for f in set(f for v in verts if v.is_valid for f in v.link_faces):
        f.material_index = mat_idx
    return verts


def bm_add_tube_along_curve(bm, points, radii, segs=16, mat_idx=0, cap_start=True, cap_end=True):
    """Sweeps a smooth circular tube along a 3D polyline (great for curved streetlight arms, rails, palm trunks)."""
    rings = []
    n = len(points)
    for i in range(n):
        p = Vector(points[i])
        if i == 0:
            t = (Vector(points[1]) - p).normalized()
        elif i == n - 1:
            t = (p - Vector(points[i - 1])).normalized()
        else:
            t = (Vector(points[i + 1]) - Vector(points[i - 1])).normalized()
        up = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        r = radii[i] if isinstance(radii, (list, tuple, np.ndarray)) else radii
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            pos = p + (u * math.cos(ang) + v * math.sin(ang)) * r
            ring.append(bm.verts.new(pos))
        rings.append(ring)

    new_faces = []
    for i in range(n - 1):
        rA, rB = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            try:
                f = bm.faces.new((rA[s], rA[sn], rB[sn], rB[s]))
                f.material_index = mat_idx
                new_faces.append(f)
            except ValueError:
                pass
    if cap_start and rings:
        try:
            f = bm.faces.new(list(reversed(rings[0])))
            f.material_index = mat_idx
        except ValueError:
            pass
    if cap_end and rings:
        try:
            f = bm.faces.new(rings[-1])
            f.material_index = mat_idx
        except ValueError:
            pass
    return new_faces


def bm_add_uv_sphere(bm, center, radius, segs=16, rings=10, mat_idx=0, scale=(1, 1, 1)):
    ret = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius)
    verts = ret["verts"]
    mat = Matrix.Translation(Vector(center)) @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    bmesh.ops.transform(bm, matrix=mat, verts=verts)
    for f in set(f for v in verts for f in v.link_faces):
        f.material_index = mat_idx
    return verts


def finalize_bmesh_object(name: str, bm: bmesh.types.BMesh, mat_list, collection):
    """Triangulates, computes box-projected UVs, creates Blender object, returns (obj, tri_count)."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)

    # Box-projected UVs for clean PBR tiling on every face
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (co.x * 0.5, co.y * 0.5)
            elif ax >= ay:
                loop[uv_layer].uv = (co.y * 0.5, co.z * 0.5)
            else:
                loop[uv_layer].uv = (co.x * 0.5, co.z * 0.5)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    for m in mat_list:
        mesh.materials.append(m)

    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    tri_count = len(mesh.polygons)
    return obj, tri_count


def export_obj_to_npz(obj, out_path: Path):
    """
    Exports a Blender mesh object to glTF Y-up coordinate system (X, Z, -Y)
    grouped cleanly by material name into a compressed .npz template.
    """
    mesh = obj.data
    mesh.calc_loop_triangles()
    uv_layer = mesh.uv_layers.active.data if mesh.uv_layers.active else None

    # Group by material slot
    buckets = {}
    for tri in mesh.loop_triangles:
        m_idx = tri.material_index
        m_name = mesh.materials[m_idx].name if m_idx < len(mesh.materials) and mesh.materials[m_idx] else "metal_dark_pole"
        b = buckets.setdefault(m_name, {"pos": [], "nrm": [], "uv": []})
        for li in tri.loops:
            vi = mesh.loops[li].vertex_index
            co = mesh.vertices[vi].co
            # Blender Z-up -> glTF Y-up: (x, z, -y)
            b["pos"].append((co.x, co.z, -co.y))
            no = tri.normal if not tri.use_smooth else mesh.vertices[vi].normal
            b["nrm"].append((no.x, no.z, -no.y))
            if uv_layer is not None:
                uv = uv_layer[li].uv
                b["uv"].append((uv.x, 1.0 - uv.y))
            else:
                b["uv"].append((0.0, 0.0))

    save_dict = {}
    mat_names = sorted(buckets.keys())
    save_dict["mat_names"] = np.array(mat_names)
    total_tris = 0
    for i, mn in enumerate(mat_names):
        pos = np.array(buckets[mn]["pos"], dtype=np.float32)
        nrm = np.array(buckets[mn]["nrm"], dtype=np.float32)
        nl = np.linalg.norm(nrm, axis=1, keepdims=True)
        nrm /= np.maximum(nl, 1e-8)
        uv = np.array(buckets[mn]["uv"], dtype=np.float32)
        idx = np.arange(len(pos), dtype=np.uint32)
        save_dict[f"pos_{i}"] = pos
        save_dict[f"nrm_{i}"] = nrm
        save_dict[f"uv_{i}"] = uv
        save_dict[f"idx_{i}"] = idx
        total_tris += len(idx) // 3

    np.savez(out_path, **save_dict)
    return total_tris


# ==============================================================================
# 1. SIX STREETLIGHT MODELS — EACH CALIBRATED TO ~3,000 TRIANGLES (Section 6)
# ==============================================================================

def add_cobra_luminaire(bm, tip: Vector, dir_x: float, m_body: int, m_glass: int, m_emit: int, scale: float = 1.0):
    """Detailed cast-aluminum cobra-head luminaire with cooling fins, reflector housing, glass lens, emitter."""
    sgn = 1.0 if dir_x >= 0 else -1.0
    bm_add_box(bm, tip + Vector((sgn * 0.42 * scale, 0.0, 0.06 * scale)),
               (0.92 * scale, 0.38 * scale, 0.16 * scale), mat_idx=m_body, bevel_width=0.045 * scale, bevel_segs=2)
    bm_add_cylinder(bm, tip + Vector((sgn * 0.04 * scale, 0.0, 0.02 * scale)),
                    0.075 * scale, 0.085 * scale, 0.24 * scale, segs=12, mat_idx=m_body, rot=Euler((0, math.pi / 2, 0)))
    for by in (-0.06, 0.06):
        bm_add_cylinder(bm, tip + Vector((sgn * 0.08 * scale, by * scale, -0.06 * scale)),
                        0.018 * scale, 0.018 * scale, 0.06 * scale, segs=6, mat_idx=m_body)
    for fi in range(6):
        fx = tip.x + sgn * (0.18 + fi * 0.105) * scale
        bm_add_box(bm, Vector((fx, 0.0, tip.z + 0.155 * scale)),
                   (0.022 * scale, 0.30 * scale, 0.045 * scale), mat_idx=m_body)
    bm_add_cylinder(bm, tip + Vector((sgn * 0.65 * scale, 0.0, 0.19 * scale)),
                    0.045 * scale, 0.038 * scale, 0.07 * scale, segs=10, mat_idx=m_body)
    bm_add_box(bm, tip + Vector((sgn * 0.46 * scale, 0.0, -0.015 * scale)),
               (0.68 * scale, 0.26 * scale, 0.04 * scale), mat_idx=m_emit)
    bm_add_uv_sphere(bm, tip + Vector((sgn * 0.46 * scale, 0.0, -0.04 * scale)),
                     0.18 * scale, segs=12, rings=6, mat_idx=m_glass, scale=(2.0, 0.85, 0.32))


def add_detailed_pole_base(bm, m_pole: int, m_bolt: int, base_r: float = 0.28, plinth_h: float = 1.05):
    """Detailed base flange, 8 hex anchor bolts + washers, stepped plinth, and electrical service hatch."""
    bm_add_cylinder(bm, (0, 0, 0.035), base_r * 1.35, base_r * 1.30, 0.07, segs=18, mat_idx=m_pole)
    for bi in range(8):
        ang = 2.0 * math.pi * bi / 8.0
        bx, by = math.cos(ang) * base_r * 1.12, math.sin(ang) * base_r * 1.12
        bm_add_cylinder(bm, (bx, by, 0.095), 0.026, 0.026, 0.055, segs=6, mat_idx=m_bolt)
        bm_add_cylinder(bm, (bx, by, 0.135), 0.016, 0.016, 0.035, segs=8, mat_idx=m_bolt)
        gx, gy = math.cos(ang + 0.39) * base_r * 0.92, math.sin(ang + 0.39) * base_r * 0.92
        bm_add_box(bm, (gx, gy, 0.17), (0.11, 0.022, 0.24), mat_idx=m_pole, rot=Euler((0, 0, ang + 0.39)))
    bm_add_cylinder(bm, (0, 0, plinth_h * 0.35), base_r * 0.92, base_r * 0.78, plinth_h * 0.58, segs=18, mat_idx=m_pole)
    bm_add_cylinder(bm, (0, 0, plinth_h * 0.72), base_r * 0.85, base_r * 0.85, 0.07, segs=18, mat_idx=m_bolt)
    bm_add_cylinder(bm, (0, 0, plinth_h * 0.88), base_r * 0.74, base_r * 0.56, plinth_h * 0.28, segs=18, mat_idx=m_pole)
    bm_add_cylinder(bm, (0, 0, plinth_h * 1.04), base_r * 0.62, base_r * 0.58, 0.06, segs=18, mat_idx=m_bolt)
    bm_add_box(bm, (base_r * 0.72, 0, plinth_h * 0.42), (0.04, 0.16, 0.34), mat_idx=m_bolt, bevel_width=0.01, bevel_segs=1)


def build_lamp_avenue_double(mats, col):
    """Model 1: Ventura Avenue Double-Arm Cantilever Pole (~3,000 tris)."""
    bm = bmesh.new()
    m_list = [mats["metal_dark_pole"], mats["metal_galvanized"], mats["glass_clear"], mats["emit_warm_sodium"]]
    add_detailed_pole_base(bm, 0, 1, base_r=0.28, plinth_h=1.15)
    col_pts = [(0, 0, 1.10 + i * 0.88) for i in range(11)]
    col_rad = [0.165 - i * 0.0075 for i in range(11)]
    bm_add_tube_along_curve(bm, col_pts, col_rad, segs=18, mat_idx=0)
    bm_add_cylinder(bm, (0, 0, 5.2), 0.155, 0.155, 0.12, segs=18, mat_idx=1)
    bm_add_cylinder(bm, (0, 0, 9.75), 0.125, 0.115, 0.28, segs=18, mat_idx=1)
    bm_add_uv_sphere(bm, (0, 0, 10.02), 0.11, segs=14, rings=7, mat_idx=1)
    for sgn in (-1.0, 1.0):
        arm_pts = []
        for k in range(11):
            t = k / 10.0
            ax = sgn * (0.09 + 2.35 * t)
            az = 9.45 + 0.92 * math.sin(t * math.pi * 0.62)
            arm_pts.append((ax, 0.0, az))
        bm_add_tube_along_curve(bm, arm_pts, [0.068 - 0.02 * (k / 10.0) for k in range(11)], segs=12, mat_idx=0)
        bm_add_tube_along_curve(bm, [(sgn * 0.09, 0, 8.75), (sgn * 1.15, 0, 9.95)], [0.03, 0.025], segs=8, mat_idx=1)
        add_cobra_luminaire(bm, Vector(arm_pts[-1]), sgn, 0, 2, 3, scale=0.88)
    return finalize_bmesh_object("Streetlight_Avenue_Double", bm, m_list, col)


def build_lamp_highway_cobra(mats, col):
    """Model 2: Highway Tall Cobra-Head Expressway Mast (~3,000 tris)."""
    bm = bmesh.new()
    m_list = [mats["metal_galvanized"], mats["metal_dark_pole"], mats["glass_clear"], mats["emit_cool_led"]]
    add_detailed_pole_base(bm, 0, 1, base_r=0.34, plinth_h=1.35)
    col_pts = [(0, 0, 1.30 + i * 0.95) for i in range(13)]
    col_rad = [0.20 - i * 0.0085 for i in range(13)]
    bm_add_tube_along_curve(bm, col_pts, col_rad, segs=22, mat_idx=0)
    for rz in (4.5, 8.5, 12.2):
        bm_add_cylinder(bm, (0, 0, rz), 0.16, 0.16, 0.10, segs=18, mat_idx=1)
    arm_pts = []
    for k in range(16):
        t = k / 15.0
        ax = 0.10 + 3.65 * t
        az = 12.40 + 1.35 * math.sin(t * math.pi * 0.58)
        arm_pts.append((ax, 0.0, az))
    bm_add_tube_along_curve(bm, arm_pts, [0.088 - 0.032 * (k / 15.0) for k in range(16)], segs=16, mat_idx=0)
    bm_add_tube_along_curve(bm, [(0.12, 0, 11.45), (2.35, 0, 13.48)], [0.036, 0.030], segs=12, mat_idx=1)
    bm_add_tube_along_curve(bm, [(1.10, 0, 12.35), (1.10, 0, 13.20)], [0.025, 0.025], segs=10, mat_idx=1)
    bm_add_tube_along_curve(bm, [(1.85, 0, 13.02), (1.85, 0, 13.55)], [0.025, 0.025], segs=10, mat_idx=1)
    add_cobra_luminaire(bm, Vector(arm_pts[-1]), 1.0, 1, 2, 3, scale=1.22)
    return finalize_bmesh_object("Streetlight_Highway_Cobra", bm, m_list, col)


def build_lamp_residential(mats, col):
    """Model 3: Residential Architectural Gooseneck Streetlamp (~3,000 tris)."""
    bm = bmesh.new()
    m_list = [mats["metal_dark_pole"], mats["metal_galvanized"], mats["glass_clear"], mats["emit_warm_sodium"]]
    add_detailed_pole_base(bm, 0, 1, base_r=0.24, plinth_h=1.05)
    col_pts = [(0, 0, 1.02 + i * 0.55) for i in range(12)]
    col_rad = [0.135 - i * 0.0052 for i in range(12)]
    bm_add_tube_along_curve(bm, col_pts, col_rad, segs=20, mat_idx=0)
    for rz, rr in [(2.1, 0.145), (4.2, 0.125), (6.9, 0.105)]:
        bm_add_cylinder(bm, (0, 0, rz), rr, rr * 0.92, 0.10, segs=20, mat_idx=1)
    arm_pts = []
    for k in range(16):
        t = k / 15.0
        ang = t * math.pi * 1.15
        ax = 0.85 * (1.0 - math.cos(ang))
        az = 6.95 + 0.85 * math.sin(ang)
        arm_pts.append((ax, 0.0, az))
    bm_add_tube_along_curve(bm, arm_pts, [0.055 - 0.015 * (k / 15.0) for k in range(16)], segs=14, mat_idx=0)
    scroll_pts = [(0.08, 0, 6.25), (0.38, 0, 6.45), (0.68, 0, 6.85), (0.85, 0, 7.60)]
    bm_add_tube_along_curve(bm, scroll_pts, [0.022] * 4, segs=8, mat_idx=1)
    tip = Vector(arm_pts[-1])
    bm_add_cylinder(bm, tip + Vector((0, 0, -0.05)), 0.08, 0.24, 0.14, segs=18, mat_idx=0)
    bm_add_cylinder(bm, tip + Vector((0, 0, -0.15)), 0.28, 0.24, 0.06, segs=18, mat_idx=1)
    bm_add_uv_sphere(bm, tip + Vector((0, 0, -0.34)), 0.20, segs=18, rings=10, mat_idx=2, scale=(1.0, 1.0, 1.28))
    bm_add_uv_sphere(bm, tip + Vector((0, 0, -0.31)), 0.11, segs=12, rings=8, mat_idx=3, scale=(1.0, 1.0, 1.35))
    for ci in range(4):
        ca = ci * math.pi * 0.5
        bm_add_tube_along_curve(bm, [
            tip + Vector((0.23 * math.cos(ca), 0.23 * math.sin(ca), -0.16)),
            tip + Vector((0.21 * math.cos(ca), 0.21 * math.sin(ca), -0.36)),
            tip + Vector((0.05 * math.cos(ca), 0.05 * math.sin(ca), -0.60)),
        ], [0.012, 0.012, 0.012], segs=6, mat_idx=0)
    return finalize_bmesh_object("Streetlight_Residential", bm, m_list, col)


def build_lamp_sidewalk_ped(mats, col):
    """Model 4: Old Town / Luxury Sidewalk Ornamental Twin-Globe Post (~3,000 tris)."""
    bm = bmesh.new()
    m_list = [mats["metal_dark_pole"], mats["metal_galvanized"], mats["glass_clear"], mats["emit_warm_sodium"]]
    add_detailed_pole_base(bm, 0, 1, base_r=0.22, plinth_h=0.95)
    col_pts = [(0, 0, 0.90 + i * 0.35) for i in range(11)]
    col_rad = [0.115 - i * 0.004 for i in range(11)]
    bm_add_tube_along_curve(bm, col_pts, col_rad, segs=18, mat_idx=0)
    bm_add_cylinder(bm, (0, 0, 4.35), 0.13, 0.09, 0.18, segs=18, mat_idx=1)
    bm_add_uv_sphere(bm, (0, 0, 4.72), 0.09, segs=12, rings=6, mat_idx=1)
    for sgn in (-1.0, 1.0):
        pts = [(sgn * (0.06 + 0.62 * (k / 9.0)), 0, 4.25 + 0.28 * math.sin(k / 9.0 * math.pi)) for k in range(10)]
        bm_add_tube_along_curve(bm, pts, [0.032] * 10, segs=10, mat_idx=0)
        gp = Vector((sgn * 0.68, 0.0, 4.35))
        bm_add_cylinder(bm, gp + Vector((0, 0, 0.06)), 0.09, 0.15, 0.12, segs=16, mat_idx=1)
        bm_add_uv_sphere(bm, gp + Vector((0, 0, 0.34)), 0.21, segs=16, rings=10, mat_idx=2, scale=(1.0, 1.0, 1.25))
        bm_add_uv_sphere(bm, gp + Vector((0, 0, 0.34)), 0.12, segs=12, rings=6, mat_idx=3)
        bm_add_cylinder(bm, gp + Vector((0, 0, 0.60)), 0.12, 0.02, 0.14, segs=14, mat_idx=0)
    return finalize_bmesh_object("Streetlight_Sidewalk_Ped", bm, m_list, col)


def build_lamp_parking_flood(mats, col):
    """Model 5: Parking Lot / Car Meet Quad LED Floodlight Mast (~3,000 tris)."""
    bm = bmesh.new()
    m_list = [mats["concrete_viaduct"], mats["metal_dark_pole"], mats["metal_galvanized"], mats["glass_clear"], mats["emit_cool_led"]]
    bm_add_cylinder(bm, (0, 0, 0.45), 0.38, 0.35, 0.90, segs=24, mat_idx=0)
    bm_add_cylinder(bm, (0, 0, 0.94), 0.30, 0.28, 0.08, segs=24, mat_idx=1)
    for bi in range(8):
        ang = 2.0 * math.pi * bi / 8.0
        bm_add_cylinder(bm, (0.24 * math.cos(ang), 0.24 * math.sin(ang), 1.00), 0.024, 0.024, 0.05, segs=8, mat_idx=2)
        bm_add_cylinder(bm, (0.24 * math.cos(ang), 0.24 * math.sin(ang), 1.04), 0.015, 0.015, 0.04, segs=8, mat_idx=2)
    col_pts = [(0, 0, 0.98 + i * 0.95) for i in range(12)]
    col_rad = [0.18 - i * 0.006 for i in range(12)]
    bm_add_tube_along_curve(bm, col_pts, col_rad, segs=24, mat_idx=1)
    for rz in (3.5, 6.5, 9.5):
        bm_add_cylinder(bm, (0, 0, rz), 0.17, 0.17, 0.12, segs=22, mat_idx=2)
    bm_add_box(bm, (0, 0, 11.45), (1.95, 0.18, 0.16), mat_idx=2, bevel_width=0.02, bevel_segs=2)
    bm_add_box(bm, (0, 0, 11.45), (0.18, 1.95, 0.16), mat_idx=2, bevel_width=0.02, bevel_segs=2)
    # 4 directional floodlights with articulated yokes, conduit arms, 7 cooling fins, visors & lenses
    for fx, fy, yaw in [(-0.88, 0, 0), (0.88, 0, math.pi), (0, -0.88, math.pi / 2), (0, 0.88, -math.pi / 2)]:
        rot = Euler((0.0, 0.32, yaw))
        c = Vector((fx, fy, 11.65))
        bm_add_box(bm, c, (0.48, 0.56, 0.16), mat_idx=1, rot=rot, bevel_width=0.025, bevel_segs=3)
        bm_add_cylinder(bm, (fx * 0.85, fy * 0.85, 11.55), 0.045, 0.045, 0.24, segs=12, mat_idx=2)
        for fin in range(7):
            bm_add_box(bm, c + Vector((0, -0.21 + fin * 0.07, 0.10)), (0.40, 0.016, 0.05), mat_idx=2, rot=rot, bevel_width=0.004, bevel_segs=1)
        bm_add_box(bm, c + Vector((0, 0, -0.07)), (0.38, 0.44, 0.03), mat_idx=4, rot=rot)
        bm_add_box(bm, c + Vector((0, 0, -0.095)), (0.42, 0.48, 0.02), mat_idx=3, rot=rot)
    return finalize_bmesh_object("Streetlight_Parking_Flood", bm, m_list, col)


def build_lamp_industrial(mats, col):
    """Model 6: Industrial & Harbor 6-Projector High-Mast Tower (~3,000 tris)."""
    bm = bmesh.new()
    m_list = [mats["metal_galvanized"], mats["metal_dark_pole"], mats["glass_clear"], mats["emit_warm_sodium"]]
    add_detailed_pole_base(bm, 0, 1, base_r=0.38, plinth_h=1.40)
    col_pts = [(0, 0, 1.35 + i * 1.15) for i in range(13)]
    col_rad = [0.23 - i * 0.008 for i in range(13)]
    bm_add_tube_along_curve(bm, col_pts, col_rad, segs=20, mat_idx=0)
    for rz in np.linspace(2.2, 13.8, 16):
        bm_add_cylinder(bm, (0.24, 0.0, float(rz)), 0.016, 0.016, 0.34, segs=6, mat_idx=1, rot=Euler((math.pi / 2, 0, 0)))
    ring_pts = [(0.92 * math.cos(2 * math.pi * k / 20), 0.92 * math.sin(2 * math.pi * k / 20), 14.85) for k in range(21)]
    bm_add_tube_along_curve(bm, ring_pts, [0.055] * 21, segs=10, mat_idx=0, cap_start=False, cap_end=False)
    for k in range(6):
        ang = 2.0 * math.pi * k / 6.0
        ca, sa = math.cos(ang), math.sin(ang)
        bm_add_tube_along_curve(bm, [(0.12 * ca, 0.12 * sa, 14.85), (0.92 * ca, 0.92 * sa, 14.85)], [0.04, 0.035], segs=8, mat_idx=1)
        pc = Vector((1.05 * ca, 1.05 * sa, 14.72))
        rot = Euler((0.0, 0.42, ang))
        bm_add_box(bm, pc, (0.44, 0.48, 0.22), mat_idx=1, rot=rot, bevel_width=0.02, bevel_segs=1)
        bm_add_box(bm, pc + Vector((0.08 * ca, 0.08 * sa, -0.10)), (0.34, 0.38, 0.04), mat_idx=3, rot=rot)
        bm_add_box(bm, pc + Vector((0.09 * ca, 0.09 * sa, -0.13)), (0.38, 0.42, 0.02), mat_idx=2, rot=rot)
    return finalize_bmesh_object("Streetlight_Industrial_HighMast", bm, m_list, col)


# ==============================================================================
# 2. ELEVATED RAILWAY SYSTEM & ARTICULATED 6-CAR TRAIN (Section 7)
# ==============================================================================

def build_rail_track_segment(mats, col):
    """20m Double-Track Elevated Concrete Viaduct + Sleepers + Rail Clips + Profiled I-Rails."""
    bm = bmesh.new()
    m_list = [mats["concrete_viaduct"], mats["concrete_sleeper"], mats["metal_rail_steel"], mats["metal_dark_pole"], mats["emit_cyan_neon"]]
    L = 20.0
    # Sculpted concrete box-girder spine + cantilevered deck
    bm_add_box(bm, (0, 0, -1.05), (5.2, L, 1.45), mat_idx=0, bevel_width=0.14, bevel_segs=1)
    bm_add_box(bm, (0, 0, -0.18), (9.6, L, 0.42), mat_idx=0, bevel_width=0.08, bevel_segs=1)
    # Left & Right safety parapet walls + handrail + subtle Ventura cyan LED underside accent strip
    for sx in (-4.65, 4.65):
        bm_add_box(bm, (sx, 0, 0.58), (0.38, L, 1.15), mat_idx=0, bevel_width=0.05, bevel_segs=1)
        bm_add_box(bm, (sx * 0.94, 0, 1.28), (0.07, L, 0.07), mat_idx=3)
        bm_add_box(bm, (sx * 1.01, 0, -0.25), (0.06, L, 0.08), mat_idx=4)
    # Central walkway grating
    bm_add_box(bm, (0, 0, 0.10), (1.1, L, 0.12), mat_idx=3)
    # Double track: left track center x = -2.25, right track center x = +2.25 (standard 1.435m gauge)
    for tx in (-2.25, 2.25):
        # 26 Concrete Sleepers (Dormentes) along 20m
        for sy in np.linspace(-L * 0.48, L * 0.48, 26):
            bm_add_box(bm, (tx, float(sy), 0.11), (2.45, 0.26, 0.18), mat_idx=1)
            # Metal tie plates & clips at both rails
            for rx in (tx - 0.7175, tx + 0.7175):
                bm_add_box(bm, (rx, float(sy), 0.22), (0.22, 0.22, 0.045), mat_idx=3)
        # Profiled Steel I-Rails (base flange + narrow web + polished rail head!)
        for rx in (tx - 0.7175, tx + 0.7175):
            bm_add_box(bm, (rx, 0, 0.255), (0.14, L, 0.03), mat_idx=2)
            bm_add_box(bm, (rx, 0, 0.325), (0.035, L, 0.11), mat_idx=2)
            bm_add_box(bm, (rx, 0, 0.405), (0.075, L, 0.055), mat_idx=2)
        # Third power rail
        bm_add_box(bm, (tx + (1.05 if tx > 0 else -1.05), 0, 0.34), (0.10, L, 0.14), mat_idx=3)
    return finalize_bmesh_object("Rail_Viaduct_Segment_20m", bm, m_list, col)


def build_rail_pier(mats, col):
    """Sculpted Concrete Flared T-Pier for Elevated Railway (origin at deck bottom Z=0, extends down to -26m)."""
    bm = bmesh.new()
    m_list = [mats["concrete_viaduct"], mats["metal_dark_pole"]]
    # Hammerhead cap beam supporting viaduct
    bm_add_box(bm, (0, 0, -1.95), (6.8, 2.1, 1.35), mat_idx=0, bevel_width=0.18, bevel_segs=2)
    # Elastomeric steel bearing pads
    for bx in (-2.1, 2.1):
        bm_add_box(bm, (bx, 0, -1.22), (0.85, 0.85, 0.18), mat_idx=1)
    # Fluted tapered concrete column extending deep so it always anchors into terrain/seabed
    bm_add_cylinder(bm, (0, 0, -14.5), 1.65, 1.25, 24.5, segs=12, mat_idx=0)
    # Structural collar near deck
    bm_add_cylinder(bm, (0, 0, -3.2), 1.48, 1.62, 1.4, segs=12, mat_idx=0)
    return finalize_bmesh_object("Rail_Concrete_Pier", bm, m_list, col)


def build_elevated_train_car(mats, col, is_cab: bool = True):
    """Detailed Modern Metro/Commuter Train Car (Ventura Express): sculpted body, windows, doors, bogies/wheels, lit interior, headlights."""
    bm = bmesh.new()
    m_list = [
        mats["metal_paint_silver"], mats["metal_paint_blue"], mats["metal_dark_pole"],
        mats["glass_tinted"], mats["emit_cool_led"], mats["emit_cyan_neon"],
        mats["emit_red_signal"], mats["emit_warm_sodium"],
    ]
    L = 20.5 if is_cab else 19.6
    W = 3.08
    H = 3.55
    # Main brushed-aluminum & midnight-blue shell
    bm_add_box(bm, (0, 0, 2.45), (W, L * 0.88, H * 0.78), mat_idx=0, bevel_width=0.22, bevel_segs=3)
    # Blue livery stripe along both sides + glowing cyan Ventura Express accent line
    for sx in (-W * 0.505, W * 0.505):
        bm_add_box(bm, (sx, 0, 1.68), (0.04, L * 0.88, 0.52), mat_idx=1)
        bm_add_box(bm, (sx * 1.006, 0, 1.42), (0.03, L * 0.86, 0.08), mat_idx=5)
    # Aerodynamic slanted nose if cab car
    if is_cab:
        bm_add_box(bm, (0, L * 0.47, 2.25), (W * 0.92, 2.2, 2.45), mat_idx=1, rot=Euler((-0.24, 0, 0)), bevel_width=0.28, bevel_segs=3)
        # Panoramic driver windshield
        bm_add_box(bm, (0, L * 0.505, 2.75), (W * 0.78, 0.14, 1.05), mat_idx=3, rot=Euler((-0.24, 0, 0)))
        # Illuminated destination display above windshield
        bm_add_box(bm, (0, L * 0.495, 3.45), (1.45, 0.10, 0.28), mat_idx=5)
        # Dual bright LED headlights + ruby marker lights
        for hx in (-0.98, 0.98):
            bm_add_box(bm, (hx, L * 0.535, 1.65), (0.42, 0.12, 0.22), mat_idx=4)
            bm_add_box(bm, (hx * 1.15, L * 0.53, 1.98), (0.18, 0.10, 0.12), mat_idx=6)
    # Side recessed panoramic windows + warm lit interior backing + 3 double sliding doors per side
    for sx in (-1.0, 1.0):
        for wy in np.linspace(-L * 0.36, L * 0.36, 7):
            # Warm illuminated interior cabin glow visible through windows
            bm_add_box(bm, (sx * (W * 0.46), float(wy), 2.68), (0.10, 1.75, 1.08), mat_idx=7)
            # Outer tinted glass recessed frame
            bm_add_box(bm, (sx * (W * 0.495), float(wy), 2.68), (0.06, 1.85, 1.16), mat_idx=3)
            # Window frame mullions
            bm_add_box(bm, (sx * (W * 0.508), float(wy) - 0.94, 2.68), (0.07, 0.10, 1.24), mat_idx=2)
        for dy in (-5.2, 0.0, 5.2):
            bm_add_box(bm, (sx * (W * 0.506), dy, 2.15), (0.06, 1.42, 2.10), mat_idx=0, bevel_width=0.02, bevel_segs=1)
            bm_add_box(bm, (sx * (W * 0.515), dy, 2.62), (0.04, 0.55, 0.95), mat_idx=3)
    # Rooftop HVAC pods & pantograph frame
    for hy in (-4.5, 4.5):
        bm_add_box(bm, (0, hy, 4.02), (1.95, 3.4, 0.42), mat_idx=2, bevel_width=0.08, bevel_segs=2)
    bm_add_box(bm, (0, 0, 4.25), (1.6, 0.14, 0.10), mat_idx=2)
    # Underframe equipment boxes & 2 articulated steel bogies with 8 flanged wheels
    bm_add_box(bm, (0, 0, 0.92), (2.2, 7.5, 0.62), mat_idx=2)
    for by in (-6.6, 6.6):
        bm_add_box(bm, (0, by, 0.72), (2.15, 2.85, 0.42), mat_idx=2)
        for wy in (by - 1.05, by + 1.05):
            # Axle shaft
            bm_add_cylinder(bm, (0, wy, 0.46), 0.08, 0.08, 1.75, segs=10, mat_idx=2, rot=Euler((0, math.pi / 2, 0)))
            # Flanged steel wheels (left & right on standard 1.435m gauge)
            for wx in (-0.72, 0.72):
                bm_add_cylinder(bm, (wx, wy, 0.46), 0.44, 0.44, 0.14, segs=18, mat_idx=0, rot=Euler((0, math.pi / 2, 0)))
                bm_add_cylinder(bm, (wx * 0.94, wy, 0.46), 0.49, 0.49, 0.03, segs=18, mat_idx=2, rot=Euler((0, math.pi / 2, 0)))
    name = "Ventura_Train_CabCar" if is_cab else "Ventura_Train_MidCar"
    return finalize_bmesh_object(name, bm, m_list, col)


def build_elevated_station(mats, col):
    """Full 88m Elevated Metro Station: twin side platforms, curved glass/steel arched canopy, walkways, stairs, glowing signage."""
    bm = bmesh.new()
    m_list = [
        mats["concrete_viaduct"], mats["metal_dark_pole"], mats["metal_galvanized"],
        mats["glass_clear"], mats["emit_cool_led"], mats["emit_cyan_neon"],
        mats["metal_paint_yellow"], mats["billboard_neon"],
    ]
    L = 88.0
    # Left & Right raised passenger platforms (outside the double track at x = ±7.2)
    for sx in (-1.0, 1.0):
        px = sx * 7.2
        bm_add_box(bm, (px, 0, 0.55), (4.6, L, 1.25), mat_idx=0, bevel_width=0.08, bevel_segs=1)
        # Yellow safety tactile platform edge
        bm_add_box(bm, (sx * 5.05, 0, 1.19), (0.35, L, 0.06), mat_idx=6)
        # Steel safety parapet wall on outer edge
        bm_add_box(bm, (sx * 9.35, 0, 1.85), (0.28, L, 1.35), mat_idx=0)
        bm_add_box(bm, (sx * 9.35, 0, 3.15), (0.10, L, 1.25), mat_idx=3)
        # Illuminated station benches & ticket info totems
        for by in np.linspace(-32, 32, 7):
            bm_add_box(bm, (sx * 7.8, float(by), 1.55), (0.65, 2.4, 0.48), mat_idx=1)
            bm_add_box(bm, (sx * 8.9, float(by) + 3.0, 2.7), (0.18, 1.8, 1.1), mat_idx=7)
    # 11 Sweeping Curved Steel Portal Arches spanning both tracks & platforms + Glass Canopy Roof
    for ay in np.linspace(-L * 0.46, L * 0.46, 11):
        arch_pts = []
        for k in range(15):
            t = k / 14.0
            ang = math.pi * (1.0 - t)
            ax = 9.45 * math.cos(ang)
            az = 3.2 + 5.8 * math.sin(ang)
            arch_pts.append((ax, float(ay), az))
        bm_add_tube_along_curve(bm, arch_pts, [0.22] * 15, segs=10, mat_idx=1)
        # Glowing overhead linear station LED strip inside each arch
        bm_add_box(bm, (0, float(ay), 8.65), (12.5, 0.25, 0.14), mat_idx=4)
    # Longitudinal canopy purlins & translucent glass roof panels
    for ang_deg in (30, 55, 80, 100, 125, 150):
        ang = math.radians(ang_deg)
        rx = 9.45 * math.cos(ang)
        rz = 3.2 + 5.8 * math.sin(ang)
        bm_add_box(bm, (rx, 0, rz), (0.18, L, 0.18), mat_idx=2)
    bm_add_box(bm, (0, 0, 8.95), (15.8, L, 0.14), mat_idx=3)
    # Glowing cyan station entrance fascia banners at both ends
    for ey in (-L * 0.5, L * 0.5):
        bm_add_box(bm, (0, ey, 7.6), (16.5, 0.35, 1.25), mat_idx=1)
        bm_add_box(bm, (0, ey * 1.005, 7.6), (15.6, 0.12, 0.42), mat_idx=5)
    # Ticket Concourse Mezzanine below tracks + Dual Enclosed Staircases down to street level (-12m)
    bm_add_box(bm, (0, 0, -4.2), (18.5, 22.0, 3.8), mat_idx=0, bevel_width=0.12, bevel_segs=1)
    bm_add_box(bm, (0, 0, -4.2), (18.7, 19.0, 2.2), mat_idx=3)
    for sx in (-1.0, 1.0):
        # Angled stair & escalator enclosed chute descending to ground (-13m)
        bm_add_box(bm, (sx * 11.4, -14.0, -7.8), (3.4, 18.0, 3.2), mat_idx=1, rot=Euler((0.46, 0, 0)))
        bm_add_box(bm, (sx * 11.4,  14.0, -7.8), (3.4, 18.0, 3.2), mat_idx=1, rot=Euler((-0.46, 0, 0)))
        # Support columns reaching below street level
        for cy in (-36, -18, 0, 18, 36):
            bm_add_cylinder(bm, (sx * 8.4, float(cy), -11.0), 0.72, 0.62, 22.0, segs=12, mat_idx=0)
    return finalize_bmesh_object("Rail_Elevated_Station", bm, m_list, col)


# ==============================================================================
# 3. URBAN FURNITURE, PROPS, AMBIENT VEHICLES, HARBOR CRANE & FLORA (Sections 9, 11)
# ==============================================================================

def build_traffic_light_cantilever(mats, col):
    """High-detail steel cantilever traffic signal mast with 3 hooded signal heads, glowing lenses, pedestrian light & street sign."""
    bm = bmesh.new()
    m_list = [
        mats["metal_dark_pole"], mats["metal_galvanized"], mats["metal_paint_yellow"],
        mats["emit_red_signal"], mats["emit_amber_signal"], mats["emit_green_signal"], mats["emit_cool_led"],
    ]
    bm_add_cylinder(bm, (0, 0, 0.12), 0.34, 0.30, 0.24, segs=16, mat_idx=0)
    bm_add_cylinder(bm, (0, 0, 3.45), 0.18, 0.13, 6.6, segs=16, mat_idx=0)
    # Cantilever mast arm reaching 7.2m over roadway
    bm_add_tube_along_curve(bm, [(0.1, 0, 6.25), (3.6, 0, 6.45), (7.2, 0, 6.55)], [0.12, 0.095, 0.075], segs=12, mat_idx=0)
    # 3 Signal Heads suspended along cantilever + 1 vertical pole-mounted head
    for hx, hz in [(2.6, 5.75), (4.8, 5.85), (6.8, 5.92), (0.36, 3.85)]:
        bm_add_box(bm, (hx, 0, hz), (0.38, 0.34, 1.12), mat_idx=2, bevel_width=0.02, bevel_segs=1)
        bm_add_box(bm, (hx, 0, hz + 0.64), (0.08, 0.08, 0.22), mat_idx=1)
        # Red, Amber, Green glowing lenses + sun visors on both sides
        for lz, m_sig in [(0.34, 3), (0.0, 4), (-0.34, 5)]:
            for sy in (-0.18, 0.18):
                bm_add_cylinder(bm, (hx, sy, hz + lz), 0.11, 0.11, 0.04, segs=14, mat_idx=m_sig, rot=Euler((math.pi / 2, 0, 0)))
                bm_add_box(bm, (hx, sy * 1.45, hz + lz + 0.09), (0.24, 0.20, 0.04), mat_idx=0)
    # Illuminated green street-name sign blade
    bm_add_box(bm, (1.5, 0, 6.38), (1.95, 0.10, 0.42), mat_idx=5)
    # Pedestrian crosswalk signal box
    bm_add_box(bm, (-0.28, 0, 2.75), (0.34, 0.30, 0.42), mat_idx=0)
    bm_add_box(bm, (-0.28, -0.16, 2.75), (0.24, 0.03, 0.28), mat_idx=6)
    return finalize_bmesh_object("Prop_TrafficLight_Cantilever", bm, m_list, col)


def build_fire_hydrant(mats, col):
    bm = bmesh.new()
    m_list = [mats["metal_paint_red"], mats["metal_galvanized"]]
    bm_add_cylinder(bm, (0, 0, 0.04), 0.20, 0.18, 0.08, segs=16, mat_idx=0)
    bm_add_cylinder(bm, (0, 0, 0.38), 0.145, 0.13, 0.62, segs=16, mat_idx=0)
    bm_add_cylinder(bm, (0, 0, 0.72), 0.165, 0.155, 0.08, segs=16, mat_idx=1)
    bm_add_uv_sphere(bm, (0, 0, 0.80), 0.14, segs=14, rings=8, mat_idx=0)
    bm_add_cylinder(bm, (0, 0, 0.94), 0.045, 0.045, 0.08, segs=6, mat_idx=1)
    bm_add_cylinder(bm, (0, 0, 0.52), 0.06, 0.06, 0.42, segs=12, mat_idx=1, rot=Euler((0, math.pi / 2, 0)))
    bm_add_cylinder(bm, (0, 0.12, 0.52), 0.075, 0.075, 0.16, segs=12, mat_idx=1, rot=Euler((math.pi / 2, 0, 0)))
    return finalize_bmesh_object("Prop_Fire_Hydrant", bm, m_list, col)


def build_park_bench(mats, col):
    bm = bmesh.new()
    m_list = [mats["metal_dark_pole"], mats["wood_bench"]]
    for sx in (-0.82, 0.0, 0.82):
        bm_add_box(bm, (sx, -0.22, 0.24), (0.06, 0.07, 0.48), mat_idx=0)
        bm_add_box(bm, (sx,  0.22, 0.42), (0.06, 0.07, 0.84), mat_idx=0)
        bm_add_box(bm, (sx,  0.00, 0.44), (0.06, 0.54, 0.05), mat_idx=0)
    for sy in (-0.22, -0.09, 0.04, 0.17):
        bm_add_box(bm, (0, sy, 0.47), (2.05, 0.10, 0.038), mat_idx=1, bevel_width=0.006, bevel_segs=1)
    for bz in (0.60, 0.74, 0.88):
        bm_add_box(bm, (0, 0.25, bz), (2.05, 0.038, 0.10), mat_idx=1, bevel_width=0.006, bevel_segs=1)
    return finalize_bmesh_object("Prop_Park_Bench", bm, m_list, col)


def build_trash_bin(mats, col):
    bm = bmesh.new()
    m_list = [mats["metal_dark_pole"], mats["metal_galvanized"]]
    bm_add_cylinder(bm, (0, 0, 0.05), 0.29, 0.28, 0.10, segs=16, mat_idx=1)
    bm_add_cylinder(bm, (0, 0, 0.48), 0.26, 0.28, 0.76, segs=16, mat_idx=0)
    for sx in (-0.24, 0.24):
        bm_add_box(bm, (sx, 0, 0.96), (0.05, 0.05, 0.24), mat_idx=1)
    bm_add_uv_sphere(bm, (0, 0, 1.06), 0.30, segs=16, rings=8, mat_idx=0, scale=(1.0, 1.0, 0.42))
    return finalize_bmesh_object("Prop_Trash_Bin", bm, m_list, col)


def build_bus_shelter(mats, col):
    bm = bmesh.new()
    m_list = [mats["metal_dark_pole"], mats["glass_clear"], mats["billboard_neon"], mats["wood_bench"], mats["emit_cool_led"]]
    # 4 Steel support posts
    for sx in (-2.2, 2.2):
        bm_add_cylinder(bm, (sx, 0.75, 1.35), 0.07, 0.07, 2.70, segs=12, mat_idx=0)
        bm_add_cylinder(bm, (sx, -0.65, 1.35), 0.07, 0.07, 2.70, segs=12, mat_idx=0)
    # Curved cantilevered steel & glass canopy roof
    bm_add_box(bm, (0, 0.0, 2.72), (4.9, 1.95, 0.14), mat_idx=0, bevel_width=0.04, bevel_segs=2)
    bm_add_box(bm, (0, 0.0, 2.80), (4.6, 1.65, 0.05), mat_idx=1)
    bm_add_box(bm, (0, 0.0, 2.63), (3.8, 0.18, 0.05), mat_idx=4)
    # Back glass panels + glowing side ad lightbox
    bm_add_box(bm, (0, 0.75, 1.45), (4.2, 0.05, 2.25), mat_idx=1)
    bm_add_box(bm, (2.2, 0.05, 1.42), (0.20, 1.35, 2.15), mat_idx=0)
    bm_add_box(bm, (2.2, 0.05, 1.42), (0.24, 1.18, 1.88), mat_idx=2)
    # Waiting bench inside shelter
    bm_add_box(bm, (-0.35, 0.42, 0.48), (2.8, 0.48, 0.08), mat_idx=3)
    for lx in (-1.4, 0.7):
        bm_add_box(bm, (lx, 0.42, 0.24), (0.08, 0.42, 0.48), mat_idx=0)
    return finalize_bmesh_object("Prop_Bus_Shelter", bm, m_list, col)


def build_neon_billboard(mats, col):
    bm = bmesh.new()
    m_list = [mats["metal_dark_pole"], mats["metal_galvanized"], mats["billboard_neon"], mats["emit_cyan_neon"]]
    for sx in (-3.6, 3.6):
        bm_add_cylinder(bm, (sx, 0, 5.5), 0.34, 0.28, 11.0, segs=14, mat_idx=0)
    bm_add_box(bm, (0, 0, 9.6), (11.6, 0.65, 5.2), mat_idx=0, bevel_width=0.08, bevel_segs=1)
    # Front & back glowing billboard faces
    bm_add_box(bm, (0, -0.35, 9.6), (11.1, 0.06, 4.7), mat_idx=2)
    bm_add_box(bm, (0,  0.35, 9.6), (11.1, 0.06, 4.7), mat_idx=2)
    # Maintenance catwalk + floodlight arms
    bm_add_box(bm, (0, -0.95, 6.85), (11.4, 0.85, 0.12), mat_idx=1)
    for fx in (-4.2, -1.4, 1.4, 4.2):
        bm_add_box(bm, (fx, -1.25, 12.25), (0.12, 1.4, 0.12), mat_idx=1)
        bm_add_box(bm, (fx, -1.85, 12.15), (0.42, 0.25, 0.16), mat_idx=3)
    return finalize_bmesh_object("Prop_Neon_Billboard", bm, m_list, col)


def build_utility_box(mats, col):
    bm = bmesh.new()
    m_list = [mats["concrete_viaduct"], mats["metal_galvanized"], mats["metal_dark_pole"]]
    bm_add_box(bm, (0, 0, 0.12), (1.35, 0.88, 0.24), mat_idx=0)
    bm_add_box(bm, (0, 0, 0.92), (1.18, 0.72, 1.38), mat_idx=1, bevel_width=0.03, bevel_segs=1)
    for vz in np.linspace(0.45, 1.35, 7):
        bm_add_box(bm, (0, -0.37, float(vz)), (0.86, 0.03, 0.045), mat_idx=2)
    return finalize_bmesh_object("Prop_Utility_Cabinet", bm, m_list, col)


def build_parked_car(mats, col, style="coupe"):
    """Detailed ambient parked car (for Ventura car meets, dealerships, streets & garages)."""
    bm = bmesh.new()
    body_mat = mats["metal_paint_red"] if style == "coupe" else mats["metal_paint_silver"]
    m_list = [body_mat, mats["glass_tinted"], mats["rubber_dark"], mats["metal_galvanized"], mats["emit_cool_led"], mats["emit_red_signal"]]
    # Lower sculpted chassis
    bm_add_box(bm, (0, 0, 0.62), (1.92, 4.55, 0.64), mat_idx=0, bevel_width=0.14, bevel_segs=2)
    # Aerodynamic cabin greenhouse
    bm_add_box(bm, (0, -0.22, 1.12), (1.58, 2.25, 0.56), mat_idx=1, bevel_width=0.16, bevel_segs=2)
    bm_add_box(bm, (0, -0.22, 1.36), (1.46, 1.65, 0.12), mat_idx=0, bevel_width=0.04, bevel_segs=1)
    # Rear GT spoiler on coupe
    if style == "coupe":
        bm_add_box(bm, (0, -2.02, 1.12), (1.76, 0.28, 0.06), mat_idx=2)
        for sx in (-0.55, 0.55):
            bm_add_box(bm, (sx, -2.00, 0.98), (0.06, 0.16, 0.24), mat_idx=2)
    # 4 Wheels with tires + metallic rims
    for wx in (-0.92, 0.92):
        for wy in (-1.38, 1.38):
            bm_add_cylinder(bm, (wx, wy, 0.35), 0.35, 0.35, 0.26, segs=18, mat_idx=2, rot=Euler((0, math.pi / 2, 0)))
            bm_add_cylinder(bm, (wx * 1.04, wy, 0.35), 0.23, 0.23, 0.20, segs=12, mat_idx=3, rot=Euler((0, math.pi / 2, 0)))
    # Headlights & LED taillights
    for lx in (-0.64, 0.64):
        bm_add_box(bm, (lx,  2.26, 0.68), (0.38, 0.08, 0.14), mat_idx=4)
        bm_add_box(bm, (lx, -2.26, 0.72), (0.44, 0.08, 0.12), mat_idx=5)
    return finalize_bmesh_object(f"Prop_Car_{style}", bm, m_list, col)


def build_harbor_crane(mats, col):
    """Monumental Ship-To-Shore (STS) Container Port Gantry Crane (48m tall) for Pacific Heights Harbor."""
    bm = bmesh.new()
    m_list = [mats["metal_paint_red"], mats["metal_paint_yellow"], mats["metal_dark_pole"], mats["emit_red_signal"], mats["emit_cool_led"]]
    # 4 Portal A-frame legs spanning 18m x 16m
    for sx in (-8.5, 8.5):
        for sy in (-7.5, 7.5):
            bm_add_box(bm, (sx, sy, 1.4), (1.8, 3.6, 2.2), mat_idx=2)
            bm_add_tube_along_curve(bm, [(sx, sy, 2.2), (sx * 0.78, sy * 0.78, 34.0)], [0.85, 0.65], segs=8, mat_idx=0)
    # Cross portal beams at multiple levels
    for hz in (12.0, 24.0, 34.0):
        s = 1.0 - (hz / 34.0) * 0.22
        bm_add_box(bm, (0, -7.5 * s, hz), (17.2 * s, 1.1, 1.3), mat_idx=0)
        bm_add_box(bm, (0,  7.5 * s, hz), (17.2 * s, 1.1, 1.3), mat_idx=0)
        bm_add_box(bm, (-8.5 * s, 0, hz), (1.1, 15.2 * s, 1.3), mat_idx=0)
        bm_add_box(bm, ( 8.5 * s, 0, hz), (1.1, 15.2 * s, 1.3), mat_idx=0)
    # Upper A-frame apex tower (up to 49m)
    for sy in (-5.8, 5.8):
        bm_add_tube_along_curve(bm, [(-6.6, sy, 34.0), (0, sy, 48.5), (6.6, sy, 34.0)], [0.55, 0.50, 0.55], segs=8, mat_idx=1)
    # Long horizontal ocean-side + land-side girder boom (68m long)
    bm_add_box(bm, (8.0, -3.2, 34.5), (68.0, 0.95, 1.85), mat_idx=0)
    bm_add_box(bm, (8.0,  3.2, 34.5), (68.0, 0.95, 1.85), mat_idx=0)
    for bx in np.linspace(-24.0, 40.0, 12):
        bm_add_box(bm, (float(bx), 0, 34.5), (0.65, 6.4, 1.1), mat_idx=1)
    # Stay cables from apex to boom ends
    for sy in (-3.2, 3.2):
        bm_add_tube_along_curve(bm, [(0, sy, 48.2), (39.0, sy, 35.2)], [0.14, 0.14], segs=6, mat_idx=2)
        bm_add_tube_along_curve(bm, [(0, sy, 48.2), (-23.0, sy, 35.2)], [0.14, 0.14], segs=6, mat_idx=2)
    # Machinery house & operator trolley cab + floodlights + red aviation beacons
    bm_add_box(bm, (-3.0, 0, 37.5), (11.5, 6.2, 4.4), mat_idx=1)
    bm_add_box(bm, (22.0, 0, 31.8), (4.2, 3.2, 2.8), mat_idx=2)
    bm_add_box(bm, (22.0, 0, 30.2), (3.4, 2.4, 0.25), mat_idx=4)
    for sy in (-5.8, 5.8):
        bm_add_uv_sphere(bm, (0, sy, 49.2), 0.55, segs=10, rings=6, mat_idx=3)
    return finalize_bmesh_object("Hero_Harbor_STS_Crane", bm, m_list, col)


def build_california_palm(mats, col, variant: int = 0):
    """Iconic Ventura Bay / Southern California tall curved Fan Palm with ringed trunk & arched 3D fronds."""
    bm = bmesh.new()
    m_list = [mats["palm_bark"], mats["foliage_palm"]]
    H = 14.5 if variant == 0 else 11.8
    lean_x = 1.45 if variant == 0 else -1.10
    lean_y = 0.65 if variant == 0 else 0.95
    # Curved ringed trunk
    pts = []
    rads = []
    for k in range(18):
        t = k / 17.0
        px = lean_x * (t ** 1.6)
        py = lean_y * math.sin(t * math.pi * 0.7)
        pz = H * t
        pts.append((px, py, pz))
        rads.append(0.36 * (1.0 - 0.52 * t) + 0.025 * (k % 2))
    bm_add_tube_along_curve(bm, pts, rads, segs=10, mat_idx=0)
    crown = Vector(pts[-1])
    bm_add_uv_sphere(bm, crown, 0.42, segs=10, rings=6, mat_idx=0)
    # 16 Arched 3D palm fronds radiating in 2 tiers
    n_fronds = 16
    for fi in range(n_fronds):
        ang = (2.0 * math.pi * fi / n_fronds) + (0.22 if fi % 2 else 0.0)
        pitch = 0.35 if fi % 2 == 0 else -0.18
        ca, sa = math.cos(ang), math.sin(ang)
        fl = 3.4 if variant == 0 else 2.9
        # Frond spine + sculpted V-shaped leaflets
        prev_l = prev_r = prev_c = None
        for s in range(7):
            u = s / 6.0
            dist = fl * u
            dz = dist * math.sin(pitch) - 1.55 * (u ** 2.1)
            c_pt = crown + Vector((ca * dist, sa * dist, dz))
            w = 0.62 * math.sin(u * math.pi * 0.92 + 0.08)
            perp = Vector((-sa, ca, 0.0))
            droop = Vector((0.0, 0.0, -0.22 * w))
            vc = bm.verts.new(c_pt)
            vl = bm.verts.new(c_pt + perp * w + droop)
            vr = bm.verts.new(c_pt - perp * w + droop)
            if prev_c is not None:
                for quad in ((prev_c, vc, vl, prev_l), (prev_c, prev_r, vr, vc)):
                    try:
                        f = bm.faces.new(quad)
                        f.material_index = 1
                    except ValueError:
                        pass
            prev_c, prev_l, prev_r = vc, vl, vr
    return finalize_bmesh_object(f"Flora_California_Palm_{variant}", bm, m_list, col)


def build_urban_tree(mats, col):
    """Multi-branch urban avenue & park shade tree with sculpted organic foliage clusters."""
    bm = bmesh.new()
    m_list = [mats["palm_bark"], mats["foliage_urban"]]
    bm_add_tube_along_curve(bm, [(0, 0, 0), (0.08, 0.05, 1.8), (-0.05, 0.1, 3.5)], [0.34, 0.25, 0.18], segs=10, mat_idx=0)
    branches = [
        [(0, 0.08, 3.2), (1.3, 0.6, 5.1), (2.2, 1.1, 6.4)],
        [(0, 0.08, 3.3), (-1.4, 0.8, 5.2), (-2.1, 1.4, 6.5)],
        [(0, 0.08, 3.1), (0.4, -1.5, 5.0), (0.8, -2.3, 6.3)],
        [(0, 0.08, 3.4), (-0.6, -1.2, 5.4), (-1.0, -1.9, 6.8)],
        [(0, 0.08, 3.4), (0.1, 0.2, 6.0), (0.2, 0.3, 7.6)],
    ]
    for br in branches:
        bm_add_tube_along_curve(bm, br, [0.16, 0.10, 0.05], segs=7, mat_idx=0)
        tip = Vector(br[-1])
        bm_add_uv_sphere(bm, tip, 1.75, segs=10, rings=7, mat_idx=1, scale=(1.15, 1.10, 0.85))
    bm_add_uv_sphere(bm, (0, 0, 6.4), 2.1, segs=12, rings=8, mat_idx=1, scale=(1.2, 1.15, 0.88))
    return finalize_bmesh_object("Flora_Urban_Broadleaf", bm, m_list, col)


def build_mountain_pine(mats, col):
    """Layered California coastal / mountain conifer for Ventura Canyon Mountain Roads & Hills."""
    bm = bmesh.new()
    m_list = [mats["palm_bark"], mats["foliage_pine"]]
    bm_add_cylinder(bm, (0, 0, 6.5), 0.42, 0.08, 13.0, segs=10, mat_idx=0)
    # 8 Overlapping sculpted conical needle tiers
    for k in range(8):
        t = k / 7.0
        z_base = 2.6 + t * 9.8
        r_bot = 3.2 * (1.0 - 0.72 * t)
        h_tier = 2.6 - 0.8 * t
        bm_add_cylinder(bm, (0, 0, z_base + h_tier * 0.5), r_bot, 0.08, h_tier, segs=11, mat_idx=1, rot=Euler((0, 0, k * 0.45)))
    return finalize_bmesh_object("Flora_Mountain_Pine", bm, m_list, col)


def import_polyhaven_cc0_samples(col):
    """Imports real downloaded Poly Haven CC0 3D models into the Blender library for genuine photogrammetry props."""
    imported = []
    for asset_name in ("power_box_01", "Barrel_01", "boulder_01", "covered_car"):
        folder = CC0_MOD_DIR / asset_name
        gltfs = sorted(folder.glob("*.gltf")) + sorted(folder.glob("*.glb"))
        if not gltfs:
            continue
        before = set(bpy.data.objects)
        try:
            bpy.ops.import_scene.gltf(filepath=str(gltfs[0]))
            after = set(bpy.data.objects) - before
            tris = 0
            for o in after:
                for c in list(o.users_collection):
                    c.objects.unlink(o)
                col.objects.link(o)
                if o.type == "MESH":
                    tris += len(o.data.polygons)
            imported.append({"asset": asset_name, "objects": len(after), "polys": tris, "license": "CC0 1.0 (Poly Haven)"})
            print(f"  [CC0 IMPORT] {asset_name}: {len(after)} objs, {tris} polys")
        except Exception as e:
            print(f"  [WARN] Could not import {asset_name}: {e}")
    return imported


def main():
    print(f"=== BLENDER {bpy.app.version_string} — BUILDING VENTURA METROPOLITAN MASTER ASSET LIBRARY ===")
    clear_scene()
    mats = setup_materials()

    col_lamps = get_or_create_collection("01_Streetlights_3000Tris")
    col_rail  = get_or_create_collection("02_Elevated_Railway_And_Train")
    col_props = get_or_create_collection("03_Urban_Props_And_Harbor")
    col_flora = get_or_create_collection("04_Vegetation_And_Palms")
    col_cc0   = get_or_create_collection("05_PolyHaven_CC0_Models")

    audit = {"blender_version": bpy.app.version_string, "streetlights": {}, "railway": {}, "props": {}, "flora": {}, "polyhaven_cc0": []}

    # 1. Six ~3,000-triangle streetlight models (spread along X so opening the .blend shows a neat showcase line!)
    lamp_builders = [
        ("lamp_avenue_double", build_lamp_avenue_double),
        ("lamp_highway_cobra", build_lamp_highway_cobra),
        ("lamp_residential",   build_lamp_residential),
        ("lamp_sidewalk_ped",  build_lamp_sidewalk_ped),
        ("lamp_parking_flood", build_lamp_parking_flood),
        ("lamp_industrial",    build_lamp_industrial),
    ]
    for idx, (key, fn) in enumerate(lamp_builders):
        obj, tris = fn(mats, col_lamps)
        npz_tris = export_obj_to_npz(obj, TPL_DIR / f"{key}.npz")
        obj.location = (idx * 8.0, 0.0, 0.0)
        audit["streetlights"][key] = {"blender_name": obj.name, "triangles": npz_tris}
        print(f"  [LAMP 3K AUDIT] {key:22s} -> {npz_tris:5d} triangles")

    # 2. Elevated Railway & Train
    rail_items = [
        ("rail_track_20m",   lambda: build_rail_track_segment(mats, col_rail), (0, 20, 0)),
        ("rail_pier",        lambda: build_rail_pier(mats, col_rail),          (16, 20, 0)),
        ("train_cab_car",    lambda: build_elevated_train_car(mats, col_rail, True),  (32, 20, 0)),
        ("train_mid_car",    lambda: build_elevated_train_car(mats, col_rail, False), (42, 20, 0)),
        ("rail_station_88m", lambda: build_elevated_station(mats, col_rail),   (70, 20, 0)),
    ]
    for key, fn, loc in rail_items:
        obj, tris = fn()
        npz_tris = export_obj_to_npz(obj, TPL_DIR / f"{key}.npz")
        obj.location = loc
        audit["railway"][key] = {"blender_name": obj.name, "triangles": npz_tris}
        print(f"  [RAIL] {key:22s} -> {npz_tris:6d} triangles")

    # 3. Urban Props & Harbor STS Crane
    prop_items = [
        ("prop_traffic_light", lambda: build_traffic_light_cantilever(mats, col_props), (0, -14, 0)),
        ("prop_fire_hydrant",  lambda: build_fire_hydrant(mats, col_props),             (10, -14, 0)),
        ("prop_park_bench",    lambda: build_park_bench(mats, col_props),               (14, -14, 0)),
        ("prop_trash_bin",     lambda: build_trash_bin(mats, col_props),                (18, -14, 0)),
        ("prop_bus_shelter",   lambda: build_bus_shelter(mats, col_props),              (24, -14, 0)),
        ("prop_billboard",     lambda: build_neon_billboard(mats, col_props),           (38, -14, 0)),
        ("prop_utility_box",   lambda: build_utility_box(mats, col_props),              (50, -14, 0)),
        ("prop_car_coupe",     lambda: build_parked_car(mats, col_props, "coupe"),      (56, -14, 0)),
        ("prop_car_sedan",     lambda: build_parked_car(mats, col_props, "sedan"),      (62, -14, 0)),
        ("hero_harbor_crane",  lambda: build_harbor_crane(mats, col_props),             (95, -14, 0)),
    ]
    for key, fn, loc in prop_items:
        obj, tris = fn()
        npz_tris = export_obj_to_npz(obj, TPL_DIR / f"{key}.npz")
        obj.location = loc
        audit["props"][key] = {"blender_name": obj.name, "triangles": npz_tris}
        print(f"  [PROP] {key:22s} -> {npz_tris:6d} triangles")

    # 4. Vegetation & Flora
    flora_items = [
        ("flora_palm_0",       lambda: build_california_palm(mats, col_flora, 0), (0, -32, 0)),
        ("flora_palm_1",       lambda: build_california_palm(mats, col_flora, 1), (10, -32, 0)),
        ("flora_urban_tree",   lambda: build_urban_tree(mats, col_flora),         (20, -32, 0)),
        ("flora_mountain_pine",lambda: build_mountain_pine(mats, col_flora),      (32, -32, 0)),
    ]
    for key, fn, loc in flora_items:
        obj, tris = fn()
        npz_tris = export_obj_to_npz(obj, TPL_DIR / f"{key}.npz")
        obj.location = loc
        audit["flora"][key] = {"blender_name": obj.name, "triangles": npz_tris}
        print(f"  [FLORA] {key:21s} -> {npz_tris:6d} triangles")

    # 5. Import real Poly Haven CC0 models into the .blend file
    audit["polyhaven_cc0"] = import_polyhaven_cc0_samples(col_cc0)
    for i, o in enumerate(col_cc0.objects):
        o.location = (i * 12.0, -52.0, 0.0)

    # Save native Blender 5.3.1 .blend project!
    blend_path = BLEND_DIR / "ventura_asset_library.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
    print(f"[OK] Saved native Blender 5.3.1 asset library: {blend_path} ({blend_path.stat().st_size / 1e6:.2f} MB)")

    (TPL_DIR / "asset_audit.json").write_text(json.dumps(audit, indent=2))
    print(f"[OK] Saved triangle audit to {TPL_DIR / 'asset_audit.json'}")


if __name__ == "__main__":
    main()
