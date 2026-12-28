"""Rival vehicles, motorcycles, auto-rickshaws and street figures for MASALA."""
import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler
import route as R
from common import (box, cyl, sphere, uv_sphere, torus, empty, curve_tube, smooth_curve_tube, text,
                    mesh_from_verts, join_objects, mat_simple, mat_emit, mat_glass, mat_water,
                    mat_noise_emit, mat_fire_volume, mat_noise_transparent, rot_from_axes, look_at_euler)

UP = Vector((0, 0, 1))
_CAR_MATS = {}
_WHEEL_MESH = {}


def paint_mat(name, color, metallic=0.7, rough=0.24, coat=0.85):
    key = f"CARPAINT_{name}"
    if key not in _CAR_MATS:
        _CAR_MATS[key] = mat_simple(key, color, metallic=metallic, rough=rough, coat=coat, coat_rough=0.045)
    return _CAR_MATS[key]


def _join_children(before, parent, name):
    new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH' and o.parent == parent]
    if len(new) > 1:
        return join_objects(new, name)
    return new[0] if new else None


def _suv_wheel_mesh(coll, radius=0.365, width=0.27, name="WHEEL_SUV_Mesh"):
    if name in bpy.data.meshes:
        return bpy.data.meshes[name]
    rubber = mat_simple("VEH_Rubber", (0.011, 0.011, 0.012), 0.0, 0.74)
    alloy = mat_simple("VEH_Alloy", (0.46, 0.47, 0.50), 1.0, 0.22, coat=0.4)
    dark = mat_simple("VEH_RimDark", (0.025, 0.026, 0.03), 0.8, 0.3)
    parts = []
    parts.append(cyl("W_Tire", (0, 0, 0), radius, width, coll, rubber, vertices=32, rot=(0, math.pi / 2, 0), bevel=0.035, cap=False))
    for sx in (-1, 1):
        parts.append(torus("W_TireSide", (sx * width * 0.48, 0, 0), radius * 0.82, 0.032, coll, rubber, rot=(0, math.pi / 2, 0), major_seg=32, minor_seg=8))
        parts.append(torus("W_RimLip", (sx * width * 0.50, 0, 0), radius * 0.68, 0.018, coll, alloy, rot=(0, math.pi / 2, 0), major_seg=32, minor_seg=6))
        parts.append(cyl("W_Rim", (sx * width * 0.38, 0, 0), radius * 0.65, 0.035, coll, dark, vertices=28, rot=(0, math.pi / 2, 0)))
        parts.append(cyl("W_Hub", (sx * width * 0.52, 0, 0), radius * 0.19, 0.04, coll, alloy, vertices=20, rot=(0, math.pi / 2, 0)))
        for k in range(5):
            a = 2 * math.pi * k / 5 + 0.3
            rr = radius * 0.40
            parts.append(box("W_Spoke", (sx * width * 0.55, rr * math.cos(a), rr * math.sin(a)), (0.034, radius * 0.52, 0.065), coll, alloy, bevel=0.01, rot=(a, 0, 0), seg=1))
    for i in range(24):
        th = 2 * math.pi * i / 24
        parts.append(box("W_Lug", (0, (radius + 0.006) * math.cos(th), (radius + 0.006) * math.sin(th)), (width * 0.9, 0.026, 0.06), coll, rubber, bevel=0.006, rot=(th, 0, 0), seg=1))
    me = join_objects(parts, name).data
    me.name = name
    return me


def _make_wheels(coll, root, positions, radius, wheel_mesh, prefix="W"):
    wheels = []
    for tag, (sx, wy) in positions:
        piv = empty(f"{prefix}Pivot_{tag}", (sx, wy, radius), coll, parent=root, size=0.2)
        w = bpy.data.objects.new(f"{prefix}_{tag}", wheel_mesh)
        coll.objects.link(w); w.parent = piv
        wheels.append(piv)
    return wheels


def build_car(coll, name, style="suv", paint=(0.010, 0.010, 0.012), police=False, plate="MH 02 XX 1234",
              with_lights=False, siren_lights=True, dirty=False, van=False):
    """Generic detailed SUV / police vehicle. Forward +Y, origin on ground at centre."""
    before = set(bpy.data.objects)
    root = empty(name + "_Root", (0, 0, 0), coll, size=0.5)
    body = empty(name + "_Body" if False else name + "_BodyPivot", (0, 0, 0), coll, parent=root, size=0.3)
    pcol = (0.74, 0.74, 0.72) if police else paint
    pmat = paint_mat(f"{name}", pcol, metallic=(0.25 if police else 0.72), rough=(0.28 if police else 0.20))
    trim = mat_simple("VEH_BlackTrim", (0.012, 0.012, 0.014), 0.2, 0.38, coat=0.4)
    plastic = mat_simple("VEH_Plastic", (0.018, 0.018, 0.02), 0.0, 0.6)
    chrome = mat_simple("VEH_Chrome", (0.62, 0.64, 0.68), 1.0, 0.10)
    glass = mat_glass("VEH_Glass", (0.012, 0.02, 0.028), alpha=0.45, rough=0.03)
    steel = mat_simple("VEH_Steel", (0.36, 0.37, 0.39), 0.95, 0.32)
    blue = mat_simple("VEH_PoliceBlue", (0.015, 0.07, 0.42), 0.3, 0.3, coat=0.6)
    head_drl = mat_emit(f"VEH_{name}_HeadDRL", (0.82, 0.90, 1.0), 16.0)
    head_warm = mat_emit(f"VEH_{name}_HeadWarm", (1.0, 0.88, 0.72), 28.0)
    tail = mat_emit(f"VEH_{name}_Tail", (1.0, 0.025, 0.012), 6.0)
    amber = mat_emit("VEH_Amber", (1.0, 0.38, 0.03), 5.0)
    plate_w = mat_simple("VEH_PlateW", (0.78, 0.78, 0.74), 0.0, 0.45)
    plate_k = mat_simple("VEH_PlateK", (0.01, 0.01, 0.01), 0.0, 0.5)

    def B(n, loc, size, mat, bevel=0.0, rot=(0, 0, 0), parent=body, seg=2):
        return box(name + "_" + n, loc, size, coll, mat, bevel=bevel, rot=rot, parent=parent, seg=seg)
    def C(n, loc, radius_, depth, mat, rot=(0, 0, 0), vertices=20, parent=body, bevel=0.0):
        return cyl(name + "_" + n, loc, radius_, depth, coll, mat, vertices=vertices, rot=rot, parent=parent, bevel=bevel)

    # proportions (police SUVs slightly taller/longer)
    L = 4.55; W = 1.86; wheel_r = 0.365
    lower_z0 = 0.43; lower_z1 = 1.03
    # body mass + wheel arch masks (dark inner cylinders for visual depth)
    lower = B("LowerBody", (0, 0.0, (lower_z0 + lower_z1) / 2), (W, L, lower_z1 - lower_z0), pmat, bevel=0.10, seg=3)
    # black cladding along sills and arches
    for ax_y in (1.40, -1.36):
        for sx in (-1, 1):
            B("ArchTrim", (sx * 0.915, ax_y, 0.64), (0.10, 0.96, 0.16), trim, bevel=0.06)
            C("WheelWell", (sx * 0.80, ax_y, wheel_r + 0.03), wheel_r + 0.075, 0.035, mat_simple("VEH_WheelWell", (0.005, 0.005, 0.006), 0.0, 0.8), rot=(0, math.pi / 2, 0), vertices=24)
    B("Undertray", (0, 0, 0.41), (1.60, 4.10, 0.09), plastic)
    for sx in (-1, 1):
        B("SideSill", (sx * 0.935, 0, 0.47), (0.10, 2.55, 0.15), trim, bevel=0.03)
        B("SideStep", (sx * 0.985, 0.05, 0.43), (0.16, 1.75, 0.055), steel, bevel=0.02)
        B("SideAccent", (sx * 0.936, 0.0, 0.85), (0.012, 4.05, 0.028), chrome)
        for yy in (0.18, -0.85):
            B("DoorHandle", (sx * 0.946, yy, 0.96), (0.03, 0.20, 0.045), chrome, bevel=0.012)
        B("DoorLine", (sx * 0.937, -0.30, 0.72), (0.008, 0.012, 0.55), trim)
        B("MirrorArm", (sx * 0.94, 0.76, 1.17), (0.14, 0.055, 0.045), trim, bevel=0.015)
        B("Mirror", (sx * 1.045, 0.75, 1.19), (0.20, 0.12, 0.13), pmat, bevel=0.04)
    # hood
    B("Hood", (0, 1.65, 1.035), (1.76, 1.20, 0.13), pmat, bevel=0.055, seg=3)
    B("HoodRidge", (0, 1.65, 1.092), (1.18, 1.05, 0.05), pmat, bevel=0.03)
    # greenhouse (tapered prism) + roof
    yb0, yb1, yt0, yt1 = -2.02, 0.98, -1.58, 0.42
    zb, zt = 1.03, 1.70
    xb, xt = W * 0.46, W * 0.40
    verts = [(-xb, yb0, zb), (xb, yb0, zb), (xb, yb1, zb), (-xb, yb1, zb),
             (-xt, yt0, zt), (xt, yt0, zt), (xt, yt1, zt), (-xt, yt1, zt)]
    faces = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    gh = mesh_from_verts(name + "_Greenhouse", verts, faces, coll, pmat, parent=body)
    B("Roof", (0, -0.58, 1.725), (1.50, 2.12, 0.075), pmat, bevel=0.035)
    # side glass (front + rear panes per side), leaning inwards with the greenhouse
    for sx in (-1, 1):
        tad = -0.115 * sx
        for yy, ww in ((0.10, 0.66), (-0.66, 0.72)):
            B("SideGlass", (sx * 0.803, yy, 1.40), (0.024, ww, 0.43), glass, bevel=0.012, rot=(0, tad, 0))
        B("BPillar", (sx * 0.815, -0.26, 1.40), (0.04, 0.085, 0.50), trim, rot=(0, tad, 0))
        B("WindowFrame", (sx * 0.822, -0.28, 1.625), (0.035, 1.78, 0.04), trim, rot=(0, tad, 0))
    # windshield & rear glass
    w_ang = math.atan2(yb1 - yt1, zt - zb)
    B("Windshield", (0, (yb1 + yt1) / 2, (zb + zt) / 2), (1.52, 0.03, 0.80), glass, bevel=0.01, rot=(w_ang, 0, 0))
    for sx in (-1, 1):
        B("APillar", (sx * 0.80, (yb1 + yt1) / 2, (zb + zt) / 2), (0.075, 0.07, 0.86), pmat, bevel=0.02, rot=(w_ang, 0, 0))
    r_ang = -math.atan2(yb0 - yt0, zt - zb)
    B("RearGlass", (0, (yb0 + yt0) / 2, (zb + zt) / 2), (1.42, 0.03, 0.72), glass, bevel=0.01, rot=(r_ang, 0, 0))
    for sx in (-1, 1):
        B("CPillar", (sx * 0.76, (yb0 + yt0) / 2, (zb + zt) / 2), (0.085, 0.08, 0.84), pmat, bevel=0.02, rot=(r_ang, 0, 0))
    # front fascia
    B("Grille", (0, 2.295, 0.89), (0.95, 0.05, 0.30), trim, bevel=0.03)
    for k in range(4):
        B("GrilleBar", (0, 2.325, 0.77 + k * 0.075), (0.86, 0.03, 0.032), chrome, bevel=0.01)
    for sx in (-1, 1):
        B("Headlight", (sx * 0.67, 2.285, 0.955), (0.37, 0.055, 0.135), head_warm if style == "suv" else head_drl, bevel=0.035)
        B("HeadlightInner", (sx * 0.62, 2.318, 0.955), (0.16, 0.025, 0.07), head_drl, bevel=0.02)
        B("FogLamp", (sx * 0.70, 2.315, 0.61), (0.16, 0.03, 0.055), head_warm, bevel=0.02)
        B("IndicatorFront", (sx * 0.86, 2.28, 0.93), (0.06, 0.04, 0.15), amber, bevel=0.012)
    B("FrontBumper", (0, 2.29, 0.60), (1.88, 0.19, 0.27), plastic, bevel=0.07, seg=3)
    B("FrontSkid", (0, 2.385, 0.505), (0.95, 0.05, 0.10), steel, bevel=0.025)
    B("FrontLowerLip", (0, 2.33, 0.455), (1.70, 0.14, 0.055), trim, bevel=0.025)
    B("FrontPlate", (0, 2.405, 0.615), (0.42, 0.02, 0.105), plate_w, bevel=0.008)
    text(name + "_FrontPlateTxt", plate, (0, 2.418, 0.613), 0.070, coll, plate_k, font_file="BebasNeue.ttf", extrude=0.002,
         right=(-1, 0, 0), up=(0, 0, 1), normal=(0, 1, 0), parent=body, spacing=1.04)
    # rear fascia
    for sx in (-1, 1):
        B("TailLamp", (sx * 0.70, -2.265, 0.96), (0.34, 0.055, 0.15), tail, bevel=0.035)
        B("TailLampSide", (sx * 0.895, -2.14, 0.96), (0.055, 0.30, 0.13), tail, bevel=0.025)
    B("RearBumper", (0, -2.27, 0.60), (1.88, 0.19, 0.28), plastic, bevel=0.07, seg=3)
    B("RearSkid", (0, -2.365, 0.50), (0.95, 0.05, 0.10), steel, bevel=0.025)
    B("RearPlate", (0, -2.375, 0.72), (0.42, 0.02, 0.105), plate_w, bevel=0.008)
    text(name + "_RearPlateTxt", plate, (0, -2.388, 0.718), 0.070, coll, plate_k, font_file="BebasNeue.ttf", extrude=0.002,
         right=(1, 0, 0), up=(0, 0, 1), normal=(0, -1, 0), parent=body, spacing=1.04)
    for sx in (-1, 1):
        C("Exhaust", (sx * 0.55, -2.36, 0.465), 0.055, 0.14, chrome, rot=(math.pi / 2, 0, 0), vertices=16)
    # roof rails / antenna
    for sx in (-1, 1):
        B("RoofRail", (sx * 0.66, -0.58, 1.79), (0.045, 1.95, 0.04), trim, bevel=0.012)
    B("SharkFin", (0, -1.50, 1.81), (0.05, 0.20, 0.065), trim, bevel=0.022, rot=(-0.25, 0, 0))
    # dirt / grime patches on lower panels and glass
    if dirty:
        grime = mat_simple("VEH_Grime", (0.065, 0.048, 0.032), 0.0, 0.78)
        for sx in (-1, 1):
            B("GrimeSill", (sx * 0.942, 0.2, 0.56), (0.02, 3.4, 0.18), grime)
            for k in range(3):
                B("GrimeSplash", (sx * 0.941, -1.4 + k * 0.9, 0.70 + 0.05 * (k % 2)), (0.018, 0.5, 0.25), grime, rot=(0, 0, 0.0))
    # police livery
    siren_mats = {}
    if police:
        for sx in (-1, 1):
            B("BlueStripe", (sx * 0.937, -0.18, 0.83), (0.02, 3.75, 0.17), blue)
            B("BlueStripeThin", (sx * 0.938, -0.18, 0.69), (0.014, 3.75, 0.035), blue)
            nrm = (sx, 0, 0); rgt = (0, sx, 0)
            text(f"{name}_PoliceText", "POLICE", (sx * 0.949, 0.25, 0.84), 0.24, coll, mat_emit("VEH_PoliceTextWhite", (0.9, 0.92, 1.0), 2.2),
                 font_file="BebasNeue.ttf", extrude=0.008, right=rgt, up=(0, 0, 1), normal=nrm, parent=body, spacing=1.08)
            text(f"{name}_PoliceSub", "MUMBAI", (sx * 0.949, 0.25, 0.70), 0.10, coll, blue,
                 font_file="BebasNeue.ttf", extrude=0.004, right=rgt, up=(0, 0, 1), normal=nrm, parent=body, spacing=1.2)
        # roof light bar
        B("LightBarBase", (0, -0.20, 1.795), (1.14, 0.20, 0.055), trim, bevel=0.025)
        B("LightBarMid", (0, -0.20, 1.835), (0.10, 0.22, 0.08), trim, bevel=0.02)
        siren_mats["red"] = mat_emit(f"VEH_{name}_SirenRed", (1.0, 0.02, 0.015), 35.0)
        siren_mats["blue"] = mat_emit(f"VEH_{name}_SirenBlue", (0.02, 0.12, 1.0), 40.0)
        B("LightBarRed", (-0.29, -0.20, 1.84), (0.42, 0.19, 0.09), siren_mats["red"], bevel=0.035)
        B("LightBarBlue", (0.29, -0.20, 1.84), (0.42, 0.19, 0.09), siren_mats["blue"], bevel=0.035)
        B("PushBarTop", (0, 2.43, 0.88), (1.15, 0.06, 0.055), trim, bevel=0.025)
        B("PushBarMid", (0, 2.43, 0.68), (1.15, 0.06, 0.055), trim, bevel=0.025)
        for sx in (-1, 1):
            B("PushBarPost", (sx * 0.44, 2.42, 0.70), (0.07, 0.07, 0.52), trim, bevel=0.02)
    # join body parts into one mesh
    _join_children(before, body, name + "_BodyGeo")
    # wheels
    wm = _suv_wheel_mesh(coll, radius=wheel_r, width=0.28)
    wheels = _make_wheels(coll, root, [("FL", (-0.84, 1.40)), ("FR", (0.84, 1.40)), ("RL", (-0.84, -1.36)), ("RR", (0.84, -1.36))],
                          wheel_r, wm, prefix=name + "_W")
    # lights
    lights = []
    if with_lights:
        for sx in (-1, 1):
            ld = bpy.data.lights.new(f"{name}_HeadBeam_{sx}", 'SPOT')
            ld.energy = 900.0; ld.color = (1.0, 0.86, 0.70); ld.spot_size = math.radians(56); ld.spot_blend = 0.6; ld.shadow_soft_size = 0.08
            lo = bpy.data.objects.new(f"{name}_HeadBeam_{sx}", ld); coll.objects.link(lo); lo.parent = root
            lo.location = (sx * 0.67, 2.42, 0.95); lo.rotation_euler = (math.radians(85), 0, 0)
            lights.append(lo)
    if police and with_lights:
        for col, x in (("red", -0.30), ("blue", 0.30)):
            ld = bpy.data.lights.new(f"{name}_Siren_{col}", 'POINT'); ld.energy = 0.0; ld.color = (1.0, 0.03, 0.02) if col == "red" else (0.03, 0.16, 1.0)
            ld.shadow_soft_size = 0.18
            lo = bpy.data.objects.new(f"{name}_Siren_{col}", ld); coll.objects.link(lo); lo.parent = root
            lo.location = (x, -0.20, 1.98)
            lights.append(lo)
    return {"root": root, "body": body, "wheels": wheels, "wheel_radius": wheel_r, "lights": lights,
            "siren_mats": siren_mats, "police": police, "name": name, "half_len": L / 2, "half_wid": W / 2}


def cyl_between(coll, name, p1, p2, radius, mat, parent=None, vertices=10):
    p1 = Vector(p1); p2 = Vector(p2); d = p2 - p1
    ob = cyl(name, (p1 + p2) / 2, radius, d.length, coll, mat, vertices=vertices)
    ob.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    if parent is not None:
        ob.parent = parent
    return ob


def _bike_wheel_mesh(coll):
    if "WHEEL_BIKE_Mesh" in bpy.data.meshes:
        return bpy.data.meshes["WHEEL_BIKE_Mesh"]
    rubber = mat_simple("VEH_Rubber", (0.011, 0.011, 0.012), 0.0, 0.74)
    alloy = mat_simple("VEH_Alloy", (0.46, 0.47, 0.50), 1.0, 0.22, coat=0.4)
    dark = mat_simple("VEH_RimDark", (0.025, 0.026, 0.03), 0.8, 0.3)
    r = 0.31
    parts = []
    parts.append(cyl("BW_Tire", (0, 0, 0), r, 0.13, coll, rubber, vertices=32, rot=(0, math.pi / 2, 0), bevel=0.025, cap=False))
    for sx in (-1, 1):
        parts.append(torus("BW_Side", (sx * 0.062, 0, 0), r * 0.84, 0.022, coll, rubber, rot=(0, math.pi / 2, 0), major_seg=32, minor_seg=6))
        parts.append(torus("BW_Rim", (sx * 0.066, 0, 0), r * 0.68, 0.014, coll, alloy, rot=(0, math.pi / 2, 0), major_seg=28, minor_seg=6))
        parts.append(cyl("BW_Hub", (sx * 0.06, 0, 0), 0.055, 0.035, coll, alloy, vertices=14, rot=(0, math.pi / 2, 0)))
    parts.append(cyl("BW_Disc", (0.0, 0, 0), 0.20, 0.02, coll, alloy, vertices=24, rot=(0, math.pi / 2, 0)))
    for k in range(1):
        a = 0.4 + k * math.pi / 3
        parts.append(box("BW_SpokeA", (0, 0, 0), (0.03, 0.44, 0.05), coll, alloy, bevel=0.008, rot=(a, 0, 0)))
        parts.append(box("BW_SpokeB", (0, 0, 0), (0.03, 0.44, 0.05), coll, alloy, bevel=0.008, rot=(a + math.pi / 3, 0, 0)))
        parts.append(box("BW_SpokeC", (0, 0, 0), (0.03, 0.44, 0.05), coll, alloy, bevel=0.008, rot=(a + 2 * math.pi / 3, 0, 0)))
    for i in range(20):
        th = 2 * math.pi * i / 20
        parts.append(box("BW_Lug", (0, (r + 0.004) * math.cos(th), (r + 0.004) * math.sin(th)), (0.115, 0.022, 0.045), coll, rubber, bevel=0.005, rot=(th, 0, 0), seg=1))
    me = join_objects(parts, "WHEEL_BIKE_Mesh").data
    me.name = "WHEEL_BIKE_Mesh"
    return me


def build_motorcycle(coll, name, color=(0.55, 0.03, 0.02), jacket=(0.02, 0.02, 0.025), helmet=(0.72, 0.06, 0.02),
                     with_lights=False, rider=True, accent=(0.9, 0.62, 0.05)):
    """Sport motorcycle with rider. Root at ground under bike centre; forward +Y."""
    before = set(bpy.data.objects)
    root = empty(name + "_Root", (0, 0, 0), coll, size=0.45)
    pivot = (0.0, -0.68, 0.31)
    body = empty(name + "_BodyPivot", pivot, coll, parent=root, size=0.25)
    pm = paint_mat(name + "_Bike", color, metallic=0.55, rough=0.24, coat=0.9)
    acm = paint_mat(name + "_Accent", accent, metallic=0.45, rough=0.26, coat=0.8)
    dark = mat_simple("VEH_BlackTrim", (0.012, 0.012, 0.014), 0.2, 0.38, coat=0.4)
    plastic = mat_simple("VEH_Plastic", (0.018, 0.018, 0.02), 0.0, 0.6)
    chrome = mat_simple("VEH_Chrome", (0.62, 0.64, 0.68), 1.0, 0.10)
    steel = mat_simple("VEH_Steel", (0.36, 0.37, 0.39), 0.95, 0.32)
    glass = mat_glass("BIKE_Glass", (0.02, 0.03, 0.04), alpha=0.35, rough=0.04)
    head = mat_emit(f"BIKE_{name}_Head", (0.90, 0.94, 1.0), 32.0)
    tail = mat_emit(f"BIKE_{name}_Tail", (1.0, 0.03, 0.015), 12.0)
    jacket_m = mat_simple(f"RIDER_Jacket_{name}", jacket, 0.0, 0.48, coat=0.25, coat_rough=0.2)
    pants_m = mat_simple("RIDER_Pants", (0.018, 0.018, 0.022), 0.0, 0.62)
    skin_m = mat_simple("RIDER_Skin", (0.28, 0.16, 0.10), 0.0, 0.55)
    helmet_m = paint_mat(name + "_Helmet", helmet, metallic=0.35, rough=0.16, coat=1.0)
    visor_m = mat_glass("RIDER_Visor", (0.015, 0.02, 0.03), alpha=0.80, rough=0.04, coat=1.0)

    def BB(n, loc, size, mat, bevel=0.0, rot=(0, 0, 0), seg=2):
        return box(name + "_" + n, (loc[0], loc[1] + 0.68, loc[2] - 0.31), size, coll, mat, bevel=bevel, rot=rot, parent=body, seg=seg)
    def CC(n, loc, radius_, depth, mat, rot=(0, 0, 0), vertices=16, bevel=0.0):
        return cyl(name + "_" + n, (loc[0], loc[1] + 0.68, loc[2] - 0.31), radius_, depth, coll, mat, vertices=vertices, rot=rot, parent=body, bevel=bevel)
    def SS(n, loc, radius_, mat, scale=(1, 1, 1), subdiv=2):
        return sphere(name + "_" + n, (loc[0], loc[1] + 0.68, loc[2] - 0.31), radius_, coll, mat, subdiv=subdiv, scale=scale, parent=body)
    def CB(n, p1, p2, radius_, mat):
        q1 = (p1[0], p1[1] + 0.68, p1[2] - 0.31); q2 = (p2[0], p2[1] + 0.68, p2[2] - 0.31)
        return cyl_between(coll, name + "_" + n, q1, q2, radius_, mat, parent=body, vertices=10)

    # frame, engine, swingarm, exhaust
    BB("Frame", (0, 0.0, 0.62), (0.18, 1.18, 0.20), steel, bevel=0.04)
    BB("Engine", (0, 0.02, 0.52), (0.34, 0.46, 0.34), steel, bevel=0.07)
    BB("EngineCover", (0.18, 0.02, 0.52), (0.05, 0.30, 0.24), dark, bevel=0.04)
    CB("SwingarmL", (-0.14, -0.25, 0.50), (-0.11, -0.68, 0.31), 0.032, steel)
    CB("SwingarmR", (0.14, -0.25, 0.50), (0.11, -0.68, 0.31), 0.032, steel)
    CC("Exhaust", (0.21, -0.38, 0.46), 0.058, 0.95, steel, rot=(math.pi / 2 - 0.10, 0, 0), vertices=14)
    CC("Muffler", (0.23, -0.82, 0.52), 0.075, 0.34, dark, rot=(math.pi / 2 - 0.16, 0, 0), vertices=14, bevel=0.02)
    CC("ExhaustTip", (0.245, -1.01, 0.56), 0.058, 0.10, chrome, rot=(math.pi / 2 - 0.16, 0, 0), vertices=14)
    # tank, seat, tail
    SS("Tank", (0, 0.22, 0.87), 1.0, pm, scale=(0.22, 0.36, 0.19))
    BB("TankTop", (0, 0.24, 1.02), (0.26, 0.46, 0.06), acm, bevel=0.025)
    BB("Seat", (0, -0.36, 0.89), (0.28, 0.58, 0.11), dark, bevel=0.045)
    BB("Tail", (0, -0.76, 0.93), (0.24, 0.50, 0.17), pm, bevel=0.055, rot=(-0.28, 0, 0))
    BB("TailLamp", (0, -1.015, 0.96), (0.16, 0.035, 0.055), tail, bevel=0.018)
    BB("PlateHolder", (0, -1.04, 0.80), (0.20, 0.03, 0.15), plastic, bevel=0.01, rot=(-0.25, 0, 0))
    # front fairing / nose
    BB("FairingMain", (0, 0.56, 0.83), (0.42, 0.56, 0.42), pm, bevel=0.10, seg=3, rot=(-0.20, 0, 0))
    BB("FairingNose", (0, 0.80, 0.88), (0.30, 0.34, 0.20), pm, bevel=0.07, rot=(-0.28, 0, 0))
    BB("FairingWingL", (-0.25, 0.68, 0.72), (0.12, 0.30, 0.035), acm, bevel=0.015, rot=(0.0, 0.18, 0.18))
    BB("FairingWingR", (0.25, 0.68, 0.72), (0.12, 0.30, 0.035), acm, bevel=0.015, rot=(0.0, -0.18, -0.18))
    BB("Windscreen", (0, 0.66, 1.10), (0.30, 0.035, 0.30), glass, bevel=0.02, rot=(-0.62, 0, 0))
    BB("HeadLampL", (-0.10, 0.925, 0.92), (0.10, 0.055, 0.13), head, bevel=0.035, rot=(-0.12, 0, 0.12))
    BB("HeadLampR", (0.10, 0.925, 0.92), (0.10, 0.055, 0.13), head, bevel=0.035, rot=(-0.12, 0, -0.12))
    BB("FrontFender", (0, 0.70, 0.60), (0.17, 0.52, 0.07), pm, bevel=0.03, rot=(-0.10, 0, 0))
    # forks + handlebars + dash
    for sx in (-1, 1):
        CB("Fork", (sx * 0.105, 0.70, 0.32), (sx * 0.105, 0.46, 1.04), 0.028, steel)
    CC("Handlebar", (0, 0.46, 1.06), 0.022, 0.74, dark, rot=(0, math.pi / 2, 0), vertices=12)
    for sx in (-1, 1):
        CC("Grip", (sx * 0.34, 0.46, 1.06), 0.032, 0.13, plastic, rot=(0, math.pi / 2, 0), vertices=12)
        CB("MirrorStalk", (sx * 0.27, 0.50, 1.08), (sx * 0.38, 0.52, 1.26), 0.012, dark)
        BB("Mirror", (sx * 0.40, 0.52, 1.28), (0.16, 0.045, 0.085), dark, bevel=0.03, rot=(0, sx * 0.15, sx * 0.2))
    BB("Dash", (0, 0.55, 1.13), (0.26, 0.16, 0.06), mat_emit(f"BIKE_{name}_Dash", (0.05, 0.35, 1.0), 3.5), bevel=0.02, rot=(-0.55, 0, 0))
    # feet pegs
    for sx in (-1, 1):
        CC("Peg", (sx * 0.28, -0.12, 0.44), 0.022, 0.14, steel, rot=(0, math.pi / 2, 0), vertices=10)
    # rider
    if rider:
        CC("Pelvis", (0, -0.28, 1.02), 0.19, 0.28, pants_m, rot=(0, math.pi / 2, 0), vertices=16)
        BB("Torso", (0, -0.06, 1.33), (0.44, 0.30, 0.64), jacket_m, bevel=0.12, seg=3, rot=(0.55, 0, 0))
        BB("BackPack", (0, -0.24, 1.38), (0.34, 0.17, 0.42), mat_simple("RIDER_Bag", (0.05, 0.05, 0.055), 0.0, 0.65), bevel=0.06, rot=(0.55, 0, 0))
        BB("JacketStripe", (0, -0.24, 1.38), (0.35, 0.04, 0.055), acm, bevel=0.012, rot=(0.55, 0, 0))
        CC("Neck", (0, 0.16, 1.62), 0.075, 0.12, skin_m, vertices=12)
        SS("Helmet", (0, 0.18, 1.77), 0.165, helmet_m, scale=(1.0, 1.12, 1.05), subdiv=2)
        BB("Visor", (0, 0.325, 1.77), (0.25, 0.07, 0.105), visor_m, bevel=0.05, rot=(-0.15, 0, 0))
        BB("HelmetStripe", (0, 0.17, 1.93), (0.055, 0.28, 0.025), acm, bevel=0.012)
        for sx in (-1, 1):
            CB("UpperArm", (sx * 0.27, 0.14, 1.52), (sx * 0.33, 0.32, 1.28), 0.072, jacket_m)
            CB("ForeArm", (sx * 0.33, 0.32, 1.28), (sx * 0.32, 0.44, 1.08), 0.060, jacket_m)
            SS("Glove", (sx * 0.33, 0.45, 1.06), 0.065, plastic, scale=(1, 1.15, 0.9), subdiv=1)
            CB("Thigh", (sx * 0.20, -0.18, 1.02), (sx * 0.29, 0.12, 0.86), 0.098, pants_m)
            CB("Shin", (sx * 0.29, 0.12, 0.86), (sx * 0.29, -0.08, 0.47), 0.078, pants_m)
            BB("Boot", (sx * 0.29, -0.01, 0.42), (0.14, 0.30, 0.14), plastic, bevel=0.05)

    _join_children(before, body, name + "_BodyGeo")
    wm = _bike_wheel_mesh(coll)
    rear = empty(name + "_RearPivot", (0, -0.68, 0.31), coll, parent=root, size=0.2)
    rw = bpy.data.objects.new(name + "_RearWheel", wm); coll.objects.link(rw); rw.parent = rear
    front = empty(name + "_FrontPivot", (0, 1.38, 0.0), coll, parent=body, size=0.2)
    fw = bpy.data.objects.new(name + "_FrontWheel", wm); coll.objects.link(fw); fw.parent = front
    lights = []
    if with_lights:
        ld = bpy.data.lights.new(name + "_HeadBeam", 'SPOT'); ld.energy = 750.0; ld.color = (0.88, 0.93, 1.0)
        ld.spot_size = math.radians(50); ld.spot_blend = 0.6; ld.shadow_soft_size = 0.06
        lo = bpy.data.objects.new(name + "_HeadBeam", ld); coll.objects.link(lo); lo.parent = root
        lo.location = (0, 0.95, 0.92); lo.rotation_euler = (math.radians(82), 0, 0)
        lights.append(lo)
    return {"root": root, "body": body, "wheels": [rear, front], "rear_pivot": rear, "front_pivot": front,
            "wheel_radius": 0.31, "lights": lights, "name": name, "pivot_offset": pivot}


# The auto-rickshaw and pedestrian builders live in a companion module to keep file sizes
# manageable; re-exported here so `from vehicles import ...` is unchanged.
from vehicles_cast import build_auto, build_pedestrian  # noqa: E402,F401
