"""Assemble the final film from rendered frames + the synthesized score, and build QC sheets.

Two modes:
  * upscale (original 720p cut):   python3 scripts/assemble_video.py --out FINAL_MASALA.mp4 --res 1280x720 --crf 17
  * native master (1080p cut):     python3 scripts/assemble_video.py --frames renders/final_frames_1080p \
        --audio renders/audio/masala_score.wav --out FINAL_MASALA_CINEMATIC_MASTER.mp4 --res 1920x1080 \
        --crf 15 --audio-bitrate 256k --native 1 --require-res 1920x1080 --qc-prefix renders/master \
        --expect-audio-sha256 a2b041a9120ef12b973077237f7ed3e5847ae2716ac1c91e89f80c3cbb28642a
"""
import os
import sys
import json
import struct
import shutil
import hashlib
import argparse
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(cmd, **kw):
    print("RUN", " ".join(cmd))
    r = subprocess.run(cmd, **kw)
    if r.returncode != 0:
        raise SystemExit(f"command failed ({r.returncode}): {' '.join(cmd)}")
    return r


def png_info(path):
    """Return (width, height, bit_depth, color_type) from the PNG IHDR chunk."""
    with open(path, "rb") as f:
        head = f.read(33)
    if len(head) < 33 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    w, h, depth, ctype = struct.unpack(">IIBB", head[16:26])
    return w, h, depth, ctype


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="renders/final_frames")
    ap.add_argument("--audio", default="renders/audio/masala_score.wav")
    ap.add_argument("--out", default="FINAL_MASALA.mp4")
    ap.add_argument("--res", default="1280x720")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--crf", type=int, default=17)
    ap.add_argument("--preset", default="slow")
    ap.add_argument("--audio-bitrate", default="192k")
    ap.add_argument("--native", type=int, default=0)
    ap.add_argument("--require-res", default="")
    ap.add_argument("--qc-prefix", default="renders")
    ap.add_argument("--expect-audio-sha256", default="")
    ap.add_argument("--total", type=int, default=600)
    ap.add_argument("--skip-frames-check", action="store_true")
    args = ap.parse_args()
    frames_dir = os.path.join(ROOT, args.frames) if not os.path.isabs(args.frames) else args.frames
    audio = os.path.join(ROOT, args.audio) if not os.path.isabs(args.audio) else args.audio
    out = os.path.join(ROOT, args.out) if not os.path.isabs(args.out) else args.out
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    ffprobe = shutil.which("ffprobe") or "ffprobe"

    missing = [f for f in range(1, args.total + 1) if not os.path.exists(os.path.join(frames_dir, f"frame_{f:04d}.png"))]
    if missing and not args.skip_frames_check:
        raise SystemExit(f"missing {len(missing)} frames, first: {missing[:8]}")
    if args.require_res:
        rw, rh = [int(v) for v in args.require_res.split("x")]
        bad = []
        for f in range(1, args.total + 1):
            p = os.path.join(frames_dir, f"frame_{f:04d}.png")
            if not os.path.exists(p):
                bad.append((f, "missing"))
                continue
            inf = png_info(p)
            if inf is None or inf[0] != rw or inf[1] != rh or inf[2] != 8 or inf[3] != 2:
                bad.append((f, "bad header %r" % (inf,)))
        if bad:
            raise SystemExit(f"frame validation failed for {len(bad)} frames, first: {bad[:6]}")
        print(f"FRAMES_VALIDATED count={args.total} res={rw}x{rh} depth=8 color=RGB")
    if not os.path.exists(audio):
        if args.expect_audio_sha256:
            raise SystemExit(f"audio missing: {audio}")
        run([sys.executable, os.path.join(ROOT, "scripts", "make_audio.py")])
    if args.expect_audio_sha256:
        got = sha256_file(audio)
        print(f"AUDIO_SHA256 {got}")
        if got != args.expect_audio_sha256:
            raise SystemExit(f"audio hash mismatch: expected {args.expect_audio_sha256}, got {got}")
        print("AUDIO_HASH_OK (original score preserved bit-for-bit)")
    if os.path.exists(out):
        os.remove(out)
    W, H = [int(v) for v in args.res.split("x")]
    if args.native:
        # Input frames ARE native WxH: no scaling and no sharpening.
        vf = (
            "eq=contrast=1.03:saturation=1.04:gamma=0.99,"
            "noise=alls=2:allf=t+u,"
            "fade=t=in:st=0:d=0.45,"
            "fade=t=out:st=24.35:d=0.65,"
            "format=yuv420p"
        )
    else:
        vf = (
            f"scale={W}:{H}:flags=lanczos,"
            "unsharp=5:5:0.55:5:5:0.0,"
            "eq=contrast=1.045:saturation=1.08:gamma=0.985,"
            "noise=alls=4:allf=t+u,"
            "fade=t=in:st=0:d=0.45,"
            "fade=t=out:st=24.35:d=0.65,"
            "format=yuv420p"
        )
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "warning",
        "-framerate", str(args.fps), "-start_number", "1", "-i", os.path.join(frames_dir, "frame_%04d.png"),
        "-i", audio,
        "-filter_complex", f"[0:v]{vf}[v]",
        "-map", "[v]", "-map", "1:a",
        "-r", str(args.fps), "-t", "25.0",
        "-c:v", "libx264", "-preset", args.preset, "-crf", str(args.crf),
    ]
    if args.native:
        cmd += ["-tune", "film"]
    cmd += [
        "-profile:v", "high", "-level", "4.1",
        "-x264-params", "keyint=48:min-keyint=24:scenecut=40",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", args.audio_bitrate, "-ar", "48000",
        out,
    ]
    run(cmd)
    # QC: probe
    pr = subprocess.run([ffprobe, "-v", "error", "-count_frames", "-show_entries",
                         "stream=index,codec_type,codec_name,profile,width,height,r_frame_rate,nb_read_frames,duration,pix_fmt,sample_rate,channels,bit_rate:format=duration,size,bit_rate,format_name",
                         "-of", "json", out], capture_output=True, text=True)
    info = json.loads(pr.stdout)
    print("PROBE_STREAMS", json.dumps(info.get("streams", [])))
    print("PROBE_FORMAT", json.dumps(info.get("format", {})))
    # contact sheet from the final encode
    qc_dir = os.path.join(ROOT, args.qc_prefix) if not os.path.isabs(args.qc_prefix) else args.qc_prefix
    os.makedirs(qc_dir, exist_ok=True)
    run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", out, "-vf",
         "select='not(mod(n+14\\,25))',scale=320:180,tile=6x4", "-frames:v", "1", "-q:v", "3",
         os.path.join(qc_dir, "contact_sheet.jpg")])
    # stills from the finished film
    stills = [("01_intro", 1.5), ("02_grille", 2.6), ("03_wheel", 3.6), ("04_launch", 5.1),
              ("05_chase", 6.7), ("06_track", 8.3), ("07_stall_crash", 10.1), ("08_ramp", 12.5),
              ("09_explosion_close", 14.3), ("10_explosion_wide", 15.2), ("11_bike_jump", 17.375),
              ("12_wheel_speed", 19.3), ("13_passby", 21.10), ("14_finale", 23.3)]
    sdir = os.path.join(qc_dir, "stills")
    os.makedirs(sdir, exist_ok=True)
    for name, t in stills:
        run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", out,
             "-frames:v", "1", "-q:v", "2", os.path.join(sdir, f"{name}.jpg")])
    print("ASSEMBLE_OK", out)


if __name__ == "__main__":
    main()
