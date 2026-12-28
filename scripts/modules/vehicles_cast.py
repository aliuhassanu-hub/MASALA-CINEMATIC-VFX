"""Auto-rickshaws and sidewalk pedestrians for MASALA (companion to vehicles.py)."""
import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler
import route as R
from common import (box, cyl, sphere, uv_sphere, torus, empty, curve_tube, smooth_curve_tube, text,
                    mesh_from_verts, join_objects, mat_simple, mat_emit, mat_glass, mat_water,
                    mat_noise_emit, mat_fire_volume, mat_noise_transparent, rot_from_axes, look_at_euler)
from vehicles import paint_mat, _join_children, cyl_between


def build_auto(coll, name, body_color=(0.85, 0.62, 0.03), canopy_color=(0.03, 0.22, 0.08), driver=True, with_light=False):
    """Indian three-wheeled auto-rickshaw. Origin on ground at centre, forward +Y."""
    before = set(bpy.data.objects)
    root = empty(name + "_Root", (0, 0, 0), coll, size=0.4)
    ym = paint_mat(name + "_Yellow", body_color, metallic=0.25, rough=0.32, coat=0.7)
    gm = paint_mat(name + "_Green", canopy_color, metallic=0.2, rough=0.35, coat=0.6)
    dark = mat_simple("VEH_BlackTrim", (0.012, 0.012, 0.014), 0.2, 0.38, coat=0.4)
    plastic = mat_simple("VEH_Plastic", (0.018, 0.018, 0.02), 0.0, 0.6)
    chrome = mat_simple("VEH_Chrome", (0.62, 0.64, 0.68), 1.0, 0.10)
    glass = mat_glass("AUTO_Glass", (0.02, 0.03, 0.04), alpha=0.35, rough=0.04)
    head = mat_emit(f"AUTO_{name}_Head", (1.0, 0.88, 0.70), 30.0)
    tail = mat_emit(f"AUTO_{name}_Tail", (1.0, 0.03, 0.015), 8.0)
    seat_m = mat_simple("AUTO_Seat", (0.035, 0.025, 0.02), 0.0, 0.60)
    skin = mat_simple("RIDER_Skin", (0.28, 0.16, 0.10), 0.0, 0.55)

    def B(n, loc, size, mat, bevel=0.0, rot=(0, 0, 0), seg=2):
        return box(name + "_" + n, loc, size, coll, mat, bevel=bevel, rot=rot, parent=root, seg=seg)
    def C(n, loc, r_, d, mat, rot=(0, 0, 0), vertices=16, bevel=0.0, r2=None):
        return cyl(name + "_" + n, loc, r_, d, coll, mat, vertices=vertices, rot=rot, parent=root, bevel=bevel, radius2=r2)
    def S(n, loc, r_, mat, scale=(1, 1, 1), subdiv=2):
        return sphere(name + "_" + n, loc, r_, coll, mat, subdiv=subdiv, scale=scale, parent=root)

    # lower monocoque body
    B("LowerBody", (0, -0.15, 0.62), (1.20, 2.05, 0.52), ym, bevel=0.16, seg=3)
    B("Nose", (0, 0.98, 0.72), (0.92, 0.62, 0.55), ym, bevel=0.20, seg=3)
    S("NoseCowl", (0, 1.08, 0.82), 0.43, ym, scale=(1.0, 0.95, 0.70))
    B("FrontFender", (0, 1.14, 0.54), (0.34, 0.58, 0.10), ym, bevel=0.04)
    B("RearBumper", (0, -1.17, 0.46), (1.08, 0.12, 0.16), dark, bevel=0.04)
    B("FrontBumper", (0, 1.34, 0.48), (0.82, 0.10, 0.10), chrome, bevel=0.035)
    # green side panels with yellow inserts
    for sx in (-1, 1):
        B("SidePanel", (sx * 0.585, -0.35, 0.68), (0.055, 1.70, 0.42), gm, bevel=0.06)
        B("SidePanelInset", (sx * 0.616, -0.20, 0.72), (0.015, 0.78, 0.22), ym, bevel=0.02)
        B("RearQuarter", (sx * 0.57, -0.85, 1.02), (0.065, 0.42, 0.52), gm, bevel=0.06)
    # canopy + roof sign
    B("Roof", (0, -0.26, 1.70), (1.16, 1.95, 0.11), dark, bevel=0.07, seg=3)
    B("RoofTop", (0, -0.15, 1.775), (1.02, 1.52, 0.055), ym, bevel=0.045)
    B("FrontHeader", (0, 0.67, 1.66), (1.14, 0.16, 0.14), ym, bevel=0.055)
    for sx in (-1, 1):
        B("FrontPillar", (sx * 0.55, 0.67, 1.34), (0.065, 0.075, 0.66), dark, bevel=0.02)
        B("MidPillar", (sx * 0.56, -0.30, 1.33), (0.06, 0.07, 0.68), gm, bevel=0.02)
        B("RoofEdge", (sx * 0.58, -0.38, 1.63), (0.055, 1.55, 0.065), gm, bevel=0.02)
    B("Windshield", (0, 0.72, 1.34), (0.98, 0.035, 0.56), glass, bevel=0.02, rot=(-0.16, 0, 0))
    B("WindshieldWiper", (0.10, 0.755, 1.16), (0.48, 0.02, 0.022), dark, rot=(0, 0.25, 0))
    # interior bench and driver
    B("Bench", (0, -0.42, 0.93), (1.02, 0.55, 0.14), seat_m, bevel=0.06)
    B("BenchBack", (0, -0.79, 1.20), (1.02, 0.15, 0.52), seat_m, bevel=0.06, rot=(-0.10, 0, 0))
    B("Dash", (0, 0.54, 1.09), (1.00, 0.26, 0.10), dark, bevel=0.04)
    C("Handlebar", (0, 0.52, 1.12), 0.025, 0.72, dark, rot=(0, math.pi / 2, 0), vertices=12)
    C("HandleStem", (0, 0.62, 1.00), 0.032, 0.42, dark, rot=(-0.45, 0, 0), vertices=12)
    B("HeadLamp", (0, 1.48, 0.80), (0.24, 0.06, 0.22), head, bevel=0.06)
    torus(name + "_HeadRing", (0, 1.505, 0.80), 0.145, 0.028, coll, chrome, rot=(math.pi / 2, 0, 0), parent=root, major_seg=24, minor_seg=8)
    for sx in (-1, 1):
        B("TailLamp", (sx * 0.46, -1.19, 0.68), (0.14, 0.035, 0.10), tail, bevel=0.035)
        B("Indicator", (sx * 0.42, 1.42, 0.86), (0.10, 0.035, 0.055), mat_emit("VEH_Amber", (1.0, 0.38, 0.03), 5.0), bevel=0.02)
    C("Step", (0.0, 0.25, 0.43), 0.28, 0.80, dark, rot=(0, math.pi / 2, 0), vertices=12) if False else None
    if driver:
        B("DriverTorso", (0, -0.06, 1.16), (0.40, 0.28, 0.52), mat_simple("AUTO_DriverShirt", (0.50, 0.46, 0.38), 0.0, 0.6), bevel=0.10, rot=(0.14, 0, 0))
        S("DriverHead", (0, 0.04, 1.55), 0.15, skin, scale=(0.92, 1.0, 1.06))
        S("DriverCap", (0, 0.03, 1.63), 0.155, mat_simple("AUTO_DriverCap", (0.04, 0.04, 0.045), 0.0, 0.6), scale=(1.0, 1.05, 0.55))
        for sx in (-1, 1):
            cyl_between(coll, name + "_DriverArm", (sx * 0.22, 0.0, 1.34), (sx * 0.28, 0.45, 1.13), 0.055, mat_simple("AUTO_DriverShirt", (0.50, 0.46, 0.38), 0.0, 0.6), parent=root)
            cyl_between(coll, name + "_DriverLeg", (sx * 0.14, -0.02, 0.98), (sx * 0.16, 0.30, 0.72), 0.075, mat_simple("RIDER_Pants", (0.018, 0.018, 0.022), 0.0, 0.62), parent=root)
    # wheels (static, joined)
    rubber = mat_simple("VEH_Rubber", (0.011, 0.011, 0.012), 0.0, 0.74)
    alloy = mat_simple("VEH_Alloy", (0.46, 0.47, 0.50), 1.0, 0.22, coat=0.4)
    for wx, wy in ((0.0, 1.12), (-0.58, -0.82), (0.58, -0.82)):
        C("Tyre", (wx, wy, 0.27), 0.27, 0.13, rubber, rot=(0, math.pi / 2, 0), vertices=26, bevel=0.035)
        C("Rim", (wx, wy, 0.27), 0.16, 0.15, alloy, rot=(0, math.pi / 2, 0), vertices=20)
        C("Hub", (wx, wy, 0.27), 0.065, 0.17, dark, rot=(0, math.pi / 2, 0), vertices=12)
    _join_children(before, root, name + "_Geo")
    if with_light:
        ld = bpy.data.lights.new(name + "_HeadBeam", 'SPOT'); ld.energy = 450.0; ld.color = (1.0, 0.85, 0.65)
        ld.spot_size = math.radians(52); ld.spot_blend = 0.6; ld.shadow_soft_size = 0.06
        lo = bpy.data.objects.new(name + "_HeadBeam", ld); coll.objects.link(lo); lo.parent = root
        lo.location = (0, 1.52, 0.82); lo.rotation_euler = (math.radians(84), 0, 0)
    return {"root": root, "name": name}


def build_pedestrian(coll, name, x, y, yaw=0.0, height=1.72, coat_color=(0.2, 0.03, 0.03), umbrella=False,
                     umbrella_color=(0.03, 0.03, 0.035), female=False, vendor=False, base_z=0.18):
    """Stylized rainy-street extra for sidewalk life: silhouette in coat/sari, optional umbrella."""
    root = empty(name + "_Root", (x, y, base_z), coll, size=0.3)
    root.rotation_euler = (0, 0, yaw)
    s = height / 1.72
    coat = mat_simple(f"PED_Coat_{coat_color[0]:.2f}_{coat_color[1]:.2f}_{coat_color[2]:.2f}", coat_color, 0.0, 0.62, coat=0.15, coat_rough=0.3)
    pants = mat_simple("PED_Pants", (0.025, 0.025, 0.03), 0.0, 0.68)
    skin = mat_simple("PED_Skin", (0.26, 0.15, 0.09), 0.0, 0.56)
    hair = mat_simple("PED_Hair", (0.012, 0.010, 0.008), 0.0, 0.62)
    shoe = mat_simple("PED_Shoe", (0.02, 0.018, 0.016), 0.0, 0.5)
    parts = []
    def A(o):
        o.parent = root; parts.append(o); return o
    # legs
    for sx in (-1, 1):
        A(cyl(f"{name}_Leg", (sx * 0.095 * s, 0, 0.43 * s), 0.060 * s, 0.86 * s, coll, pants, vertices=10, radius2=0.075 * s))
        A(box(f"{name}_Shoe", (sx * 0.095 * s, 0.045 * s, 0.035 * s), (0.11 * s, 0.25 * s, 0.07 * s), coll, shoe, bevel=0.025 * s))
    if female:
        # sari drape: tapered skirt wrapping the legs
        A(cyl(f"{name}_SariSkirt", (0, 0, 0.73 * s), 0.20 * s, 0.72 * s, coll, coat, vertices=14, radius2=0.25 * s, bevel=0.03))
        A(box(f"{name}_SariDrape", (0.10 * s, -0.15 * s, 1.16 * s), (0.28 * s, 0.07 * s, 0.75 * s), coll, coat, bevel=0.04 * s, rot=(0.10, 0, -0.20)))
    else:
        A(cyl(f"{name}_Kurta", (0, 0, 0.98 * s), 0.21 * s, 0.72 * s, coll, coat, vertices=14, radius2=0.23 * s, bevel=0.04 * s))
    # torso/shoulders
    if female:
        A(cyl(f"{name}_Torso", (0, 0, 1.14 * s), 0.20 * s, 0.48 * s, coll, coat, vertices=14, radius2=0.22 * s))
        A(box(f"{name}_Pallu", (0.0, -0.17 * s, 1.22 * s), (0.40 * s, 0.05 * s, 0.56 * s), coll, mat_simple("PED_SariGold", (0.55, 0.35, 0.05), 0.65, 0.38), bevel=0.02 * s))
    else:
        A(cyl(f"{name}_Shoulders", (0, 0, 1.38 * s), 0.24 * s, 0.24 * s, coll, coat, vertices=14, radius2=0.20 * s))
    A(cyl(f"{name}_Neck", (0, 0, 1.52 * s), 0.055 * s, 0.10 * s, coll, skin, vertices=10))
    A(uv_sphere(f"{name}_Head", (0, 0, 1.63 * s), 0.105 * s, coll, skin, seg=14, rings=8, scale=(0.92, 1.0, 1.08)))
    A(uv_sphere(f"{name}_Hair", (0, -0.018 * s, 1.665 * s), 0.108 * s, coll, hair, seg=14, rings=8, scale=(0.96, 1.02, 0.85)))
    # arms
    if umbrella:
        # right arm raised holding the umbrella
        A(cyl_between(coll, f"{name}_UpperArmR", (0.24 * s, 0, 1.40 * s), (0.33 * s, 0.05 * s, 1.34 * s), 0.052 * s, coat, parent=root))
        A(cyl_between(coll, f"{name}_ForeArmR", (0.33 * s, 0.05 * s, 1.34 * s), (0.30 * s, 0.15 * s, 1.58 * s), 0.046 * s, coat, parent=root))
        A(sphere(f"{name}_HandR", (0.29 * s, 0.15 * s, 1.60 * s), 0.048 * s, coll, skin, subdiv=1))
    else:
        A(cyl_between(coll, f"{name}_UpperArmR", (0.24 * s, 0, 1.40 * s), (0.29 * s, 0.02 * s, 1.14 * s), 0.052 * s, coat, parent=root))
        A(cyl_between(coll, f"{name}_ForeArmR", (0.29 * s, 0.02 * s, 1.14 * s), (0.28 * s, 0.10 * s, 0.90 * s), 0.046 * s, coat, parent=root))
        A(sphere(f"{name}_HandR", (0.28 * s, 0.10 * s, 0.87 * s), 0.046 * s, coll, skin, subdiv=1))
    if vendor:
        A(cyl_between(coll, f"{name}_UpperArmL", (-0.24 * s, 0, 1.40 * s), (-0.34 * s, 0.12 * s, 1.22 * s), 0.052 * s, coat, parent=root))
        A(cyl_between(coll, f"{name}_ForeArmL", (-0.34 * s, 0.12 * s, 1.22 * s), (-0.18 * s, 0.36 * s, 1.24 * s), 0.046 * s, coat, parent=root))
    else:
        A(cyl_between(coll, f"{name}_UpperArmL", (-0.24 * s, 0, 1.40 * s), (-0.29 * s, 0.02 * s, 1.14 * s), 0.052 * s, coat, parent=root))
        A(cyl_between(coll, f"{name}_ForeArmL", (-0.29 * s, 0.02 * s, 1.14 * s), (-0.28 * s, 0.10 * s, 0.90 * s), 0.046 * s, coat, parent=root))
        A(sphere(f"{name}_HandL", (-0.28 * s, 0.10 * s, 0.87 * s), 0.046 * s, coll, skin, subdiv=1))
    if umbrella:
        um = mat_simple(f"PED_Umbrella_{umbrella_color[0]:.2f}_{umbrella_color[1]:.2f}", umbrella_color, 0.0, 0.5, coat=0.2)
        A(cyl(f"{name}_UmbrellaShaft", (0.29 * s, 0.15 * s, 1.88 * s), 0.012, 0.72 * s, coll, mat_simple("PED_Chrome", (0.5, 0.5, 0.52), 0.9, 0.2), vertices=8))
        A(cyl(f"{name}_UmbrellaCanopy", (0.29 * s, 0.15 * s, 2.22 * s), 0.58 * s, 0.20 * s, coll, um, vertices=20, radius2=0.05, bevel=0.02))
        A(torus(f"{name}_UmbrellaRib", (0.29 * s, 0.15 * s, 2.12 * s), 0.56 * s, 0.012, coll, mat_simple("PED_Chrome", (0.5, 0.5, 0.52), 0.9, 0.2), major_seg=20, minor_seg=5))
        parts[-1].parent = root
    ob = join_objects(parts, name + "_Geo")
    ob.parent = root
    return root
