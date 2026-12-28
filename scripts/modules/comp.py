"""World, render settings and compositor for MASALA."""
import bpy
import os
import math
from common import ASSETS


def build_world(scene):
    w = bpy.data.worlds.new("MASALA_NightWorld")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    # HDRI for reflections and ambient night fill
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    hdr_path = os.path.join(ASSETS, "hdri", "shanghai_bund_2k.hdr")
    try:
        env.image = bpy.data.images.load(hdr_path, check_existing=True)
    except Exception:
        env.image = None
    bg_env = nt.nodes.new("ShaderNodeBackground")
    bg_env.inputs["Strength"].default_value = 0.26
    if env.image is not None:
        nt.links.new(env.outputs["Color"], bg_env.inputs["Color"])
    else:
        bg_env.inputs["Color"].default_value = (0.02, 0.03, 0.07, 1)
    # camera rays see a deep indigo monsoon sky with a soft warm haze near the horizon
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position = 0.42; e[0].color = (0.045, 0.030, 0.055, 1)
    e[1].position = 0.62; e[1].color = (0.006, 0.010, 0.030, 1)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    bg_sky = nt.nodes.new("ShaderNodeBackground")
    bg_sky.inputs["Strength"].default_value = 0.50
    nt.links.new(ramp.outputs["Color"], bg_sky.inputs["Color"])
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_env.outputs[0], mix.inputs[1])
    nt.links.new(bg_sky.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return w


def setup_render(scene, samples=6, resolution=(1280, 720), pct=100, denoise=True, motion_blur=True, threads=2):
    r = scene.render
    r.engine = 'CYCLES'
    r.resolution_x, r.resolution_y = resolution
    r.resolution_percentage = pct
    r.fps = 24
    r.fps_base = 1.0
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '8'
    r.image_settings.compression = 25
    r.use_persistent_data = True
    r.threads_mode = 'FIXED'
    r.threads = threads
    r.film_transparent = False
    scene.cycles.filter_width = 1.6
    scene.frame_start = 1
    scene.frame_end = 600
    cy = scene.cycles
    cy.device = 'CPU'
    cy.samples = samples
    cy.use_adaptive_sampling = False
    cy.use_denoising = denoise
    try:
        cy.denoiser = 'OPENIMAGEDENOISE'
        cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
        cy.denoising_prefilter = 'FAST'
    except Exception:
        pass
    cy.max_bounces = 4
    cy.diffuse_bounces = 2
    cy.glossy_bounces = 2
    cy.transmission_bounces = 2
    cy.volume_bounces = 1
    cy.transparent_max_bounces = 12
    cy.volume_step_rate = 1.6
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.sample_clamp_indirect = 4.0
    cy.sample_clamp_direct = 0.0
    cy.use_light_tree = False
    cy.use_fast_gi = False
    cy.blur_glossy = 1.0
    # motion blur
    r.use_motion_blur = motion_blur
    try:
        r.motion_blur_shutter = 0.20
        r.motion_blur_position = 'CENTER'
    except Exception:
        pass
    # colour management
    scene.display_settings.display_device = 'sRGB'
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = 0.26
    scene.view_settings.gamma = 1.0


def setup_compositor(scene):
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    comp = nt.nodes.new("CompositorNodeComposite")
    rl.location = (-700, 100)
    # --- bloom / fog glow
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.location = (-420, 120)
    try:
        glare.glare_type = 'BLOOM'
    except Exception:
        try:
            glare.glare_type = 'FOG_GLOW'
        except Exception:
            pass
    for attr, val in (("quality", 'MEDIUM'), ("threshold", 1.5), ("size", 5), ("mix", -0.5)):
        try:
            setattr(glare, attr, val)
        except Exception:
            pass
    for nm, val in (("Threshold", 1.5), ("Smoothness", 0.35), ("Strength", 0.24), ("Size", 0.32), ("Saturation", 0.9), ("Tint", (1.0, 0.95, 0.88, 1.0))):
        try:
            if nm in glare.inputs:
                glare.inputs[nm].default_value = val
        except Exception:
            pass
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    # --- cinematic teal / warm grade
    cb = nt.nodes.new("CompositorNodeColorBalance")
    cb.location = (-140, 120)
    try:
        cb.correction_method = 'LIFT_GAMMA_GAIN'
    except Exception:
        pass
    for nm, val in (("Lift", (0.965, 1.0, 1.06, 1.0)), ("Gamma", (1.0, 0.985, 1.0, 1.0)),
                    ("Gain", (1.055, 1.0, 0.94, 1.0))):
        try:
            if nm in cb.inputs:
                cb.inputs[nm].default_value = val
        except Exception:
            pass
    nt.links.new(glare.outputs["Image"], cb.inputs["Image"])
    # --- subtle anamorphic lens distortion / chromatic fringe
    ld = nt.nodes.new("CompositorNodeLensdist")
    ld.location = (140, 120)
    for nm, val in (("Distort", 0.010), ("Dispersion", 0.008), ("Fit", True)):
        try:
            if nm in ld.inputs:
                ld.inputs[nm].default_value = val
        except Exception:
            pass
    nt.links.new(cb.outputs["Image"], ld.inputs["Image"])
    # --- vignette (soft ellipse multiply)
    try:
        ell = nt.nodes.new("CompositorNodeEllipseMask"); ell.location = (-140, -220)
        for nm, val in (("Size", (0.86, 0.86)), ("Width", 0.86), ("Height", 0.86)):
            try:
                ell.inputs[nm].default_value = val
            except Exception:
                pass
        blur = nt.nodes.new("CompositorNodeBlur"); blur.location = (80, -220)
        for nm, val in (("Size", (220, 220)), ("Filter Type", 'Gaussian')):
            try:
                blur.inputs[nm].default_value = val
            except Exception:
                pass
        try:
            blur.filter_type = 'GAUSS'
            blur.size_x = 220; blur.size_y = 220
        except Exception:
            pass
        nt.links.new(ell.outputs["Mask"], blur.inputs["Image"])
        vig = nt.nodes.new("CompositorNodeMixRGB"); vig.location = (360, 40); vig.blend_type = 'MULTIPLY'
        vig.inputs[0].default_value = 0.58
        nt.links.new(ld.outputs["Image"], vig.inputs[1])
        nt.links.new(blur.outputs["Image"], vig.inputs[2])
        nt.links.new(vig.outputs["Image"], comp.inputs["Image"])
    except Exception as e:
        print("Vignette skipped:", e)
        nt.links.new(ld.outputs["Image"], comp.inputs["Image"])
    comp.location = (600, 100)


def build_comp(scene, samples=6, resolution=(1280, 720), denoise=True, motion_blur=True):
    build_world(scene)
    setup_render(scene, samples=samples, resolution=resolution, denoise=denoise, motion_blur=motion_blur)
    setup_compositor(scene)
