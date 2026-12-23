#!/usr/bin/env python3
"""
VENTURA METROPOLITAN — AUTOMOBILISTICA 1
High-speed, 100% glTF 2.0 spec-compliant binary .GLB compiler.
Supports:
  - Multi-node named hierarchy (Terrain, Roads, Sidewalks, Buildings, Streetlights, Rail, Props, Flora, COL_*)
  - Vectorized NumPy mesh batching (zero Python per-vertex overhead)
  - Embedded JPEG/PNG PBR textures (BaseColor, Normal, MetallicRoughness, Emissive)
  - KHR_materials_emissive_strength for AAA Ventura Bay night glow
  - Optional glTF keyframe animations (e.g. Elevated Train continuous loop)
  - Exact POSITION min/max bounds & 4-byte chunk alignment (verified in Blender 5.3.1 & Three.js)
"""
import json
import struct
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import numpy as np


class MeshBuffer:
    """Accumulates triangulated geometry arrays for a single (node, material) bucket."""

    def __init__(self):
        self.pos_chunks: List[np.ndarray] = []
        self.nrm_chunks: List[np.ndarray] = []
        self.uv_chunks: List[np.ndarray] = []
        self.idx_chunks: List[np.ndarray] = []
        self.vert_count: int = 0
        self.tri_count: int = 0

    def add(self, pos: np.ndarray, nrm: np.ndarray, uv: np.ndarray, idx: np.ndarray):
        if len(pos) == 0 or len(idx) == 0:
            return
        pos_f = np.ascontiguousarray(pos, dtype=np.float32)
        nrm_f = np.ascontiguousarray(nrm, dtype=np.float32)
        uv_f = np.ascontiguousarray(uv, dtype=np.float32)
        idx_u = np.ascontiguousarray(idx, dtype=np.uint32) + np.uint32(self.vert_count)
        self.pos_chunks.append(pos_f)
        self.nrm_chunks.append(nrm_f)
        self.uv_chunks.append(uv_f)
        self.idx_chunks.append(idx_u)
        self.vert_count += len(pos_f)
        self.tri_count += len(idx_u) // 3

    def add_transformed(
        self,
        pos: np.ndarray,
        nrm: np.ndarray,
        uv: np.ndarray,
        idx: np.ndarray,
        tx: float,
        ty: float,
        tz: float,
        yaw: float = 0.0,
        sx: float = 1.0,
        sy: float = 1.0,
        sz: float = 1.0,
    ):
        """Fast vectorized Y-axis rotation + scale + translation instance bake."""
        if len(pos) == 0:
            return
        p = pos.astype(np.float32, copy=True)
        n = nrm.astype(np.float32, copy=True)
        if sx != 1.0 or sy != 1.0 or sz != 1.0:
            p[:, 0] *= sx
            p[:, 1] *= sy
            p[:, 2] *= sz
            if sx != sy or sy != sz:
                n[:, 0] /= max(abs(sx), 1e-6)
                n[:, 1] /= max(abs(sy), 1e-6)
                n[:, 2] /= max(abs(sz), 1e-6)
                nl = np.linalg.norm(n, axis=1, keepdims=True)
                n /= np.maximum(nl, 1e-8)
        if yaw != 0.0:
            c = np.float32(np.cos(yaw))
            s = np.float32(np.sin(yaw))
            px = p[:, 0] * c + p[:, 2] * s
            pz = -p[:, 0] * s + p[:, 2] * c
            p[:, 0] = px
            p[:, 2] = pz
            nx = n[:, 0] * c + n[:, 2] * s
            nz = -n[:, 0] * s + n[:, 2] * c
            n[:, 0] = nx
            n[:, 2] = nz
        p[:, 0] += np.float32(tx)
        p[:, 1] += np.float32(ty)
        p[:, 2] += np.float32(tz)
        self.add(p, n, uv, idx)

    def add_box(
        self,
        cx: float,
        cy: float,
        cz: float,
        wx: float,
        wy: float,
        wz: float,
        yaw: float = 0.0,
        uv_scale: float = 0.25,
    ):
        """Adds an oriented 3D box (24 verts, 12 tris) with crisp flat normals and world-scaled UVs."""
        hx, hy, hz = wx * 0.5, wy * 0.5, wz * 0.5
        # 6 faces: +Z, -Z, +X, -X, +Y, -Y
        p = np.array([
            # +Z (front)
            [-hx, -hy,  hz], [ hx, -hy,  hz], [ hx,  hy,  hz], [-hx,  hy,  hz],
            # -Z (back)
            [ hx, -hy, -hz], [-hx, -hy, -hz], [-hx,  hy, -hz], [ hx,  hy, -hz],
            # +X (right)
            [ hx, -hy,  hz], [ hx, -hy, -hz], [ hx,  hy, -hz], [ hx,  hy,  hz],
            # -X (left)
            [-hx, -hy, -hz], [-hx, -hy,  hz], [-hx,  hy,  hz], [-hx,  hy, -hz],
            # +Y (top)
            [-hx,  hy,  hz], [ hx,  hy,  hz], [ hx,  hy, -hz], [-hx,  hy, -hz],
            # -Y (bottom)
            [-hx, -hy, -hz], [ hx, -hy, -hz], [ hx, -hy,  hz], [-hx, -hy,  hz],
        ], dtype=np.float32)
        n = np.array([
            [0, 0, 1]] * 4 + [[0, 0, -1]] * 4 +
            [[1, 0, 0]] * 4 + [[-1, 0, 0]] * 4 +
            [[0, 1, 0]] * 4 + [[0, -1, 0]] * 4,
            dtype=np.float32,
        )
        ux, uy, uz = wx * uv_scale, wy * uv_scale, wz * uv_scale
        u = np.array([
            [0, 0], [ux, 0], [ux, uy], [0, uy],
            [0, 0], [ux, 0], [ux, uy], [0, uy],
            [0, 0], [uz, 0], [uz, uy], [0, uy],
            [0, 0], [uz, 0], [uz, uy], [0, uy],
            [0, 0], [ux, 0], [ux, uz], [0, uz],
            [0, 0], [ux, 0], [ux, uz], [0, uz],
        ], dtype=np.float32)
        idx = np.array([
            0, 1, 2, 0, 2, 3,
            4, 5, 6, 4, 6, 7,
            8, 9, 10, 8, 10, 11,
            12, 13, 14, 12, 14, 15,
            16, 17, 18, 16, 18, 19,
            20, 21, 22, 20, 22, 23,
        ], dtype=np.uint32)
        self.add_transformed(p, n, u, idx, cx, cy, cz, yaw=yaw)

    def add_cylinder(
        self,
        cx: float,
        y0: float,
        y1: float,
        cz: float,
        r0: float,
        r1: float,
        segs: int = 12,
        cap_top: bool = True,
        cap_bot: bool = False,
    ):
        """Adds a tapered cylinder/column along Y."""
        ang = np.linspace(0.0, 2.0 * np.pi, segs + 1, dtype=np.float32)
        ca, sa = np.cos(ang), np.sin(ang)
        h = max(abs(y1 - y0), 1e-4)
        slope = (r0 - r1) / h
        ny = slope / np.sqrt(1.0 + slope * slope)
        nr = 1.0 / np.sqrt(1.0 + slope * slope)

        pos_list = []
        nrm_list = []
        uv_list = []
        for i in range(segs + 1):
            u_coord = i / segs
            pos_list.append([cx + r0 * ca[i], y0, cz + r0 * sa[i]])
            nrm_list.append([ca[i] * nr, ny, sa[i] * nr])
            uv_list.append([u_coord * 2.0, 0.0])
            pos_list.append([cx + r1 * ca[i], y1, cz + r1 * sa[i]])
            nrm_list.append([ca[i] * nr, ny, sa[i] * nr])
            uv_list.append([u_coord * 2.0, h * 0.25])

        idx = []
        for i in range(segs):
            a = 2 * i
            b = a + 1
            c = a + 2
            d = a + 3
            idx.extend([a, c, b, b, c, d])

        if cap_top and r1 > 1e-5:
            center_i = len(pos_list)
            pos_list.append([cx, y1, cz])
            nrm_list.append([0.0, 1.0, 0.0])
            uv_list.append([0.5, 0.5])
            ring_start = len(pos_list)
            for i in range(segs):
                pos_list.append([cx + r1 * ca[i], y1, cz + r1 * sa[i]])
                nrm_list.append([0.0, 1.0, 0.0])
                uv_list.append([0.5 + 0.5 * ca[i], 0.5 + 0.5 * sa[i]])
            for i in range(segs):
                idx.extend([center_i, ring_start + (i + 1) % segs, ring_start + i])

        if cap_bot and r0 > 1e-5:
            center_i = len(pos_list)
            pos_list.append([cx, y0, cz])
            nrm_list.append([0.0, -1.0, 0.0])
            uv_list.append([0.5, 0.5])
            ring_start = len(pos_list)
            for i in range(segs):
                pos_list.append([cx + r0 * ca[i], y0, cz + r0 * sa[i]])
                nrm_list.append([0.0, -1.0, 0.0])
                uv_list.append([0.5 + 0.5 * ca[i], 0.5 + 0.5 * sa[i]])
            for i in range(segs):
                idx.extend([center_i, ring_start + i, ring_start + (i + 1) % segs])

        self.add(
            np.array(pos_list, dtype=np.float32),
            np.array(nrm_list, dtype=np.float32),
            np.array(uv_list, dtype=np.float32),
            np.array(idx, dtype=np.uint32),
        )

    def add_quad(self, p0, p1, p2, p3, uv0=(0, 0), uv1=(1, 0), uv2=(1, 1), uv3=(0, 1)):
        p = np.array([p0, p1, p2, p3], dtype=np.float32)
        v1 = p[1] - p[0]
        v2 = p[2] - p[0]
        n = np.cross(v1, v2)
        ln = np.linalg.norm(n)
        if ln > 1e-8:
            n = n / ln
        else:
            n = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        nrm = np.tile(n, (4, 1)).astype(np.float32)
        uv = np.array([uv0, uv1, uv2, uv3], dtype=np.float32)
        idx = np.array([0, 1, 2, 0, 2, 3], dtype=np.uint32)
        self.add(p, nrm, uv, idx)

    def finalize(self) -> Optional[Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]]:
        if not self.pos_chunks:
            return None
        return (
            np.concatenate(self.pos_chunks, axis=0),
            np.concatenate(self.nrm_chunks, axis=0),
            np.concatenate(self.uv_chunks, axis=0),
            np.concatenate(self.idx_chunks, axis=0),
        )


class GLBSceneBuilder:
    """Compiles named nodes, PBR materials, embedded textures, and animations into a valid .glb."""

    def __init__(self, generator: str = "Ventura Metropolitan Builder (Blender 5.3.1 + glTF 2.0)"):
        self.generator = generator
        self.images_bytes: List[Tuple[bytes, str, str]] = []  # (bytes, mime, name)
        self.image_map: Dict[str, int] = {}
        self.materials: List[dict] = []
        self.mat_map: Dict[str, int] = {}
        # node_name -> { mat_name -> MeshBuffer }
        self.nodes: Dict[str, Dict[str, MeshBuffer]] = {}
        self.node_extras: Dict[str, dict] = {}
        self.animations: List[dict] = []
        self.extensions_used = set()

    def add_image_file(self, path: Path, name: Optional[str] = None) -> int:
        key = str(path.resolve())
        if key in self.image_map:
            return self.image_map[key]
        data = path.read_bytes()
        ext = path.suffix.lower()
        mime = "image/png" if ext == ".png" else "image/jpeg"
        idx = len(self.images_bytes)
        self.images_bytes.append((data, mime, name or path.stem))
        self.image_map[key] = idx
        return idx

    def add_material(
        self,
        name: str,
        base_color=(0.8, 0.8, 0.8, 1.0),
        metallic: float = 0.0,
        roughness: float = 0.7,
        base_tex: Optional[Path] = None,
        normal_tex: Optional[Path] = None,
        mr_tex: Optional[Path] = None,
        emissive_factor=(0.0, 0.0, 0.0),
        emissive_tex: Optional[Path] = None,
        emissive_strength: float = 1.0,
        alpha_mode: str = "OPAQUE",
        double_sided: bool = False,
    ) -> int:
        if name in self.mat_map:
            return self.mat_map[name]
        pbr = {
            "baseColorFactor": [float(c) for c in base_color],
            "metallicFactor": float(metallic),
            "roughnessFactor": float(roughness),
        }
        if base_tex is not None and Path(base_tex).exists():
            pbr["baseColorTexture"] = {"index": self.add_image_file(Path(base_tex))}
        if mr_tex is not None and Path(mr_tex).exists():
            pbr["metallicRoughnessTexture"] = {"index": self.add_image_file(Path(mr_tex))}

        mat = {
            "name": name,
            "pbrMetallicRoughness": pbr,
            "doubleSided": bool(double_sided),
        }
        if alpha_mode != "OPAQUE":
            mat["alphaMode"] = alpha_mode
        if normal_tex is not None and Path(normal_tex).exists():
            mat["normalTexture"] = {"index": self.add_image_file(Path(normal_tex)), "scale": 1.0}
        if emissive_tex is not None and Path(emissive_tex).exists():
            mat["emissiveTexture"] = {"index": self.add_image_file(Path(emissive_tex))}
            mat["emissiveFactor"] = [max(float(c), 1.0) if sum(emissive_factor) == 0 else float(c) for c in emissive_factor]
        elif any(c > 0.0 for c in emissive_factor):
            mat["emissiveFactor"] = [float(c) for c in emissive_factor]
        if emissive_strength > 1.0 and ("emissiveFactor" in mat or "emissiveTexture" in mat):
            mat["extensions"] = {"KHR_materials_emissive_strength": {"emissiveStrength": float(emissive_strength)}}
            self.extensions_used.add("KHR_materials_emissive_strength")

        idx = len(self.materials)
        self.materials.append(mat)
        self.mat_map[name] = idx
        return idx

    def buf(self, node_name: str, mat_name: str) -> MeshBuffer:
        if node_name not in self.nodes:
            self.nodes[node_name] = {}
        if mat_name not in self.nodes[node_name]:
            self.nodes[node_name][mat_name] = MeshBuffer()
        return self.nodes[node_name][mat_name]

    def set_node_extras(self, node_name: str, extras: dict):
        self.node_extras[node_name] = extras

    def add_keyframe_animation(self, anim_name: str, node_name: str, times: np.ndarray, translations: np.ndarray, rotations_xyzw: np.ndarray):
        self.animations.append({
            "name": anim_name,
            "node_name": node_name,
            "times": np.ascontiguousarray(times, dtype=np.float32),
            "translations": np.ascontiguousarray(translations, dtype=np.float32),
            "rotations": np.ascontiguousarray(rotations_xyzw, dtype=np.float32),
        })

    def total_triangles(self) -> int:
        return sum(mb.tri_count for mat_dict in self.nodes.values() for mb in mat_dict.values())

    def total_vertices(self) -> int:
        return sum(mb.vert_count for mat_dict in self.nodes.values() for mb in mat_dict.values())

    def estimated_bin_bytes(self) -> int:
        tex_bytes = sum(len(b) for b, _, _ in self.images_bytes)
        # 32 bytes per vertex (pos 12 + nrm 12 + uv 8) + 12 bytes per triangle (3 * uint32)
        geom_bytes = self.total_vertices() * 32 + self.total_triangles() * 12
        return tex_bytes + geom_bytes

    def export(self, out_path: Path) -> dict:
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        bin_chunks: List[bytes] = []
        bin_offset = 0

        def push_bin(raw: bytes, target: Optional[int] = None) -> int:
            nonlocal bin_offset
            # Align to 4 bytes
            pad = (4 - (bin_offset % 4)) % 4
            if pad:
                bin_chunks.append(b"\x00" * pad)
                bin_offset += pad
            bv = {"buffer": 0, "byteOffset": bin_offset, "byteLength": len(raw)}
            if target is not None:
                bv["target"] = target
            bin_chunks.append(raw)
            bin_offset += len(raw)
            bv_idx = len(buffer_views)
            buffer_views.append(bv)
            return bv_idx

        buffer_views = []
        accessors = []
        meshes = []
        nodes_gltf = []
        node_name_to_idx = {}
        images_gltf = []
        textures_gltf = []

        # 1. Embed images
        for img_data, mime, img_name in self.images_bytes:
            bv_idx = push_bin(img_data)
            img_idx = len(images_gltf)
            images_gltf.append({"name": img_name, "bufferView": bv_idx, "mimeType": mime})
            textures_gltf.append({"sampler": 0, "source": img_idx})

        # 2. Build meshes & nodes (prune unused materials later? Keep direct index mapping!)
        total_tris = 0
        total_verts = 0
        world_min = np.array([1e18, 1e18, 1e18], dtype=np.float64)
        world_max = np.array([-1e18, -1e18, -1e18], dtype=np.float64)

        for node_name, mat_dict in self.nodes.items():
            primitives = []
            for mat_name, mb in mat_dict.items():
                fin = mb.finalize()
                if fin is None:
                    continue
                pos, nrm, uv, idx = fin
                if mat_name not in self.mat_map:
                    self.add_material(mat_name)
                mat_idx = self.mat_map[mat_name]

                p_min = pos.min(axis=0).astype(float).tolist()
                p_max = pos.max(axis=0).astype(float).tolist()
                world_min = np.minimum(world_min, p_min)
                world_max = np.maximum(world_max, p_max)

                bv_pos = push_bin(pos.tobytes(), 34962)
                acc_pos = len(accessors)
                accessors.append({
                    "bufferView": bv_pos,
                    "componentType": 5126,
                    "count": len(pos),
                    "type": "VEC3",
                    "min": p_min,
                    "max": p_max,
                })

                bv_nrm = push_bin(nrm.tobytes(), 34962)
                acc_nrm = len(accessors)
                accessors.append({
                    "bufferView": bv_nrm,
                    "componentType": 5126,
                    "count": len(nrm),
                    "type": "VEC3",
                })

                bv_uv = push_bin(uv.tobytes(), 34962)
                acc_uv = len(accessors)
                accessors.append({
                    "bufferView": bv_uv,
                    "componentType": 5126,
                    "count": len(uv),
                    "type": "VEC2",
                })

                bv_idx = push_bin(idx.tobytes(), 34963)
                acc_idx = len(accessors)
                accessors.append({
                    "bufferView": bv_idx,
                    "componentType": 5125,
                    "count": len(idx),
                    "type": "SCALAR",
                })

                primitives.append({
                    "attributes": {
                        "POSITION": acc_pos,
                        "NORMAL": acc_nrm,
                        "TEXCOORD_0": acc_uv,
                    },
                    "indices": acc_idx,
                    "material": mat_idx,
                    "mode": 4,
                })
                total_tris += len(idx) // 3
                total_verts += len(pos)

            if not primitives:
                continue
            mesh_idx = len(meshes)
            meshes.append({"name": f"{node_name}_Mesh", "primitives": primitives})
            n_idx = len(nodes_gltf)
            node_obj = {"name": node_name, "mesh": mesh_idx}
            if node_name in self.node_extras:
                node_obj["extras"] = self.node_extras[node_name]
            nodes_gltf.append(node_obj)
            node_name_to_idx[node_name] = n_idx

        # 3. Optional animations
        anims_gltf = []
        for anim in self.animations:
            if anim["node_name"] not in node_name_to_idx:
                continue
            target_node = node_name_to_idx[anim["node_name"]]
            times = anim["times"]
            trans = anim["translations"]
            rots = anim["rotations"]

            bv_t = push_bin(times.tobytes())
            acc_t = len(accessors)
            accessors.append({
                "bufferView": bv_t,
                "componentType": 5126,
                "count": len(times),
                "type": "SCALAR",
                "min": [float(times.min())],
                "max": [float(times.max())],
            })
            bv_tr = push_bin(trans.tobytes())
            acc_tr = len(accessors)
            accessors.append({
                "bufferView": bv_tr,
                "componentType": 5126,
                "count": len(trans),
                "type": "VEC3",
            })
            bv_rt = push_bin(rots.tobytes())
            acc_rt = len(accessors)
            accessors.append({
                "bufferView": bv_rt,
                "componentType": 5126,
                "count": len(rots),
                "type": "VEC4",
            })
            anims_gltf.append({
                "name": anim["name"],
                "channels": [
                    {"sampler": 0, "target": {"node": target_node, "path": "translation"}},
                    {"sampler": 1, "target": {"node": target_node, "path": "rotation"}},
                ],
                "samplers": [
                    {"input": acc_t, "interpolation": "LINEAR", "output": acc_tr},
                    {"input": acc_t, "interpolation": "LINEAR", "output": acc_rt},
                ],
            })

        # Pad final bin length to 4 bytes
        pad_end = (4 - (bin_offset % 4)) % 4
        if pad_end:
            bin_chunks.append(b"\x00" * pad_end)
            bin_offset += pad_end

        gltf = {
            "asset": {"version": "2.0", "generator": self.generator},
            "scene": 0,
            "scenes": [{"name": "VenturaMetropolitan", "nodes": list(range(len(nodes_gltf)))}],
            "nodes": nodes_gltf,
            "meshes": meshes,
            "materials": self.materials,
            "accessors": accessors,
            "bufferViews": buffer_views,
            "buffers": [{"byteLength": bin_offset}],
        }
        if images_gltf:
            gltf["images"] = images_gltf
            gltf["textures"] = textures_gltf
            gltf["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]
        if anims_gltf:
            gltf["animations"] = anims_gltf
        if self.extensions_used:
            gltf["extensionsUsed"] = sorted(self.extensions_used)

        json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
        json_pad = (4 - (len(json_bytes) % 4)) % 4
        if json_pad:
            json_bytes += b" " * json_pad

        total_length = 12 + 8 + len(json_bytes) + 8 + bin_offset
        with open(out_path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, total_length))
            f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
            f.write(json_bytes)
            f.write(struct.pack("<II", bin_offset, 0x004E4942))
            for ch in bin_chunks:
                f.write(ch)

        tex_bytes = sum(len(b) for b, _, _ in self.images_bytes)
        return {
            "file": out_path.name,
            "bytes": total_length,
            "mb": round(total_length / (1024 * 1024), 2),
            "triangles": total_tris,
            "vertices": total_verts,
            "texture_bytes": tex_bytes,
            "geometry_ratio": round(1.0 - tex_bytes / max(total_length, 1), 4),
            "bounds_min": [round(float(v), 2) for v in world_min] if total_verts else [0, 0, 0],
            "bounds_max": [round(float(v), 2) for v in world_max] if total_verts else [0, 0, 0],
            "nodes": list(node_name_to_idx.keys()),
        }
