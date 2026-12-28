"""Procedural Mercedes-AMG G 63 (G-Wagon) hero vehicle, built from detailed 3D parts."""
import bpy
import bmesh
import math
import random
from mathutils import Vector, Euler, Matrix
from common import (box, cyl, sphere, uv_sphere, torus, empty, curve_tube, smooth_curve_tube,
                    text, join_objects, duplicate_linked, move_to_coll, mat_simple, mat_emit,
                    mat_glass, mat_hero_paint, mat_hero_paint_dirty, mat_noise_emit, mat_water,
                    mat_noise_transparent, rot_from_axes)


def _mat(name, color, metallic=0.0, rough=0.5, **kw):
    return mat_simple(name, color, metallic=metallic, rough=rough, **kw)


def _boolean_cut(target, cutter):
    mod = target.modifiers.new("arch_cut", 'BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    mod.object = cutter
    bpy.ops.object.select_all(action='DESELECT')
    target.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def _star(name, center, radius, coll, mat, facing=1, parent=None, ring_minor=0.014):
    """Three-pointed Mercedes star in the XZ plane. facing=+1 -> normal +Y."""
    x, y, z = center
    torus(name + "_ring", (x, y, z), radius, ring_minor, coll, mat,
          rot=(math.pi / 2, 0, 0), major_seg=28, minor_seg=8, parent=parent)
    for k in range(3):
        ang = math.radians(120 * k)
        rr = radius * 0.49
        oy = rr * math.sin(ang)
        oz = rr * math.cos(ang)
        # thin blade: local Z long axis rotated around Y
        b = box(f"{name}_spoke{k}", (x, y + facing * 0.003, z + oz), (radius * 0.15, 0.018, radius * 0.94),
                coll, mat, bevel=0.004, rot=(0, ang, 0), parent=parent)
    cyl(name + "_hub", (x, y + facing * 0.008, z), radius * 0.16, 0.03, coll, mat,
        vertices=16, rot=(math.pi / 2, 0, 0), parent=parent)


def _build_wheel_template(coll, mats):
    """One detailed 22-inch AMG wheel + tyre, origin at hub, axle along X. Symmetric outer faces."""
    parts = []
    rubber, alloy, gunmetal, chrome, disc_m, black = (mats[k] for k in
        ("rubber", "alloy", "gunmetal", "chrome", "disc", "black_trim"))
    add = parts.append
    # Tyre carcass
    add(cyl("W_Tire", (0, 0, 0), 0.398, 0.30, coll, rubber, vertices=48,
            rot=(0, math.pi / 2, 0), bevel=0.045, cap=False))
    # Shoulder + sidewall rings
    for sx in (-0.148, 0.148):
        add(torus("W_Shoulder", (sx, 0, 0), 0.365, 0.035, coll, rubber, rot=(0, math.pi / 2, 0),
                  major_seg=40, minor_seg=8))
        add(torus("W_Sidewall", (sx * 1.04, 0, 0), 0.315, 0.022, coll, rubber, rot=(0, math.pi / 2, 0),
                  major_seg=36, minor_seg=8))
        add(torus("W_RimLip", (sx * 1.05, 0, 0), 0.268, 0.022, coll, alloy, rot=(0, math.pi / 2, 0),
                  major_seg=36, minor_seg=8))
    # Aggressive tread blocks
    for i in range(34):
        th = 2 * math.pi * i / 34
        for row, off in ((0, 0.0), (1, 0.07)):
            aa = th + (math.pi / 34 if row else 0.0)
            add(box("W_Lug", (off, 0.398 * math.cos(aa), 0.398 * math.sin(aa)),
                    (0.115, 0.028, 0.060), coll, rubber, bevel=0.008, rot=(aa, 0, 0), seg=1))
    # Rim barrel + dark recess
    add(cyl("W_Barrel", (0, 0, 0), 0.262, 0.27, coll, gunmetal, vertices=36,
            rot=(0, math.pi / 2, 0), cap=False))
    add(cyl("W_Recess", (0, 0, 0), 0.238, 0.25, coll, black, vertices=36,
            rot=(0, math.pi / 2, 0)))
    # 5 twin spokes on both faces (so left/right wheels both look finished)
    for sx in (-0.137, 0.137):
        for k in range(5):
            for twin in (-1, 1):
                a = math.radians(k * 72 + twin * 8.0 + 18.0)
                r = 0.165
                add(box("W_Spoke", (sx, r * math.cos(a), r * math.sin(a)),
                        (0.040, 0.195, 0.046), coll, alloy, bevel=0.009, rot=(a, 0, 0), seg=2))
        # hub, cap and lug nuts
        add(cyl("W_Hub", (sx * 0.55, 0, 0), 0.085, 0.09, coll, gunmetal, vertices=24,
                rot=(0, math.pi / 2, 0), bevel=0.01))
        add(cyl("W_Cap", (sx * 1.11, 0, 0), 0.056, 0.022, coll, chrome, vertices=24,
                rot=(0, math.pi / 2, 0)))
        add(torus("W_CapRing", (sx * 1.125, 0, 0), 0.040, 0.006, coll, gunmetal,
                  rot=(0, math.pi / 2, 0), major_seg=20, minor_seg=6))
        for j in range(5):
            a = 2 * math.pi * j / 5
            add(cyl("W_LugNut", (sx * 1.065, 0.062 * math.cos(a), 0.062 * math.sin(a)),
                    0.007, 0.016, coll, gunmetal, vertices=8, rot=(0, math.pi / 2, 0)))
    # Brake disc (vented look: two discs with a dark gap)
    add(cyl("W_Disc", (0.0, 0, 0), 0.205, 0.022, coll, disc_m, vertices=36,
            rot=(0, math.pi / 2, 0), bevel=0.004))
    add(cyl("W_DiscHat", (0.0, 0, 0), 0.09, 0.055, coll, gunmetal, vertices=24,
            rot=(0, math.pi / 2, 0)))
    wheel = join_objects(parts, "HERO_WheelTemplate")
    move_to_coll(wheel, coll)
    # join_objects keeps the first part's transform on the object; bake it into the mesh so the
    # shared wheel mesh has its axle along local X (matching the wheel pivots' spin axis).
    wheel.data.transform(wheel.matrix_basis)
    wheel.matrix_basis = Matrix.Identity(4)
    return wheel


def build_g_wagon(coll):
    """Create the hero G 63 rig. Returns dict with root, body, wheels etc."""
    mats = {
        "paint": mat_hero_paint(),
        "dirty": mat_hero_paint_dirty(),
        "black_trim": _mat("HERO_BlackTrim", (0.010, 0.010, 0.012), 0.25, 0.32, coat=0.6, coat_rough=0.06),
        "plastic": _mat("HERO_Plastic", (0.016, 0.016, 0.018), 0.0, 0.58),
        "chrome": _mat("HERO_Chrome", (0.72, 0.74, 0.78), 1.0, 0.06, coat=0.4),
        "gunmetal": _mat("HERO_Gunmetal", (0.10, 0.11, 0.13), 0.92, 0.28, coat=0.3),
        "alloy": _mat("HERO_Alloy", (0.52, 0.54, 0.58), 1.0, 0.19, coat=0.4),
        "rubber": _mat("HERO_Rubber", (0.011, 0.011, 0.012), 0.0, 0.74),
        "disc": _mat("HERO_BrakeDisc", (0.33, 0.34, 0.36), 0.95, 0.34),
        "caliper": _mat("HERO_CaliperRed", (0.65, 0.015, 0.012), 0.2, 0.25, coat=0.8, coat_rough=0.08),
        "glass": mat_glass("HERO_Glass", (0.018, 0.028, 0.036), alpha=0.30, rough=0.025),
        "leather_red": _mat("HERO_LeatherRed", (0.21, 0.018, 0.022), 0.0, 0.46, coat=0.25, coat_rough=0.3, sheen=0.2),
        "leather_black": _mat("HERO_LeatherBlack", (0.014, 0.014, 0.016), 0.0, 0.52, coat=0.2, coat_rough=0.3),
        "interior": _mat("HERO_InteriorMatte", (0.018, 0.018, 0.020), 0.0, 0.62),
        "head_drl": mat_emit("HERO_HeadlampDRL", (0.80, 0.90, 1.0), 28.0),
        "head_proj": mat_emit("HERO_HeadlampProjector", (1.0, 0.84, 0.64), 70.0),
        "amber": mat_emit("HERO_Amber", (1.0, 0.38, 0.03), 8.0),
        "tail": mat_emit("HERO_TailLamp", (1.0, 0.025, 0.012), 8.0),
        "tail_dim": mat_emit("HERO_TailDim", (1.0, 0.02, 0.01), 2.6),
        "plate": _mat("HERO_Plate", (0.82, 0.82, 0.78), 0.0, 0.42),
        "plate_ink": _mat("HERO_PlateInk", (0.01, 0.01, 0.01), 0.0, 0.5),
        "screen": mat_noise_emit("HERO_Screen", (0.01, 0.12, 0.42), (0.95, 0.25, 0.06), strength=3.2, scale=3.2),
        "ambient": mat_emit("HERO_AmbientOrange", (1.0, 0.22, 0.04), 2.4),
        "scratch": _mat("HERO_Scratch", (0.42, 0.44, 0.47), 0.6, 0.32),
    }

    root = empty("HERO_Root", (0, 0, 0), coll, size=1.0)
    body = empty("HERO_BodyPivot", (0, 0, 0), coll, parent=root, size=0.6)

    def B(name, loc, size, mat, bevel=0.0, rot=(0, 0, 0), parent=body, seg=2):
        return box("HERO_" + name, loc, size, coll, mat, bevel=bevel, rot=rot, parent=parent, seg=seg)

    def C(name, loc, radius, depth, mat, rot=(0, 0, 0), vertices=24, parent=body, bevel=0.0, radius2=None, cap=True):
        return cyl("HERO_" + name, loc, radius, depth, coll, mat, vertices=vertices, rot=rot, parent=parent,
                   bevel=bevel, radius2=radius2, cap=cap)

    def T(name, loc, major, minor, mat, rot=(0, 0, 0), parent=body, major_seg=32, minor_seg=8, scale=(1, 1, 1)):
        return torus("HERO_" + name, loc, major, minor, coll, mat, rot=rot, parent=parent,
                     major_seg=major_seg, minor_seg=minor_seg, scale=scale)

    paint, dirty, trim, plastic, chrome = mats["paint"], mats["dirty"], mats["black_trim"], mats["plastic"], mats["chrome"]
    gunmetal, alloy, rubber, glass = mats["gunmetal"], mats["alloy"], mats["rubber"], mats["glass"]
    leather_r, leather_b, interior = mats["leather_red"], mats["leather_black"], mats["interior"]

    # ------------------------------------------------------------------ lower body
    lower = B("LowerBody", (0, 0.02, 0.80), (1.86, 4.66, 0.66), paint, bevel=0.075, seg=3)
    # wheel-arch cut-outs
    for ax_y in (1.47, -1.43):
        for sx in (-1, 1):
            cut = cyl("ArchCutter", (sx * 0.85, ax_y, 0.40), 0.445, 3.0, coll, None, vertices=40,
                      rot=(0, math.pi / 2, 0), cap=True)
            _boolean_cut(lower, cut)
    # Undertray + dark wheel-well backing
    B("Undertray", (0, 0.0, 0.455), (1.62, 4.25, 0.12), interior, bevel=0.03)
    for ax_y in (1.47, -1.43):
        for sx in (-1, 1):
            B("WheelWell", (sx * 0.655, ax_y, 0.66), (0.03, 1.02, 0.82), interior)
            C("AxleShaft", (sx * 0.36, ax_y, 0.41), 0.045, 0.62, gunmetal, rot=(0, math.pi / 2, 0), vertices=12)
            C("ShockAbsorber", (sx * 0.56, ax_y + 0.05, 0.66), 0.035, 0.52, alloy, vertices=12)
    # Rocker panels / side cladding
    for sx in (-1, 1):
        B("RockerChrome", (sx * 0.936, 0.0, 1.005), (0.022, 4.30, 0.032), chrome, bevel=0.008)
        # door shut lines
        for yy, zz0, zz1 in ((0.24, 0.86, 1.13), (-0.60, 0.86, 1.13)):
            B("DoorShutLine", (sx * 0.9385, yy, zz0 + (zz1 - zz0) / 2), (0.008, 0.012, zz1 - zz0), trim)
        B("DoorSill", (sx * 0.9375, 0.30, 0.88), (0.010, 1.32, 0.014), trim)
        B("DoorMidLine", (sx * 0.939, -0.48, 0.88), (0.010, 1.92, 0.014), trim)
        B("RearQuarterLine", (sx * 0.939, -1.95, 0.98), (0.010, 0.014, 0.25), trim)
        # door handles (G-Class push-button style)
        for yy in (0.18, -0.66):
            B("DoorHandleBase", (sx * 0.947, yy, 1.075), (0.035, 0.25, 0.060), trim, bevel=0.012)
            B("DoorHandleGrip", (sx * 0.972, yy + 0.02, 1.078), (0.032, 0.19, 0.032), gunmetal, bevel=0.010)
            B("DoorHandleButton", (sx * 0.970, yy + 0.10, 1.078), (0.022, 0.032, 0.026), chrome, bevel=0.006)
        # running boards with alloy insert and side-exit exhaust
        B("RunningBoard", (sx * 0.985, 0.02, 0.365), (0.235, 1.96, 0.070), trim, bevel=0.018)
        B("RunningBoardAlloy", (sx * 1.015, 0.02, 0.404), (0.155, 1.86, 0.018), alloy, bevel=0.006)
        for yy in (-0.86, 0.02, 0.90):
            B("RunningBoardBracket", (sx * 0.89, yy, 0.40), (0.14, 0.07, 0.05), gunmetal)
        B("SideExhaust", (sx * 1.02, 0.94, 0.355), (0.10, 0.26, 0.075), gunmetal, bevel=0.03)
        C("SideExhaustTip", (sx * 1.035, 0.82, 0.355), 0.045, 0.14, chrome, rot=(math.pi / 2, 0, 0), vertices=16)
        # side V8 BITURBO badge
        text("HERO_Badge_Fender", "V8 BITURBO", (sx * 0.941, 1.02, 1.075), 0.060, coll, alloy,
             font_file="BebasNeue.ttf", extrude=0.004, spacing=1.05,
             right=(0, sx, 0), up=(0, 0, 1), normal=(sx, 0, 0), parent=body)
        # fender flares
        for ax_y in (1.47, -1.43):
            T("FenderFlare", (sx * 0.945, ax_y, 0.405), 0.428, 0.040, trim, rot=(0, math.pi / 2, 0),
              major_seg=40, minor_seg=10, scale=(1.0, 1.04, 1.0))
            T("FenderFlareInner", (sx * 0.915, ax_y, 0.405), 0.458, 0.020, plastic, rot=(0, math.pi / 2, 0),
              major_seg=40, minor_seg=8, scale=(1.0, 1.04, 1.0))
        # scratches and scuffs on the rear quarter and door (visible in hero close-ups)
        for i, pts in enumerate([
            [(sx * 0.941, -1.42, 1.02), (sx * 0.941, -1.62, 0.985), (sx * 0.941, -1.86, 0.995)],
            [(sx * 0.941, -1.52, 0.96), (sx * 0.941, -1.70, 0.925), (sx * 0.941, -1.80, 0.90)],
            [(sx * 0.941, -0.20, 1.045), (sx * 0.941, -0.42, 1.01), (sx * 0.941, -0.55, 1.005)],
        ]):
            curve_tube(f"HERO_Scratch_{sx}_{i}", pts, 0.0030, coll, mats["scratch"], bevel_res=0, parent=body)

    # ------------------------------------------------------------------ hood and nose
    B("Hood", (0, 1.80, 1.115), (1.78, 1.25, 0.13), paint, bevel=0.050, seg=3)
    B("HoodPowerDome", (0, 1.83, 1.186), (1.38, 1.08, 0.052), paint, bevel=0.028, seg=3)
    B("CowlPanel", (0, 1.165, 1.168), (1.73, 0.13, 0.060), trim, bevel=0.02)
    for sx in (-1, 1):
        B("HoodVent", (sx * 0.56, 1.355, 1.210), (0.23, 0.31, 0.020), trim, bevel=0.015)
        for j in range(4):
            B("HoodVentFin", (sx * 0.56, 1.28 + j * 0.055, 1.224), (0.19, 0.016, 0.014), alloy, bevel=0.004)
        B("HoodHinge", (sx * 0.79, 1.27, 1.175), (0.075, 0.12, 0.045), gunmetal, bevel=0.012)
    # front fender top indicator pods
    for sx in (-1, 1):
        B("IndicatorPod", (sx * 0.795, 2.14, 1.192), (0.20, 0.105, 0.050), trim, bevel=0.020)
        B("IndicatorLens", (sx * 0.795, 2.195, 1.205), (0.15, 0.028, 0.026), mats["amber"], bevel=0.010)

    # ------------------------------------------------------------------ cabin / greenhouse
    B("Roof", (0, -0.60, 1.925), (1.74, 3.42, 0.12), paint, bevel=0.050, seg=3)
    B("RoofFrontLip", (0, 1.085, 1.925), (1.70, 0.10, 0.065), paint, bevel=0.022)
    B("RoofSpoiler", (0, -2.335, 1.942), (1.68, 0.21, 0.060), paint, bevel=0.022, rot=(-0.10, 0, 0))
    B("RoofAntennaFin", (0, -1.92, 2.010), (0.055, 0.22, 0.075), trim, bevel=0.028, rot=(-0.25, 0, 0))
    # roof rails
    for sx in (-1, 1):
        B("RoofRail", (sx * 0.77, -0.68, 2.002), (0.045, 2.45, 0.036), gunmetal, bevel=0.012)
        for yy in (-1.75, -0.68, 0.38):
            B("RoofRailFoot", (sx * 0.77, yy, 1.992), (0.055, 0.11, 0.045), trim, bevel=0.012)
    # roof stiffening ribs (classic G-Class roof channels)
    for xx in (-0.55, 0.0, 0.55):
        B("RoofRib", (xx, -0.62, 1.982), (0.035, 2.95, 0.012), paint, bevel=0.005)
    # side glass (front door, rear door, rear quarter)
    panes = [(0.655, 0.70), (-0.17, 0.78), (-1.32, 1.28)]
    for sx in (-1, 1):
        for i, (yy, ww) in enumerate(panes):
            B(f"SideGlass{i}", (sx * 0.879, yy, 1.535), (0.020, ww, 0.655), glass, bevel=0.008)
        # pillars / window frames
        for yy in (1.04, 0.265, -0.60, -1.995):
            B("Pillar", (sx * 0.887, yy, 1.535), (0.055, 0.060, 0.72), paint, bevel=0.012)
        B("WindowTopRail", (sx * 0.884, -0.46, 1.868), (0.055, 3.08, 0.060), paint, bevel=0.014)
        B("WindowBeltRail", (sx * 0.894, -0.46, 1.192), (0.036, 3.10, 0.042), chrome, bevel=0.010)
        B("WindowInnerSeal", (sx * 0.865, -0.46, 1.862), (0.022, 2.98, 0.020), trim)
        B("DPostPanel", (sx * 0.879, -2.14, 1.535), (0.055, 0.30, 0.72), paint, bevel=0.015)
        # upper door frames with vertical black B-pillar trim
        B("BPillarTrim", (sx * 0.910, 0.24, 1.53), (0.018, 0.085, 0.68), trim, bevel=0.008)
        B("CPillarTrim", (sx * 0.910, -0.62, 1.53), (0.018, 0.090, 0.68), trim, bevel=0.008)
    # windshield (leaning back slightly)
    tilt = 0.235
    B("Windshield", (0, 1.055, 1.548), (1.62, 0.024, 0.77), glass, rot=(tilt, 0, 0), bevel=0.01)
    for sx in (-1, 1):
        B("APillar", (sx * 0.842, 1.055, 1.548), (0.078, 0.080, 0.82), paint, bevel=0.022, rot=(tilt, 0, 0))
    B("WindshieldHeader", (0, 0.955, 1.908), (1.76, 0.14, 0.075), paint, bevel=0.020)
    B("WindshieldBase", (0, 1.155, 1.165), (1.72, 0.11, 0.060), trim, bevel=0.016)
    # rear glass
    B("RearWindow", (0, -2.305, 1.615), (1.46, 0.026, 0.56), glass, bevel=0.02)
    B("RearWindowFrameTop", (0, -2.315, 1.905), (1.62, 0.075, 0.060), paint, bevel=0.016)
    B("RearWindowFrameBottom", (0, -2.315, 1.322), (1.62, 0.075, 0.060), paint, bevel=0.016)
    for sx in (-1, 1):
        B("RearWindowPillar", (sx * 0.775, -2.315, 1.61), (0.085, 0.075, 0.64), paint, bevel=0.018)
    B("TailgatePanel", (0, -2.345, 0.86), (1.74, 0.10, 0.72), paint, bevel=0.045)
    B("RearWiperArm", (-0.25, -2.345, 1.39), (0.50, 0.025, 0.022), trim, bevel=0.006, rot=(0, 0.12, 0.28))
    B("RearWiperBlade", (-0.05, -2.365, 1.50), (0.42, 0.022, 0.030), rubber, bevel=0.006, rot=(0, 0.12, 0.28))
    # rear spoiler brake light
    B("HighBrakeLight", (0, -2.448, 1.955), (0.92, 0.022, 0.026), mats["tail"], bevel=0.008)

    # ------------------------------------------------------------------ mirrors
    for sx in (-1, 1):
        B("MirrorArm", (sx * 0.955, 0.84, 1.30), (0.16, 0.065, 0.045), trim, bevel=0.02)
        B("MirrorHousing", (sx * 1.075, 0.83, 1.33), (0.24, 0.15, 0.145), paint, bevel=0.050, seg=3)
        B("MirrorGlass", (sx * 1.075, 0.750, 1.332), (0.175, 0.014, 0.095), _mat("HERO_Mirror", (0.45, 0.5, 0.55), 1.0, 0.05), bevel=0.006)
        B("MirrorIndicator", (sx * 1.16, 0.786, 1.335), (0.020, 0.07, 0.020), mats["amber"], bevel=0.006)

    # ------------------------------------------------------------------ interior
    B("InteriorFloor", (0, -0.35, 1.18), (1.60, 3.0, 0.05), interior)
    B("Dashboard", (0, 0.77, 1.355), (1.58, 0.34, 0.24), leather_b, bevel=0.06)
    B("DashTrim", (0, 0.605, 1.39), (1.42, 0.03, 0.045), alloy, bevel=0.01)
    B("CenterScreen", (0.08, 0.588, 1.50), (0.66, 0.025, 0.18), mats["screen"], bevel=0.02, rot=(-0.12, 0, 0))
    B("DriverDisplay", (-0.43, 0.595, 1.52), (0.30, 0.025, 0.13), _mat("HERO_DriverDisplay", (0.02, 0.2, 0.75), 0.0, 0.2, emission=(0.04, 0.3, 1.0), estr=3.0), bevel=0.018, rot=(-0.12, 0, 0))
    for xx in (-0.55, -0.47, -0.39, -0.31):
        B("AmbientDash", (xx, 0.55, 1.30), (0.04, 0.02, 0.012), mats["ambient"])
    # steering wheel
    T("SteeringWheel", (-0.42, 0.51, 1.435), 0.165, 0.024, leather_b, rot=(1.10, 0, 0), major_seg=28, minor_seg=10)
    C("SteeringHub", (-0.42, 0.535, 1.445), 0.058, 0.035, trim, rot=(1.10, 0, 0), vertices=20)
    C("SteeringColumn", (-0.42, 0.64, 1.39), 0.030, 0.25, trim, rot=(1.10, 0, 0), vertices=12)
    # front seats
    for sx in (-1, 1):
        B("SeatBase", (sx * 0.43, 0.04, 1.30), (0.50, 0.52, 0.16), leather_r, bevel=0.06)
        B("SeatBack", (sx * 0.43, -0.26, 1.56), (0.50, 0.16, 0.62), leather_r, bevel=0.07, rot=(-0.13, 0, 0))
        B("SeatHeadrest", (sx * 0.43, -0.335, 1.90), (0.27, 0.13, 0.19), leather_r, bevel=0.055, rot=(-0.13, 0, 0))
        B("SeatInsert", (sx * 0.43, -0.178, 1.57), (0.28, 0.03, 0.44), leather_b, bevel=0.04, rot=(-0.13, 0, 0))
        B("DoorAmbient", (sx * 0.82, 0.05, 1.34), (0.02, 1.15, 0.014), mats["ambient"])
    # rear bench
    B("RearSeatBase", (0, -1.00, 1.30), (1.36, 0.50, 0.17), leather_r, bevel=0.06)
    B("RearSeatBack", (0, -1.27, 1.55), (1.36, 0.16, 0.58), leather_r, bevel=0.07, rot=(-0.12, 0, 0))
    for xx in (-0.42, 0.42):
        B("RearHeadrest", (xx, -1.345, 1.875), (0.27, 0.13, 0.18), leather_r, bevel=0.05)
    # center console / armrest
    B("CenterConsole", (0, 0.20, 1.30), (0.24, 0.88, 0.22), leather_b, bevel=0.045)
    B("Armrest", (0, -0.18, 1.425), (0.26, 0.48, 0.07), leather_b, bevel=0.03)
    B("GearSelector", (0.0, 0.33, 1.435), (0.055, 0.10, 0.055), gunmetal, bevel=0.018)
    B("Cupholder", (-0.055, 0.12, 1.418), (0.07, 0.07, 0.02), trim, bevel=0.01)

    # ------------------------------------------------------------------ front fascia
    B("GrilleBacking", (0, 2.447, 1.035), (0.86, 0.050, 0.44), trim, bevel=0.02)
    # Panamericana vertical slats
    for i in range(13):
        xx = -0.36 + i * 0.06
        B("GrilleSlat", (xx, 2.480, 1.035), (0.026, 0.038, 0.385), chrome, bevel=0.008, seg=1)
    B("GrilleTop", (0, 2.484, 1.255), (0.93, 0.050, 0.036), chrome, bevel=0.010)
    B("GrilleBottom", (0, 2.484, 0.815), (0.93, 0.050, 0.036), chrome, bevel=0.010)
    for sx in (-1, 1):
        B("GrilleSide", (sx * 0.448, 2.484, 1.035), (0.040, 0.050, 0.46), chrome, bevel=0.012)
    _star("HERO_GrilleStar", (0, 2.522, 1.045), 0.105, coll, chrome, facing=1, parent=body, ring_minor=0.015)
    # AMG badge
    B("AMGBadge", (0.30, 2.492, 0.862), (0.125, 0.020, 0.038), chrome, bevel=0.006)
    B("AMGBadgeRed", (0.30, 2.504, 0.874), (0.105, 0.008, 0.012), mats["caliper"])
    # headlamps
    for sx in (-1, 1):
        hx = sx * 0.705
        T("HeadlampBezel", (hx, 2.458, 1.045), 0.168, 0.026, chrome, rot=(math.pi / 2, 0, 0), major_seg=36, minor_seg=10)
        C("HeadlampBack", (hx, 2.45, 1.045), 0.16, 0.06, trim, rot=(math.pi / 2, 0, 0), vertices=36)
        uv_sphere("HERO_HeadlampGlass", (hx, 2.485, 1.045), 0.155, coll, mat_noise_transparent("HERO_LampGlass", (0.8, 0.9, 1.0), alpha=0.20, rough=0.03, emission=(0.8, 0.85, 1.0), estr=0.3, scale=6.0, falloff=0.05),
                  seg=32, rings=12, scale=(1.0, 0.20, 1.0), parent=body)
        T("DRLRing", (hx, 2.506, 1.045), 0.122, 0.013, mats["head_drl"], rot=(math.pi / 2, 0, 0), major_seg=36, minor_seg=8)
        C("ProjectorOuter", (hx - sx * 0.025, 2.503, 1.045), 0.064, 0.026, mats["head_drl"], rot=(math.pi / 2, 0, 0), vertices=24)
        C("ProjectorCore", (hx - sx * 0.025, 2.518, 1.045), 0.040, 0.020, mats["head_proj"], rot=(math.pi / 2, 0, 0), vertices=24)
        # twin LED eyebrow dots
        for j, off in enumerate((0.065, 0.095)):
            C("HeadlampEyebrow", (hx + sx * off, 2.492, 1.155 - j * 0.02), 0.012, 0.018, mats["head_drl"],
              rot=(math.pi / 2, 0, 0), vertices=10)
    # front bumper assembly
    B("FrontBumper", (0, 2.405, 0.625), (1.94, 0.24, 0.27), dirty, bevel=0.06, seg=3)
    B("FrontBumperLowerLip", (0, 2.46, 0.455), (1.82, 0.16, 0.060), trim, bevel=0.025)
    B("FrontSkidPlate", (0, 2.535, 0.455), (0.95, 0.055, 0.115), alloy, bevel=0.025)
    for sx in (-1, 1):
        B("FrontIntake", (sx * 0.64, 2.515, 0.69), (0.43, 0.055, 0.16), trim, bevel=0.025)
        for j in range(2):
            B("FrontIntakeFin", (sx * 0.64, 2.546, 0.66 + j * 0.055), (0.36, 0.012, 0.016), alloy, bevel=0.005)
        B("FrontReflector", (sx * 0.88, 2.52, 0.555), (0.08, 0.02, 0.03), mats["amber"], bevel=0.008)
    B("FrontPlate", (0, 2.545, 0.635), (0.44, 0.020, 0.115), mats["plate"], bevel=0.010)
    text("HERO_FrontPlateText", "MH 01 AM 63", (0, 2.557, 0.633), 0.075, coll, mats["plate_ink"],
         font_file="BebasNeue.ttf", extrude=0.002, right=(-1, 0, 0), up=(0, 0, 1), normal=(0, 1, 0),
         parent=body, spacing=1.04)
    # suspension detail under front bumper (two tow hooks)
    for sx in (-1, 1):
        T("TowHook", (sx * 0.42, 2.50, 0.47), 0.045, 0.014, mats["caliper"], rot=(0, math.pi / 2, 0), major_seg=20, minor_seg=6)

    # ------------------------------------------------------------------ tail, spare wheel, rear bumper
    # spare wheel on tailgate
    C("SpareTyre", (0, -2.475, 1.075), 0.395, 0.28, rubber, rot=(math.pi / 2, 0, 0), vertices=40, bevel=0.045)
    C("SpareCoverOuter", (0, -2.635, 1.075), 0.33, 0.055, paint, rot=(math.pi / 2, 0, 0), vertices=40, bevel=0.030)
    T("SpareCoverRing", (0, -2.668, 1.075), 0.30, 0.045, mats["alloy"], rot=(math.pi / 2, 0, 0), major_seg=40, minor_seg=10)
    _star("HERO_SpareStar", (0, -2.685, 1.075), 0.105, coll, chrome, facing=-1, parent=body, ring_minor=0.014)
    for i in range(10):
        a = 2 * math.pi * i / 10
        C("SpareCoverBolt", (0.268 * math.cos(a), -2.672, 1.075 + 0.268 * math.sin(a)), 0.011, 0.03, chrome,
          rot=(math.pi / 2, 0, 0), vertices=8)
    # tailgate handle / trim
    B("TailgateHandle", (0.55, -2.405, 1.22), (0.24, 0.04, 0.045), chrome, bevel=0.014)
    # tail lamps
    for sx in (-1, 1):
        B("TailLampHousing", (sx * 0.795, -2.357, 1.03), (0.17, 0.055, 0.37), trim, bevel=0.025)
        B("TailLampLens", (sx * 0.795, -2.390, 1.03), (0.125, 0.032, 0.31), mats["tail"], bevel=0.020)
        B("TailLampClear", (sx * 0.795, -2.398, 0.955), (0.10, 0.020, 0.065), mats["amber"], bevel=0.015)
    B("RearBumper", (0, -2.385, 0.585), (1.94, 0.24, 0.25), dirty, bevel=0.06, seg=3)
    B("RearSkidPlate", (0, -2.515, 0.455), (0.98, 0.05, 0.105), alloy, bevel=0.022)
    for sx in (-1, 1):
        B("RearReflector", (sx * 0.85, -2.50, 0.60), (0.11, 0.02, 0.035), mats["tail_dim"], bevel=0.01)
        C("RearExhaust", (sx * 0.57, -2.535, 0.455), 0.056, 0.17, chrome, rot=(math.pi / 2, 0, 0), vertices=20)
        C("RearExhaustInner", (sx * 0.57, -2.545, 0.455), 0.044, 0.175, interior, rot=(math.pi / 2, 0, 0), vertices=20)
    B("RearPlate", (-0.52, -2.517, 0.665), (0.44, 0.02, 0.115), mats["plate"], bevel=0.01)
    text("HERO_RearPlateText", "MH 01 AM 63", (-0.52, -2.530, 0.663), 0.075, coll, mats["plate_ink"],
         font_file="BebasNeue.ttf", extrude=0.002, right=(1, 0, 0), up=(0, 0, 1), normal=(0, -1, 0),
         parent=body, spacing=1.04)
    # AMG & G63 badges on tailgate (right side of spare)
    text("HERO_RearAMG", "AMG", (0.70, -2.32, 1.20), 0.075, coll, chrome,
         font_file="BebasNeue.ttf", extrude=0.006, right=(1, 0, 0), up=(0, 0, 1), normal=(0, -1, 0),
         parent=body, spacing=1.08)
    text("HERO_RearG63", "G 63", (0.68, -2.32, 0.78), 0.085, coll, chrome,
         font_file="BebasNeue.ttf", extrude=0.006, right=(1, 0, 0), up=(0, 0, 1), normal=(0, -1, 0),
         parent=body, spacing=1.08)

    # ------------------------------------------------------------------ wheels
    wheel_template = _build_wheel_template(coll, mats)
    # keep template hidden/unlinked? Linked duplicates share the mesh; remove template object after instances.
    wheel_mesh = wheel_template.data
    bpy.data.objects.remove(wheel_template, do_unlink=True)
    wheels = {}
    wheel_radius = 0.405
    for tag, sx, wy in (("FL", -1, 1.47), ("FR", 1, 1.47), ("RL", -1, -1.43), ("RR", 1, -1.43)):
        pivot = empty(f"HERO_WheelPivot_{tag}", (sx * 0.85, wy, 0.40), coll, parent=root, size=0.25)
        w = bpy.data.objects.new(f"HERO_Wheel_{tag}", wheel_mesh)
        coll.objects.link(w)
        w.parent = pivot
        # red AMG brake caliper stays with the upright (does not spin)
        cal = box(f"HERO_Caliper_{tag}", (sx * 0.065, -0.115, 0.10), (0.075, 0.16, 0.25), coll, mats["caliper"],
                  bevel=0.035, rot=(0.65, 0, 0), parent=pivot)
        box(f"HERO_CaliperLogo_{tag}", (sx * 0.108, -0.115, 0.10), (0.012, 0.075, 0.030), coll, chrome,
            bevel=0.005, rot=(0.65, 0, 0), parent=pivot)
        wheels[tag] = pivot
    # archive wheel mesh under descriptive name
    wheel_mesh.name = "HERO_Wheel_22in_AMG_Mesh"

    # ------------------------------------------------------------------ lights (parented to root)
    lights = []
    for sx, tag in ((-1, "L"), (1, "R")):
        ld = bpy.data.lights.new(f"HERO_HeadlightBeam_{tag}", 'SPOT')
        ld.energy = 2600.0
        ld.color = (1.0, 0.86, 0.70)
        ld.spot_size = math.radians(52)
        ld.spot_blend = 0.55
        ld.shadow_soft_size = 0.10
        lo = bpy.data.objects.new(f"HERO_HeadlightBeam_{tag}", ld)
        coll.objects.link(lo)
        lo.parent = root
        lo.location = (sx * 0.705, 2.58, 1.045)
        lo.rotation_euler = (math.radians(84), 0, 0)   # point +Y, slightly down
        lights.append(lo)
    # soft red tail glow (area) for wet-road reflections
    tl = bpy.data.lights.new("HERO_TailGlow", 'AREA')
    tl.energy = 55.0
    tl.color = (1.0, 0.03, 0.015)
    tl.shape = 'RECTANGLE'
    tl.size = 1.5
    tl.size_y = 0.25
    tlo = bpy.data.objects.new("HERO_TailGlow", tl)
    coll.objects.link(tlo)
    tlo.parent = root
    tlo.location = (0, -2.62, 1.02)
    tlo.rotation_euler = (math.radians(-90), 0, 0)  # point -Y
    lights.append(tlo)

    # headlight volumetric-style beam cones (real 3D geometry, additive transparent emission)
    beam_mat = mat_noise_transparent("HERO_BeamHaze", (1.0, 0.88, 0.72), alpha=0.032, rough=0.5,
                                     emission=(1.0, 0.86, 0.68), estr=0.7, scale=1.6, falloff=0.46)
    for sx, tag in ((-1, "L"), (1, "R")):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=0.09, radius2=1.55, depth=8.0)
        me = bpy.data.meshes.new(f"HERO_BeamCone_{tag}")
        bm.to_mesh(me); bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(beam_mat)
        co = bpy.data.objects.new(f"HERO_BeamCone_{tag}", me)
        coll.objects.link(co)
        co.parent = body
        co.location = (sx * 0.705, 2.52 + 4.0, 0.98)  # cone axis along +Y (rotated below)
        co.rotation_euler = (-math.pi / 2, 0, 0)
        co.visible_shadow = False
        # fade weighting would need UVs; scale gives soft taper. Store for fades if needed.

    info = {
        "root": root, "body": body, "wheels": wheels, "mats": mats, "lights": lights,
        "wheel_radius": wheel_radius,
    }
    return info
