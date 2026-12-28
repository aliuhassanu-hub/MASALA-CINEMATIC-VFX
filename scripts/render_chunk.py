"""Resumable frame-range renderer for MASALA_MASTER.blend.

Example (final 1080p master worker):
  blender -b MASALA_MASTER.blend -P scripts/render_chunk.py -- --start 1 --end 15 \
      --res 1920x1080 --samples 96 --adaptive 1 --threshold 0.05 --min-samples 16 \
      --denoise 1 --denoise-prefilter ACCURATE --denoise-quality HIGH \
      --motion-blur 1 --threads 4 --out renders/final_frames_1080p --skip-existing 1 \
      --stats renders/final_frames_1080p/_worker_stats_001.jsonl

Frames already on disk with a valid size are skipped, so interrupted batches can be resumed.
Scene content, cameras, lights, materials, compositing and colour management all come from
the .blend; this script only sets resolution / sampling / denoise / output options.
"""
import bpy
import sys
import os
import json
import time
import argparse
import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--start", type=int, default=1)
ap.add_argument("--end", type=int, default=600)
ap.add_argument("--res", default="640x360")
ap.add_argument("--samples", type=int, default=4)
ap.add_argument("--adaptive", type=int, default=0)
ap.add_argument("--threshold", type=float, default=0.05)
ap.add_argument("--min-samples", type=int, default=0)
ap.add_argument("--denoise", type=int, default=1)
ap.add_argument("--denoise-prefilter", default="")
ap.add_argument("--denoise-quality", default="")
ap.add_argument("--motion-blur", type=int, default=1)
ap.add_argument("--shutter", type=float, default=None)
ap.add_argument("--threads", type=int, default=2)
ap.add_argument("--fmt", default="PNG")
ap.add_argument("--out", default="renders/final_frames")
ap.add_argument("--skip-existing", type=int, default=1)
ap.add_argument("--stats", default="")
args = ap.parse_args(argv)

scene = bpy.context.scene
rx, ry = [int(v) for v in args.res.lower().split("x")]
scene.render.resolution_x = rx
scene.render.resolution_y = ry
scene.render.resolution_percentage = 100
scene.cycles.samples = args.samples
scene.cycles.use_adaptive_sampling = bool(args.adaptive)
if args.adaptive:
    scene.cycles.adaptive_threshold = args.threshold
    scene.cycles.adaptive_min_samples = args.min_samples
scene.cycles.use_denoising = bool(args.denoise)
if args.denoise:
    try:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
        scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
        if args.denoise_prefilter:
            scene.cycles.denoising_prefilter = args.denoise_prefilter
        if args.denoise_quality:
            scene.cycles.denoising_quality = args.denoise_quality
    except Exception as e:
        print("denoise setting warning:", e, flush=True)
scene.render.use_motion_blur = bool(args.motion_blur)
if args.shutter is not None:
    try:
        scene.render.motion_blur_shutter = args.shutter
    except Exception:
        pass
scene.render.threads_mode = 'FIXED'
scene.render.threads = args.threads
scene.render.image_settings.file_format = args.fmt
if args.fmt == 'PNG':
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.image_settings.compression = 20
else:
    scene.render.image_settings.quality = 94
outdir = os.path.join(ROOT, args.out) if not os.path.isabs(args.out) else args.out
os.makedirs(outdir, exist_ok=True)
ext = 'png' if args.fmt == 'PNG' else 'jpg'
markers = sorted([(m.frame, m.camera) for m in scene.timeline_markers if m.camera is not None], key=lambda x: x[0])


def cam_for(f):
    cam = markers[0][1]
    for mf, mc in markers:
        if mf <= f:
            cam = mc
        else:
            break
    return cam


config = {
    "blender": bpy.app.version_string,
    "start": args.start, "end": args.end, "res": f"{rx}x{ry}",
    "samples": args.samples, "adaptive": bool(args.adaptive), "threshold": args.threshold,
    "min_samples": args.min_samples, "denoise": bool(args.denoise),
    "denoiser": scene.cycles.denoiser if args.denoise else "",
    "prefilter": scene.cycles.denoising_prefilter if args.denoise else "",
    "quality": scene.cycles.denoising_quality if args.denoise else "",
    "input_passes": scene.cycles.denoising_input_passes if args.denoise else "",
    "motion_blur": bool(args.motion_blur), "shutter": scene.render.motion_blur_shutter,
    "threads": args.threads, "fmt": args.fmt,
    "use_persistent_data": scene.render.use_persistent_data,
    "max_bounces": scene.cycles.max_bounces, "filter_width": scene.cycles.filter_width,
    "view_transform": scene.view_settings.view_transform, "look": scene.view_settings.look,
    "exposure": scene.view_settings.exposure,
    "artist": "MASALA cinematic master worker",
}
print("CHUNK_CONFIG " + json.dumps(config), flush=True)

stats_path = os.path.join(ROOT, args.stats) if (args.stats and not os.path.isabs(args.stats)) else args.stats
if stats_path:
    os.makedirs(os.path.dirname(os.path.abspath(stats_path)), exist_ok=True)

t_all = time.time()
done = 0
for f in range(args.start, args.end + 1):
    path = os.path.join(outdir, f"frame_{f:04d}.{ext}")
    if args.skip_existing and os.path.exists(path) and os.path.getsize(path) > 4000:
        continue
    scene.frame_set(f)
    scene.camera = cam_for(f)
    scene.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t
    done += 1
    ok = os.path.exists(path) and os.path.getsize(path) > 4000
    if stats_path:
        with open(stats_path, "a") as sf:
            sf.write(json.dumps({
                "frame": f, "camera": scene.camera.name, "seconds": round(dt, 2),
                "bytes": os.path.getsize(path) if os.path.exists(path) else 0,
                "ok": ok, "res": f"{rx}x{ry}", "samples": args.samples,
                "adaptive": bool(args.adaptive), "threshold": args.threshold,
                "min_samples": args.min_samples, "denoise": bool(args.denoise),
                "denoise_quality": scene.cycles.denoising_quality if args.denoise else "",
                "denoise_prefilter": scene.cycles.denoising_prefilter if args.denoise else "",
                "threads": args.threads,
                "finished_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }) + "\n")
            sf.flush()
    print(f"CHUNK frame={f} cam={scene.camera.name} time={dt:.2f}s elapsed={time.time() - t_all:.0f}s bytes={os.path.getsize(path) if os.path.exists(path) else 0} ok={ok}", flush=True)

missing = [f for f in range(args.start, args.end + 1)
           if not (os.path.exists(os.path.join(outdir, f"frame_{f:04d}.{ext}")) and os.path.getsize(os.path.join(outdir, f"frame_{f:04d}.{ext}")) > 4000)]
print(f"CHUNK_DONE start={args.start} end={args.end} rendered={done} total_time={time.time() - t_all:.0f}s missing={len(missing)}", flush=True)
if missing:
    print("CHUNK_MISSING " + ",".join(str(m) for m in missing[:20]), flush=True)
    sys.exit(1)
