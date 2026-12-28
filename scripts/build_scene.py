"""Build the complete MASALA production scene and save MASALA_MASTER.blend.

Run:
  blender -b --factory-startup -P scripts/build_scene.py [-- --out path.blend]
"""
import bpy
import sys
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts", "modules"))

import common as C
import city as CITY
import route as R
import fx as FX
import anim as ANIM
import comp as COMP
from g_wagon import build_g_wagon
from mathutils import Vector


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out_path = None
    if "--out" in argv:
        out_path = argv[argv.index("--out") + 1]
        if not os.path.isabs(out_path):
            out_path = os.path.join(ROOT, out_path)
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "MASALA_CHASE"
    c_hero = C.get_collection("01_HERO_G63")
    c_city = C.get_collection("02_CITY_ENV")
    c_fly = C.get_collection("03_FLYOVER")
    c_traffic = C.get_collection("04_TRAFFIC_CAST")
    c_fx = C.get_collection("05_FX_RAIN_SMOKE_DEBRIS")
    c_cam = C.get_collection("06_CAMERAS")
    c_light = C.get_collection("07_LIGHTS")
    # put city lamps/lights in their own collection for tidy editing
    CITY.build_ground(c_city)
    CITY.build_buildings(c_city)
    CITY.build_skyline(c_city)
    CITY.build_flyover(c_fly)
    CITY.build_props(c_city)
    print(f"[build] city done {time.time() - t0:.1f}s objects={len(bpy.data.objects)}")

    hero = build_g_wagon(c_hero)
    print(f"[build] hero done {time.time() - t0:.1f}s objects={len(bpy.data.objects)}")

    hfx = FX.build_hero_fx(c_fx, hero["root"])
    stall_fx = FX.build_stall_crash_fx(c_fx)
    expl_fx = FX.build_explosion_fx(c_fx)
    FX.build_rain(c_fx)
    FX.build_rain_ripples(c_fx)
    FX.build_atmosphere(c_fx)
    print(f"[build] fx done {time.time() - t0:.1f}s objects={len(bpy.data.objects)}")

    rigs = ANIM.build_traffic_and_animate(c_traffic)
    frames = R.hero_frames()
    ANIM.animate_hero(hero, frames, hfx)
    FX.animate_stall_crash(stall_fx)
    FX.animate_explosion(expl_fx)
    print(f"[build] animation done {time.time() - t0:.1f}s objects={len(bpy.data.objects)}")

    cams = ANIM.build_cameras(c_cam, frames)

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy = energy; ld.size = size; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        c_light.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        return lo

    add_area("LIGHT_JunctionFill", (-7.0, 98.0, 16.0), (1.0, 114.0, 1.5), 2600.0, 10.0, (1.0, 0.86, 0.72))
    add_area("LIGHT_RampKey", (-7.0, 105.5, 13.0), (5.0, 116.0, 2.0), 2600.0, 8.0, (0.78, 0.84, 1.0))
    for i, x in enumerate((46.0, 80.0, 112.0, 148.0, 184.0)):
        add_area(f"LIGHT_FlyoverFill_{i}", (x, 121.0, 17.0), (x, 124.0, 7.2), 1300.0 if i < 3 else 1100.0, 12.0, (0.72, 0.80, 1.0))
    COMP.build_comp(scene, samples=6, resolution=(1280, 720), denoise=True, motion_blur=True)
    scene.frame_start = 1
    scene.frame_end = R.TOTAL_FRAMES
    scene.render.fps = R.FPS
    scene.frame_set(1)
    scene.camera = cams[0]["cam"]
    # Organise lights into the lights collection (purely cosmetic for the editable master)
    for o in list(bpy.data.objects):
        if o.type == 'LIGHT' and o.users_collection and o.users_collection[0] in (c_city, c_fx, c_hero, c_traffic):
            try:
                o.users_collection[0].objects.unlink(o)
                c_light.objects.link(o)
            except Exception:
                pass
    # Store production metadata as scene custom properties
    scene["production"] = "MASALA — Bollywood Action Chase VFX Test"
    scene["fps"] = R.FPS
    scene["duration_seconds"] = R.DURATION
    scene["total_frames"] = R.TOTAL_FRAMES
    scene["hero_vehicle"] = "Mercedes-AMG G 63 (procedural model)"
    scene["preview_samples"] = 6
    # pack textures/fonts so the master file is self-contained
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print("pack_all warning:", e)
    out = out_path or os.path.join(ROOT, "MASALA_MASTER.blend")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True, relative_remap=False)
    print(f"[build] saved {out} in {time.time() - t0:.1f}s objects={len(bpy.data.objects)} meshes={len(bpy.data.meshes)} mats={len(bpy.data.materials)} cameras={len(bpy.data.cameras)} lights={len(bpy.data.lights)} images={len(bpy.data.images)} fonts={len(bpy.data.fonts)}")
    print(f"[build] build_seconds={time.time() - t0:.2f}")


if __name__ == "__main__":
    main()
