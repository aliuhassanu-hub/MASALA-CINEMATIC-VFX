"""Timeline, route geometry and hero-car motion for the 25 s MASALA chase.

World convention: +Y is the first street (north), +X is east along the flyover.
The hero car starts at (0, 4, 0) facing +Y, turns right onto a 24 m radius ramp
starting at y=100 and continues east on a flyover at z=7.2 m.
"""
import math

FPS = 24
TOTAL_FRAMES = 600
DURATION = 25.0

# Flyover geometry
RAMP_Y = 100.0
RAMP_X0 = 0.0
RAMP_R = 24.0
DECK_Z = 7.2
DECK_HALF = 5.0
DECK_START_X = 24.0
DECK_END_X = 260.0

# Key timeline (seconds)
HERO_LAUNCH_T = 3.90
RAMP_ENTER_T = 11.60
RAMP_EXIT_T = 13.90
FLYOVER_SPEED = 13.5
SUV_CRASH_T = 9.75
STALL_X, STALL_Y = -4.65, 88.3
POLICE_CRASH_T = 13.58
EXPLOSION_T = 13.95
POLICE_CRASH_X, POLICE_CRASH_Y = 0.85, 116.35


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(x):
    x = clamp(x)
    return x * x * (3.0 - 2.0 * x)


def smoother(x):
    x = clamp(x)
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def lerp(a, b, t):
    return a + (b - a) * t


def ramp_center(s):
    """Arc-length-ish parameter s in [0,1] on the flyover turn ramp."""
    s = clamp(s)
    phi = math.pi - s * (math.pi / 2.0)
    x = RAMP_R + RAMP_R * math.cos(phi)
    y = RAMP_Y + RAMP_R * math.sin(phi)
    z = DECK_Z * smooth(s)
    return x, y, z


def ramp_tangent(s):
    s = clamp(s)
    phi = math.pi - s * (math.pi / 2.0)
    tx, ty = math.sin(phi), -math.cos(phi)
    return tx, ty


def ramp_slope(s):
    # dz / horizontal arc length; arc length = R * (pi/2) * ds
    s = clamp(s)
    dzds = DECK_Z * 6.0 * s * (1.0 - s)
    return dzds / (RAMP_R * (math.pi / 2.0))


def street_u(v):
    """Launch curve: zero speed at launch, fast build-up, non-zero speed at ramp entry."""
    v = clamp(v)
    return 2.0 * v * v - v * v * v


def ramp_u(v):
    """Hermite ease on the ramp with non-zero entry/exit speed (m=0.80)."""
    v = clamp(v)
    m = 0.80
    h10 = v ** 3 - 2 * v ** 2 + v
    h01 = -2 * v ** 3 + 3 * v ** 2
    h11 = v ** 3 - v ** 2
    return m * h10 + h01 + m * h11


def yaw_from_dir(dx, dy):
    """Z rotation that maps local +Y (car forward) to (dx, dy)."""
    return math.atan2(-dx, dy)


def hero_state(t):
    """Hero pose at time t (seconds) -> dict(x,y,z,yaw,speed,ramp_s,phase)."""
    x = 0.0; y = 4.0; z = 0.0; yaw = 0.0; phase = "intro"; s = -1.0
    if t < HERO_LAUNCH_T:
        # tiny rock/burnout creep, then launch
        phase = "intro"
        y = 4.0
    elif t < RAMP_ENTER_T:
        phase = "street"
        u = (t - HERO_LAUNCH_T) / (RAMP_ENTER_T - HERO_LAUNCH_T)
        # quick initial launch then strong pull to the ramp
        y = 4.0 + 96.0 * street_u(u)
    elif t < RAMP_EXIT_T:
        phase = "ramp"
        u = ramp_u((t - RAMP_ENTER_T) / (RAMP_EXIT_T - RAMP_ENTER_T))
        s = u
        x, y, z = ramp_center(u)
        tx, ty = ramp_tangent(u)
        yaw = yaw_from_dir(tx, ty)
    else:
        phase = "flyover"
        s = 1.0
        x = DECK_START_X + (t - RAMP_EXIT_T) * FLYOVER_SPEED
        y = RAMP_Y + RAMP_R
        z = DECK_Z
        yaw = -math.pi / 2.0
    # numerical speed and yaw-rate
    dt = 1.0 / 240.0
    a = hero_state_raw(t - dt)
    b = hero_state_raw(t + dt)
    vx = (b[0] - a[0]) / (2 * dt); vy = (b[1] - a[1]) / (2 * dt); vz = (b[2] - a[2]) / (2 * dt)
    speed = math.sqrt(vx * vx + vy * vy + vz * vz)
    dyaw = (b[3] - a[3]) / (2 * dt)
    return {"x": x, "y": y, "z": z, "yaw": yaw, "speed": speed, "dyaw": dyaw, "s": s, "phase": phase}


def hero_state_raw(t):
    """Lightweight pose without derived speed (used for finite differences)."""
    if t < HERO_LAUNCH_T:
        return (0.0, 4.0, 0.0, 0.0)
    if t < RAMP_ENTER_T:
        u = (t - HERO_LAUNCH_T) / (RAMP_ENTER_T - HERO_LAUNCH_T)
        return (0.0, 4.0 + 96.0 * street_u(u), 0.0, 0.0)
    if t < RAMP_EXIT_T:
        u = ramp_u((t - RAMP_ENTER_T) / (RAMP_EXIT_T - RAMP_ENTER_T))
        x, y, z = ramp_center(u)
        tx, ty = ramp_tangent(u)
        return (x, y, z, yaw_from_dir(tx, ty))
    return (DECK_START_X + (t - RAMP_EXIT_T) * FLYOVER_SPEED, RAMP_Y + RAMP_R, DECK_Z, -math.pi / 2.0)


def hero_frames():
    """Per-frame pose list for frames 1..600, including wheel spin distance."""
    out = []
    dist = 0.0
    prev = None
    for f in range(1, TOTAL_FRAMES + 1):
        t = (f - 1) / FPS
        st = hero_state(t)
        # distance integration by path (ignore body squat)
        if prev is not None:
            dx = st["x"] - prev["x"]; dy = st["y"] - prev["y"]; dz = st["z"] - prev["z"]
            dist += math.sqrt(dx * dx + dy * dy + dz * dz)
        prev = st
        out.append({"f": f, "t": t, **st, "dist": dist})
    return out


def point_on_deck(x, y):
    """Return deck top z if (x,y) is on the ramp/straight flyover, else 0."""
    if x >= DECK_START_X and abs(y - (RAMP_Y + RAMP_R)) <= DECK_HALF:
        return DECK_Z
    cx, cy = RAMP_R, RAMP_Y
    r = math.hypot(x - cx, y - cy)
    if RAMP_R - DECK_HALF <= r <= RAMP_R + DECK_HALF and y >= RAMP_Y - 0.5:
        # phi in [pi/2, pi]
        phi = math.atan2(y - cy, x - cx)
        if math.pi / 2.0 - 0.05 <= phi <= math.pi + 0.05:
            s = clamp((math.pi - phi) / (math.pi / 2.0))
            return DECK_Z * smooth(s)
    return 0.0


if __name__ == "__main__":
    fr = hero_frames()
    for f in (1, 73, 94, 97, 193, 235, 281, 300, 330, 340, 346, 385, 457, 481, 534, 600):
        d = fr[f - 1]
        print(f, round(d["t"], 2), round(d["x"], 2), round(d["y"], 2), round(d["z"], 2), round(d["yaw"], 2), round(d["speed"], 1), round(d["dist"], 1))
