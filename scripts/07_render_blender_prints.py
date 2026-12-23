#!/usr/bin/env python3
"""
VENTURA METROPOLITAN — AUTOMOBILISTICA 1
Etapa 13: Inspeção Visual Cinematográfica em BLENDER 5.3.1 (Cycles CPU + OpenImageDenoise + AgX)
Usa céu procedural cinematográfico Ventura Bay (sem objetos externos de HDRI fotográfico poluindo o horizonte!)
e renderiza 8 prints em alta definição (1280x720) de ângulos variados das 2 megacidades, pontes, trem elevado,
close-up completo dos 6 postes de ~3.000 triângulos, porto, car meet e túneis de montanha!
"""
import math
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path("/home/antigravity/ventura_metropolitan")
PRINTS = ROOT / "prints"
BLEND = ROOT / "blender"
PRINTS.mkdir(parents=True, exist_ok=True)
BLEND.mkdir(parents=True, exist_ok=True)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 20
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 1
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.55
    return scene


def setup_ventura_procedural_sky(scene, mood="night"):
    """Pure cinematic Ventura Bay gradient sky shader (midnight indigo-cyan-amber glow or coastal dusk/sunrise)."""
    world = bpy.data.worlds.new(f"VenturaSky_{mood}")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")

    # Map Generated Z (0 at horizon, 1 at zenith) smoothly to Ventura Bay sky tones
    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = -0.05
    map_r.inputs["From Max"].default_value = 0.55

    if mood == "night":
        bg.inputs["Strength"].default_value = 0.85
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (0.04, 0.07, 0.14, 1.0)
        e1 = ramp.color_ramp.elements.new(0.14)
        e1.color = (0.14, 0.11, 0.18, 1.0)   # warm Ventura urban horizon skyglow
        e2 = ramp.color_ramp.elements.new(0.38)
        e2.color = (0.025, 0.055, 0.13, 1.0)  # deep coastal indigo
        ramp.color_ramp.elements[-1].position = 1.0
        ramp.color_ramp.elements[-1].color = (0.008, 0.016, 0.042, 1.0)
    elif mood == "dusk":
        bg.inputs["Strength"].default_value = 1.25
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (0.08, 0.06, 0.12, 1.0)
        e1 = ramp.color_ramp.elements.new(0.10)
        e1.color = (0.85, 0.30, 0.18, 1.0)   # glowing California sunset amber-coral
        e2 = ramp.color_ramp.elements.new(0.28)
        e2.color = (0.28, 0.14, 0.32, 1.0)   # twilight violet-magenta
        ramp.color_ramp.elements[-1].position = 1.0
        ramp.color_ramp.elements[-1].color = (0.03, 0.06, 0.16, 1.0)
    else:  # dawn
        bg.inputs["Strength"].default_value = 1.15
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = (0.12, 0.14, 0.22, 1.0)
        e1 = ramp.color_ramp.elements.new(0.12)
        e1.color = (0.72, 0.44, 0.28, 1.0)
        e2 = ramp.color_ramp.elements.new(0.35)
        e2.color = (0.14, 0.26, 0.46, 1.0)
        ramp.color_ramp.elements[-1].position = 1.0
        ramp.color_ramp.elements[-1].color = (0.04, 0.08, 0.18, 1.0)

    nt.links.new(tex_coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_moon_and_fill_lights(scene, sun_energy=1.35, sun_color=(0.55, 0.72, 1.0), rot_deg=(40, 0, -35)):
    ld = bpy.data.lights.new("Ventura_KeyLight", type="SUN")
    ld.energy = sun_energy
    ld.color = sun_color
    ld.angle = math.radians(2.5)
    lo = bpy.data.objects.new("Ventura_KeyLight", ld)
    lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    scene.collection.objects.link(lo)

    ld2 = bpy.data.lights.new("Ventura_CityBounce", type="SUN")
    ld2.energy = 0.48
    ld2.color = (1.0, 0.70, 0.42)
    lo2 = bpy.data.objects.new("Ventura_CityBounce", ld2)
    lo2.rotation_euler = (math.radians(62), 0, math.radians(145))
    scene.collection.objects.link(lo2)


def add_area_fill(scene, loc, target, energy=12000.0, size=14.0, color=(0.88, 0.94, 1.0)):
    ld = bpy.data.lights.new("AccentFill", type="AREA")
    ld.energy = energy
    ld.size = size
    ld.color = color
    lo = bpy.data.objects.new("AccentFill", ld)
    lo.location = Vector(loc)
    lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(lo)


def import_glbs(paths):
    for p in paths:
        if Path(p).exists():
            bpy.ops.import_scene.gltf(filepath=str(p))
    for o in bpy.data.objects:
        if "Collision_" in o.name:
            o.hide_render = True
            o.hide_viewport = True


def gltf_to_blender(x, y, z):
    return Vector((x, -z, y))


def place_camera_and_render(scene, cam_pos_gltf, target_gltf, out_png: Path, lens=28.0, clip_end=25000.0):
    cam_data = bpy.data.cameras.new("RenderCam")
    cam_data.lens = lens
    cam_data.clip_start = 0.5
    cam_data.clip_end = clip_end
    cam_obj = bpy.data.objects.new("RenderCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    p = gltf_to_blender(*cam_pos_gltf) if isinstance(cam_pos_gltf, tuple) else cam_pos_gltf
    t = gltf_to_blender(*target_gltf) if isinstance(target_gltf, tuple) else target_gltf
    cam_obj.location = p
    cam_obj.rotation_euler = (t - p).to_track_quat("-Z", "Y").to_euler()

    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    print(f"[PRINT OK] Rendered {out_png}", flush=True)
    bpy.data.objects.remove(cam_obj, do_unlink=True)


def render_streetlights_closeup():
    """Print 4: Clean full-height night studio showcase of ALL 6 audited ~3,000-triangle Streetlights!"""
    bpy.ops.wm.open_mainfile(filepath=str(BLEND / "ventura_asset_library.blend"))
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.view_settings.view_transform = "AgX"
    except Exception:
        pass
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.view_settings.exposure = 0.65
    setup_ventura_procedural_sky(scene, "night")

    for col in bpy.data.collections:
        is_lamp = col.name == "01_Streetlights_3000Tris"
        col.hide_render = not is_lamp
        col.hide_viewport = not is_lamp

    bpy.ops.mesh.primitive_plane_add(size=180.0, location=(14.0, 0.0, 0.0))
    fl = bpy.context.active_object
    fm = bpy.data.materials.new("WetAsphaltStudio")
    fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.035, 0.04, 0.055, 1.0)
    fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.14
    fm.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 0.12
    fl.data.materials.append(fm)

    lamp_objs = sorted(bpy.data.collections["01_Streetlights_3000Tris"].objects, key=lambda o: o.name)
    for i, o in enumerate(lamp_objs):
        o.location = (i * 5.6, 0.0, 0.0)

    add_moon_and_fill_lights(scene, sun_energy=1.6, sun_color=(0.75, 0.88, 1.0), rot_deg=(48, 0, -28))
    add_area_fill(scene, (14.0, -26.0, 14.0), (14.0, 0.0, 7.0), energy=18000.0, size=18.0, color=(0.88, 0.94, 1.0))

    cam_data = bpy.data.cameras.new("LampCam")
    cam_data.lens = 28.0
    cam_obj = bpy.data.objects.new("LampCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    cam_obj.location = Vector((14.0, -33.0, 7.6))
    cam_obj.rotation_euler = (Vector((14.0, 0.0, 7.4)) - cam_obj.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(PRINTS / "04_streetlights_3000tris_closeup.png")
    bpy.ops.render.render(write_still=True)
    print("[PRINT OK] Rendered 04_streetlights_3000tris_closeup.png", flush=True)


def render_ventura_downtown_and_bridge():
    """Prints 1, 2, 3, 6, 8 — Dense Ventura Downtown, Suspension Bridge, Elevated Train, Car Meet & Aerial Twin Cities!"""
    scene = reset_scene()
    setup_ventura_procedural_sky(scene, "night")
    add_moon_and_fill_lights(scene, sun_energy=1.45, sun_color=(0.55, 0.74, 1.0), rot_deg=(38, 0, -40))

    import_glbs([
        ROOT / "sectors" / "Ventura_S03_05_downtown.glb",
        ROOT / "sectors" / "Ventura_S03_04_financial.glb",
        ROOT / "sectors" / "Ventura_S04_05_railway.glb",
        ROOT / "sectors" / "Ventura_S05_05_pacific_downtown.glb",
        ROOT / "sectors" / "Ventura_S02_06_entertainment.glb",
        ROOT / "hero_modules" / "hero_01_ventura_downtown_skyscrapers.glb",
        ROOT / "hero_modules" / "hero_02_ventura_auto_culture.glb",
        ROOT / "hero_modules" / "infra_04_bridge_ventura_bay_suspension.glb",
        ROOT / "hero_modules" / "infra_07_elevated_rail_part07_downtown.glb",
        ROOT / "hero_modules" / "infra_09_elevated_rail_stations_and_train.glb",
    ])

    # PRINT 1: Dense Ventura Metropolis Downtown Skyscraper Canyon & Wet Night Avenue!
    place_camera_and_render(
        scene,
        cam_pos_gltf=(-6370.0, 52.0, 1450.0),
        target_gltf=(-5400.0, 105.0, -350.0),
        out_png=PRINTS / "01_ventura_downtown_night.png",
        lens=26.0,
    )

    # PRINT 2: Monumental Ventura Bay Suspension Bridge (188m Twin Towers + Dusk Glow + Twin Megacities!)
    setup_ventura_procedural_sky(scene, "dusk")
    place_camera_and_render(
        scene,
        cam_pos_gltf=(-1620.0, 118.0, 2680.0),
        target_gltf=(250.0, 74.0, 1950.0),
        out_png=PRINTS / "02_ventura_bay_suspension_bridge.png",
        lens=26.0,
    )

    # PRINT 3: Elevated Metro Station & 6-Car Ventura Express Train!
    setup_ventura_procedural_sky(scene, "night")
    place_camera_and_render(
        scene,
        cam_pos_gltf=(-6115.0, 38.0, -345.0),
        target_gltf=(-6255.0, 27.0, -448.0),
        out_png=PRINTS / "03_elevated_train_station_night.png",
        lens=28.0,
    )

    # PRINT 6: AUTOMOBILISTICA 1 Midnight Car Meet Plaza, Dealership & Quad Floodlights!
    place_camera_and_render(
        scene,
        cam_pos_gltf=(-9470.0, 32.0, 4005.0),
        target_gltf=(-9600.0, 14.0, 3900.0),
        out_png=PRINTS / "06_auto_culture_car_meet_dealership.png",
        lens=26.0,
    )

    # PRINT 8: High-Altitude Twin Megacities Aerial Overview across Ventura Bay!
    setup_ventura_procedural_sky(scene, "dusk")
    place_camera_and_render(
        scene,
        cam_pos_gltf=(-1500.0, 920.0, 5200.0),
        target_gltf=(-900.0, 45.0, 500.0),
        out_png=PRINTS / "08_twin_cities_aerial_overview.png",
        lens=24.0,
    )


def render_pacific_harbor_and_mountain():
    """Prints 5 (Pacific Heights Harbor & Cable-Stayed Bridge) and 7 (Mountain Canyon Tunnels)."""
    scene = reset_scene()
    setup_ventura_procedural_sky(scene, "night")
    add_moon_and_fill_lights(scene, sun_energy=1.5, sun_color=(0.60, 0.78, 1.0), rot_deg=(40, 0, 35))
    import_glbs([
        ROOT / "sectors" / "Ventura_S06_06_harbor.glb",
        ROOT / "sectors" / "Ventura_S06_05_pacific_downtown.glb",
        ROOT / "hero_modules" / "hero_04_pacific_downtown_and_luxury.glb",
        ROOT / "hero_modules" / "hero_05_pacific_harbor_and_industrial.glb",
        ROOT / "hero_modules" / "infra_05_bridge_pacific_harbor_cablestayed.glb",
    ])
    place_camera_and_render(
        scene,
        cam_pos_gltf=(820.0, 130.0, 6850.0),
        target_gltf=(2650.0, 32.0, 5400.0),
        out_png=PRINTS / "05_pacific_heights_harbor_cranes.png",
        lens=26.0,
    )

    scene = reset_scene()
    setup_ventura_procedural_sky(scene, "dawn")
    add_moon_and_fill_lights(scene, sun_energy=1.55, sun_color=(1.0, 0.78, 0.56), rot_deg=(35, 0, -55))
    import_glbs([
        ROOT / "sectors" / "Ventura_S01_01_mountain_roads.glb",
        ROOT / "sectors" / "Ventura_S02_01_mountain_roads.glb",
        ROOT / "hero_modules" / "infra_03_highway_mountain_tunnels.glb",
    ])
    place_camera_and_render(
        scene,
        cam_pos_gltf=(-14420.0, 198.0, -14250.0),
        target_gltf=(-14080.0, 155.0, -13890.0),
        out_png=PRINTS / "07_mountain_canyon_tunnels_overlook.png",
        lens=26.0,
    )


def main():
    render_streetlights_closeup()
    render_ventura_downtown_and_bridge()
    render_pacific_harbor_and_mountain()
    print("=== ALL 8 POLISHED BLENDER 5.3.1 CYCLES PRINTS COMPLETE ===", flush=True)


if __name__ == "__main__":
    main()
