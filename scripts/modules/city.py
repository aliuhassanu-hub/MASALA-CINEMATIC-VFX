"""Procedural night-time Indian metropolitan environment for MASALA."""
import bpy
import bmesh
import math
import random
import zlib
from mathutils import Vector, Matrix, Euler
import route as R
from common import (box, cyl, sphere, uv_sphere, torus, empty, curve_tube, smooth_curve_tube, text,
                    mesh_from_verts, join_objects, mat_simple, mat_emit, mat_glass, mat_wet_road,
                    mat_concrete, mat_noise_transparent, mat_noise_emit, rot_from_axes, look_at_euler)

UP = Vector((0, 0, 1))
PALETTE = {
    "magenta": (1.0, 0.04, 0.42), "pink": (1.0, 0.22, 0.58), "cyan": (0.04, 0.72, 1.0),
    "blue": (0.10, 0.28, 1.0), "orange": (1.0, 0.26, 0.03), "yellow": (1.0, 0.68, 0.06),
    "green": (0.08, 1.0, 0.28), "red": (1.0, 0.035, 0.025), "warm": (1.0, 0.74, 0.42),
    "cool": (0.62, 0.80, 1.0), "purple": (0.55, 0.16, 1.0), "white": (1.0, 0.93, 0.82), "amber": (1.0, 0.55, 0.03),
}
FACADE_COLORS = [(0.20, 0.13, 0.08), (0.09, 0.17, 0.19), (0.25, 0.11, 0.12), (0.20, 0.20, 0.18),
                 (0.31, 0.24, 0.14), (0.08, 0.10, 0.19), (0.24, 0.17, 0.10), (0.16, 0.22, 0.17),
                 (0.27, 0.20, 0.20), (0.12, 0.14, 0.23)]
SIGNS_EN = ["MASALA CHAI", "MUMBAI MASALA", "SHREE CINEMA", "PAAN HOUSE", "AMBAANI SWEETS",
            "RAJU AUTO PARTS", "TAXI STAND", "BOMBAY BARBER", "GYPSY DHABA", "CHANDNI HOTEL",
            "LAXMI CYBER CAFE", "DIL SE MUSIC", "ZANZIBAR NIGHTS", "SHOLAY TALKIES", "NEW STAR TEXTILES",
            "PUNJABI TADKA", "CHITRA MEDICALS", "MAYA LAUNDRY", "SETHJI JEWELLERS", "MOONLIGHT TAILORS",
            "SUPER 24", "RAIN CITY BOOKS", "KOHINOOR OPTICALS", "ANARKALI SAREES"]
SIGNS_HI = ["चाय", "पान", "होटल", "सिनेमा", "मसाला", "धाबा", "बाज़ार", "दिल", "रात", "मिठाई",
            "शराब", "टैक्सी", "पुलिस", "दवाई", "स्टेशन", "अम्बानी", "शिवाजी", "चांदनी"]
BN = "BebasNeue.ttf"; DEV = "NotoSansDevanagari.ttf"; ANT = "Anton.ttf"


def _join_new_meshes(before, name):
    """Join all mesh objects created since snapshot `before` into one multi-material mesh."""
    new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
    if len(new) > 1:
        ob = join_objects(new, name)
        return ob
    return new[0] if new else None


def _axes(right, up, normal):
    r = Vector(right).normalized(); u = Vector(up).normalized(); n = Vector(normal).normalized()
    return Matrix((r, u, n)).transposed()


def facade_axes(normal):
    n = Vector((normal[0], normal[1], 0)).normalized()
    r = UP.cross(n)
    return r, UP.copy(), n


def neon(color, strength=12.0):
    c = PALETTE.get(color, color)
    key = f"NEON_{c[0]:.2f}_{c[1]:.2f}_{c[2]:.2f}_{strength:.0f}"
    return mat_emit(key, c, strength)


def local_box(coll, name, front, axes, off, size, mat, bevel=0.0, rot_x=0.0, rot_z=0.0, seg=2):
    r, u, n = axes
    v = Vector((front[0], front[1], front[2])) + r * off[0] + u * off[1] + n * off[2]
    m = _axes(r, u, n)
    if rot_x:
        m = m @ Matrix.Rotation(rot_x, 3, 'X')
    if rot_z:
        m = m @ Matrix.Rotation(rot_z, 3, 'Z')
    return box(name, v, size, coll, mat, bevel=bevel, rot=m.to_euler(), seg=seg)


def local_text(coll, name, body, front, axes, off, size, mat, font_file=BN, extrude=0.015,
               spacing=1.0, align_x='CENTER', align_y='CENTER', offset=0.0):
    r, u, n = axes
    v = Vector((front[0], front[1], front[2])) + r * off[0] + u * off[1] + n * off[2]
    return text(name, body, v, size, coll, mat, font_file=font_file, extrude=extrude,
                align_x=align_x, align_y=align_y, right=r, up=u, normal=n, spacing=spacing, offset=offset)


def local_cyl(coll, name, front, axes, off, radius, depth, mat, vertices=16, rot_x=0.0, bevel=0.0, radius2=None, cap=True):
    r, u, n = axes
    v = Vector((front[0], front[1], front[2])) + r * off[0] + u * off[1] + n * off[2]
    m = _axes(r, u, n)
    if rot_x:
        m = m @ Matrix.Rotation(rot_x, 3, 'X')
    return cyl(name, v, radius, depth, coll, mat, vertices=vertices, rot=m.to_euler(), bevel=bevel, radius2=radius2, cap=cap)


# ---------------------------------------------------------------------------
# Ground, road, sidewalks
# ---------------------------------------------------------------------------

def build_ground(coll):
    road = mat_wet_road()
    ground = mat_concrete("CITY_GroundAsphalt", (0.035, 0.036, 0.040), rough=0.55, bump=0.35, scale=1.2)
    sidewalk = mat_concrete("CITY_Sidewalk", (0.20, 0.19, 0.17), rough=0.48, bump=0.4, scale=7.0)
    # huge dark base (keeps horizon full)
    box("CITY_GroundBase", (80, 90, -0.08), (700, 560, 0.12), coll, ground)
    # main street, slightly above base
    box("CITY_RoadMain", (0, 37, 0.002), (11.7, 156, 0.025), coll, road)
    box("CITY_RoadCross", (-25, 118, 0.008), (120, 12.2, 0.025), coll, road)
    # sidewalks
    box("CITY_Sidewalk_L", (-7.0, 25, 0.09), (2.4, 130, 0.18), coll, sidewalk, bevel=0.03)
    box("CITY_Sidewalk_R", (7.0, 25, 0.09), (2.4, 130, 0.18), coll, sidewalk, bevel=0.03)
    # yellow/black kerb stones
    kerb_y = mat_simple("CITY_KerbYellow", (0.55, 0.38, 0.04), 0.0, 0.42)
    kerb_k = mat_simple("CITY_KerbBlack", (0.02, 0.02, 0.02), 0.0, 0.45)
    for i in range(22):
        yy = -34 + i * 2.4
        for sx in (-1, 1):
            box("CITY_Kerb", (sx * 5.85, yy, 0.10), (0.12, 1.15, 0.20), coll,
                kerb_y if i % 2 == 0 else kerb_k, bevel=0.02)
    # lane markings
    paint_y = mat_simple("CITY_LineYellow", (0.62, 0.48, 0.08), 0.0, 0.35, emission=(0.8, 0.55, 0.1), estr=0.05)
    paint_w = mat_simple("CITY_LineWhite", (0.62, 0.64, 0.66), 0.0, 0.38)
    for yy in range(-42, 94, 7):
        box("CITY_CenterDash", (0, yy + 1.5, 0.020), (0.12, 2.6, 0.010), coll, paint_y)
    for sx in (-1, 1):
        box("CITY_EdgeLine", (sx * 5.35, 32, 0.020), (0.10, 138, 0.010), coll, paint_w)
    # zebra crossing before the ramp/intersection
    for i in range(11):
        xx = -5.2 + i * 1.04
        box("CITY_Zebra", (xx, 106.6, 0.021), (0.55, 3.6, 0.010), coll, paint_w)
    box("CITY_StopLine", (0, 103.6, 0.022), (10.4, 0.32, 0.012), coll, paint_w)
    # arrows
    for yy in (24, 52, 80):
        box("CITY_ArrowShaft", (0.0, yy, 0.021), (0.22, 2.6, 0.010), coll, paint_w)
        for sgn in (-1, 1):
            box("CITY_ArrowHead", (sgn * 0.36, yy + 1.55, 0.021), (0.20, 1.25, 0.010), coll, paint_w, rot=(0, 0, sgn * 0.55))
    # cross street dashes
    for xx in range(-76, 30, 8):
        box("CITY_CrossDash", (xx, 118, 0.032), (3.0, 0.12, 0.010), coll, paint_y)
    # puddles (dark mirror pools on the road)
    puddle = mat_simple("CITY_PuddleWater", (0.008, 0.011, 0.018), 0.0, 0.02, coat=1.0, coat_rough=0.01, spec=0.9)
    rng = random.Random(77)
    for i in range(38):
        yy = rng.uniform(-25, 112)
        xx = rng.uniform(-4.7, 4.7)
        if abs(xx) < 1.0 and rng.random() < 0.5:
            xx = rng.choice([-1, 1]) * rng.uniform(1.2, 4.5)
        c = cyl("CITY_Puddle", (xx, yy, 0.028), 1.0, 0.006, coll, puddle, vertices=18,
                rot=(0, 0, rng.uniform(0, 3.14)))
        c.scale = (rng.uniform(0.7, 2.2), rng.uniform(1.0, 3.0), 1.0)
    # manhole covers
    iron = mat_simple("CITY_Manhole", (0.035, 0.035, 0.038), 0.85, 0.38)
    for xx, yy in [(-2.4, 14), (1.6, 39), (-1.2, 66), (2.8, 92), (-3.2, 119)]:
        cyl("CITY_Manhole", (xx, yy, 0.024), 0.38, 0.022, coll, iron, vertices=24)
        torus("CITY_ManholeRim", (xx, yy, 0.033), 0.38, 0.018, coll, iron, major_seg=24, minor_seg=6)
    # flyover landing plaza (construction asphalt)
    box("CITY_RampPlaza", (2.5, 104.5, 0.016), (13.5, 17.0, 0.025), coll, road)


# ---------------------------------------------------------------------------
# Buildings & signs
# ---------------------------------------------------------------------------

def make_building(coll, name, front_xy, normal, width, height, depth, seed, ground_z=0.0,
                  sign_en="MASALA", sign_hi="मसाला", accent="magenta", style="street",
                  balcony_prob=0.35, projecting_sign=True, sign_font=None):
    rng = random.Random(seed)
    before = set(bpy.data.objects)
    r, u, n = facade_axes(normal)
    front = Vector((front_xy[0], front_xy[1], ground_z))
    ax = (r, u, n)
    color = FACADE_COLORS[rng.randrange(len(FACADE_COLORS))]
    fmat = mat_concrete(f"FACADE_{zlib.crc32(repr(color).encode()) % 10000}", color, rough=0.74, bump=0.30, scale=2.6)
    dark = mat_simple("CITY_DarkMetal", (0.018, 0.018, 0.022), 0.75, 0.33)
    win_dark = mat_simple("CITY_WindowDark", (0.005, 0.008, 0.015), 0.85, 0.07, coat=0.5)
    win_warm = neon("warm", 2.2)
    win_cool = neon("cool", 1.9)
    win_dim = mat_emit("CITY_WinDim", (0.35, 0.24, 0.12), 0.7)
    win_tv = mat_emit("CITY_WinTV", (0.10, 0.24, 0.65), 1.6)
    win_pink = mat_emit("CITY_WinPink", (0.85, 0.12, 0.36), 1.5)
    win_mats = [win_warm, win_warm, win_cool, win_cool, win_dim, win_dim, win_tv, win_pink]
    # main mass
    local_box(coll, name + "_Mass", front, ax, (0, height / 2, -depth / 2), (width, height, depth), fmat, bevel=0.06)
    # parapet + roof clutter
    local_box(coll, name + "_Parapet", front, ax, (0, height + 0.18, -depth / 2), (width + 0.24, 0.36, depth + 0.24), fmat, bevel=0.05)
    if rng.random() < 0.75:
        local_box(coll, name + "_Stairwell", front, ax, (rng.uniform(-0.25, 0.25) * width, height + 1.1, -depth * 0.6),
                  (width * 0.24, 2.0, depth * 0.3), fmat, bevel=0.04)
    if rng.random() < 0.65:
        tank = local_cyl(coll, name + "_WaterTank", front, ax, (rng.uniform(-0.3, 0.3) * width, height + 1.15, -depth * 0.35),
                         0.75, 1.4, dark, vertices=18)
        for k in range(4):
            local_box(coll, name + "_TankLeg", front, ax, (rng.uniform(-0.3, 0.3) * width + (k % 2 - 0.5) * 0.7, height + 0.35, -depth * 0.35 + (k // 2 - 0.5) * 0.7),
                      (0.08, 0.7, 0.08), dark)
    # ground-floor shop
    shop_col = rng.choice(["warm", "warm", "cool", "pink", "yellow", "green"])
    shop_emit = neon(shop_col, rng.uniform(1.6, 3.2))
    local_box(coll, name + "_ShopRecess", front, ax, (0, 1.72, 0.04), (width - 0.55, 3.05, 0.10), mat_simple("CITY_ShopDark", (0.012, 0.011, 0.012), 0.0, 0.7))
    # glowing interior zones
    local_box(coll, name + "_ShopGlowA", front, ax, (-width * 0.20, 1.60, 0.10), (width * 0.34, 2.25, 0.05), shop_emit)
    local_box(coll, name + "_ShopGlowB", front, ax, (width * 0.27, 1.35, 0.10), (width * 0.24, 1.65, 0.05), neon(rng.choice(["warm", "cyan", "orange"]), rng.uniform(1.2, 2.2)))
    # shelves / silhouettes inside the shop
    for k in range(3):
        local_box(coll, name + "_Shelf", front, ax, (-width * 0.32 + k * width * 0.12, 1.4 + 0.55 * k, 0.145), (width * 0.22, 0.06, 0.05), dark)
    # rolling shutter slats at one side
    sx0 = width * 0.39
    for k in range(7):
        local_box(coll, name + "_ShutterSlat", front, ax, (sx0, 0.35 + k * 0.12, 0.105), (width * 0.14, 0.055, 0.035), dark)
    # awning
    awn_col = rng.choice([(0.36, 0.03, 0.03), (0.04, 0.12, 0.36), (0.40, 0.26, 0.03), (0.04, 0.26, 0.16), (0.30, 0.05, 0.28)])
    awn_mat = mat_simple(f"CITY_Awning_{awn_col[0]:.2f}_{awn_col[1]:.2f}", awn_col, 0.0, 0.62)
    local_box(coll, name + "_Awning", front, ax, (0, 3.34, 0.57), (width - 0.35, 0.07, 1.15), awn_mat, bevel=0.02, rot_x=-0.20)
    local_box(coll, name + "_AwningValance", front, ax, (0, 3.05, 1.11), (width - 0.35, 0.24, 0.035), awn_mat)
    for sx in (-1, 1):
        local_box(coll, name + "_AwningPole", front, ax, (sx * (width * 0.43), 2.9, 1.04), (0.045, 2.9, 0.045), dark)
    # sign board + neon lettering + tube border
    board_col = rng.choice([(0.025, 0.02, 0.045), (0.05, 0.015, 0.02), (0.015, 0.035, 0.05), (0.03, 0.03, 0.03)])
    board_mat = mat_simple(f"CITY_SignBoard_{board_col[0]:.3f}_{board_col[2]:.3f}", board_col, 0.15, 0.35, coat=0.4)
    local_box(coll, name + "_SignBoard", front, ax, (0, 4.02, 0.28), (width - 0.45, 0.90, 0.13), board_mat, bevel=0.035)
    neon_col = accent
    nm = neon(neon_col, 13.0)
    local_box(coll, name + "_SignBorderTop", front, ax, (0, 4.44, 0.365), (width - 0.58, 0.032, 0.032), nm)
    local_box(coll, name + "_SignBorderBot", front, ax, (0, 3.60, 0.365), (width - 0.58, 0.032, 0.032), nm)
    for sx in (-1, 1):
        local_box(coll, name + "_SignBorderSide", front, ax, (sx * (width - 0.48) / 2, 4.02, 0.365), (0.032, 0.87, 0.032), nm)
    ffile = sign_font or (BN if rng.random() < 0.68 else DEV)
    s_en = sign_en; s_hi = sign_hi
    if ffile == DEV:
        local_text(coll, name + "_SignText", s_hi, front, ax, (0, 4.02, 0.37), 0.62, neon(rng.choice([neon_col, "yellow", "white"]), 17.0),
                   font_file=DEV, extrude=0.02, spacing=1.0, offset=0.002)
    else:
        # fit sign text roughly to width
        fs = min(0.66, (width - 1.1) / max(5, len(s_en)) * 1.45)
        local_text(coll, name + "_SignText", s_en, front, ax, (0, 4.02, 0.37), fs, neon(rng.choice([neon_col, "white", "yellow"]), 17.0),
                   font_file=BN, extrude=0.02, spacing=1.04)
        local_text(coll, name + "_SignSubText", s_hi, front, ax, (width * 0.33, 4.25, 0.38), 0.28, neon("yellow", 10.0),
                   font_file=DEV, extrude=0.012, offset=0.004)
    # upper-floor windows
    first_win = 5.0
    fh = 3.0
    nfloors = max(1, int((height - first_win - 0.5) / fh) + 1)
    ncols = max(2, int((width - 0.6) / 1.9))
    col_w = (width - 0.8) / ncols
    for fl in range(nfloors):
        cz = first_win + fl * fh
        if cz + 0.75 > height - 0.2:
            break
        for c in range(ncols):
            cx = -width / 2 + 0.4 + col_w * (c + 0.5)
            lit = rng.random() < 0.43
            wm = rng.choice(win_mats) if lit else win_dark
            local_box(coll, name + "_WinFrame", front, ax, (cx, cz, 0.055), (col_w * 0.66, 1.22, 0.09), dark, bevel=0.02)
            local_box(coll, name + "_WinGlass", front, ax, (cx, cz, 0.105), (col_w * 0.56, 1.08, 0.025), wm)
            # mullion
            local_box(coll, name + "_WinBar", front, ax, (cx, cz, 0.125), (0.035, 1.08, 0.035), dark)
            if rng.random() < 0.22:
                local_box(coll, name + "_WinSill", front, ax, (cx, cz - 0.68, 0.17), (col_w * 0.72, 0.08, 0.28), fmat, bevel=0.02)
            if rng.random() < 0.16:
                local_box(coll, name + "_ACUnit", front, ax, (cx + col_w * 0.28, cz - 0.82, 0.24), (0.66, 0.42, 0.38), mat_simple("CITY_AC", (0.32, 0.32, 0.30), 0.2, 0.55), bevel=0.03)
        if style == "street" and rng.random() < balcony_prob and fl > 0:
            local_box(coll, name + "_BalconySlab", front, ax, (0, cz - 1.05, 0.48), (width - 0.9, 0.11, 0.9), fmat, bevel=0.03)
            local_box(coll, name + "_BalconyRail", front, ax, (0, cz - 0.05, 0.91), (width - 0.9, 0.045, 0.045), dark)
            for k in range(6):
                bx = -(width - 1.0) / 2 + k * (width - 1.0) / 5
                local_box(coll, name + "_BalconyBar", front, ax, (bx, cz - 0.55, 0.90), (0.032, 1.0, 0.032), dark)
    # drain pipe
    local_box(coll, name + "_DrainPipe", front, ax, (-width / 2 + 0.10, height / 2 + 0.2, 0.10), (0.10, height - 0.5, 0.10), dark, bevel=0.03)
    # projecting hanging sign, perpendicular to facade (faces oncoming traffic)
    if projecting_sign and style == "street" and normal[1] == 0:
        side = -1 if normal[0] > 0 else 1
        sc = Vector((front.x, front.y, 0)) + n * 1.45 + Vector((0, rng.uniform(-0.25, 0.25) * width, 0))
        p_center = (sc.x, sc.y, ground_z + 5.55)
        p_ax = facade_axes((0, -1, 0))
        p_col = rng.choice(["yellow", "cyan", "pink", "orange", "green"])
        pm = neon(p_col, 15.0)
        local_box(coll, name + "_HangSign", p_center, p_ax, (0, 0, 0), (1.42, 0.72, 0.12), board_mat, bevel=0.04)
        local_box(coll, name + "_HangBorderT", p_center, p_ax, (0, 0.33, 0.085), (1.34, 0.028, 0.028), pm)
        local_box(coll, name + "_HangBorderB", p_center, p_ax, (0, -0.33, 0.085), (1.34, 0.028, 0.028), pm)
        local_text(coll, name + "_HangText", sign_hi, p_center, p_ax, (0, 0, 0.085), 0.46, pm, font_file=DEV, extrude=0.015, offset=0.002)
        # hanger rods
        for sx in (-0.45, 0.45):
            box(name + "_HangRod", (sc.x + sx, sc.y, ground_z + 6.35), (0.035, 0.035, 1.0), coll, dark)
    _join_new_meshes(before, name + "_Geo")


def make_billboard(coll, name, center, normal, width, height, title, subtitle, title_col="yellow",
                   sub_col="magenta", title_font=ANT, tilt_deg=0.0):
    before = set(bpy.data.objects)
    r, u, n = facade_axes(normal)
    c = Vector(center)
    ax = (r, u, n)
    dark = mat_simple("CITY_BillboardBack", (0.022, 0.018, 0.04), 0.25, 0.36, coat=0.3)
    local_box(coll, name + "_Back", c, ax, (0, 0, 0), (width, height, 0.20), dark, bevel=0.05, rot_x=math.radians(tilt_deg))
    bm = neon("yellow", 20.0)
    # border bulbs
    for i in range(int(width / 0.55) + 1):
        x = -width / 2 + 0.2 + i * (width - 0.4) / max(1, int(width / 0.55))
        for yy in (-height / 2 + 0.10, height / 2 - 0.10):
            sphere(name + "_Bulb", local_pos(c, r, u, n, x, yy, 0.14), 0.065, coll, neon("warm", 24.0), subdiv=1)
    for j in range(int(height / 0.55)):
        yy = -height / 2 + 0.2 + j * (height - 0.4) / max(1, int(height / 0.55))
        for x in (-width / 2 + 0.10, width / 2 - 0.10):
            sphere(name + "_Bulb", local_pos(c, r, u, n, x, yy, 0.14), 0.065, coll, neon("warm", 24.0), subdiv=1)
    local_text(coll, name + "_Title", title, c, ax, (0, height * 0.10, 0.16), height * 0.55, neon(title_col, 13.0),
               font_file=title_font, extrude=0.03, spacing=1.0)
    local_text(coll, name + "_Sub", subtitle, c, ax, (0, -height * 0.32, 0.16), height * 0.13, neon(sub_col, 12.0),
               font_file=BN, extrude=0.02, spacing=1.12)
    # support truss
    for sx in (-width * 0.32, width * 0.32):
        p = local_pos(c, r, u, n, sx, -height * 0.5 - 2.4, -0.35)
        box(name + "_Truss", p, (0.16, 4.8, 0.16), coll, dark)
        box(name + "_TrussBrace", p + r * 0.6 + n * 0.3, (0.10, 5.3, 0.10), coll, dark, rot=(0.25, 0, 0.2))
    _join_new_meshes(before, name + "_Geo")


def local_pos(c, r, u, n, x, y, z):
    return Vector(c) + r * x + u * y + n * z


def build_buildings(coll):
    rng = random.Random(2026)
    b = [0]
    def next_name():
        b[0] += 1
        return f"BLD_{b[0]:03d}"
    accents = ["magenta", "cyan", "orange", "yellow", "green", "pink", "purple", "red", "blue"]

    # --- main street canyon (both sides), y from -36 to 90
    for side, normal in ((-1, (1, 0, 0)), (1, (-1, 0, 0))):
        front_x = side * 8.6
        y = -38.0
        while y < 92.0:
            w = rng.uniform(6.2, 9.2)
            yc = y + w / 2
            if yc > 93:
                break
            h = rng.uniform(11.5, 19.5)
            acc = rng.choice(accents)
            en = rng.choice(SIGNS_EN); hi = rng.choice(SIGNS_HI)
            make_building(coll, next_name(), (front_x, yc), normal, w, h, rng.uniform(10.0, 14.0),
                          seed=rng.randrange(1_000_000), sign_en=en, sign_hi=hi, accent=acc,
                          balcony_prob=0.45, projecting_sign=True)
            y += w + rng.uniform(0.12, 0.35)

    # --- left corner block beyond the main street (frames the junction)
    make_building(coll, next_name(), (-11.0, 108.0), (1, 0, 0), 19.0, 15.5, 12.0, 7771,
                  sign_en="SHREE CINEMA", sign_hi="सिनेमा", accent="magenta", balcony_prob=0.3, projecting_sign=False, sign_font=BN)
    make_building(coll, next_name(), (-9.6, 139.0), (1, 0, 0), 26.0, 18.0, 12.0, 7772,
                  sign_en="CHANDNI HOTEL", sign_hi="होटल", accent="cyan", balcony_prob=0.3, projecting_sign=False, sign_font=BN)
    # far cross-street wall on the left, facing the intersection (+Y normal)
    make_building(coll, next_name(), (-36.0, 112.0), (0, -1, 0), 24.0, 16.0, 12.0, 7773,
                  sign_en="MUMBAI MASALA", sign_hi="मसाला", accent="orange", balcony_prob=0.0, projecting_sign=False, sign_font=BN)
    make_building(coll, next_name(), (-28.0, 139.0), (0, 1, 0), 26.0, 19.0, 8.0, 7774,
                  sign_en="NEW STAR TEXTILES", sign_hi="बाज़ार", accent="green", balcony_prob=0.0, projecting_sign=False, sign_font=BN)

    # --- flyover buildings: north side faces -Y, south side faces +Y
    for normal, front_y in (((0, -1, 0), 135.2), ((0, 1, 0), 112.8)):
        x = 36.0
        while x < 250.0:
            w = rng.uniform(7.0, 11.5)
            if x + w > 252:
                break
            xc = x + w / 2
            h = rng.uniform(14.0, 26.0)
            acc = rng.choice(accents)
            en = rng.choice(SIGNS_EN); hi = rng.choice(SIGNS_HI)
            make_building(coll, next_name(), (xc, front_y), normal, w, h, rng.uniform(11.0, 15.0),
                          seed=rng.randrange(1_000_000), ground_z=7.2, sign_en=en, sign_hi=hi, accent=acc,
                          style="flyover", balcony_prob=0.0, projecting_sign=False,
                          sign_font=(BN if rng.random() < 0.75 else DEV))
            x += w + rng.uniform(0.2, 0.7)
    # one north-side building continues along near-ramp beyond flyover, facing the junction
    make_building(coll, next_name(), (22.0, 137.0), (0, -1, 0), 20.0, 17.0, 11.0, 7790, ground_z=0.0,
                  sign_en="ZANZIBAR NIGHTS", sign_hi="रात", accent="purple", style="flyover", projecting_sign=False)

    # --- hero billboards
    make_billboard(coll, "BILLBOARD_MASALA", (-10.6, 84.5, 15.2), (0.16, -1, 0), 10.5, 5.2,
                   "MASALA", "THE CHASE  •  25 SECONDS", title_col="yellow", sub_col="magenta")
    make_billboard(coll, "BILLBOARD_G63", (9.9, 60.0, 14.2), (-0.20, -1, 0), 8.6, 4.2,
                   "G 63", "DIL SE DHAMAKA  •  AMG", title_col="orange", sub_col="cyan", title_font=BN)
    make_billboard(coll, "BILLBOARD_FLY", (168.0, 136.2, 19.5), (-1, -0.12, 0), 13.0, 5.4,
                   "MASALA", "BOLLYWOOD NIGHTS  •  MUMBAI 2026", title_col="pink", sub_col="yellow")
    make_billboard(coll, "BILLBOARD_FLY2", (64.0, 136.0, 17.0), (-1, -0.10, 0), 10.0, 4.6,
                   "DHAMAKA", "THE NIGHT IS ON FIRE", title_col="cyan", sub_col="orange")


# ---------------------------------------------------------------------------
# Skyline
# ---------------------------------------------------------------------------

def tower(coll, name, x, y, w, d, h, seed):
    rng = random.Random(seed)
    body_mat = mat_concrete(f"TOWER_Body_{seed % 11}", (0.045, 0.05, 0.065), rough=0.55, bump=0.08, scale=1.0)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob); me.materials.append(body_mat)
    ob.location = (x, y, h / 2.0)
    # window quads on all 4 facades
    wmats = [neon("warm", 2.6), neon("warm", 1.5), neon("cool", 2.2), neon("cool", 1.2),
             mat_emit("TOWER_Dim", (0.28, 0.20, 0.14), 0.6), neon("magenta", 2.4), neon("cyan", 2.0)]
    verts = []; faces = []; midx = []
    cols = max(3, int(w / 2.4)); rows = max(4, int(h / 3.2))
    for face in range(4):
        for c in range(cols):
            for rr in range(rows):
                if rng.random() > 0.46:
                    continue
                # skip ground and very top rows sometimes
                if rr == 0 and rng.random() < 0.6:
                    continue
                u0 = (c + 0.22) / cols; u1 = (c + 0.78) / cols
                v0 = (rr + 0.25) / rows; v1 = (rr + 0.78) / rows
                zn = (rr + 0.5) / rows * h
                wy = (v0 + v1) / 2 * h - h / 2 + h / 2  # z center in tower-local
                # local coordinates (centered): z from 0..h
                z0 = v0 * h; z1 = v1 * h
                e = 0.06
                if face == 0:   # +Y face
                    p = [(-w/2 + u0*w, d/2 + e, z0), (-w/2 + u1*w, d/2 + e, z0), (-w/2 + u1*w, d/2 + e, z1), (-w/2 + u0*w, d/2 + e, z1)]
                elif face == 1:  # -Y
                    p = [(w/2 - u1*w, -d/2 - e, z0), (w/2 - u0*w, -d/2 - e, z0), (w/2 - u0*w, -d/2 - e, z1), (w/2 - u1*w, -d/2 - e, z1)]
                elif face == 2:  # +X
                    p = [(w/2 + e, d/2 - u0*d, z0), (w/2 + e, d/2 - u1*d, z0), (w/2 + e, d/2 - u1*d, z1), (w/2 + e, d/2 - u0*d, z1)]
                else:            # -X
                    p = [(-w/2 - e, -d/2 + u1*d, z0), (-w/2 - e, -d/2 + u0*d, z0), (-w/2 - e, -d/2 + u0*d, z1), (-w/2 - e, -d/2 + u1*d, z1)]
                base = len(verts)
                verts.extend([(px, py, pz - h / 2.0) for px, py, pz in p])
                faces.append((base, base + 1, base + 2, base + 3))
                midx.append(rng.randrange(len(wmats)))
    me2 = bpy.data.meshes.new(name + "_Win"); me2.from_pydata(verts, [], faces); me2.update()
    for m in wmats:
        me2.materials.append(m)
    for i, p in enumerate(me2.polygons):
        p.material_index = midx[i]
    wob = bpy.data.objects.new(name + "_Win", me2); coll.objects.link(wob)
    wob.location = (x, y, h / 2.0)
    # rooftop beacon
    if rng.random() < 0.5:
        bead = mat_emit("TOWER_BeaconRed", (1.0, 0.03, 0.02), 30.0)
        sphere(name + "_Beacon", (x, y, h + 0.4), 0.22, coll, bead, subdiv=1)
    return ob


def build_skyline(coll):
    rng = random.Random(991)
    spots = []
    # east / flyover skyline
    for i in range(26):
        x = rng.uniform(50, 330); y = rng.uniform(30, 230)
        if abs(y - 124) < 15 and x < 265:
            y += 34 * (1 if y > 124 else -1)
        spots.append((x, y, rng.uniform(20, 72)))
    # north / background behind ramp and junction
    for i in range(12):
        x = rng.uniform(-60, 110); y = rng.uniform(145, 260)
        spots.append((x, y, rng.uniform(30, 75)))
    # behind main-street canyon
    for sx in (-1, 1):
        for i in range(9):
            x = sx * rng.uniform(26, 90); y = rng.uniform(-40, 100)
            spots.append((x, y, rng.uniform(24, 55)))
    # western far skyline
    for i in range(10):
        spots.append((rng.uniform(-230, -45), rng.uniform(-20, 200), rng.uniform(25, 70)))
    for i, (x, y, h) in enumerate(spots):
        w = rng.uniform(9, 20); d = rng.uniform(9, 20)
        tower(coll, f"TOWER_{i:02d}", x, y, w, d, h, seed=5000 + i)
        if rng.random() < 0.35:
            tower(coll, f"TOWER_{i:02d}_Podium", x + rng.uniform(-6, 6), y + rng.uniform(-6, 6),
                  w * 0.7, d * 0.7, h * rng.uniform(0.45, 0.7), seed=6000 + i)


# ---------------------------------------------------------------------------
# Street furniture
# ---------------------------------------------------------------------------

def make_street_lamp(coll, name, x, y, base_z=0.0, side=-1, arm_len=2.2, height=7.4, color="warm", energy=600.0, aim_at=None):
    metal = mat_simple("CITY_PoleMetal", (0.035, 0.038, 0.042), 0.85, 0.34)
    pole = cyl(name + "_Pole", (x, y, base_z + height / 2), 0.085, height, coll, metal, vertices=12, radius2=0.065)
    # arm toward the road (side=-1 pole on left arm goes +X; side=+1 arm goes -X)
    ax = -side
    arm_pts = [(x, y, base_z + height - 0.05), (x + ax * 0.5, y, base_z + height + 0.22),
               (x + ax * 1.2, y, base_z + height + 0.38), (x + ax * arm_len, y, base_z + height + 0.34)]
    smooth_curve_tube(name + "_Arm", arm_pts, 0.055, coll, metal)
    hx = x + ax * arm_len; hz = base_z + height + 0.25
    box(name + "_Head", (hx, y, hz), (0.75, 0.34, 0.12), coll, metal, bevel=0.045)
    col = PALETTE[color]
    em = mat_emit(f"LAMP_{color}_{int(energy)}", tuple(c * 1.0 for c in col), 22.0)
    box(name + "_Lens", (hx, y, hz - 0.075), (0.60, 0.25, 0.035), coll, em, bevel=0.02)
    # light
    ld = bpy.data.lights.new(name + "_Light", 'AREA')
    ld.energy = energy; ld.color = col; ld.shape = 'RECTANGLE'; ld.size = 1.1; ld.size_y = 0.5
    lo = bpy.data.objects.new(name + "_Light", ld); coll.objects.link(lo)
    lo.location = (hx, y, hz - 0.18)
    lo.rotation_euler = look_at_euler(lo.location, aim_at or (hx, y, base_z))
    return lo


def make_wires(coll, y_list, x_left=-8.6, x_right=8.6, z0=7.6, z1=8.6, sag=0.9, seed=4):
    rng = random.Random(seed)
    wmat = mat_simple("CITY_Wire", (0.010, 0.010, 0.012), 0.2, 0.55)
    for i, y in enumerate(y_list):
        for k in range(3):
            za = z0 + rng.uniform(-0.4, 1.2); zb = z1 + rng.uniform(-0.5, 1.0)
            sag_k = sag * rng.uniform(0.55, 1.25)
            pts = []
            for j in range(9):
                t = j / 8.0
                pts.append((x_left + (x_right - x_left) * t + rng.uniform(-0.1, 0.1),
                            y + rng.uniform(-0.35, 0.35) + 0.3 * k,
                            za + (zb - za) * t - sag_k * 4 * t * (1 - t)))
            smooth_curve_tube(f"WIRE_{i}_{k}", pts, 0.014, coll, wmat, bevel_res=1)


def make_string_lights(coll, y, z=7.3, x_left=-8.4, x_right=8.4, sag=1.0, n=17, seed=1):
    rng = random.Random(seed)
    wire = mat_simple("CITY_StringWire", (0.01, 0.01, 0.01), 0.0, 0.6)
    pts = []
    for j in range(15):
        t = j / 14.0
        pts.append((x_left + (x_right - x_left) * t, y, z - sag * 4 * t * (1 - t)))
    smooth_curve_tube(f"STRING_{seed}_Wire", pts, 0.018, coll, wire, bevel_res=1)
    cols = ["warm", "yellow", "orange", "pink", "cyan", "green"]
    for j in range(n):
        t = (j + 0.5) / n
        xx = x_left + (x_right - x_left) * t
        zz = z - sag * 4 * t * (1 - t) - 0.12
        m = neon(rng.choice(cols), rng.uniform(12.0, 22.0))
        sphere(f"STRING_{seed}_Bulb{j}", (xx, y + rng.uniform(-0.05, 0.05), zz), 0.065, coll, m, subdiv=1)


def make_banner(coll, name, y, z, text_body, bg_col, fg_col, width=6.4, height=1.15, font_file=BN):
    # banner across the street, readable by traffic coming up +Y (normal -Y)
    r, u, n = facade_axes((0, -1, 0))
    c = Vector((0, y, z))
    bg = mat_simple(f"BANNER_{name}", bg_col, 0.0, 0.65, emission=bg_col, estr=0.15)
    local_box(coll, name + "_Cloth", c, (r, u, n), (0, 0, 0), (width, height, 0.035), bg, bevel=0.02, rot_x=0.03)
    local_text(coll, name + "_Text", text_body, c, (r, u, n), (0, 0, 0.035), height * 0.66, neon(fg_col, 9.0),
               font_file=font_file, extrude=0.01, spacing=1.02)
    for sx in (-width / 2, width / 2):
        pts = [(sx, y, z + height / 2 + 0.05), (sx + (0.9 if sx > 0 else -0.9), y, z + height / 2 + 1.2)]
        curve_tube(name + "_Rope", pts, 0.015, coll, mat_simple("CITY_Rope", (0.12, 0.10, 0.07), 0.0, 0.8), bevel_res=1)


def make_barricade(coll, name, x, y, yaw=0.0, z=0.0, lamp=True):
    orange = mat_simple("PROP_BarricadeOrange", (0.85, 0.22, 0.015), 0.0, 0.45, coat=0.3)
    white = mat_simple("PROP_BarricadeWhite", (0.72, 0.72, 0.70), 0.0, 0.42)
    metal = mat_simple("CITY_PoleMetal", (0.035, 0.038, 0.042), 0.85, 0.34)
    rot = (0, 0, yaw)
    box(name + "_Plank", (x, y, z + 0.84), (1.9, 0.07, 0.30), coll, orange, bevel=0.025, rot=rot)
    for k in range(3):
        off = -0.62 + k * 0.62
        dx = off * math.cos(yaw); dy = off * math.sin(yaw)
        box(name + "_Stripe", (x + dx, y + dy - 0.04 * math.cos(yaw), z + 0.84), (0.26, 0.015, 0.31), coll, white, rot=rot)
    for sx in (-0.82, 0.82):
        dx = sx * math.cos(yaw); dy = sx * math.sin(yaw)
        box(name + "_LegA", (x + dx, y + dy, z + 0.45), (0.08, 0.78, 0.92), coll, metal, bevel=0.02, rot=(0, 0, yaw))
        box(name + "_LegB", (x + dx, y + dy, z + 0.07), (0.12, 0.95, 0.12), coll, metal, bevel=0.02, rot=(0, 0, yaw))
    if lamp:
        m = neon("yellow", 28.0)
        cyl(name + "_Beacon", (x - 0.72 * math.cos(yaw), y - 0.72 * math.sin(yaw), z + 1.12), 0.075, 0.14, coll, m, vertices=12)


def make_cone(coll, name, x, y, z=0.0):
    orange = mat_simple("PROP_ConeOrange", (0.9, 0.20, 0.02), 0.0, 0.5)
    white = mat_simple("PROP_ConeWhite", (0.8, 0.8, 0.78), 0.0, 0.45)
    cyl(name + "_Base", (x, y, z + 0.03), 0.23, 0.06, coll, orange, vertices=16)
    cyl(name + "_Cone", (x, y, z + 0.36), 0.16, 0.62, coll, orange, vertices=16, radius2=0.03)
    cyl(name + "_Band", (x, y, z + 0.37), 0.125, 0.12, coll, white, vertices=16, radius2=0.10)


def traffic_light(coll, name, x, y, facing_yaw=0.0, state="red", z=0.0):
    metal = mat_simple("CITY_PoleMetal", (0.035, 0.038, 0.042), 0.85, 0.34)
    cyl(name + "_Pole", (x, y, z + 2.4), 0.075, 4.8, coll, metal, vertices=12)
    box(name + "_Head", (x, y, z + 4.6), (0.36, 0.25, 0.92), coll, mat_simple("PROP_SignalBox", (0.018, 0.018, 0.02), 0.2, 0.45), bevel=0.04, rot=(0, 0, facing_yaw))
    cols = {"red": (1.0, 0.03, 0.02), "amber": (1.0, 0.55, 0.03), "green": (0.05, 1.0, 0.35)}
    for i, key in enumerate(("red", "amber", "green")):
        on = (key == state)
        em = neon(key, 22.0 if on else 0.25)
        dx = 0.14 * math.sin(facing_yaw); dy = -0.14 * math.cos(facing_yaw)
        sphere(f"{name}_{key}", (x - dx, y - dy, z + 4.90 - i * 0.28), 0.095, coll, em, subdiv=2, scale=(1, 0.45, 1))
        if on:
            c = cols[key]
            ld = bpy.data.lights.new(f"{name}_{key}_L", 'POINT'); ld.energy = 40.0; ld.color = c; ld.shadow_soft_size = 0.15
            lo = bpy.data.objects.new(f"{name}_{key}_L", ld); coll.objects.link(lo); lo.location = (x - dx * 2.2, y - dy * 2.2, z + 4.90 - i * 0.28)


# ---------------------------------------------------------------------------
# Roadside stalls and props
# ---------------------------------------------------------------------------

def build_stall(coll, name, x, y, yaw=0.0, palette="red", fruit=True, lamp_energy=90.0, crash=False):
    """Indian roadside chai / fruit stall. Front faces local +X before yaw."""
    before = set(bpy.data.objects)
    root = empty(name + "_Root", (x, y, 0), coll, size=0.4)
    root.rotation_euler = (0, 0, yaw)
    wood = mat_simple("PROP_Wood", (0.21, 0.12, 0.06), 0.0, 0.68)
    wood_d = mat_simple("PROP_WoodDark", (0.09, 0.055, 0.03), 0.0, 0.72)
    steel = mat_simple("PROP_Steel", (0.45, 0.46, 0.48), 0.95, 0.32)
    tarp_col = {"red": (0.42, 0.035, 0.03), "blue": (0.03, 0.10, 0.36), "green": (0.04, 0.24, 0.12), "orange": (0.55, 0.23, 0.02)}[palette]
    tarp = mat_simple(f"PROP_Tarp_{palette}", tarp_col, 0.0, 0.52, coat=0.25, coat_rough=0.2)
    tarp2 = mat_simple(f"PROP_TarpStripe_{palette}", (0.62, 0.55, 0.36), 0.0, 0.62)
    def lb(n, loc, size, mat, bevel=0.0, rot=(0, 0, 0), parent=root):
        return box(n, loc, size, coll, mat, bevel=bevel, rot=rot, parent=parent)
    # canopy
    lb(name + "_Canopy", (0, 0, 2.45), (3.1, 2.5, 0.07), tarp, bevel=0.025, rot=(0.0, -0.12, 0.0))
    lb(name + "_CanopyStripeA", (-0.5, 0, 2.53), (0.42, 2.52, 0.04), tarp2, rot=(0.0, -0.12, 0.0))
    lb(name + "_CanopyStripeB", (0.55, 0, 2.49), (0.30, 2.52, 0.04), tarp2, rot=(0.0, -0.12, 0.0))
    for sx in (-1.42, 1.42):
        for sy in (-1.12, 1.12):
            lb(name + "_Pole", (sx, sy, 1.25), (0.06, 0.06, 2.55), steel, bevel=0.012)
    # counter and cloth skirt
    lb(name + "_Counter", (0.35, 0, 0.90), (1.0, 2.15, 0.10), wood, bevel=0.025)
    lb(name + "_CounterFront", (0.84, 0, 0.55), (0.05, 2.1, 0.70), tarp)
    lb(name + "_CounterSide", (0.35, 1.05, 0.55), (0.95, 0.05, 0.70), wood_d)
    for sy in (-0.85, 0.0, 0.85):
        lb(name + "_CounterLeg", (0.50, sy, 0.42), (0.60, 0.07, 0.85), wood_d)
    # stove + kettle + glasses
    lb(name + "_Stove", (0.30, -0.45, 1.02), (0.55, 0.50, 0.22), mat_simple("PROP_Stove", (0.03, 0.03, 0.032), 0.5, 0.5), bevel=0.05)
    cyl(name + "_Kettle", (0.30, -0.45, 1.24), 0.15, 0.24, coll, steel, vertices=16, parent=root, bevel=0.02)
    cyl(name + "_KettleLid", (0.30, -0.45, 1.38), 0.10, 0.05, coll, steel, vertices=16, parent=root)
    for k in range(4):
        cyl(name + "_Glass", (0.26 + 0.04 * (k % 2), 0.05 + 0.14 * k, 1.03), 0.038, 0.075, coll,
            mat_simple("PROP_ChaiGlass", (0.35, 0.25, 0.16), 0.0, 0.15, coat=1.0), vertices=10, parent=root)
    # jars / snack boxes
    for k in range(3):
        cyl(name + "_Jar", (0.38, 0.25 + 0.22 * k, 1.13), 0.085, 0.26, coll,
            mat_simple(f"PROP_Jar{k}", [(0.35, 0.20, 0.05), (0.4, 0.08, 0.03), (0.18, 0.3, 0.08)][k], 0.0, 0.18, coat=0.8, coat_rough=0.05),
            vertices=12, parent=root)
    # crates stacked at the back/sides
    crate_pos = [(-0.55, -1.35, 0.32), (-0.55, 1.45, 0.32), (0.10, 1.58, 0.32), (-0.55, -1.35, 0.86), (0.65, 1.62, 0.30)]
    crate_m = mat_simple("PROP_Crate", (0.26, 0.17, 0.075), 0.0, 0.75)
    bt = 0.045
    for ci, (cx, cy, cz) in enumerate(crate_pos):
        if crash or ci < 3:
            s = (0.72, 0.60, 0.48)
            lb(f"{name}_Crate{ci}_Base", (cx, cy, cz - s[2] / 2 + 0.03), (s[0], s[1], 0.05), crate_m)
            for ex in (-1, 1):
                for ey in (-1, 1):
                    lb(f"{name}_Crate{ci}_Post", (cx + ex * (s[0] / 2 - bt / 2), cy + ey * (s[1] / 2 - bt / 2), cz), (bt, bt, s[2]), crate_m)
            for ex in (-1, 1):
                for ez in (-1, 1):
                    lb(f"{name}_Crate{ci}_RailX", (cx + ex * (s[0] / 2 - bt / 2), cy, cz + ez * (s[2] / 2 - bt / 2)), (bt, s[1], bt), crate_m)
                    lb(f"{name}_Crate{ci}_RailY", (cx, cy + ex * (s[1] / 2 - bt / 2), cz + ez * (s[2] / 2 - bt / 2)), (s[0], bt, bt), crate_m)
    # fruit piles / baskets
    if fruit:
        fruit_cols = [(0.95, 0.38, 0.02), (0.72, 0.04, 0.03), (0.80, 0.62, 0.04), (0.20, 0.45, 0.06), (0.95, 0.55, 0.05)]
        f_objs = []
        for bi, (bx, by, bz) in enumerate([(0.10, -0.92, 1.02), (0.12, 0.62, 1.02), (0.14, 0.86, 1.02)]):
            f_objs.append(torus(name + f"_Basket{bi}", (bx, by, bz), 0.25, 0.055, coll, mat_simple("PROP_Basket", (0.24, 0.15, 0.06), 0.0, 0.7), major_seg=20, minor_seg=6, parent=root))
            f_objs.append(cyl(name + f"_BasketFill{bi}", (bx, by, bz + 0.03), 0.24, 0.08, coll, mat_simple("PROP_BasketDark", (0.11, 0.07, 0.03), 0.0, 0.8), vertices=16, parent=root))
            fm = mat_simple(f"PROP_Fruit{bi}", fruit_cols[bi % len(fruit_cols)], 0.0, 0.30, coat=0.45, coat_rough=0.2)
            rr = random.Random(100 + bi)
            for k in range(11):
                ang = rr.uniform(0, 6.28); rad = rr.uniform(0.0, 0.19)
                f_objs.append(sphere(name + f"_Fruit{bi}_{k}", (bx + rad * math.cos(ang), by + rad * math.sin(ang), bz + 0.10 + rr.uniform(0.0, 0.07)), 0.052, coll, fm, subdiv=1, parent=root))
        # hanging fruit bundle
        for k in range(4):
            sphere(name + "_HangFruit", (1.05, -1.15 + k * 0.12, 2.05 + 0.03 * (k % 2)), 0.07, coll, mat_simple("PROP_FruitYellow", (0.85, 0.65, 0.05), 0.0, 0.35), subdiv=1, parent=root)
    # bulb
    bulb = sphere(name + "_Bulb", (0.45, 0.0, 2.20), 0.07, coll, neon("warm", 28.0), subdiv=1, parent=root)
    if lamp_energy > 0:
        ld = bpy.data.lights.new(name + "_BulbLight", 'POINT'); ld.energy = lamp_energy; ld.color = (1.0, 0.60, 0.30); ld.shadow_soft_size = 0.12
        lo = bpy.data.objects.new(name + "_BulbLight", ld); coll.objects.link(lo); lo.parent = root; lo.location = (0.45, 0.0, 2.08)
    _join_new_meshes(before, name + "_Geo")
    return root


def build_props(coll):
    # chai stall near the hero intro, on the right sidewalk, facing the street
    build_stall(coll, "STALL_CHAI", 6.55, 11.6, yaw=math.radians(180), palette="red", fruit=True, lamp_energy=110.0)
    # crash stall: sticks slightly into the road on the left; rival SUV hits it
    build_stall(coll, "STALL_CRASH", R.STALL_X - 0.75, R.STALL_Y, yaw=math.radians(0), palette="blue", fruit=True, lamp_energy=70.0, crash=True)
    # another warm stall further up the street
    build_stall(coll, "STALL_MASALA", -6.55, 52.0, yaw=0.0, palette="orange", fruit=True, lamp_energy=80.0)
    build_stall(coll, "STALL_LASSI", 6.55, 40.0, yaw=math.radians(180), palette="green", fruit=False, lamp_energy=70.0)
    # street lamps along the main street
    for i, yy in enumerate((-16, 6, 28, 50, 72, 90)):
        side = -1 if i % 2 == 0 else 1
        make_street_lamp(coll, f"LAMP_MAIN_{i}", side * 6.25, yy, base_z=0.0, side=side, height=7.3,
                         color=("warm" if i % 3 != 1 else "cool"), energy=520.0)
    # wires, string lights and banners
    make_wires(coll, [-10, 14, 36, 58, 82], seed=11)
    make_string_lights(coll, 18.5, z=7.25, seed=21)
    make_string_lights(coll, 43.0, z=7.45, seed=22)
    make_string_lights(coll, 66.5, z=7.20, seed=23)
    make_banner(coll, "BANNER_MASALA", 32.0, 6.55, "DIL SE DHAMAKA", (0.28, 0.02, 0.12), "yellow", 6.8, 1.05)
    make_banner(coll, "BANNER_CHASE", 57.0, 6.65, "MASALA  •  THE CHASE", (0.02, 0.04, 0.19), "cyan", 7.4, 1.1)
    # traffic lights at the junction
    traffic_light(coll, "SIGNAL_A", -6.2, 103.5, facing_yaw=0.0, state="red")
    traffic_light(coll, "SIGNAL_B", 6.2, 110.0, facing_yaw=0.0, state="red")
    traffic_light(coll, "SIGNAL_C", -15.0, 125.0, facing_yaw=math.pi / 2, state="green")
    # barricades near ramp entry + hazard markers around crash point
    for i, (bx, by, yaw) in enumerate([(3.3, 93.2, 0.1), (4.2, 96.0, -0.25), (4.8, 99.0, 0.15), (6.6, 101.2, 0.8)]):
        make_barricade(coll, f"BARR_RAMP_{i}", bx, by, yaw=yaw)
    for i, (cx, cy) in enumerate([(3.3, 101.0), (4.0, 102.6), (5.0, 100.0), (2.6, 104.0), (6.2, 98.0)]):
        make_cone(coll, f"CONE_{i}", cx, cy)
    for i, (bx, by, yaw, z) in enumerate([(-1.6, 111.0, 0.15, 0.0), (-2.8, 108.5, -0.1, 0.0), (-0.6, 114.0, 0.2, 0.0)]):
        make_barricade(coll, f"BARR_CRASH_{i}", bx, by, yaw=yaw, z=z)
    # hazard chevron boards on outer ramp barrier near crash point (visible to police SUV)
    chev_orange = mat_simple("PROP_ChevronOrange", (0.9, 0.28, 0.015), 0.0, 0.4, emission=(1.0, 0.25, 0.02), estr=0.35)
    chev_black = mat_simple("PROP_ChevronBlack", (0.015, 0.015, 0.015), 0.0, 0.45)
    for k in range(7):
        # sample outer ramp barrier near s 0.10 .. 0.34
        s = 0.08 + k * 0.04
        x, y, z = R.ramp_center(s)
        tx, ty = R.ramp_tangent(s)
        rx, ry = ty, -tx
        bx = x + rx * (R.DECK_HALF - 0.05); by = y + ry * (R.DECK_HALF - 0.05)
        yaw = math.atan2(ty, tx)
        b = box(f"PROP_Chevron_{k}", (bx, by, z + 0.72), (1.1, 0.08, 0.34), coll, chev_orange if k % 2 == 0 else chev_black,
                bevel=0.02, rot=(0, 0, yaw))
    # bus stop / auto stand sign near intersection
    make_hoarding_stand(coll, "AUTO_STAND", (7.3, 84.0), (-1, 0, 0), 2.6, 1.0, "रिक्शा", "AUTO", "yellow")


def make_hoarding_stand(coll, name, front_xy, normal, width, height, title, subtitle, accent="yellow", z_center=2.7, poles=True):
    r, u, n = facade_axes(normal)
    c = Vector((front_xy[0], front_xy[1], z_center))
    ax = (r, u, n)
    dark = mat_simple("CITY_StandBoard", (0.025, 0.025, 0.03), 0.3, 0.35)
    local_box(coll, name + "_Board", c, ax, (0, 0, 0), (width, height, 0.12), dark, bevel=0.04)
    nm = neon(accent, 14.0)
    local_text(coll, name + "_Title", title, c, ax, (0, 0.10, 0.075), height * 0.46, nm, font_file=DEV, extrude=0.012, offset=0.003)
    local_text(coll, name + "_Sub", subtitle, c, ax, (0, -0.25, 0.075), height * 0.22, neon("white", 10.0), font_file=BN, extrude=0.008)
    if poles:
        metal = mat_simple("CITY_PoleMetal", (0.035, 0.038, 0.042), 0.85, 0.34)
        for sx in (-width * 0.38, width * 0.38):
            p = local_pos(c, r, u, n, sx, -z_center / 2 - height / 2, -0.07)
            cyl(name + "_Post", p, 0.055, z_center + height / 2, coll, metal, vertices=10)


# ---------------------------------------------------------------------------
# Flyover
# ---------------------------------------------------------------------------

def _ribbon_solid(name, sections, width, height, z_off, coll, mat, offset_lat=0.0, start_k=0, end_k=None):
    """Build a solid ribbon strip following cross-sections (center, right).
    section: (cx, cy, z, rx, ry, tx, ty). Lateral offset from centerline, width across, height up."""
    end_k = len(sections) if end_k is None else end_k
    verts = []; faces = []
    for i in range(start_k, end_k):
        cx, cy, z, rx, ry, tx, ty = sections[i]
        for lat in (offset_lat - width / 2, offset_lat + width / 2):
            wx = cx + rx * lat; wy = cy + ry * lat
            verts.append((wx, wy, z + z_off))
            verts.append((wx, wy, z + z_off + height))
    for i in range(end_k - start_k - 1):
        a = i * 4; b = (i + 1) * 4
        # top, bottom, left, right
        faces.append((a + 1, a + 3, b + 3, b + 1))
        faces.append((a + 2, a, b, b + 2))
        faces.append((a, a + 1, b + 1, b))
        faces.append((a + 3, a + 2, b + 2, b + 3))
    # end caps
    a = 0; b = (end_k - start_k - 1) * 4
    faces.append((a, a + 2, a + 3, a + 1))
    faces.append((b, b + 1, b + 3, b + 2))
    return mesh_from_verts(name, verts, faces, coll, mat)


def _ribbon_top(name, sections, half, z_off, coll, mat, start_k=0, end_k=None):
    end_k = len(sections) if end_k is None else end_k
    verts = []; faces = []
    for i in range(start_k, end_k):
        cx, cy, z, rx, ry, tx, ty = sections[i]
        verts.append((cx - rx * half, cy - ry * half, z + z_off))
        verts.append((cx + rx * half, cy + ry * half, z + z_off))
    for i in range(end_k - start_k - 1):
        a = i * 2; b = (i + 1) * 2
        faces.append((a, a + 1, b + 1, b))
    return mesh_from_verts(name, verts, faces, coll, mat)


def flyover_sections():
    secs = []
    # ramp: sample s from 0 to 1
    n_ramp = 44
    for i in range(n_ramp + 1):
        s = i / n_ramp
        x, y, z = R.ramp_center(s)
        tx, ty = R.ramp_tangent(s)
        secs.append((x, y, z, ty, -tx, tx, ty))
    # straight deck from x=24 to DECK_END_X
    n_str = 64
    for i in range(1, n_str + 1):
        x = R.DECK_START_X + (R.DECK_END_X - R.DECK_START_X) * i / n_str
        secs.append((x, R.RAMP_Y + R.RAMP_R, R.DECK_Z, 0.0, -1.0, 1.0, 0.0))
    return secs


def build_flyover(coll):
    secs = flyover_sections()
    wet = mat_wet_road()
    conc = mat_concrete("FLY_Concrete", (0.22, 0.21, 0.205), rough=0.58, bump=0.3, scale=3.5)
    barrier = mat_concrete("FLY_Barrier", (0.32, 0.31, 0.29), rough=0.55, bump=0.22, scale=4.0)
    metal = mat_simple("CITY_PoleMetal", (0.035, 0.038, 0.042), 0.85, 0.34)
    # top asphalt surface
    _ribbon_top("FLY_DeckTop", secs, R.DECK_HALF, 0.035, coll, wet)
    # deck slab (underside + sides)
    _ribbon_solid("FLY_DeckSlab", secs, 2 * R.DECK_HALF, 0.62, -0.62, coll, conc)
    # barriers on both sides, leave a small opening at ramp landing for geometry simplicity
    n_ramp = 44
    for side, label in ((-1, "L"), (1, "R")):
        lat = side * (R.DECK_HALF - 0.14)
        _ribbon_solid(f"FLY_Barrier_{label}_Ramp", secs, 0.28, 0.92, 0.02, coll, barrier, offset_lat=lat, start_k=1, end_k=n_ramp + 1)
        _ribbon_solid(f"FLY_Barrier_{label}_Straight", secs, 0.28, 0.92, 0.02, coll, barrier, offset_lat=lat, start_k=n_ramp, end_k=len(secs))
        # handrail tube along the barrier top
        pts = []
        for i in range(1, len(secs)):
            cx, cy, z, rx, ry, tx, ty = secs[i]
            pts.append((cx + rx * (lat + side * 0.02), cy + ry * (lat + side * 0.02), z + 1.07))
        p = curve_tube(f"FLY_Handrail_{label}", pts, 0.035, coll, metal, bevel_res=1)
        # hazard reflector plates near ramp entry
        for i in range(2, 13):
            if i % 2 == 0:
                cx, cy, z, rx, ry, tx, ty = secs[i]
                px = cx + rx * (lat - side * 0.17); py = cy + ry * (lat - side * 0.17)
                yaw = math.atan2(ty, tx)
                box(f"FLY_Reflector_{label}_{i}", (px, py, z + 0.63), (0.34, 0.04, 0.22), coll,
                    mat_emit("FLY_ReflectorAmber", (1.0, 0.42, 0.04), 2.5), bevel=0.02, rot=(0, 0, yaw))
    # lane markings on deck: dashed centre line along straight + ramp
    ymark = mat_simple("CITY_LineYellow", (0.62, 0.48, 0.08), 0.0, 0.35, emission=(0.8, 0.55, 0.1), estr=0.05)
    for k in range(78):
        # straight deck
        x = 27.0 + k * 3.0
        if x > R.DECK_END_X - 2:
            break
        box("FLY_Dash", (x, R.RAMP_Y + R.RAMP_R, R.DECK_Z + 0.050), (1.5, 0.13, 0.010), coll, ymark)
    # dashes around ramp
    for k in range(9):
        s = 0.08 + k * 0.105
        x, y, z = R.ramp_center(s); tx, ty = R.ramp_tangent(s)
        box("FLY_DashRamp", (x, y, z + 0.055), (0.13, 1.3, 0.010), coll, ymark, rot=(0, 0, R.yaw_from_dir(tx, ty)))
    # solid edge lines (thin strips)
    for side in (-1, 1):
        _ribbon_solid(f"FLY_EdgeLine_{side}", secs, 0.11, 0.010, 0.042, coll,
                      mat_simple("CITY_LineWhite", (0.62, 0.64, 0.66), 0.0, 0.38),
                      offset_lat=side * (R.DECK_HALF - 0.62), start_k=2, end_k=len(secs) - 1)
    # pillars: straight flyover and ramp supports
    for k, x in enumerate(range(40, 252, 20)):
        box(f"FLY_Pillar_{k}", (x, R.RAMP_Y + R.RAMP_R, (R.DECK_Z - 0.70) / 2), (1.5, 2.6, R.DECK_Z - 0.70), coll, conc, bevel=0.08)
        box(f"FLY_PillarCap_{k}", (x, R.RAMP_Y + R.RAMP_R, R.DECK_Z - 0.85), (3.2, 3.4, 0.42), coll, conc, bevel=0.08)
    for k, s in enumerate((0.30, 0.55, 0.80, 0.97)):
        x, y, z = R.ramp_center(s)
        top = z - 0.62
        hh = max(0.4, top)
        # pillars stay outside driving line? they are below the deck center, fine
        box(f"FLY_RampPillar_{k}", (x, y, top / 2), (1.3, 1.3, top), coll, conc, bevel=0.08)
        box(f"FLY_RampPillarCap_{k}", (x, y, top - 0.18), (2.8, 2.8, 0.36), coll, conc, bevel=0.07)
    # street lamps on flyover
    for i, x in enumerate(range(46, 250, 24)):
        side = 1 if i % 2 == 0 else -1
        yy = R.RAMP_Y + R.RAMP_R + side * (R.DECK_HALF - 0.35)
        make_street_lamp(coll, f"LAMP_FLY_{i}", x, yy, base_z=R.DECK_Z, side=side, arm_len=2.0, height=5.6,
                         color=("warm" if i % 3 == 0 else "cool"), energy=560.0, aim_at=(x, R.RAMP_Y + R.RAMP_R, R.DECK_Z))
    # ramp entry lamps
    for i, (xx, yy) in enumerate([(-5.2, 96.0), (2.8, 97.5)]):
        make_street_lamp(coll, f"LAMP_RAMP_{i}", xx, yy, base_z=0.0, side=(-1 if xx < 0 else 1), arm_len=1.8, height=6.8,
                         color="warm", energy=480.0, aim_at=(0.5, 100.0, 0.0))
    # overhead gantry sign on flyover
    make_hoarding_stand(coll, "FLY_GANTRY", (80.0, R.RAMP_Y + R.RAMP_R), (-1, 0, 0), 5.6, 1.7,
                        "फ्लाईओवर", "CITY FLYOVER  •  EAST", "cyan", z_center=R.DECK_Z + 4.9, poles=False)
    for yy in (R.RAMP_Y + R.RAMP_R - 4.25, R.RAMP_Y + R.RAMP_R + 4.25):
        box("FLY_GantryPost", (80.0, yy, R.DECK_Z + 2.4), (0.16, 0.16, 4.8), coll, metal, bevel=0.03)
    # weaving small ramp for the background motorcycle jump (on the far edge of the deck, x ~ 70)
    # built later in fx based on hero location; leave static ramp visible here near x=64
    ramp_mat = mat_simple("PROP_JumpRamp", (0.025, 0.025, 0.03), 0.2, 0.72)
    jy = R.RAMP_Y + R.RAMP_R
    box("FLY_JumpRamp", (72.5, jy + 2.75, R.DECK_Z + 0.35), (3.0, 1.4, 0.10), coll, ramp_mat, bevel=0.03, rot=(0, -0.30, 0))
    for k in range(3):
        box("FLY_JumpRampLeg", (71.6 + k * 0.85, jy + 2.2 + k * 0.55, R.DECK_Z + 0.15 + k * 0.12), (0.08, 1.2, 0.35 + k * 0.25), coll, ramp_mat)


def build_city(coll):
    build_ground(coll)
    build_buildings(coll)
    build_skyline(coll)
    build_flyover(coll)
    build_props(coll)
