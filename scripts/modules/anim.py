"""Choreography, vehicle animation, camera editing and compositing for MASALA."""
import bpy
import math
import random
import zlib
from mathutils import Vector, Euler, Matrix
import route as R
import fx as FX
import city as CITY
from common import (look_at_euler, empty, mat_simple, mat_emit, mat_glass, mat_water)
from vehicles import build_car, build_motorcycle, build_auto, build_pedestrian

FPS = R.FPS
N = R.TOTAL_FRAMES
UP = Vector((0, 0, 1))


def wrap_pi(a):
    while a > math.pi:
        a -= 2 * math.pi
    while a < -math.pi:
        a += 2 * math.pi
    return a


def clamp(x, a, b):
    return max(a, min(b, x))


def right_vec(yaw):
    return Vector((math.cos(yaw), math.sin(yaw), 0.0))


def fwd_vec(yaw):
    return Vector((-math.sin(yaw), math.cos(yaw), 0.0))


def rel(x, y, z, yaw, right=0.0, fwd=0.0, up=0.0):
    r = right_vec(yaw); f = fwd_vec(yaw)
    return Vector((x, y, z)) + r * right + f * fwd + UP * up


def hrel(fd, right=0.0, fwd=0.0, up=0.0):
    return rel(fd["x"], fd["y"], fd["z"], fd["yaw"], right, fwd, up)


# ---------------------------------------------------------------------------
# Hero
# ---------------------------------------------------------------------------

def animate_hero(hero, frames, fx):
    root, body = hero["root"], hero["body"]
    wheels = hero["wheels"]; r = hero["wheel_radius"]
    n = len(frames)
    speeds = [d["speed"] for d in frames]
    for i, fd in enumerate(frames):
        f = fd["f"]; t = fd["t"]
        x, y, z, yaw, dist, speed, dyaw, s = fd["x"], fd["y"], fd["z"], fd["yaw"], fd["dist"], fd["speed"], fd["dyaw"], fd["s"]
        sp_prev = speeds[max(0, i - 1)]; sp_next = speeds[min(n - 1, i + 1)]
        accel = (sp_next - sp_prev) * FPS * 0.5
        if fd["phase"] == "ramp":
            slope = math.atan(R.ramp_slope(s))
            # smooth the slope in/out at both ends of the ramp
            slope *= R.smooth(min(1.0, s / 0.10)) * R.smooth(min(1.0, (1.0 - s) / 0.10))
        else:
            slope = 0.0
        pitch = slope + clamp(accel * 0.0045, -0.030, 0.040)
        roll = clamp(speed * dyaw * 0.0045, -0.065, 0.065)
        # engine idle / road buzz
        if t < R.HERO_LAUNCH_T:
            vib = (0.0015 if t < 2.3 else 0.0045) * math.sin(f * 2.15) + 0.0012 * math.sin(f * 3.7)
        else:
            vib = 0.006 * math.sin(f * 1.7) + 0.003 * math.sin(f * 3.1 + 0.7) + clamp(accel, -4, 6) * 0.004
        root.location = (x, y, z)
        root.rotation_euler = (0, 0, yaw)
        root.keyframe_insert(data_path="location", frame=f)
        root.keyframe_insert(data_path="rotation_euler", frame=f)
        body.location = (0, 0, vib)
        body.rotation_euler = (pitch, roll, 0.0)
        body.keyframe_insert(data_path="location", frame=f)
        body.keyframe_insert(data_path="rotation_euler", frame=f)
        # wheel spin: physical roll + brake-torque burnout before launch
        if f < 64:
            extra = 0.0; fade = 0.0
        elif f <= 96:
            extra = (f - 64) * 0.52; fade = 1.0
        else:
            extra = 32 * 0.52; fade = 1.0 - R.smooth((f - 96) / 20.0)
        steer = clamp(dyaw * 0.55, -0.48, 0.48)
        for tag, piv in wheels.items():
            front = tag in ("FL", "FR")
            sx = -1 if tag.endswith("L") else 1
            spin = -dist / r - (extra * fade if not front else 0.0)
            bump = 0.006 * math.sin(f * 1.3 + (0.0 if front else 1.7) + sx * 0.6) + (0.008 * math.sin(f * 0.42) if not front else 0.0)
            base_z = 0.40 + bump
            piv.location = (sx * 0.85, 1.47 if front else -1.43, base_z)
            piv.rotation_euler = (spin, 0.0, steer if front else 0.0)
            piv.keyframe_insert(data_path="location", frame=f)
            piv.keyframe_insert(data_path="rotation_euler", frame=f)
    # --- hero FX curves
    def key_scale(ob, keys):
        for f, s in keys:
            kf = (s, s, s) if not isinstance(s, tuple) else s
            ob.scale = kf
            ob.keyframe_insert(data_path="scale", frame=f)
    for j, ctl in enumerate(fx["spray_ctl"]):
        sgn = 1.0 if j == 0 else 0.92
        for f, s in [(1, 0.001), (56, 0.001), (70, 0.35 * sgn), (95, 0.80 * sgn), (99, 1.22 * sgn), (112, 1.10 * sgn), (150, 1.0 * sgn),
                     (278, 1.0 * sgn), (292, 1.14 * sgn), (334, 1.0 * sgn), (480, 0.95 * sgn), (600, 1.0 * sgn)]:
            ctl.scale = (s, s, s)
            ctl.keyframe_insert(data_path="scale", frame=f)
    for j, ctl in enumerate(fx["launch_smoke"]):
        for f, s in [(1, 0.001), (62, 0.001), (68, 0.18), (78, 0.42), (90, 0.58), (98, 0.74), (116, 0.56), (148, 0.26), (190, 0.001)]:
            ctl.scale = (s, s, s * 0.86)
            ctl.keyframe_insert(data_path="scale", frame=f)
    ctl = fx["ramp_smoke"]
    for f, s in [(1, 0.001), (282, 0.001), (290, 0.55), (304, 0.95), (322, 0.85), (336, 0.001)]:
        ctl.scale = (s, s, s * 0.8)
        ctl.keyframe_insert(data_path="scale", frame=f)
    sp = fx["turn_sparks"]
    for f, s in [(1, 0.001), (286, 0.001), (295, 1.0), (328, 1.0), (337, 0.001)]:
        sp.scale = (s, s, s)
        sp.keyframe_insert(data_path="scale", frame=f)
    ck = fx["crack_ctl"]
    for f, s in [(1, 0.001), (236, 0.001), (238, 1.0), (600, 1.0)]:
        ck.scale = (s, s, s)
        ck.keyframe_insert(data_path="scale", frame=f)
    # engine start cue: headlight beams flicker alive during the intro
    for lo in hero.get("lights", []):
        for f, e in [(1, 420.0), (16, 420.0), (19, 1700.0), (21, 620.0), (25, 2600.0), (600, 2600.0)]:
            lo.data.energy = e
            lo.data.keyframe_insert(data_path="energy", frame=f)


# ---------------------------------------------------------------------------
# Generic vehicle animator (cars and bikes)
# ---------------------------------------------------------------------------

def animate_vehicle(rig, pose_fn, frames=range(1, N + 1), is_bike=False, seed=0, siren=None, fx_bike=None,
                    wheelie_fn=None, lean_scale=1.0, crash_body_fn=None):
    """Generic per-frame vehicle animation using a pose function pose_fn(t) -> dict(x,y,z,yaw,...)."""
    root, body = rig["root"], rig["body"]
    r = rig["wheel_radius"]
    dt = 1.0 / 240.0
    dist = 0.0
    prev = None
    prev_speed = 0.0
    for f in frames:
        t = (f - 1) / FPS
        p = pose_fn(t)
        p0 = pose_fn(t - dt); p1 = pose_fn(t + dt)
        vx = (p1["x"] - p0["x"]) / (2 * dt); vy = (p1["y"] - p0["y"]) / (2 * dt); vz = (p1["z"] - p0["z"]) / (2 * dt)
        speed = math.sqrt(vx * vx + vy * vy + vz * vz)
        dyaw = wrap_pi(p1["yaw"] - p0["yaw"]) / (2 * dt)
        vh = math.hypot(vx, vy)
        slope = math.atan2(vz, vh) if vh > 0.6 else 0.0
        yaw = p["yaw"]
        x, y, z = p["x"], p["y"], p["z"]
        if prev is not None:
            dist += math.sqrt((x - prev[0]) ** 2 + (y - prev[1]) ** 2 + (z - prev[2]) ** 2)
        prev = (x, y, z)
        accel = (speed - prev_speed) * FPS if f > 1 else 0.0
        prev_speed = speed
        # default dynamics
        if is_bike:
            pitch = slope * 0.0 + clamp(accel * 0.008, -0.09, 0.11)
            roll = clamp(speed * dyaw * 0.11, -0.5, 0.5) * lean_scale
        else:
            pitch = slope + clamp(accel * 0.004, -0.035, 0.04)
            roll = clamp(speed * dyaw * 0.004, -0.06, 0.06)
        bob = 0.004 * math.sin(f * 1.9 + seed) * min(1.0, speed / 8.0)
        if "pitch" in p:
            pitch = p["pitch"]
        if "roll" in p:
            roll = p["roll"]
        if crash_body_fn is not None:
            extra = crash_body_fn(t)
            pitch += extra.get("pitch", 0.0); roll += extra.get("roll", 0.0)
            z += extra.get("dz", 0.0)
        if wheelie_fn is not None:
            pitch += wheelie_fn(t)
        steer = clamp(dyaw * (0.35 if is_bike else 0.55), -0.5, 0.5)
        root.location = (x, y, z)
        root.rotation_euler = (0, 0, yaw)
        root.keyframe_insert(data_path="location", frame=f)
        root.keyframe_insert(data_path="rotation_euler", frame=f)
        body.location = (0, 0, bob)
        body.rotation_euler = (pitch, roll, 0.0)
        body.keyframe_insert(data_path="location", frame=f)
        body.keyframe_insert(data_path="rotation_euler", frame=f)
        spin = -dist / r
        if is_bike:
            rig["rear_pivot"].rotation_euler = (spin, 0, 0)
            rig["rear_pivot"].keyframe_insert(data_path="rotation_euler", frame=f)
            rig["front_pivot"].rotation_euler = (spin, 0, steer)
            rig["front_pivot"].keyframe_insert(data_path="rotation_euler", frame=f)
        else:
            for i, piv in enumerate(rig["wheels"]):
                front = i < 2
                sx = -1 if i % 2 == 0 else 1
                base = piv.location.copy()
                piv.location = (base.x, base.y, r + 0.005 * math.sin(f * 1.5 + i))
                piv.rotation_euler = (spin, 0, steer if front else 0.0)
                piv.keyframe_insert(data_path="location", frame=f)
                piv.keyframe_insert(data_path="rotation_euler", frame=f)
        if siren is not None:
            _siren_step(rig, f, siren[0], siren[1])
        if fx_bike is not None:
            _bike_fx_step(rig, fx_bike, f, t, speed, wheelie_fn, pose_fn)


def _siren_step(rig, f, f_start, f_stop):
    active = f_start <= f < f_stop
    s = math.sin(f * 1.45)
    red = max(0.0, s); blue = max(0.0, -s)
    mats = rig.get("siren_mats", {})
    for key, val in (("red", red), ("blue", blue)):
        m = mats.get(key)
        if m is not None:
            b = m.node_tree.nodes.get("Principled BSDF")
            inp = b.inputs.get("Emission Strength") if b else None
            if inp is not None:
                inp.default_value = (3.0 + 46.0 * val) if active else (1.2 if f >= f_stop else 3.0)
                inp.keyframe_insert(data_path="default_value", frame=f)
    for lo in rig.get("lights", []):
        if "Siren" not in lo.name:
            continue
        key = "red" if lo.name.endswith("red") else "blue"
        val = red if key == "red" else blue
        lo.data.energy = (1500.0 * val * val) if active else 0.0
        lo.data.keyframe_insert(data_path="energy", frame=f)


def _bike_fx_step(rig, fx_bike, f, t, speed, wheelie_fn, pose_fn):
    sp = fx_bike["sparks"]; st = fx_bike["streaks"]
    # sparks on during wheelie; streaks on during fast flight
    s_sp = 0.001
    if wheelie_fn is not None:
        w = wheelie_fn(t)
        if w > 0.12:
            s_sp = clamp(w * 1.8, 0.2, 1.0)
    for fkey, val in ((f, s_sp),):
        sp.scale = (val, val, val); sp.keyframe_insert(data_path="scale", frame=f)
    s_st = 1.0 if speed > 12.0 else (0.001 if speed <= 0.1 else 0.35)
    if f < 6:
        st.scale = (0.001, 0.001, 0.001)
    else:
        st.scale = (0.001 + 0.75 * s_st, 1.0, s_st)
    st.keyframe_insert(data_path="scale", frame=f)


# ---------------------------------------------------------------------------
# Rival / police / bike pose functions
# ---------------------------------------------------------------------------

def pose_static(x, y, z, yaw):
    return lambda t: {"x": x, "y": y, "z": z, "yaw": yaw}


def make_suv_a_pose():
    """Rival black SUV: overtakes, swerves and slams into the roadside stall at t=9.75."""
    def pose(t):
        if t < 4.2:
            return {"x": -1.9, "y": -2.0, "z": 0.0, "yaw": 0.0}
        if t < 8.8:
            u = (t - 4.2) / 4.6
            return {"x": -1.9, "y": -2.0 + 78.0 * R.street_u(u), "z": 0.0, "yaw": 0.0}
        if t < R.SUV_CRASH_T:
            u = (t - 8.8) / (R.SUV_CRASH_T - 8.8)
            return {"x": -1.9 - 1.0 * u, "y": 76.0 + 12.0 * u, "z": 0.0, "yaw": 0.95 * (u ** 1.6)}
        u = t - R.SUV_CRASH_T
        su = R.smooth(u / 0.55)
        spin = R.smooth(u / 0.75)
        yaw = 0.95 + 1.35 * spin
        return {"x": -2.9 - 0.55 * su, "y": 88.0 + 0.85 * su, "z": 0.0, "yaw": yaw}
    return pose


def suv_a_crash_body(t):
    u = t - R.SUV_CRASH_T
    if u <= 0:
        return {}
    dec = math.exp(-u * 4.0)
    hop = 0.12 * math.sin(min(1.0, u / 0.45) * math.pi) if u < 0.45 else 0.0
    pitch = -0.065 * math.exp(-u * 3.0) * math.cos(u * 14.0) + (-0.045 if u > 0.08 else 0.0) * (1.0 - math.exp(-u * 3.0))
    roll = 0.075 * math.sin(min(1.0, u / 0.7) * math.pi) * (0.6 + 0.4 * dec) - 0.055 * (1.0 - math.exp(-u * 2.0))
    return {"pitch": pitch, "roll": roll, "dz": hop}


def make_suv_b_pose():
    def pose(t):
        lag = 0.55 + 1.55 * R.smooth((t - 18.0) / 3.2)  # lets the hero pull away in the final shot
        st = R.hero_state(t - lag)
        base_drop = -10.0 * (1.0 - R.smooth((t - 4.2) / 1.5))
        yaw = st["yaw"]
        lat = 1.72
        p = rel(st["x"], st["y"], st["z"], yaw, right=lat) + Vector((0, base_drop, 0))
        return {"x": p.x, "y": p.y, "z": p.z, "yaw": yaw}
    return pose


def make_suv_c_pose():
    def pose(t):
        st = R.hero_state(t - 1.05)
        base_drop = -9.0 * (1.0 - R.smooth((t - 4.5) / 1.6))
        yaw = st["yaw"]
        if st["phase"] == "street":
            lat = -1.65 + 0.45 * math.sin(1.15 * t)
        elif st["phase"] == "intro":
            lat = -1.65
        else:
            lat = -1.55
        p = rel(st["x"], st["y"], st["z"], yaw, right=lat) + Vector((0, base_drop, 0))
        return {"x": p.x, "y": p.y, "z": p.z, "yaw": yaw}
    return pose


def make_p1_pose():
    """Police SUV that fails to make the flyover turn and hits the outer barrier at t=13.58."""
    def pose(t):
        if t < 4.0:
            return {"x": 0.85, "y": -12.0, "z": 0.0, "yaw": 0.0}
        if t < R.POLICE_CRASH_T:
            u = (t - 4.0) / (R.POLICE_CRASH_T - 4.0)
            return {"x": 0.85, "y": -12.0 + 128.35 * R.street_u(u), "z": 0.0, "yaw": 0.0}
        u = t - R.POLICE_CRASH_T
        su = R.smooth(u / 0.35)
        return {"x": 0.85, "y": 116.35 + 0.28 * su, "z": 0.28 * su, "yaw": 0.0}
    return pose


def p1_crash_body(t):
    u = t - R.POLICE_CRASH_T
    if u <= 0:
        return {}
    su = R.smooth(u / 0.28)
    return {"pitch": 0.34 * su + 0.05 * math.sin(u * 22.0) * math.exp(-u * 5.0),
            "roll": 0.16 * R.smooth(u / 0.5) + 0.04 * math.sin(u * 17.0) * math.exp(-u * 4.0)}


def make_p2_pose():
    def pose(t):
        st = R.hero_state(t - 1.35)
        base_drop = -14.0 * (1.0 - R.smooth((t - 4.3) / 1.8))
        yaw = st["yaw"]
        p = rel(st["x"], st["y"], st["z"], yaw, right=-1.45) + Vector((0, base_drop, 0))
        return {"x": p.x, "y": p.y, "z": p.z, "yaw": yaw}
    return pose


def make_bike_a_pose():
    def pose(t):
        if t < 4.2:
            return {"x": 1.8, "y": 6.8, "z": 0.0, "yaw": 0.0}
        st = R.hero_state(min(t + 0.75, R.DURATION - 0.2))
        yaw = st["yaw"]
        lat = 1.75 + 0.95 * math.sin(1.45 * (t - 4.2))
        if st["phase"] == "ramp":
            lat *= 0.55
        p = rel(st["x"], st["y"], st["z"], yaw, right=lat)
        return {"x": p.x, "y": p.y, "z": p.z, "yaw": yaw}
    return pose


def bike_a_wheelie(t):
    if 15.15 < t < 17.05:
        return 0.52 * math.sin(math.pi * (t - 15.15) / 1.90)
    return 0.0


def make_bike_b_pose():
    jump_start = 17.2
    jump_end = 18.35
    def pose(t):
        if t < jump_start:
            x = 72.5 - 14.0 * (jump_start - t)
            z = R.DECK_Z
        elif t < jump_end:
            tau = t - jump_start
            x = 72.5 + 14.0 * tau
            z = R.DECK_Z + 0.42 + 6.2 * tau - 5.5 * tau * tau
        else:
            x = 72.5 + 14.0 * (t - jump_start)
            z = R.DECK_Z
        if t < 16.2:
            x = 72.5 - 14.0 * (jump_start - 16.2)  # parked at the approach before its run-up
        return {"x": x, "y": R.RAMP_Y + R.RAMP_R + 2.75, "z": z, "yaw": -math.pi / 2.0}
    return pose


def bike_b_wheelie(t):
    js, je = 17.2, 18.35
    if js - 0.15 < t < js:
        return 0.22 * R.smooth((t - (js - 0.15)) / 0.15)  # preload
    if js <= t < je:
        tau = t - js
        return 0.42 - 0.55 * (tau / (je - js)) ** 1.5
    landing = t - je
    if 0 <= landing < 0.30:
        return -0.10 * math.sin(math.pi * landing / 0.30)
    return 0.0


# ---------------------------------------------------------------------------
# Traffic cast, parked vehicles, pedestrians and flyover smoke/embers
# ---------------------------------------------------------------------------

def _build_flyover_smoke_and_embers(coll):
    sm1 = FX.smoke_mat("FX_FlySmokeGate1", (0.21, 0.20, 0.20), alpha=0.45, emission=(0.20, 0.13, 0.08), estr=0.30, scale=1.6)
    sm2 = FX.smoke_mat("FX_FlySmokeGate2", (0.18, 0.17, 0.17), alpha=0.42, emission=(0.18, 0.12, 0.08), estr=0.28, scale=1.5)
    gates = []
    for i, (x, y, z, mat, n, seed) in enumerate([(76.5, 124.4, 8.25, sm1, 10, 611), (93.0, 123.8, 8.45, sm2, 12, 612), (106.5, 124.2, 8.45, sm2, 10, 613)]):
        ctl = FX.make_smoke_cluster(coll, f"FX_FlySmokeGate_{i}", mat, n=n, spread=1.5, size=1.15, seed=seed, aspect=(1.25, 2.2, 0.95))
        ctl.location = (x, y, z)
        gates.append(ctl)
        # gates are already there from frame ~330 on; gently billow
        for f, s, dx in [(1, 0.001, 0.0), (300, 0.001, 0.0), (330, 0.55, 0.0), (400, 0.95, 0.5), (470, 1.10, 1.2), (600, 1.05, 2.4)]:
            ctl.scale = (s, s, s * 0.9)
            ctl.keyframe_insert(data_path="scale", frame=f)
            ctl.location = (x + dx, y, z + 0.15 * dx)
            ctl.keyframe_insert(data_path="location", frame=f)
    # glowing embers / shredded debris carried across the flyover during the 16-20 s showcase
    rng = random.Random(919)
    mats = [FX.emission_mat("FlyEmberHot", (1.0, 0.42, 0.06), 30.0), FX.emission_mat("FlyEmberYellow", (1.0, 0.72, 0.20), 26.0)]
    embers = []
    for i in range(30):
        ob = FX.make_chunk(coll, f"FX_FlyEmber_{i}", mats[i % 2], "plate", (rng.uniform(0.03, 0.10), rng.uniform(0.05, 0.16), 0.02), seed=i)
        ob.visible_shadow = False
        x0 = rng.uniform(62, 96); y0 = rng.uniform(120.2, 128.0); z0 = R.DECK_Z + rng.uniform(0.8, 3.4)
        vx = rng.uniform(7.0, 14.0); vy = rng.uniform(-1.2, 1.2); vz = rng.uniform(-0.25, 0.55)
        ph = rng.uniform(0, 6.28); amp = rng.uniform(0.15, 0.55)
        f_start = 360 + rng.randint(0, 40); f_end = 600
        kf = (0.001, 0.001, 0.001)
        ob.scale = kf; ob.keyframe_insert(data_path="scale", frame=1)
        ob.keyframe_insert(data_path="scale", frame=f_start - 2)
        ob.scale = (1, 1, 1); ob.keyframe_insert(data_path="scale", frame=f_start)
        for f in range(f_start, f_end + 1, 6):
            dt = (f - f_start) / FPS
            px = x0 + vx * dt; py = y0 + vy * dt + amp * math.sin(ph + f * 0.07); pz = z0 + vz * dt + 0.25 * math.sin(ph * 1.7 + f * 0.05)
            ob.location = (px, py, pz)
            ob.rotation_euler = (f * 0.11 + i, f * 0.07, f * 0.13 + i * 0.5)
            ob.keyframe_insert(data_path="location", frame=f)
            ob.keyframe_insert(data_path="rotation_euler", frame=f)
        embers.append(ob)
    return gates, embers


def build_traffic_and_animate(coll):
    rigs = {}
    # --- moving cast
    rigs["suv_a"] = build_car(coll, "RIVAL_A", paint=(0.008, 0.008, 0.010), plate="MH 02 KJ 4417", with_lights=True, dirty=True)
    rigs["suv_b"] = build_car(coll, "RIVAL_B", paint=(0.012, 0.013, 0.017), plate="MH 01 DX 7092", with_lights=True)
    rigs["suv_c"] = build_car(coll, "RIVAL_C", paint=(0.018, 0.017, 0.016), plate="MH 03 BR 2219", with_lights=True)
    rigs["p1"] = build_car(coll, "POLICE_01", police=True, plate="MH 01 PG 100", with_lights=True)
    rigs["p2"] = build_car(coll, "POLICE_02", police=True, plate="MH 01 PG 204", with_lights=True)
    rigs["bike_a"] = build_motorcycle(coll, "BIKE_A", color=(0.52, 0.025, 0.02), jacket=(0.018, 0.018, 0.022), helmet=(0.80, 0.55, 0.04), with_lights=True, accent=(0.92, 0.75, 0.12))
    rigs["bike_b"] = build_motorcycle(coll, "BIKE_B", color=(0.03, 0.10, 0.48), jacket=(0.30, 0.05, 0.02), helmet=(0.86, 0.86, 0.84), with_lights=True, accent=(0.90, 0.90, 0.88))
    fe = round(R.EXPLOSION_T * FPS) + 1
    animate_vehicle(rigs["suv_a"], make_suv_a_pose(), seed=1, crash_body_fn=suv_a_crash_body)
    animate_vehicle(rigs["suv_b"], make_suv_b_pose(), seed=2)
    animate_vehicle(rigs["suv_c"], make_suv_c_pose(), seed=3)
    animate_vehicle(rigs["p1"], make_p1_pose(), seed=4, crash_body_fn=p1_crash_body, siren=(1, fe))
    animate_vehicle(rigs["p2"], make_p2_pose(), seed=5, siren=(1, 700))
    fxa = FX.build_bike_fx(coll, rigs["bike_a"], "A")
    fxb = FX.build_bike_fx(coll, rigs["bike_b"], "B")
    animate_vehicle(rigs["bike_a"], make_bike_a_pose(), is_bike=True, seed=6, fx_bike=fxa, wheelie_fn=bike_a_wheelie, lean_scale=1.0)
    animate_vehicle(rigs["bike_b"], make_bike_b_pose(), is_bike=True, seed=7, fx_bike=fxb, wheelie_fn=bike_b_wheelie, lean_scale=0.7)
    # wrong-way drama: bike B streaks but otherwise normal; both keep their headlights on
    # --- crossing auto-rickshaw at the junction
    auto = build_auto(coll, "AUTO_CROSS", body_color=(0.86, 0.62, 0.03), canopy_color=(0.03, 0.22, 0.08), driver=True, with_light=True)
    ar = auto["root"]
    for f in range(1, N + 1, 2):
        t = (f - 1) / FPS
        x = -22.0 if t < 7.8 else (-22.0 + 7.0 * (t - 7.8))
        x = min(x, 16.0)
        z = 0.03 + 0.008 * math.sin(f * 1.4) if 7.8 < t < 12.3 else 0.03
        ar.location = (x, 118.0, z)
        ar.rotation_euler = (0, 0, -math.pi / 2)
        ar.keyframe_insert(data_path="location", frame=f)
        ar.keyframe_insert(data_path="rotation_euler", frame=f)
    rigs["auto_cross"] = auto
    # --- parked vehicles along the kerbs
    parked_specs = [
        ("PARKED_SILVER", (-4.72, 31.0, 0.0, 0.0), {"paint": (0.34, 0.35, 0.37)}),
        ("PARKED_MAROON", (4.72, 58.5, 0.0, math.pi), {"paint": (0.16, 0.02, 0.025)}),
        ("PARKED_WHITE", (-4.74, 73.8, 0.0, 0.0), {"paint": (0.55, 0.56, 0.58)}),
        ("PARKED_BLUE", (4.72, 8.0, 0.0, math.pi), {"paint": (0.02, 0.06, 0.18)}),
    ]
    for nm, (x, y, z, yaw), kw in parked_specs:
        r = build_car(coll, nm, plate="MH 04 " + nm[-3:] + " 88", with_lights=False, **kw)
        r["root"].location = (x, y, z); r["root"].rotation_euler = (0, 0, yaw)
        rigs[nm] = r
    for nm, (x, y, yaw) in [("AUTO_PARK_1", (4.95, 21.5, math.pi)), ("AUTO_PARK_2", (-4.95, 46.0, 0.0)), ("AUTO_PARK_3", (6.3, 30.0, math.pi))]:
        a = build_auto(coll, nm, driver=False)
        a["root"].location = (x, y, 0.03); a["root"].rotation_euler = (0, 0, yaw)
        a["root"].rotation_euler = (0, 0, yaw)
        rigs[nm] = a
    for i, (x, y, yaw, col) in enumerate([(5.35, 36.0, 0.4, (0.03, 0.03, 0.035)), (5.45, 37.0, 0.35, (0.42, 0.04, 0.03)), (-5.35, 67.0, math.pi - 0.3, (0.04, 0.06, 0.32)), (5.35, 86.0, 0.2, (0.35, 0.32, 0.05))]):
        b = build_motorcycle(coll, f"BIKE_PARK_{i}", color=col, rider=False, with_lights=False)
        b["root"].location = (x, y, 0.03); b["root"].rotation_euler = (0, 0, yaw)
        b["root"].rotation_euler = (0, 0, yaw)
        rigs[f"bike_park_{i}"] = b
    # --- rainy street pedestrians (sidewalks only)
    peds = [
        ("STALL_CHAI", 6.55, 11.6, 180, "red", True, 110.0, True, True),
        ("STALL_MASALA", -6.55, 52.0, 0, "orange", True, 80.0, True, True),
    ]
    # (stalls are built in city.py; vendors placed just behind their counters)
    vendors = [("VENDOR_CHAI", 6.95, 12.25, math.radians(95), 1.70, (0.52, 0.48, 0.40), False, False, True),
               ("VENDOR_MASALA", -6.95, 52.65, math.radians(-95), 1.72, (0.46, 0.42, 0.34), False, False, True),
               ("VENDOR_CRASH", -6.95, 88.95, math.radians(-95), 1.69, (0.42, 0.44, 0.48), False, False, True)]
    for nm, x, y, yaw, h, coat, umb, fem, vend in vendors:
        build_pedestrian(coll, nm, x, y, yaw=yaw, height=h, coat_color=coat, umbrella=umb, female=fem, vendor=vend, base_z=0.18)
    extras = [
        ("PED_01", -7.15, 2.5, 0.2, (0.22, 0.03, 0.03), True, (0.02, 0.022, 0.03), False),
        ("PED_02", -7.05, 15.5, -0.4, (0.05, 0.08, 0.22), False, (0, 0, 0), True),
        ("PED_03", 7.25, 23.5, 0.3, (0.28, 0.20, 0.03), True, (0.45, 0.28, 0.02), False),
        ("PED_04", -7.2, 39.5, 0.5, (0.06, 0.20, 0.16), True, (0.02, 0.02, 0.025), True),
        ("PED_05", 7.15, 47.5, -0.3, (0.20, 0.04, 0.12), True, (0.30, 0.02, 0.08), False),
        ("PED_06", -7.1, 63.0, 0.1, (0.035, 0.035, 0.04), True, (0.02, 0.02, 0.02), False),
        ("PED_07", 7.2, 71.0, -0.1, (0.36, 0.12, 0.025), True, (0.03, 0.05, 0.16), False),
        ("PED_08", -7.2, 80.5, -0.2, (0.04, 0.05, 0.12), True, (0.16, 0.025, 0.03), True),
        ("PED_09", 7.2, 93.0, 0.4, (0.10, 0.12, 0.05), False, (0, 0, 0), False),
        ("PED_10", -7.25, 95.5, -0.3, (0.30, 0.05, 0.04), True, (0.025, 0.025, 0.03), False),
        ("PED_11", -16.0, 109.2, 1.2, (0.06, 0.06, 0.07), True, (0.20, 0.03, 0.03), False),
        ("PED_12", -22.0, 109.4, 1.7, (0.28, 0.12, 0.02), True, (0.03, 0.03, 0.04), False),
    ]
    for nm, x, y, yaw, coat, umb, ucol, fem in extras:
        build_pedestrian(coll, nm, x, y, yaw=yaw, height=random.Random(zlib.crc32(nm.encode()) % 997).uniform(1.56, 1.82), coat_color=coat, umbrella=umb, umbrella_color=ucol, female=fem, base_z=0.18)
    # --- flyover smoke gates and embers
    gates, embers = _build_flyover_smoke_and_embers(coll)
    rigs["fx_gates"] = gates; rigs["fx_embers"] = embers
    return rigs


# ---------------------------------------------------------------------------
# Cinematography: 18 edited shots
# --------------------------------------------------------------------------

def gs(t, right=0.0, fwd=0.0, up=0.0):
    st = R.hero_state(t)
    return rel(st["x"], st["y"], st["z"], st["yaw"], right, fwd, up)


def hd(st, right=0.0, fwd=0.0, up=0.0):
    return rel(st["x"], st["y"], st["z"], st["yaw"], right, fwd, up)


def _cam_noise(f, seed):
    return Vector((math.sin(f * 1.31 + seed) + 0.5 * math.sin(f * 2.73 + seed * 1.7),
                   math.sin(f * 1.57 + seed * 2.1) + 0.5 * math.sin(f * 3.11 + seed * 0.9),
                   0.6 * math.sin(f * 1.13 + seed * 3.3)))


def shot_result(idx, f, t, fd):
    """Return camera pose for shot idx (0-based) at frame f."""
    hx, hy, hz, hyaw = fd["x"], fd["y"], fd["z"], fd["yaw"]
    hero = Vector((hx, hy, hz))
    rng = {"f0": SHOTS[idx][2], "f1": SHOTS[idx][3]}
    f0, f1 = rng["f0"], rng["f1"]
    u = R.clamp((f - f0) / max(1, f1 - f0))
    loc = None; target = None; lens = 35.0; fstop = 4.0; shake = 0.03; roll = 0.0
    exp_c = Vector((R.POLICE_CRASH_X, R.POLICE_CRASH_Y + 0.5, 2.1))
    if idx == 0:      # S01 intro low angle push-in
        loc = Vector((-4.3, 14.8, 0.52)).lerp(Vector((-3.0, 12.2, 0.72)), R.smooth(u))
        target = Vector((0.25, 4.7, 1.02)).lerp(Vector((0.1, 4.5, 0.95)), R.smooth(u))
        lens = 38.0 + 4.0 * u; fstop = 3.2; shake = 0.018 + 0.004 * math.sin(f * 0.1)
    elif idx == 1:    # S02 Panamericana grille / headlights close-up
        loc = Vector((1.15, 9.25, 0.92)).lerp(Vector((-0.45, 8.85, 1.02)), R.smooth(u))
        target = Vector((0.02, 6.38, 1.03))
        lens = 62.0; fstop = 2.8; shake = 0.012
    elif idx == 2:    # S03 wheel close-up + burnout
        loc = Vector((3.35, 2.48, 0.64)).lerp(Vector((2.85, 1.98, 0.52)), R.smooth(u))
        target = Vector((0.86, 2.60, 0.42))
        lens = 60.0; fstop = 2.8; shake = 0.012 + 0.006 * R.smooth((f - 64) / 20.0)
    elif idx == 3:    # S04 launch wide, rivals swarm in behind hero
        loc = Vector((4.30, -8.8, 1.25)).lerp(Vector((3.0, 3.0, 1.05)), R.smooth(u))
        target = hero + fwd_vec(hyaw) * 0.8 + UP * 1.0
        lens = 28.0 + 8.0 * u; fstop = 4.0; shake = 0.032 + 0.012 * R.smooth((f - 96) / 14.0)
    elif idx == 4:    # S05 front tracking
        an = R.hero_state(t + 0.45)
        loc = hd(an, right=1.25, up=1.05, fwd=-0.2)
        target = hero + fwd_vec(hyaw) * 0.3 + UP * 1.0
        lens = 32.0 + 4.0 * u; fstop = 4.0; shake = 0.040
    elif idx == 5:    # S06 side tracking on the left
        an = R.hero_state(t + 0.08)
        loc = hd(an, right=-4.6, fwd=0.35, up=1.05)
        target = hero + fwd_vec(hyaw) * 1.0 + UP * 0.95
        lens = 38.0 + 3.0 * u; fstop = 3.2; shake = 0.030
    elif idx == 6:    # S07 overhead crane through the chase
        loc = Vector((hx - 3.6, hy - 7.5, 6.2 - 0.4 * u))
        target = Vector((hx, hy + 7.0, 0.85))
        lens = 26.0; fstop = 5.6; shake = 0.025
    elif idx == 7:    # S08 stall crash side/rear angle
        loc = Vector((-0.3 + 0.5 * u, 93.8 + 0.5 * u, 1.55 + 0.10 * u))
        target = Vector((-4.3 + 0.9 * u, 88.4 + 0.25 * u, 1.15))
        lens = 30.0; fstop = 4.0
        shake = 0.03 + (0.17 * math.exp(-(f - 235) / 7.0) if f >= 235 else 0.0)
    elif idx == 8:    # S09 junction low front 3/4
        an = R.hero_state(t + 0.42)
        loc = hd(an, right=-1.85, fwd=0.0, up=0.62)
        target = hero + fwd_vec(hyaw) * 0.5 + UP * 1.05
        lens = 30.0 + 5.0 * u; fstop = 4.0; shake = 0.042
    elif idx == 9:    # S10 aerial crane over the flyover turn
        loc = Vector((-4.4 + 0.8 * u, 106.8 + 1.3 * u, 8.8 - 0.75 * u))
        target = hero + fwd_vec(hyaw) * 1.6 + UP * 0.8
        lens = 30.0; fstop = 6.3; shake = 0.022
    elif idx == 10:   # S11a barrier impact low angle
        loc = Vector((-5.2 + 1.0 * u, 110.8 + 1.4 * u, 6.5 - 0.5 * u))
        tg_up = 2.55 + 0.95 * R.smooth((f - 330) / 7.0)
        target = Vector((R.POLICE_CRASH_X, R.POLICE_CRASH_Y + 0.10, tg_up))
        lens = 34.0; fstop = 4.0
        shake = 0.035 + (0.11 * math.exp(-(f - 327) / 9.0) if f >= 327 else 0.0) + (0.24 * R.smooth((f - 335) / 2.0) if f >= 335 else 0.0)
    elif idx == 11:   # S11b explosion close side angle
        loc = Vector((-6.1 + 0.7 * u, 121.8 - 0.5 * u, 3.55))
        target = Vector((1.0, 117.2, 2.85 + 0.30 * u))
        lens = 28.0; fstop = 4.0; shake = 0.065 + 0.07 * math.exp(-(f - 338) / 11.0)
    elif idx == 12:   # S11c wide aerial aftermath + hero escape + bike wheelie
        loc = Vector((hx + 20.5, 127.6, 14.4 - 0.4 * u))
        target = Vector((hx - 5.0, 123.2, 5.2))
        lens = 24.0; fstop = 8.0; shake = 0.045
    elif idx == 13:   # S12 rear-left tracking, bike ahead, smoke gate ahead
        an = R.hero_state(t - 0.25)
        loc = hd(an, right=-3.25, fwd=0.25, up=1.15)
        target = hero + fwd_vec(hyaw) * 5.0 + UP * 1.0
        lens = 36.0; fstop = 3.5; shake = 0.045
    elif idx == 14:   # S13 front tracking, hero bursts through smoke; bike jumps behind
        an = R.hero_state(t + 0.50)
        loc = hd(an, right=1.45, fwd=0.0, up=1.15)
        target = hero + fwd_vec(hyaw) * 0.2 + UP * 1.05
        lens = 32.0; fstop = 3.5; shake = 0.050
    elif idx == 15:   # S14 low wheel / spray close-up
        an = R.hero_state(t - 0.12)
        loc = hd(an, right=2.0, fwd=0.55, up=0.58)
        target = hd(fd, right=0.0, fwd=-1.25, up=0.52)
        lens = 38.0; fstop = 2.4; shake = 0.040
    elif idx == 16:   # S15 hero emerges, drives toward camera and passes it
        loc = Vector((124.2, 120.05, 8.45))
        target = hero + fwd_vec(hyaw) * 0.2 + UP * 1.08
        lens = 36.0 - 6.0 * u; fstop = 4.0
        shake = 0.028 + 0.055 * math.exp(-abs(f - 513) / 3.2)
    elif idx == 17:   # S16 rear tracking into the city
        an = R.hero_state(t - 0.45)
        loc = hd(an, right=-1.25, fwd=0.0, up=2.65)
        target = hero + fwd_vec(hyaw) * 9.0 + UP * 1.0
        lens = 28.0; fstop = 5.6; shake = 0.030
    # camera shake
    n1 = _cam_noise(f, 3.17 + idx * 2.31); n2 = _cam_noise(f + 13, 7.77 + idx * 1.93)
    loc = loc + n1 * shake
    target = target + n2 * (shake * 0.55)
    if loc.z < 0.32 and loc.x < 30 and not (loc.x > -30 and loc.y > 118):
        loc.z = 0.32
    # never drop below the flyover deck while on it
    if loc.x > 30 and abs(loc.y - (R.RAMP_Y + R.RAMP_R)) < 6.5:
        loc.z = max(loc.z, R.DECK_Z + 0.30)
    roll += shake * 0.25 * math.sin(f * 1.9 + idx)
    return loc, target, lens, fstop, shake, roll


# (name, camera label, first frame, last frame, editorial note)
SHOTS = [
    ("S01_IntroPushIn", "CAM_01_Intro", 1, 44, "Low-angle night intro, slow push-in on the G 63"),
    ("S02_GrilleHeadlamps", "CAM_02_Grille", 45, 70, "AMG Panamericana grille and LED headlamps close-up"),
    ("S03_WheelSpin", "CAM_03_Wheel", 71, 96, "AMG wheel close-up, brake-torque burnout before launch"),
    ("S04_LaunchWide", "CAM_04_Launch", 97, 132, "Wide launch; rivals charge in behind the hero"),
    ("S05_FrontTrack", "CAM_05_FrontTrack", 133, 164, "Front tracking camera, hero charges toward lens"),
    ("S06_SideTrack", "CAM_06_SideTrack", 165, 192, "Left side tracking past neon shopfronts"),
    ("S07_OverheadChase", "CAM_07_Overhead", 193, 220, "Dynamic overhead crane following the pursuit"),
    ("S08_StallCrash", "CAM_08_StallCrash", 221, 251, "Rival SUV loses control and hits the roadside stall"),
    ("S09_JunctionApproach", "CAM_09_Junction", 252, 288, "Low front three-quarter through the junction"),
    ("S10_RampAerial", "CAM_10_RampAerial", 289, 318, "Aerial three-quarter of the flyover turn; police overshoot"),
    ("S11a_BarrierImpact", "CAM_11a_Impact", 319, 337, "Low-angle barrier impact and ignition"),
    ("S11b_ExplosionClose", "CAM_11b_ExplosionClose", 338, 356, "Close slow-motion explosion angle"),
    ("S11c_ExplosionWide", "CAM_11c_ExplosionWide", 357, 384, "Wide aerial aftermath; hero escapes, bike wheelie"),
    ("S12_FlyoverRearLeft", "CAM_12_RearLeft", 385, 424, "Rear-left tracking; stunt bike launches off ramp beside hero, smoke gate"),
    ("S13_FlyoverFront", "CAM_13_FrontSmoke", 425, 456, "Front tracking; hero bursts through smoke gate"),
    ("S14_WheelLow", "CAM_14_WheelLow", 457, 482, "Low wheel/spray close-up at speed"),
    ("S15_HeroPassBy", "CAM_15_PassBy", 483, 534, "Hero emerges from smoke, approaches and passes camera"),
    ("S16_RearCity", "CAM_16_RearCity", 535, 600, "Rear tracking into the illuminated city, fade out"),
]


def build_cameras(coll, frames):
    scene = bpy.context.scene
    cams = []
    for idx, (name, cam_label, f0, f1, note) in enumerate(SHOTS):
        cd = bpy.data.cameras.new(cam_label)
        cd.sensor_width = 36.0
        cd.clip_start = 0.08; cd.clip_end = 900.0
        cd.dof.use_dof = True
        co = bpy.data.objects.new(cam_label, cd)
        coll.objects.link(co)
        co.rotation_mode = 'XYZ'
        prev_q = None
        for f in range(f0, f1 + 1):
            fd = frames[f - 1]
            t = (f - 1) / FPS
            loc, target, lens, fstop, shake, roll = shot_result(idx, f, t, fd)
            co.location = loc
            q = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y')
            if roll:
                q = q @ Euler((0, 0, roll)).to_quaternion()
            e = q.to_euler('XYZ', prev_q) if prev_q is not None else q.to_euler('XYZ')
            prev_q = e
            co.rotation_euler = e
            co.keyframe_insert(data_path="location", frame=f)
            co.keyframe_insert(data_path="rotation_euler", frame=f)
            cd.lens = lens; cd.dof.aperture_fstop = fstop
            cd.dof.focus_distance = max(0.6, (Vector(target) - Vector(loc)).length)
            cd.keyframe_insert(data_path="lens", frame=f)
            cd.dof.keyframe_insert(data_path="aperture_fstop", frame=f)
            cd.dof.keyframe_insert(data_path="focus_distance", frame=f)
        for ob in (co, cd):
            try:
                for fc in ob.animation_data.action.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'LINEAR'
            except Exception:
                pass
        # timeline marker switches the active camera during animation playback / render
        m = scene.timeline_markers.new(name, frame=f0)
        m.camera = co
        cams.append({"idx": idx, "name": name, "cam": co, "f0": f0, "f1": f1, "note": note})
    scene.camera = cams[0]["cam"]
    return cams


def cam_for_frame(cams, f):
    for c in cams:
        if c["f0"] <= f <= c["f1"]:
            return c["cam"]
    return cams[-1]["cam"]


SHOT_FRAMES = {s[0]: (s[2], s[3]) for s in SHOTS}
