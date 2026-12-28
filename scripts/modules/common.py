"""Shared Blender helpers for the MASALA production."""
import bpy
import bmesh
import math
import random
import os
from mathutils import Vector, Matrix, Euler

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ASSETS = os.path.join(ROOT, "assets")

# ---------------------------------------------------------------------------
# Collections / objects
# ---------------------------------------------------------------------------

def get_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def move_to_coll(obj, coll):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)
    return obj


def link_obj(obj, coll):
    coll.objects.link(obj)
    return obj


def rot_from_axes(right, up, normal):
    """Euler rotation whose local X/Y/Z map to the given world axes."""
    m = Matrix((right, up, normal)).transposed()
    return m.to_euler()


def look_at_euler(src, dst, roll=0.0):
    d = Vector(dst) - Vector(src)
    q = d.to_track_quat('-Z', 'Y')
    if roll:
        q = q @ Euler((0, 0, roll)).to_quaternion()
    return q.to_euler()


# ---------------------------------------------------------------------------
# Primitive builders (bmesh-based for speed)
# ---------------------------------------------------------------------------

def _finish_bm(name, bm, coll, mat=None, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat is not None:
        if isinstance(mat, (list, tuple)):
            for m in mat:
                me.materials.append(m)
        else:
            me.materials.append(mat)
    return ob


def box(name, loc, size, coll, mat=None, bevel=0.0, seg=2, rot=(0, 0, 0), smooth=False, parent=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0:
        bevel = min(bevel, min(size) * 0.49)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=seg,
                        affect='EDGES', profile=0.5, clamp_overlap=True)
    ob = _finish_bm(name, bm, coll, mat, smooth or bevel > 0)
    ob.location = loc
    ob.rotation_euler = rot
    if parent is not None:
        ob.parent = parent
    return ob


def cyl(name, loc, radius, depth, coll, mat=None, vertices=24, rot=(0, 0, 0), radius2=None, cap=True, smooth=True, parent=None, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=vertices,
                          radius1=radius, radius2=(radius if radius2 is None else radius2), depth=depth)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect='EDGES', profile=0.5, clamp_overlap=True)
    ob = _finish_bm(name, bm, coll, mat, smooth)
    ob.location = loc
    ob.rotation_euler = rot
    if parent is not None:
        ob.parent = parent
    return ob


def sphere(name, loc, radius, coll, mat=None, subdiv=2, scale=(1, 1, 1), parent=None, smooth=True, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
    ob = _finish_bm(name, bm, coll, mat, smooth)
    ob.location = loc
    ob.rotation_euler = rot
    if parent is not None:
        ob.parent = parent
    return ob


def uv_sphere(name, loc, radius, coll, mat=None, seg=24, rings=12, scale=(1, 1, 1), parent=None, rot=(0, 0, 0), smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=radius)
    bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
    ob = _finish_bm(name, bm, coll, mat, smooth)
    ob.location = loc
    ob.rotation_euler = rot
    if parent is not None:
        ob.parent = parent
    return ob


def torus(name, loc, major, minor, coll, mat=None, rot=(0, 0, 0), major_seg=32, minor_seg=10, parent=None, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
                                     major_segments=major_seg, minor_segments=minor_seg,
                                     location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    ob.scale = scale
    for p in ob.data.polygons:
        p.use_smooth = True
    move_to_coll(ob, coll)
    if mat is not None:
        ob.data.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def empty(name, loc, coll, parent=None, size=0.3):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size = size
    ob.empty_display_type = 'PLAIN_AXES'
    coll.objects.link(ob)
    ob.location = loc
    if parent is not None:
        ob.parent = parent
    return ob


def curve_tube(name, points, radius, coll, mat=None, resolution=2, bevel_res=2, parent=None, cyclic=False):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius
    cu.bevel_resolution = bevel_res
    cu.resolution_u = resolution
    sp = cu.splines.new('POLY')
    sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (p[0], p[1], p[2], 1.0)
    sp.use_cyclic_u = cyclic
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    if mat is not None:
        cu.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def smooth_curve_tube(name, points, radius, coll, mat=None, bevel_res=2, parent=None, cyclic=False):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius
    cu.bevel_resolution = bevel_res
    cu.resolution_u = 6
    sp = cu.splines.new('NURBS')
    sp.points.add(len(points) - 1)
    for i, p in enumerate(points):
        sp.points[i].co = (p[0], p[1], p[2], 1.0)
    sp.use_endpoint_u = True
    sp.order_u = min(4, len(points))
    sp.use_cyclic_u = cyclic
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    if mat is not None:
        cu.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def mesh_from_verts(name, verts, faces, coll, mat=None, smooth=False, parent=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat is not None:
        if isinstance(mat, (list, tuple)):
            for m in mat:
                me.materials.append(m)
        else:
            me.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def join_objects(objs, name=None):
    """Join objects (keeping material slots) and return the resulting object."""
    objs = [o for o in objs if o is not None]
    if not objs:
        return None
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.object
    if name:
        ob.name = name
    return ob


def duplicate_linked(ob, name, loc=(0, 0, 0), rot=(0, 0, 0), coll=None, parent=None, scale=None):
    nb = bpy.data.objects.new(name, ob.data)
    (coll or ob.users_collection[0]).objects.link(nb)
    nb.location = loc
    nb.rotation_euler = rot
    if scale is not None:
        nb.scale = scale
    if parent is not None:
        nb.parent = parent
    return nb


# ---------------------------------------------------------------------------
# Fonts / text
# ---------------------------------------------------------------------------

_FONTS = {}

def font(filename):
    if filename in _FONTS:
        return _FONTS[filename]
    path = os.path.join(ASSETS, "fonts", filename)
    f = bpy.data.fonts.load(path) if os.path.exists(path) else None
    _FONTS[filename] = f
    return f


def text(name, body, loc, size, coll, mat=None, font_file="BebasNeue.ttf", extrude=0.012,
         align_x='CENTER', align_y='CENTER', right=(1, 0, 0), up=(0, 1, 0), normal=(0, 0, 1),
         spacing=1.0, line_spacing=1.0, bevel=0.0, parent=None, offset=0.0, shear=0.0):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    f = font(font_file)
    if f is not None:
        cu.font = f
    cu.size = size
    cu.extrude = extrude
    cu.align_x = align_x
    cu.align_y = align_y
    cu.space_character = spacing
    cu.space_line = line_spacing
    cu.bevel_depth = bevel
    cu.offset = offset
    cu.shear = shear
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = rot_from_axes(Vector(right), Vector(up), Vector(normal))
    if mat is not None:
        cu.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

_MATS = {}


def _bsdf(mat):
    return mat.node_tree.nodes.get("Principled BSDF")


def _set(node, names, value):
    if isinstance(names, str):
        names = (names,)
    for n in names:
        if n in node.inputs:
            node.inputs[n].default_value = value
            return node.inputs[n]
    return None


def mat_simple(name, color, metallic=0.0, rough=0.5, coat=0.0, coat_rough=0.03,
               emission=None, estr=0.0, alpha=1.0, transmission=0.0, ior=1.45,
               spec=0.5, sheen=0.0):
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = _bsdf(m)
    _set(b, "Base Color", (*color[:3], 1.0))
    _set(b, "Metallic", metallic)
    _set(b, "Roughness", rough)
    _set(b, "Coat Weight", coat)
    _set(b, "Coat Roughness", coat_rough)
    _set(b, "Alpha", alpha)
    _set(b, "Transmission Weight", transmission)
    _set(b, "IOR", ior)
    _set(b, "Specular IOR Level", spec)
    _set(b, "Sheen Weight", sheen)
    if emission is not None:
        _set(b, ("Emission Color", "Emission"), (*emission[:3], 1.0))
        _set(b, "Emission Strength", estr)
    if alpha < 1.0:
        m.surface_render_method = 'DITHERED'
        m.use_transparency_overlap = True
        try:
            m.blend_method = 'HASHED'
        except Exception:
            pass
    _MATS[name] = m
    return m


def mat_emit(name, color, strength=10.0):
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (*color[:3], 1.0)
    em.inputs['Strength'].default_value = strength
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    _MATS[name] = m
    return m


def mat_glass(name, tint=(0.02, 0.035, 0.045), alpha=0.32, rough=0.03, coat=1.0):
    """Tinted automotive glass that still lets the interior read at low samples."""
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = _bsdf(m)
    _set(b, "Base Color", (*tint, 1.0))
    _set(b, "Metallic", 0.35)
    _set(b, "Roughness", rough)
    _set(b, "Coat Weight", coat)
    _set(b, "Coat Roughness", 0.015)
    _set(b, "IOR", 1.52)
    _set(b, "Alpha", alpha)
    m.surface_render_method = 'DITHERED'
    m.use_transparency_overlap = True
    try:
        m.blend_method = 'HASHED'
    except Exception:
        pass
    _MATS[name] = m
    return m


def mat_hero_paint():
    """Glossy obsidian black metallic with raindrop bump, dirt at the sills and micro scratches."""
    name = "HERO_Paint_ObsidianBlack"
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(m)
    _set(b, "Base Color", (0.0045, 0.005, 0.0065, 1.0))
    _set(b, "Metallic", 0.82)
    _set(b, "Roughness", 0.16)
    _set(b, "Coat Weight", 1.0)
    _set(b, "Coat Roughness", 0.022)
    _set(b, "Coat IOR", 1.5)
    # Rain beads + subtle orange-peel on the clearcoat
    tc = nt.nodes.new('ShaderNodeTexCoord')
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 260.0
    noise.inputs['Detail'].default_value = 2.0
    noise.inputs['Roughness'].default_value = 0.55
    nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.010
    bump.inputs['Distance'].default_value = 0.006
    nt.links.new(noise.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    _MATS[name] = m
    return m


def mat_hero_paint_dirty():
    """Lower-body/dirty variant of the black paint with road grime mixed in."""
    name = "HERO_Paint_DirtySills"
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(m)
    _set(b, "Metallic", 0.72)
    _set(b, "Coat Weight", 0.85)
    _set(b, "Coat Roughness", 0.07)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 14.0
    noise.inputs['Detail'].default_value = 6.0
    noise.inputs['Roughness'].default_value = 0.65
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.38
    ramp.color_ramp.elements[0].color = (0.008, 0.009, 0.011, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (0.105, 0.078, 0.052, 1.0)
    nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.35
    mr.inputs['From Max'].default_value = 0.8
    mr.inputs['To Min'].default_value = 0.20
    mr.inputs['To Max'].default_value = 0.58
    nt.links.new(noise.outputs['Fac'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], b.inputs['Roughness'])
    _MATS[name] = m
    return m


def mat_noise_emit(name, col_a, col_b, strength=6.0, scale=4.0, bump_strength=0.0):
    """Noise-coloured emissive (flames, hot metal, neon haze)."""
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = 4.0
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (*col_a, 1.0)
    ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[1].color = (*col_b, 1.0)
    nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
    em.inputs['Strength'].default_value = strength
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    _MATS[name] = m
    return m


def mat_wet_road():
    """Rain-soaked asphalt with puddles, aggregate bump and reflective micro-sheen."""
    name = "CITY_WetAsphalt"
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(m)
    _set(b, "Metallic", 0.0)
    _set(b, "Specular IOR Level", 0.65)
    _set(b, "Coat Weight", 0.85)
    _set(b, "Coat Roughness", 0.045)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mapping = nt.nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (1.0, 1.0, 1.0)
    nt.links.new(tc.outputs['Object'], mapping.inputs['Vector'])
    # aggregate / uneven tarmac
    n1 = nt.nodes.new('ShaderNodeTexNoise')
    n1.inputs['Scale'].default_value = 3.2
    n1.inputs['Detail'].default_value = 5.0
    n1.inputs['Roughness'].default_value = 0.62
    nt.links.new(mapping.outputs['Vector'], n1.inputs['Vector'])
    # puddle mask from large slow noise
    n2 = nt.nodes.new('ShaderNodeTexNoise')
    n2.inputs['Scale'].default_value = 0.28
    n2.inputs['Detail'].default_value = 2.0
    n2.inputs['Roughness'].default_value = 0.5
    nt.links.new(mapping.outputs['Vector'], n2.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.42
    ramp.color_ramp.elements[0].color = (0.012, 0.013, 0.016, 1.0)
    ramp.color_ramp.elements[1].position = 0.62
    ramp.color_ramp.elements[1].color = (0.030, 0.031, 0.036, 1.0)
    nt.links.new(n2.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    rr = nt.nodes.new('ShaderNodeValToRGB')
    rr.color_ramp.elements[0].position = 0.40
    rr.color_ramp.elements[0].color = (0.035, 0.035, 0.035, 1.0)
    rr.color_ramp.elements[1].position = 0.68
    rr.color_ramp.elements[1].color = (0.24, 0.24, 0.24, 1.0)
    nt.links.new(n2.outputs['Fac'], rr.inputs['Fac'])
    nt.links.new(rr.outputs['Color'], b.inputs['Roughness'])
    # puddle normal: flat where wet, bumpy where dry
    inv = nt.nodes.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 0.60
    nt.links.new(n2.outputs['Fac'], inv.inputs[1])
    cl = nt.nodes.new('ShaderNodeClamp')
    nt.links.new(inv.outputs[0], cl.inputs['Value'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.38
    bump.inputs['Distance'].default_value = 0.025
    nt.links.new(n1.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(cl.outputs[0], bump.inputs['Strength'])
    nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    _MATS[name] = m
    return m


def mat_concrete(name="CITY_Concrete", color=(0.18, 0.18, 0.19), rough=0.62, bump=0.25, scale=5.0):
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = _bsdf(m)
    _set(b, "Roughness", rough)
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = 5.0
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.32
    ramp.color_ramp.elements[0].color = (color[0] * 0.55, color[1] * 0.55, color[2] * 0.55, 1)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (color[0] * 1.25, color[1] * 1.25, color[2] * 1.25, 1)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], b.inputs['Base Color'])
    bmp = nt.nodes.new('ShaderNodeBump')
    bmp.inputs['Strength'].default_value = bump
    bmp.inputs['Distance'].default_value = 0.03
    nt.links.new(noise.outputs['Fac'], bmp.inputs['Height'])
    nt.links.new(bmp.outputs['Normal'], b.inputs['Normal'])
    _MATS[name] = m
    return m


def mat_noise_transparent(name, color, alpha=0.35, rough=0.35, emission=None, estr=0.0,
                          scale=3.0, detail=4.0, falloff=0.5, transparent_only=False, bump=0.0):
    """Volumetric-looking smoke/fog/steam: noise-driven alpha over glossy or emissive shading."""
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = detail
    noise.inputs['Roughness'].default_value = 0.6
    nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = max(0.0, falloff - 0.18)
    ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = min(1.0, falloff + 0.22)
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    trans = nt.nodes.new('ShaderNodeBsdfTransparent')
    if transparent_only:
        surf = nt.nodes.new('ShaderNodeBsdfDiffuse')
        _set(surf, "Color", (*color, 1.0))
        _set(surf, "Roughness", rough)
    else:
        surf = nt.nodes.new('ShaderNodeBsdfPrincipled')
        _set(surf, "Base Color", (*color, 1.0))
        _set(surf, "Roughness", rough)
        _set(surf, "Specular IOR Level", 0.25)
        if emission is not None:
            _set(surf, ("Emission Color", "Emission"), (*emission, 1.0))
            _set(surf, "Emission Strength", estr)
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.35
    inv = nt.nodes.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs['Facing'], inv.inputs[1])
    cl = nt.nodes.new('ShaderNodeClamp')
    nt.links.new(inv.outputs[0], cl.inputs['Value'])
    mul = nt.nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    nt.links.new(ramp.outputs['Color'], mul.inputs[0])
    nt.links.new(cl.outputs[0], mul.inputs[1])
    mul2 = nt.nodes.new('ShaderNodeMath')
    mul2.operation = 'MULTIPLY'
    mul2.inputs[1].default_value = alpha
    nt.links.new(mul.outputs[0], mul2.inputs[0])
    mix = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(mul2.outputs[0], mix.inputs['Fac'])
    nt.links.new(trans.outputs[0], mix.inputs[1])
    nt.links.new(surf.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    m.surface_render_method = 'DITHERED'
    m.use_transparency_overlap = True
    _MATS[name] = m
    return m


def mat_fire_volume(name="FX_FireVolume", color_hot=(1.0, 0.72, 0.22), color_cool=(1.0, 0.12, 0.01),
                    strength=18.0, density=1.6, scale=1.6, detail=5.0):
    """True Cycles volume: emissive turbulent fire with spherical density falloff."""
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Density'].default_value = density
    vol.inputs['Anisotropy'].default_value = 0.25
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mapping = nt.nodes.new('ShaderNodeMapping')
    nt.links.new(tc.outputs['Object'], mapping.inputs['Vector'])
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = detail
    noise.inputs['Roughness'].default_value = 0.62
    noise.inputs['Distortion'].default_value = 0.9
    nt.links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    e = ramp.color_ramp.elements
    e[0].position = 0.34
    e[0].color = (*color_cool, 1.0)
    e[1].position = 0.66
    e[1].color = (*color_hot, 1.0)
    mid = e.new(0.50)
    mid.color = (1.0, 0.32, 0.03, 1.0)
    nt.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], vol.inputs['Emission Color'])
    # volumetric falloff: sphere gradient on object coords
    grad = nt.nodes.new('ShaderNodeTexGradient')
    grad.gradient_type = 'QUADRATIC_SPHERE'
    sep = nt.nodes.new('ShaderNodeMapping')
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    nt.links.new(sep.outputs['Vector'], grad.inputs['Vector'])
    dens = nt.nodes.new('ShaderNodeMath')
    dens.operation = 'MULTIPLY'
    dens.inputs[1].default_value = density
    nt.links.new(grad.outputs['Fac'], dens.inputs[0])
    nt.links.new(dens.outputs[0], vol.inputs['Density'])
    em = nt.nodes.new('ShaderNodeMath')
    em.operation = 'MULTIPLY'
    em.inputs[1].default_value = strength
    nt.links.new(grad.outputs['Fac'], em.inputs[0])
    nt.links.new(em.outputs[0], vol.inputs['Emission Strength'])
    nt.links.new(vol.outputs[0], out.inputs['Volume'])
    _MATS[name] = m
    return m


def mat_smoke_volume(name="FX_SmokeVolume", color=(0.10, 0.10, 0.11), density=0.9, scale=2.0):
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (*color, 1.0)
    vol.inputs['Anisotropy'].default_value = 0.1
    tc = nt.nodes.new('ShaderNodeTexCoord')
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = 4.0
    nt.links.new(tc.outputs['Object'], noise.inputs['Vector'])
    grad = nt.nodes.new('ShaderNodeTexGradient')
    grad.gradient_type = 'QUADRATIC_SPHERE'
    nt.links.new(tc.outputs['Object'], grad.inputs['Vector'])
    m1 = nt.nodes.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'
    m2 = nt.nodes.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; m2.inputs[1].default_value = density
    nt.links.new(noise.outputs['Fac'], m1.inputs[0])
    nt.links.new(grad.outputs['Fac'], m1.inputs[1])
    nt.links.new(m1.outputs[0], m2.inputs[0])
    nt.links.new(m2.outputs[0], vol.inputs['Density'])
    nt.links.new(vol.outputs[0], out.inputs['Volume'])
    _MATS[name] = m
    return m


def mat_water(name="FX_Water", color=(0.72, 0.84, 0.92), rough=0.04, alpha=0.55, emission=0.0):
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = _bsdf(m)
    _set(b, "Base Color", (*color, 1.0))
    _set(b, "Metallic", 0.1)
    _set(b, "Roughness", rough)
    _set(b, "Coat Weight", 0.9)
    _set(b, "IOR", 1.33)
    _set(b, "Alpha", alpha)
    _set(b, "Emission Color", (*color, 1.0))
    _set(b, "Emission Strength", emission)
    _MATS[name] = m
    return m


def mat_glass_shard(name="FX_GlassShard"):
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = _bsdf(m)
    _set(b, "Base Color", (0.75, 0.9, 1.0, 1.0))
    _set(b, "Roughness", 0.03)
    _set(b, "Transmission Weight", 0.92)
    _set(b, "IOR", 1.52)
    _set(b, "Coat Weight", 0.6)
    _MATS[name] = m
    return m
