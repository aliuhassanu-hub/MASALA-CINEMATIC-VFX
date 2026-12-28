"""3D effects for MASALA: rain, smoke, water spray, debris, glass, sparks and the flyover explosion."""
import bpy
import bmesh
import math
import random
import zlib
from mathutils import Vector, Euler, Matrix
import route as R
from common import (box, cyl, sphere, uv_sphere, torus, empty, curve_tube, smooth_curve_tube, mesh_from_verts,
                    join_objects, mat_simple, mat_emit, mat_glass, mat_water, mat_noise_emit,
                    mat_noise_transparent, mat_fire_volume, mat_smoke_volume, mat_glass_shard)

FPS = R.FPS
UP = Vector((0, 0, 1))


def tf(frame):
    return (frame - 1) / FPS


def kf(ob, path, frame, value, index=-1):
    if index >= 0:
        v = getattr(ob, path)
        v[index] = value
        ob.keyframe_insert(data_path=path, frame=frame, index=index)
    else:
        setattr(ob, path, value)
        ob.keyframe_insert(data_path=path, frame=frame)


def linearize(ob):
    ad = ob.animation_data
    if not ad or not ad.action:
        return
    try:
        for fc in ad.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    except Exception:
        pass


def emission_mat(name, color, strength, alpha=1.0):
    key = f"FXE_{name}_{strength}"
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color[:3], 1)
    b.inputs["Roughness"].default_value = 0.4
    for n in ("Emission Color", "Emission"):
        if n in b.inputs:
            b.inputs[n].default_value = (*color[:3], 1)
            break
    if "Emission Strength" in b.inputs:
        b.inputs["Emission Strength"].default_value = strength
    if alpha < 1.0:
        if "Alpha" in b.inputs:
            b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = 'DITHERED'
        m.use_transparency_overlap = True
    return m


# ---------------------------------------------------------------------------
# Rain
# ---------------------------------------------------------------------------

def _rain_block_mesh(name, coll, bounds, count, seed):
    """Thin elongated quads distributed in a box. bounds=(x0,x1,y0,y1,z0,z1)."""
    rng = random.Random(seed)
    x0, x1, y0, y1, z0, z1 = bounds
    verts = []; faces = []
    for i in range(count):
        x = rng.uniform(x0, x1); y = rng.uniform(y0, y1); z = z0 + (z1 - z0) * rng.random()
        ln = rng.uniform(0.28, 0.62)
        wd = rng.uniform(0.004, 0.009)
        ang = rng.uniform(0, math.pi)
        dx = math.cos(ang) * wd; dy = math.sin(ang) * wd
        # slight wind slant in X
        sl = rng.uniform(-0.10, 0.04) * ln
        b = len(verts)
        verts.extend([(x - dx, y - dy, z), (x + dx, y + dy, z),
                      (x + dx + sl, y + dy, z + ln), (x - dx + sl, y - dy, z + ln)])
        faces.append((b, b + 1, b + 2, b + 3))
    mat = bpy.data.materials.get("FX_RainStreak")
    if mat is None:
        # camera-distance faded emissive streak so drops never become huge bars on the lens
        mat = bpy.data.materials.new("FX_RainStreak")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        mix = nt.nodes.new("ShaderNodeMixShader")
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (0.50, 0.64, 0.95, 1.0)
        em.inputs["Strength"].default_value = 1.1
        cd = nt.nodes.new("ShaderNodeCameraData")
        mr_near = nt.nodes.new("ShaderNodeMapRange"); mr_near.clamp = True
        mr_near.inputs[1].default_value = 1.6; mr_near.inputs[2].default_value = 4.5
        mr_near.inputs[3].default_value = 0.0; mr_near.inputs[4].default_value = 1.0
        mr_far = nt.nodes.new("ShaderNodeMapRange"); mr_far.clamp = True
        mr_far.inputs[1].default_value = 38.0; mr_far.inputs[2].default_value = 72.0
        mr_far.inputs[3].default_value = 1.0; mr_far.inputs[4].default_value = 0.0
        m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = 'MULTIPLY'
        m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = 'MULTIPLY'; m2.inputs[1].default_value = 0.34
        nt.links.new(cd.outputs["View Distance"], mr_near.inputs[0])
        nt.links.new(cd.outputs["View Distance"], mr_far.inputs[0])
        nt.links.new(mr_near.outputs[0], m1.inputs[0])
        nt.links.new(mr_far.outputs[0], m1.inputs[1])
        nt.links.new(m1.outputs[0], m2.inputs[0])
        nt.links.new(m2.outputs[0], mix.inputs["Fac"])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
    ob = mesh_from_verts(name, verts, faces, coll, mat)
    ob.visible_shadow = False
    return ob


def build_rain(coll):
    # bounds + counts tuned to cover every shot; period = 12 frames drop = z1-z0
    specs = [
        ((-11, 11, -9, 23, 0, 15), 360, 301, 0.0),
        ((-11, 11, 20, 52, 0, 15), 300, 302, 3.0),
        ((-11, 11, 48, 80, 0, 15), 320, 303, 6.0),
        ((-13, 13, 76, 106, 0, 16), 360, 304, 1.5),
        ((-16, 46, 94, 134, 0, 19), 460, 305, 4.0),
        ((34, 86, 111, 137, 7.0, 22), 320, 306, 2.0),
        ((82, 132, 111, 137, 7.0, 22), 320, 307, 7.0),
        ((128, 190, 111, 137, 7.0, 22), 380, 308, 5.0),
    ]
    blocks = []
    for i, (bounds, count, seed, phase) in enumerate(specs):
        ob = _rain_block_mesh(f"FX_RainBlock_{i}", coll, bounds, count, seed)
        z0, z1 = bounds[4], bounds[5]
        drop = z1 - z0
        period = 12
        base_z = 0.0
        kf(ob, "location", 1 + phase, base_z, 2)
        kf(ob, "location", 1 + phase + period, base_z - drop, 2)
        kf(ob, "location", 1 + phase + 2 * period, base_z - 2 * drop, 2)
        if ob.animation_data and ob.animation_data.action:
            try:
                for fc in ob.animation_data.action.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'LINEAR'
                    fc.modifiers.new('CYCLES')
            except Exception:
                pass
        ob.rotation_euler = (0.0, 0.035, 0.0)
        blocks.append(ob)
    return blocks


def build_rain_ripples(coll, n=34, seed=901):
    rng = random.Random(seed)
    mat = mat_simple("FX_Ripple", (0.55, 0.68, 0.85), 0.1, 0.1, emission=(0.5, 0.65, 0.95), estr=0.8, alpha=0.42)
    ripples = []
    for i in range(n):
        y = rng.uniform(-6, 102)
        x = rng.uniform(-4.8, 4.8)
        z = 0.030
        ob = torus(f"FX_Ripple_{i}", (x, y, z), 0.22, 0.007, coll, mat, major_seg=18, minor_seg=4)
        ob.scale = (0.05, 0.05, 0.6)
        dur = rng.randint(9, 15)
        ph = rng.uniform(0, dur)
        for k in range(0, 625, dur):
            f0 = 1 + ph + k
            s0 = 0.06; s1 = rng.uniform(0.8, 1.7)
            kf(ob, "scale", f0, (s0, s0, 0.7))
            kf(ob, "scale", f0 + dur * 0.45, (s1 * 0.6, s1 * 0.6, 0.5))
            kf(ob, "scale", f0 + dur, (s1, s1, 0.12))
        ripples.append(ob)
    return ripples


# ---------------------------------------------------------------------------
# Atmospheric haze volumes / generic smoke
# ---------------------------------------------------------------------------

def build_atmosphere(coll):
    mats = [
        mat_noise_transparent("FX_MistBlue", (0.16, 0.20, 0.30), alpha=0.13, rough=0.95, emission=(0.12, 0.16, 0.28), estr=0.25, scale=1.1, falloff=0.42),
        mat_noise_transparent("FX_MistWarm", (0.28, 0.22, 0.18), alpha=0.12, rough=0.95, emission=(0.35, 0.22, 0.12), estr=0.25, scale=1.3, falloff=0.42),
    ]
    specs = [((0, 18, 1.5), (11.5, 17, 2.6), 0, 1), ((0, 46, 1.6), (11, 16, 2.8), 1, 2),
             ((0, 80, 1.8), (11, 15, 3.0), 0, 3), ((-2, 104, 2.2), (18, 14, 3.5), 1, 4),
             ((58, 124, 8.8), (22, 7.5, 2.4), 0, 5), ((102, 124, 8.9), (23, 7.5, 2.5), 1, 6),
             ((146, 124, 9.0), (24, 7.5, 2.6), 0, 7), ((186, 124, 9.1), (24, 7.5, 2.6), 1, 8)]
    vols = []
    for i, ((x, y, z), (sx, sy, sz), mi, seed) in enumerate(specs):
        # mesh unit sphere; object scale keys below apply the intended metre dimensions exactly once
        ob = uv_sphere(f"FX_Haze_{i}", (x, y, z), 1.0, coll, mats[mi], seg=18, rings=10)
        ob.visible_shadow = False
        # slow drift/pulse keeps the fog alive
        kf(ob, "location", 1, (x, y, z))
        kf(ob, "location", 600, (x + 0.5, y + 1.0, z + 0.2))
        kf(ob, "scale", 1, (sx, sy, sz))
        kf(ob, "scale", 300, (sx * 1.06, sy * 1.05, sz * 1.08))
        kf(ob, "scale", 600, (sx, sy, sz))
        vols.append(ob)
    return vols


def smoke_mat(name, color=(0.32, 0.32, 0.34), alpha=0.55, rough=0.95, emission=None, estr=0.0, scale=1.8, falloff=0.44):
    return mat_noise_transparent(name, color, alpha=alpha, rough=rough, emission=emission, estr=estr, scale=scale, falloff=falloff)


def make_smoke_cluster(coll, name, mat, n=7, spread=0.8, size=1.0, seed=0, aspect=(1.0, 1.0, 1.0), subdiv=2, parent=None):
    rng = random.Random(seed)
    ctl = empty(name + "_Ctl", (0, 0, 0), coll, size=0.4)
    for i in range(n):
        r = size * rng.uniform(0.55, 1.0)
        ang = rng.uniform(0, 6.283); rad = rng.uniform(0, spread) if i else 0.0
        px = rad * math.cos(ang) * aspect[0]; py = rad * math.sin(ang) * aspect[1]; pz = (rng.uniform(-0.2, 0.6) * spread * 0.7) * aspect[2]
        s = (r * rng.uniform(0.9, 1.4), r * rng.uniform(0.9, 1.4), r * rng.uniform(0.8, 1.2) * aspect[2])
        o = sphere(f"{name}_Puff{i}", (px, py, pz), 1.0, coll, mat, subdiv=subdiv, scale=s, parent=ctl)
        o.visible_shadow = False
    if parent is not None:
        ctl.parent = parent
    return ctl


# ---------------------------------------------------------------------------
# Ballistic debris / sparks / glass
# ---------------------------------------------------------------------------

def make_chunk(coll, name, mat, kind="box", size=(0.16, 0.10, 0.05), seed=0):
    if kind == "box":
        return box(name, (0, 0, 0), size, coll, mat, bevel=0.02, seg=1)
    if kind == "plate":
        return box(name, (0, 0, 0), size, coll, mat, bevel=0.01, rot=(0.2, 0.1, 0.3), seg=1)
    if kind == "shard":
        rng = random.Random(seed)
        verts = [(rng.uniform(-1, 1) * size[0], rng.uniform(-0.3, 0.3) * size[1], 0),
                 (rng.uniform(0.4, 1.2) * size[0], rng.uniform(-1, 1) * size[1], 0.02),
                 (rng.uniform(-1, -0.2) * size[0], rng.uniform(-0.9, 0.9) * size[1], 0.03),
                 (rng.uniform(-0.5, 0.5) * size[0], rng.uniform(-0.5, 0.5) * size[1], rng.uniform(0.5, 1.1) * size[2])]
        faces = [(0, 1, 2), (0, 1, 3), (1, 2, 3), (2, 0, 3)]
        return mesh_from_verts(name, verts, faces, coll, mat, smooth=False)
    if kind == "streak":
        return box(name, (0, 0, 0), size, coll, mat, bevel=0.0, rot=(0.0, 0.0, 0.0), seg=1)
    return sphere(name, (0, 0, 0), size[0], coll, mat, subdiv=1)


def animate_ballistic(ob, p0, v0, f_start, f_end, ground_z=0.0, step=2, bounce=0.30, gravity=9.8,
                      spin=(3.0, 2.0, 4.0), drag=0.0, fade_out=True, size_h=0.05, dt_scale=1.0):
    """Bake a physically plausible ballistic path (gravity, bounce, friction) into keyframes."""
    ob.rotation_mode = 'XYZ'
    p = Vector(p0); v = Vector(v0)
    rot = Vector(ob.rotation_euler)
    # initial key
    ob.location = p
    kf(ob, "location", f_start, tuple(p))
    ob.rotation_euler = rot
    kf(ob, "rotation_euler", f_start, tuple(rot))
    dt = dt_scale / FPS
    frame = f_start
    # simulate at step frames
    steps = max(1, int((f_end - f_start) / step))
    h = dt * step
    s0 = tuple(ob.scale)
    for i in range(1, steps + 1):
        # integrate in sub-steps of 1/48 s for stable bounce
        sub = 4
        hh = h / sub
        for _ in range(sub):
            if drag > 0:
                v *= max(0.0, 1.0 - drag * hh)
            v.z -= gravity * hh
            p += v * hh
            if p.z < ground_z + size_h:
                p.z = ground_z + size_h
                if v.z < 0:
                    v.z = -v.z * bounce
                    v.x *= 0.62; v.y *= 0.62
                    if abs(v.z) < 0.6:
                        v.z = 0.0
        rot += Vector(spin) * (h * 0.9)
        fr = f_start + i * step
        ob.location = p; ob.keyframe_insert(data_path="location", frame=fr)
        ob.rotation_euler = rot; ob.keyframe_insert(data_path="rotation_euler", frame=fr)
    if fade_out:
        # shrink out at the end
        kf(ob, "scale", f_end, s0)
        kf(ob, "scale", f_end + 5, (0.001, 0.001, 0.001))
    linearize(ob)


def make_spark_streaks(coll, name, n=24, mat=None, length=0.45, width=0.016, radius=0.5, seed=0, tail=(0, -1, 0)):
    """One mesh of emissive spark streaks in a cone, trailing along `tail` (local coords)."""
    rng = random.Random(seed)
    verts = []; faces = []
    if mat is None:
        mat = emission_mat("Spark", (1.0, 0.55, 0.10), 28.0)
    for i in range(n):
        # random point in a forward cone / sphere
        u = rng.uniform(-1, 1); th = rng.uniform(0, 6.283)
        rr = radius * (rng.random() ** 0.55)
        sx = rr * math.sqrt(max(0, 1 - u * u)) * math.cos(th)
        sy = rr * math.sqrt(max(0, 1 - u * u)) * math.sin(th) + rng.uniform(0.0, radius)
        sz = rr * u * 0.75 + rng.uniform(0.0, radius * 0.6)
        ln = length * rng.uniform(0.5, 1.5)
        w = width * rng.uniform(0.6, 1.4)
        # streak quad aligned with tail vector
        t = Vector(tail).normalized()
        side = t.cross(Vector((0, 0, 1)))
        if side.length < 0.1:
            side = Vector((1, 0, 0))
        side = side.normalized() * w
        a = Vector((sx, sy, sz)); b = a + t * ln
        base = len(verts)
        verts.extend([tuple(a - side), tuple(a + side), tuple(b + side), tuple(b - side)])
        faces.append((base, base + 1, base + 2, base + 3))
    ob = mesh_from_verts(name, verts, faces, coll, mat)
    ob.visible_shadow = False
    return ob


# ---------------------------------------------------------------------------
# Hero FX: wheel water spray, launch smoke, cracked windscreen, turn sparks
# ---------------------------------------------------------------------------

def build_hero_fx(coll, hero_root):
    fx = {}
    # translucent water-mist around rear wheels (parented to the hero rig so it tracks the car)
    water_drop = mat_water("FX_SprayDrops", color=(0.72, 0.84, 0.96), rough=0.10, alpha=0.42, emission=0.12)
    mist_mat = mat_noise_transparent("FX_WaterMist", (0.72, 0.84, 0.96), alpha=0.20, rough=0.85,
                                     emission=(0.55, 0.72, 0.92), estr=0.55, scale=3.2, falloff=0.42)
    mist_mat2 = mat_noise_transparent("FX_WaterMistFine", (0.82, 0.90, 0.98), alpha=0.13, rough=0.85,
                                      emission=(0.6, 0.76, 0.95), estr=0.40, scale=5.5, falloff=0.40)
    rng = random.Random(555)
    spray_objs = []
    for sx in (-1, 1):
        ctl = empty(f"HERO_SprayCtl_{sx}", (sx * 0.85, -1.78, 0.34), coll, parent=hero_root, size=0.4)
        # 3D droplet cloud: elongated droplets fanning backwards from the rear tyre
        verts = []; faces = []
        for i in range(80):
            t = rng.random()
            # local coords: x lateral fan, y backward trail (-Y), z upward arc
            px = sx * rng.uniform(-0.08, 0.55) * (0.35 + t) + rng.uniform(-0.10, 0.10)
            py = -rng.uniform(0.0, 2.7) * (0.4 + 0.6 * t)
            pz = -0.28 + rng.uniform(0.0, 1.15) * (0.4 + 0.6 * math.sin(t * math.pi)) - 0.18 * t * t * py * 0.3
            ll = rng.uniform(0.025, 0.085)
            ww = rng.uniform(0.012, 0.032)
            base = len(verts)
            verts.extend([(px - ww, py, pz - ll), (px + ww, py, pz - ll), (px + ww * 0.7, py + ll * 0.8, pz + ll), (px - ww * 0.7, py + ll * 0.8, pz + ll)])
            faces.append((base, base + 1, base + 2, base + 3))
        drops = mesh_from_verts(f"HERO_SprayDrops_{sx}", verts, faces, coll, water_drop, parent=ctl)
        drops.visible_shadow = False
        # translucent mist lobe
        lobe = uv_sphere(f"HERO_SprayMist_{sx}", (sx * 0.35, -1.25, 0.06), 1.0, coll, mist_mat, seg=16, rings=9,
                         scale=(0.44, 1.45, 0.40), parent=ctl, rot=(-0.20, 0, sx * 0.12))
        lobe.visible_shadow = False
        lobe2 = uv_sphere(f"HERO_SprayMistFine_{sx}", (sx * 0.48, -2.25, 0.42), 1.0, coll, mist_mat2, seg=14, rings=8,
                          scale=(0.58, 1.8, 0.55), parent=ctl, rot=(-0.12, 0, sx * 0.2))
        lobe2.visible_shadow = False
        spray_objs += [ctl, drops, lobe, lobe2]
    fx["spray_ctl"] = [o for o in spray_objs if o.type == 'EMPTY']
    fx["spray_meshes"] = [o for o in spray_objs if o.type != 'EMPTY']

    # launch / burnout tyre smoke, also attached to the hero rig near the rear tyres
    tire_smoke_m = smoke_mat("FX_TireSmokeHero", (0.42, 0.43, 0.46), alpha=0.52, emission=(0.32, 0.32, 0.36), estr=0.35, scale=2.2)
    fx["launch_smoke"] = []
    for sx in (-1, 1):
        ctl = make_smoke_cluster(coll, f"HERO_LaunchSmoke_{sx}", tire_smoke_m, n=6, spread=0.55, size=0.55, seed=40 + sx,
                                 aspect=(1.2, 1.5, 0.9), parent=hero_root)
        ctl.location = (sx * 1.05, -2.25, 0.40)
        fx["launch_smoke"].append(ctl)
    # skid/drift smoke for hard cornering on the ramp
    ramp_smoke_mat = smoke_mat("FX_TireSmokeRamp", (0.38, 0.39, 0.42), alpha=0.45, emission=(0.28, 0.28, 0.32), estr=0.32, scale=2.4)
    ctl = make_smoke_cluster(coll, "HERO_RampSmoke", ramp_smoke_mat, n=8, spread=0.85, size=0.62, seed=77, aspect=(1.0, 1.8, 1.0), parent=hero_root)
    ctl.location = (0.0, -2.2, 0.35)
    fx["ramp_smoke"] = ctl

    # sparks spraying from the rear wheels during the hard right turn onto the ramp
    spark_mat = emission_mat("HeroSpark", (1.0, 0.48, 0.08), 32.0)
    sparks = make_spark_streaks(coll, "HERO_TurnSparks", n=26, mat=spark_mat, length=0.55, width=0.014, radius=0.45, seed=51, tail=(0.35, -1.0, 0.15))
    sparks.parent = hero_root
    sparks.location = (0.25, -1.9, 0.18)
    sparks.scale = (0.001, 0.001, 0.001)
    fx["turn_sparks"] = sparks

    # cracked windscreen overlay (appears after the street crash at t = 9.75 s)
    crack_ctl = empty("HERO_CrackCtl", (0, 1.047, 1.552), coll, parent=hero_root, size=0.2)
    crack_ctl.rotation_euler = (0.235, 0, 0)
    crack_mat = emission_mat("CrackGlass", (0.72, 0.82, 0.92), 0.55)
    crack_mat.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.85
    rngc = random.Random(63)
    ox, oz = 0.34, 0.10
    def add_crack(n, pts, r=0.0032):
        o = curve_tube("HERO_Crack_" + n, pts, r, coll, crack_mat, bevel_res=0, parent=crack_ctl)
        o.visible_shadow = False
    add_crack("core", [(ox - 0.05, -0.035, oz + 0.02), (ox, -0.035, oz), (ox + 0.05, -0.035, oz - 0.025)], 0.005)
    for k in range(9):
        ang = k * 2 * math.pi / 9 + rngc.uniform(-0.2, 0.2)
        ln = rngc.uniform(0.18, 0.46)
        pts = [(ox, -0.035, oz)]
        for j in range(1, 5):
            t = j / 4
            a = ang + rngc.uniform(-0.30, 0.30)
            pts.append((ox + math.cos(a) * ln * t, -0.035, oz + math.sin(a) * ln * t))
        add_crack(f"radial{k}", pts, 0.0026)
    for ring, rad in enumerate((0.11, 0.22, 0.34)):
        pts = []
        for j in range(18):
            a = j * 2 * math.pi / 18
            rr = rad * rngc.uniform(0.85, 1.15)
            pts.append((ox + math.cos(a) * rr, -0.035, oz + math.sin(a) * rr * 0.82))
        o = curve_tube(f"HERO_Crack_ring{ring}", pts, 0.0022, coll, crack_mat, bevel_res=0, parent=crack_ctl, cyclic=True)
        o.visible_shadow = False
    crack_ctl.scale = (0.001, 0.001, 0.001)
    fx["crack_ctl"] = crack_ctl

    # small underbody glow / ground light for the hero (subtle)
    return fx


def build_stall_crash_fx(coll):
    """Debris, glass, fruit, sparks, dust and wreckage for the roadside stall crash (frame 235)."""
    fc = round(R.SUV_CRASH_T * FPS) + 1
    rng = random.Random(808)
    fx = {"frame": fc}
    ox, oy = R.STALL_X + 0.15, R.STALL_Y + 0.05
    wood = mat_simple("PROP_Wood", (0.21, 0.12, 0.06), 0.0, 0.68)
    wood_d = mat_simple("PROP_WoodDark", (0.09, 0.055, 0.03), 0.0, 0.72)
    tarp_blue = mat_simple("PROP_Tarp_blue", (0.03, 0.10, 0.36), 0.0, 0.52, coat=0.25, coat_rough=0.2)
    tarp_stripe = mat_simple("PROP_TarpStripe_blue", (0.62, 0.55, 0.36), 0.0, 0.62)
    fruits = [mat_simple(f"PROP_FruitPile{k}", c, 0.0, 0.30, coat=0.45, coat_rough=0.2) for k, c in
              enumerate([(0.95, 0.38, 0.02), (0.72, 0.04, 0.03), (0.80, 0.62, 0.04), (0.20, 0.45, 0.06)])]
    glass_mat = mat_simple("FX_StallGlass", (0.58, 0.80, 0.95), 0.15, 0.06, emission=(0.45, 0.7, 0.95), estr=1.4, alpha=0.72)
    spark_mat = emission_mat("StallSpark", (1.0, 0.50, 0.09), 34.0)
    debris = []
    # wooden crate chunks and planks
    for i in range(12):
        kind = "box"
        sz = (rng.uniform(0.16, 0.42), rng.uniform(0.10, 0.34), rng.uniform(0.05, 0.22))
        ob = make_chunk(coll, f"FX_StallCrate_{i}", wood if i % 3 else wood_d, "box", sz, seed=i)
        p0 = (ox + rng.uniform(-0.7, 0.5), oy + rng.uniform(-0.7, 0.7), rng.uniform(0.7, 1.8))
        v0 = (rng.uniform(-1.5, 4.0), rng.uniform(-3.5, 3.0), rng.uniform(2.0, 7.0))
        animate_ballistic(ob, p0, v0, fc, fc + rng.randint(42, 62), ground_z=0.04, step=2, bounce=0.22,
                          spin=(rng.uniform(-8, 8), rng.uniform(-8, 8), rng.uniform(-8, 8)), size_h=max(sz) / 2)
        debris.append(ob)
    for i in range(10):
        sz = (rng.uniform(0.04, 0.07), rng.uniform(0.45, 0.95), rng.uniform(0.025, 0.045))
        ob = make_chunk(coll, f"FX_StallPlank_{i}", wood, "box", sz, seed=i)
        p0 = (ox + rng.uniform(-0.9, 0.4), oy + rng.uniform(-0.8, 0.8), rng.uniform(0.5, 1.9))
        v0 = (rng.uniform(-1.0, 4.5), rng.uniform(-3.0, 3.0), rng.uniform(2.5, 8.0))
        animate_ballistic(ob, p0, v0, fc, fc + rng.randint(45, 70), ground_z=0.04, step=2, bounce=0.20,
                          spin=(rng.uniform(-10, 10), rng.uniform(-10, 10), rng.uniform(-10, 10)), size_h=0.03)
        debris.append(ob)
    # fruit thrown into the air (small spheres, visually iconic)
    for i in range(22):
        r = rng.uniform(0.055, 0.085)
        ob = make_chunk(coll, f"FX_StallFruit_{i}", fruits[i % len(fruits)], "sphere", (r,), seed=i)
        p0 = (ox + rng.uniform(-0.7, 0.25), oy + rng.uniform(-0.8, 0.8), rng.uniform(0.9, 1.35))
        v0 = (rng.uniform(0.0, 4.5), rng.uniform(-3.0, 3.0), rng.uniform(2.5, 7.5))
        animate_ballistic(ob, p0, v0, fc, fc + rng.randint(40, 70), ground_z=0.04, step=2, bounce=0.38,
                          spin=(rng.uniform(-6, 6), rng.uniform(-6, 6), rng.uniform(-6, 6)), size_h=r)
        debris.append(ob)
    # canopy cloth and sign plate torn off
    for i in range(3):
        sz = (rng.uniform(0.6, 1.1), rng.uniform(0.45, 0.8), 0.03)
        ob = make_chunk(coll, f"FX_StallCloth_{i}", tarp_blue if i != 1 else tarp_stripe, "plate", sz, seed=i)
        p0 = (ox + rng.uniform(-0.5, 0.2), oy + rng.uniform(-0.5, 0.5), rng.uniform(1.8, 2.4))
        v0 = (rng.uniform(0.5, 3.2), rng.uniform(-2.0, 2.5), rng.uniform(1.5, 4.2))
        animate_ballistic(ob, p0, v0, fc, fc + rng.randint(40, 55), ground_z=0.07, step=2, bounce=0.08, drag=0.55,
                          spin=(rng.uniform(-4, 4), rng.uniform(-4, 4), rng.uniform(-4, 4)), size_h=0.05)
        debris.append(ob)
    # car glass shards (shattered windscreen / side glass) and ceramic chunks
    for i in range(26):
        sz = (rng.uniform(0.05, 0.15), rng.uniform(0.05, 0.16), rng.uniform(0.018, 0.05))
        ob = make_chunk(coll, f"FX_StallGlassShard_{i}", glass_mat, "shard", sz, seed=100 + i)
        p0 = (ox + 0.9 + rng.uniform(-0.6, 0.5), oy - 0.7 + rng.uniform(-0.7, 0.7), rng.uniform(0.9, 1.5))
        v0 = (rng.uniform(-0.5, 3.8), rng.uniform(-4.0, 1.5), rng.uniform(2.0, 6.2))
        animate_ballistic(ob, p0, v0, fc, fc + rng.randint(36, 56), ground_z=0.04, step=2, bounce=0.26,
                          spin=(rng.uniform(-12, 12), rng.uniform(-12, 12), rng.uniform(-12, 12)), size_h=0.03)
        debris.append(ob)
    # sparks
    for i in range(48):
        ob = make_chunk(coll, f"FX_StallSpark_{i}", spark_mat, "box", (0.022, 0.022, rng.uniform(0.14, 0.36)), seed=i)
        p0 = (ox + 0.9 + rng.uniform(-0.3, 0.3), oy - 0.55 + rng.uniform(-0.4, 0.4), rng.uniform(0.8, 1.3))
        v0 = (rng.uniform(-1.5, 4.2), rng.uniform(-4.5, 2.5), rng.uniform(1.0, 7.5))
        animate_ballistic(ob, p0, v0, fc, fc + rng.randint(16, 34), ground_z=0.04, step=1, bounce=0.32,
                          spin=(rng.uniform(-20, 20), rng.uniform(-20, 20), rng.uniform(-20, 20)), size_h=0.03, drag=0.3)
        debris.append(ob)
    fx["debris"] = debris
    # dust clouds
    dust_mat = smoke_mat("FX_StallDust", (0.42, 0.34, 0.25), alpha=0.46, emission=(0.34, 0.24, 0.14), estr=0.35, scale=2.0)
    dust_ctl = make_smoke_cluster(coll, "FX_StallDustCtl", dust_mat, n=9, spread=0.95, size=0.82, seed=303, aspect=(1.2, 1.2, 0.9))
    dust_ctl.location = (ox + 0.2, oy, 1.0)
    fx["dust_ctl"] = dust_ctl
    dark_smoke_mat = smoke_mat("FX_WreckSmoke", (0.10, 0.095, 0.09), alpha=0.62, emission=(0.16, 0.06, 0.02), estr=0.4, scale=2.0)
    smokectl = make_smoke_cluster(coll, "FX_WreckSmokeCtl", dark_smoke_mat, n=8, spread=0.6, size=0.70, seed=404, aspect=(0.9, 0.9, 1.5))
    smokectl.location = (ox + 0.8, oy - 0.55, 1.35)
    fx["wreck_smoke_ctl"] = smokectl
    # wreckage prop: collapsed canopy and scattered crate parts, shown from the crash frame onward
    wreck_ctl = empty("FX_StallWreckCtl", (0, 0, 0), coll, size=0.4)
    box("FX_Wreck_Canopy", (ox + 0.1, oy, 0.52), (2.3, 1.7, 0.08), coll, tarp_blue, bevel=0.03, rot=(0.10, 0.16, 0.22), parent=wreck_ctl)
    box("FX_Wreck_CanopyStripe", (ox + 0.1, oy, 0.57), (0.4, 1.72, 0.045), coll, tarp_stripe, rot=(0.10, 0.16, 0.22), parent=wreck_ctl)
    for k, (dx, dy, ang) in enumerate([(-0.8, -0.4, 0.3), (-0.5, 0.5, -0.6), (0.7, 0.2, 0.9), (0.2, -0.7, -0.2)]):
        box(f"FX_Wreck_Plank{k}", (ox + dx, oy + dy, 0.11), (1.1, 0.09, 0.06), coll, wood_d, bevel=0.015, rot=(0.0, 0.0, ang), parent=wreck_ctl)
    box("FX_Wreck_Counter", (ox - 0.3, oy + 0.45, 0.38), (1.2, 0.55, 0.5), coll, wood, bevel=0.04, rot=(0.15, 0.05, 0.35), parent=wreck_ctl)
    fx["wreck_ctl"] = wreck_ctl
    # point light for sparks / burning cart
    ld = bpy.data.lights.new("FX_StallFlash", 'POINT'); ld.energy = 0.0; ld.color = (1.0, 0.48, 0.18); ld.shadow_soft_size = 0.35
    lo = bpy.data.objects.new("FX_StallFlash", ld); coll.objects.link(lo); lo.location = (ox + 0.4, oy - 0.2, 1.25)
    fx["flash"] = lo
    return fx


def animate_stall_crash(fx):
    fc = fx["frame"]
    # dust
    ctl = fx["dust_ctl"]
    for f, s, dz in [(1, 0.001, 0.0), (fc - 1, 0.001, 0.0), (fc + 2, 0.55, 0.15), (fc + 10, 1.25, 0.45), (fc + 28, 1.65, 0.9), (fc + 52, 1.15, 1.45), (fc + 82, 0.001, 2.0)]:
        kf(ctl, "scale", f, (s, s, s * 0.82))
        kf(ctl, "location", f, (ctl.location.x, ctl.location.y, 1.0 + dz))
    # dark smoke
    ctl = fx["wreck_smoke_ctl"]
    base = (ctl.location.x, ctl.location.y, 1.35)
    for f, s, dz in [(1, 0.001, 0.0), (fc + 2, 0.001, 0.0), (fc + 12, 0.55, 0.35), (fc + 35, 1.0, 1.0), (fc + 70, 1.35, 1.8), (fc + 110, 1.6, 2.7), (fc + 150, 0.001, 3.8)]:
        kf(ctl, "scale", f, (s, s, s * 1.15))
        kf(ctl, "location", f, (base[0], base[1], base[2] + dz))
    # wreck visibility
    w = fx["wreck_ctl"]
    kf(w, "scale", 1, (0.001, 0.001, 0.001)); kf(w, "scale", fc - 1, (0.001, 0.001, 0.001)); kf(w, "scale", fc + 1, (1, 1, 1))
    # flash light
    lo = fx["flash"]; ld = lo.data
    for f, e in [(1, 0.0), (fc - 1, 0.0), (fc + 1, 650.0), (fc + 6, 280.0), (fc + 18, 90.0), (fc + 45, 25.0), (fc + 80, 0.0)]:
        ld.energy = e; ld.keyframe_insert(data_path="energy", frame=f)


def build_bike_fx(coll, bike_rig, tag):
    """Spark trail + jump streak object for a stunt motorcycle (parented to the bike root)."""
    spark_mat = emission_mat(f"BikeSpark_{tag}", (1.0, 0.50, 0.09), 34.0)
    sp = make_spark_streaks(coll, f"FX_BikeSparks_{tag}", n=22, mat=spark_mat, length=0.75, width=0.016, radius=0.35, seed=zlib.crc32(tag.encode()) % 1000, tail=(0.0, -1.0, 0.1))
    sp.parent = bike_rig["root"]
    sp.location = (0.0, -1.05, 0.18)
    sp.scale = (0.001, 0.001, 0.001)
    # motion streaks behind the rider
    streak_mat = mat_simple(f"FX_BikeSpeed_{tag}", (0.75, 0.85, 1.0), 0.1, 0.2, emission=(0.6, 0.75, 1.0), estr=3.0, alpha=0.22)
    verts = []; faces = []
    rr = random.Random(zlib.crc32(tag.encode()) % 1000 + 7)
    for sx, sz in [(-0.42, 1.25), (0.42, 1.05), (-0.28, 0.72), (0.30, 1.55), (0.05, 1.88)]:
        ln = rr.uniform(2.4, 4.5); w = 0.022
        y0 = -0.25; y1 = y0 - ln
        b = len(verts)
        verts.extend([(sx - w, y0, sz), (sx + w, y0, sz), (sx + w, y1, sz), (sx - w, y1, sz)])
        faces.append((b, b + 1, b + 2, b + 3))
    streaks = mesh_from_verts(f"FX_BikeStreaks_{tag}", verts, faces, coll, streak_mat, parent=bike_rig["root"])
    streaks.visible_shadow = False
    streaks.scale = (0.001, 0.001, 0.001)
    return {"sparks": sp, "streaks": streaks}


def build_explosion_fx(coll):
    """Large flyover-barrier explosion: volumetric fire core, flame lobes, shockwave rings, smoke column, debris and sparks."""
    fh = round(R.POLICE_CRASH_T * FPS) + 1
    fe = round(R.EXPLOSION_T * FPS) + 1
    rng = random.Random(1212)
    C = Vector((R.POLICE_CRASH_X, R.POLICE_CRASH_Y + 0.35, 2.55))
    fx = {"fh": fh, "fe": fe, "center": C}
    # --- surface fire lobes (opaque noise emission) + real volume blobs
    hot = mat_noise_emit("EXPL_FlameHot", (1.0, 0.32, 0.02), (1.0, 0.92, 0.58), strength=46.0, scale=1.9)
    orange = mat_noise_emit("EXPL_FlameOrange", (0.95, 0.10, 0.008), (1.0, 0.55, 0.08), strength=7.0, scale=2.2)
    deep = mat_noise_emit("EXPL_FlameDeep", (0.55, 0.03, 0.004), (1.0, 0.23, 0.018), strength=4.5, scale=2.4)
    v_hot = bpy.data.materials.get("EXPL_FireVolOrange")
    if v_hot is None:
        v_hot = mat_fire_volume("EXPL_FireVolOrange", color_hot=(1.0, 0.86, 0.42), color_cool=(1.0, 0.16, 0.018), strength=8.6, density=1.0, scale=1.25, detail=4.0)
    v_red = bpy.data.materials.get("EXPL_FireVolDeep")
    if v_red is None:
        v_red = mat_fire_volume("EXPL_FireVolDeep", color_hot=(1.0, 0.47, 0.10), color_cool=(0.55, 0.04, 0.007), strength=5.2, density=0.8, scale=1.1, detail=4.0)
    fire_ctl = empty("FX_Explosion_FireCtl", C, coll, size=1.0)
    fx["fire_ctl"] = fire_ctl
    fire_objs = []
    # opaque/semi-turbulent surface lobes
    lobes = []
    for i, (off, sc, key) in enumerate(lobes):
        mat = {"hot": hot, "orange": orange, "deep": deep}[key]
        o = sphere(f"FX_Explosion_Lobe{i}", off, 1.0, coll, mat, subdiv=2, scale=sc, parent=fire_ctl,
                   rot=(rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, 3.14)))
        fire_objs.append(o)
    # true turbulent volumetric fireballs (no hard surface shells -> softer, hot gas look)
    vols = [((0.0, 0.0, 0.25), (2.5, 2.4, 2.1), v_hot),
            ((-0.5, -0.3, 0.60), (2.1, 2.0, 2.3), v_red),
            ((0.65, 0.30, 0.35), (1.9, 1.8, 1.85), v_hot),
            ((-1.30, 0.40, 0.75), (1.35, 1.3, 1.6), v_red),
            ((1.10, -0.50, 0.90), (1.25, 1.25, 1.55), v_hot),
            ((0.10, -1.00, 0.15), (1.55, 1.45, 1.55), v_red)]
    for i, (off, sc, mat) in enumerate(vols):
        o = sphere(f"FX_Explosion_Vol{i}", off, 1.0, coll, mat, subdiv=2, scale=sc, parent=fire_ctl)
        o.visible_shadow = False
        fire_objs.append(o)
    fx["fire_objs"] = fire_objs
    # --- smoke column (surface puffs; lingers into the hero ending)
    expl_smoke_m = smoke_mat("FX_ExplosionSmoke", (0.085, 0.078, 0.072), alpha=0.68, rough=1.0, emission=(0.16, 0.055, 0.015), estr=0.55, scale=1.5, falloff=0.42)
    smoke_ctl = make_smoke_cluster(coll, "FX_Explosion_SmokeCtl", expl_smoke_m, n=13, spread=1.35, size=1.55, seed=1414, aspect=(1.25, 1.25, 1.15), subdiv=2)
    smoke_ctl.location = C + Vector((0, 0.2, 1.0))
    fx["smoke_ctl"] = smoke_ctl
    # --- shockwave rings (removed for a more photographic look)
    fx["rings"] = []
    # --- scorch mark on the tarmac
    scorch_mat = mat_simple("FX_Scorch", (0.006, 0.005, 0.005), 0.0, 0.72)
    scorch = cyl("FX_Explosion_Scorch", (C.x, C.y, 0.040), 3.2, 0.012, coll, scorch_mat, vertices=24)
    scorch.scale = (0.001, 0.001, 0.001)
    fx["scorch"] = scorch
    # --- lights
    lights = []
    for nm, col, size in (("FX_Explosion_Light", (1.0, 0.40, 0.10), 0.8), ("FX_Explosion_LightCore", (1.0, 0.80, 0.50), 0.5)):
        ld = bpy.data.lights.new(nm, 'POINT'); ld.energy = 0.0; ld.color = col; ld.shadow_soft_size = size
        lo = bpy.data.objects.new(nm, ld); coll.objects.link(lo); lo.location = C + Vector((0, -0.2, 0.35))
        lights.append(lo)
    fx["lights"] = lights
    # --- debris: hot metal, car panels, glass, barrier concrete
    metal = mat_simple("FX_HotMetal", (0.035, 0.03, 0.028), 0.7, 0.45, emission=(1.0, 0.20, 0.025), estr=5.0)
    metal_dark = mat_simple("FX_CrashMetal", (0.05, 0.05, 0.055), 0.8, 0.4)
    concrete = mat_simple("FLY_Barrier", (0.32, 0.31, 0.29), 0.0, 0.55)
    glass_mat = mat_simple("FX_ExplosionGlass", (0.58, 0.82, 0.96), 0.2, 0.06, emission=(0.5, 0.75, 1.0), estr=2.0, alpha=0.75)
    spark_mat = emission_mat("ExplosionSpark", (1.0, 0.52, 0.10), 42.0)
    debris = []
    f_start = fe + 2
    for i in range(34):
        mat = metal if i % 3 == 0 else (concrete if i % 5 == 0 else metal_dark)
        sz = (rng.uniform(0.10, 0.42), rng.uniform(0.08, 0.34), rng.uniform(0.04, 0.20))
        ob = make_chunk(coll, f"FX_Explosion_Debris_{i}", mat, "box" if i % 4 else "plate", sz, seed=i)
        ang = rng.uniform(0, 6.283); rad = rng.uniform(0.0, 1.3)
        p0 = (C.x + rad * math.cos(ang), C.y + rad * math.sin(ang), C.z + rng.uniform(-0.6, 0.8))
        # bias toward the junction/cameras
        v0 = (rng.uniform(-7.0, 8.0), rng.uniform(-9.0, 4.0), rng.uniform(4.0, 14.5))
        animate_ballistic(ob, p0, v0, f_start + rng.randint(0, 4), f_start + rng.randint(55, 105), ground_z=0.04, step=2, bounce=0.22,
                          spin=(rng.uniform(-9, 9), rng.uniform(-9, 9), rng.uniform(-9, 9)), size_h=max(sz) / 2)
        debris.append(ob)
    for i in range(30):
        sz = (rng.uniform(0.07, 0.18), rng.uniform(0.07, 0.2), rng.uniform(0.02, 0.055))
        ob = make_chunk(coll, f"FX_Explosion_Glass_{i}", glass_mat, "shard", sz, seed=200 + i)
        ang = rng.uniform(0, 6.283); rad = rng.uniform(0.2, 1.5)
        p0 = (C.x + rad * math.cos(ang), C.y + rad * math.sin(ang), C.z + rng.uniform(-0.4, 0.9))
        v0 = (rng.uniform(-6.5, 7.5), rng.uniform(-9.0, 3.0), rng.uniform(4.0, 13.0))
        animate_ballistic(ob, p0, v0, f_start + rng.randint(0, 3), f_start + rng.randint(52, 95), ground_z=0.04, step=2, bounce=0.28,
                          spin=(rng.uniform(-14, 14), rng.uniform(-14, 14), rng.uniform(-14, 14)), size_h=0.035)
        debris.append(ob)
    for i in range(72):
        ob = make_chunk(coll, f"FX_Explosion_Spark_{i}", spark_mat, "box", (0.026, 0.026, rng.uniform(0.18, 0.55)), seed=i)
        ang = rng.uniform(0, 6.283); rad = rng.uniform(0.0, 1.2)
        p0 = (C.x + rad * math.cos(ang), C.y + rad * math.sin(ang), C.z + rng.uniform(-0.5, 0.7))
        v0 = (rng.uniform(-8.0, 9.0), rng.uniform(-11.0, 4.0), rng.uniform(3.0, 15.0))
        animate_ballistic(ob, p0, v0, f_start - 2 + rng.randint(0, 3), f_start + rng.randint(22, 48), ground_z=0.05, step=1, bounce=0.35,
                          spin=(rng.uniform(-22, 22), rng.uniform(-22, 22), rng.uniform(-22, 22)), size_h=0.035, drag=0.22)
        debris.append(ob)
    fx["debris"] = debris
    # --- barrier impact sparks & glass before the fireball (frames fh..fh+10)
    pre = []
    for i in range(34):
        ob = make_chunk(coll, f"FX_BarrierSpark_{i}", spark_mat, "box", (0.024, 0.024, rng.uniform(0.14, 0.38)), seed=i)
        p0 = (R.POLICE_CRASH_X + rng.uniform(-0.7, 0.7), R.POLICE_CRASH_Y - 0.3 + rng.uniform(-0.2, 0.2), rng.uniform(0.8, 1.5))
        v0 = (rng.uniform(-4.5, 4.5), rng.uniform(-4.0, 5.5), rng.uniform(2.0, 8.0))
        animate_ballistic(ob, p0, v0, fh + rng.randint(0, 2), fh + rng.randint(18, 34), ground_z=0.04, step=1, bounce=0.30,
                          spin=(rng.uniform(-20, 20), rng.uniform(-10, 10), rng.uniform(-20, 20)), size_h=0.035, drag=0.3)
        pre.append(ob)
    fx["pre_debris"] = pre
    # --- pre-explosion impact flash light
    return fx


def animate_explosion(fx):
    fe = fx["fe"]; fh = fx["fh"]
    C = fx["center"]
    ctl = fx["fire_ctl"]
    # fireball growth & collapse (slow-motion timing): birth f336, peak ~f350, collapse by f420
    keys = [(1, 0.001, 0.0), (fe - 2, 0.001, 0.0), (fe, 0.20, 0.0), (fe + 2, 0.55, 0.10), (fe + 6, 0.82, 0.35), (fe + 12, 0.96, 0.65),
            (fe + 20, 1.00, 0.95), (fe + 30, 0.90, 1.35), (fe + 46, 0.62, 1.9), (fe + 64, 0.33, 2.35), (fe + 82, 0.001, 2.6)]
    for f, s, dz in keys:
        kf(ctl, "scale", f, (s, s, s * 0.94))
        kf(ctl, "location", f, (C.x, C.y, C.z + dz))
    # smoke column birth and long rise
    sm = fx["smoke_ctl"]
    b = tuple(sm.location)
    for f, s, dz in [(1, 0.001, 0.0), (fe + 1, 0.001, 0.0), (fe + 6, 0.55, 0.35), (fe + 18, 1.05, 0.9), (fe + 38, 1.55, 1.9),
                     (fe + 70, 1.95, 3.3), (fe + 120, 2.25, 4.8), (fe + 200, 2.45, 6.5), (600, 2.55, 8.2)]:
        kf(sm, "scale", f, (s, s, s * 1.20))
        kf(sm, "location", f, (b[0], b[1], b[2] + dz))
    # shockwave rings
    for i, rc in enumerate(fx["rings"]):
        delay = i * 2
        for f, s, sz in [(1, 0.001, 0.001), (fe - 1 + delay, 0.001, 0.001), (fe + 1 + delay, 0.35, 0.24), (fe + 5 + delay, 2.2, 0.20),
                         (fe + 10 + delay, 4.8, 0.12), (fe + 15 + delay, 7.5, 0.04), (fe + 18 + delay, 8.6, 0.001)]:
            kf(rc, "scale", f, (s, s, sz))
    # lights
    l1, l2 = fx["lights"]
    for f, e in [(1, 0.0), (fe - 1, 0.0), (fe, 850.0), (fe + 3, 1550.0), (fe + 10, 1050.0), (fe + 24, 520.0), (fe + 50, 190.0), (fe + 95, 60.0), (fe + 150, 22.0), (fe + 230, 0.0)]:
        l1.data.energy = e; l1.data.keyframe_insert(data_path="energy", frame=f)
    for f, e in [(1, 0.0), (fe - 1, 0.0), (fe, 1900.0), (fe + 2, 3200.0), (fe + 6, 1600.0), (fe + 14, 600.0), (fe + 30, 90.0), (fe + 45, 0.0)]:
        l2.data.energy = e; l2.data.keyframe_insert(data_path="energy", frame=f)
    sc = fx["scorch"]
    kf(sc, "scale", 1, (0.001, 0.001, 0.001)); kf(sc, "scale", fe - 1, (0.001, 0.001, 0.001)); kf(sc, "scale", fe + 6, (1, 1, 1))
