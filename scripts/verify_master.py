"""Verify the native-1080p cinematic master: frames, MP4, audio, decode test and render stats."""
import argparse
import array
import datetime
import glob
import hashlib
import json
import math
import os
import struct
import subprocess
import sys
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = [("S01_Intro", 1, 44), ("S02_Grille", 45, 70), ("S03_Wheel", 71, 96), ("S04_Launch", 97, 132),
         ("S05_FrontTrack", 133, 164), ("S06_SideTrack", 165, 192), ("S07_Overhead", 193, 220),
         ("S08_StallCrash", 221, 251), ("S09_Junction", 252, 288), ("S10_RampAerial", 289, 318),
         ("S11a_Impact", 319, 337), ("S11b_ExplosionClose", 338, 356), ("S11c_ExplosionWide", 357, 384),
         ("S12_RearLeft", 385, 424), ("S13_FrontSmoke", 425, 456), ("S14_WheelLow", 457, 482),
         ("S15_PassBy", 483, 534), ("S16_RearCity", 535, 600)]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def png_info(path):
    with open(path, "rb") as f:
        head = f.read(33)
        f.seek(-12, os.SEEK_END)
        tail = f.read(12)
    if len(head) < 33 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    w, h, depth, ctype = struct.unpack(">IIBB", head[16:26])
    return {"w": w, "h": h, "depth": depth, "ctype": ctype, "iend": tail[4:8] == b"IEND"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mp4", default="FINAL_MASALA_CINEMATIC_MASTER.mp4")
    ap.add_argument("--frames", default="renders/final_frames_1080p")
    ap.add_argument("--audio", default="renders/audio/masala_score.wav")
    ap.add_argument("--expect-audio-sha256", default="a2b041a9120ef12b973077237f7ed3e5847ae2716ac1c91e89f80c3cbb28642a")
    ap.add_argument("--expected-res", default="1920x1080")
    ap.add_argument("--total", type=int, default=600)
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()
    ok = True
    report = {}

    def check(name, cond, detail=""):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + name + (f" -- {detail}" if detail else ""))
        if not cond:
            ok = False
        return bool(cond)

    def abspath(p):
        return p if os.path.isabs(p) else os.path.join(ROOT, p)

    mp4 = abspath(args.mp4)
    frames_dir = abspath(args.frames)
    audio = abspath(args.audio)
    ew, eh = [int(v) for v in args.expected_res.split("x")]

    # ---------------- frames ----------------
    sizes, bad = [], []
    for f in range(1, args.total + 1):
        p = os.path.join(frames_dir, f"frame_{f:04d}.png")
        if not os.path.exists(p):
            bad.append((f, "missing"))
            continue
        inf = png_info(p)
        sz = os.path.getsize(p)
        if inf is None or (inf["w"], inf["h"]) != (ew, eh) or inf["depth"] != 8 or inf["ctype"] != 2 or not inf["iend"]:
            bad.append((f, inf))
        elif sz < 20000:
            bad.append((f, f"small {sz}"))
        sizes.append(sz)
    extra = [n for n in os.listdir(frames_dir)
             if n.startswith("frame_") and n.endswith(".png") and not (1 <= int(n[6:10]) <= args.total)] if os.path.isdir(frames_dir) else []
    check("600 valid PNG frames", len(sizes) == args.total and not bad and not extra,
          f"valid={len(sizes)} bad={len(bad)} extra={len(extra)} first_bad={bad[:3]}")
    check("every frame is native %dx%d RGB 8-bit" % (ew, eh), len(sizes) == args.total and not bad)
    report["frames"] = {"dir": os.path.relpath(frames_dir, ROOT), "count": len(sizes), "total_bytes": sum(sizes),
                        "min_bytes": min(sizes) if sizes else 0, "max_bytes": max(sizes) if sizes else 0,
                        "avg_bytes": round(sum(sizes) / len(sizes), 1) if sizes else 0}

    # ---------------- MP4 ----------------
    if check("MP4 exists", os.path.exists(mp4), mp4):
        pr = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", mp4],
                            capture_output=True, text=True)
        info = json.loads(pr.stdout)
        vs = [s for s in info["streams"] if s["codec_type"] == "video"]
        aus = [s for s in info["streams"] if s["codec_type"] == "audio"]
        check("one video stream", len(vs) == 1)
        check("one audio stream", len(aus) == 1)
        v = vs[0] if vs else {}
        a = aus[0] if aus else {}
        check("video codec H.264 High", v.get("codec_name") == "h264" and v.get("profile") == "High",
              f'{v.get("codec_name")} {v.get("profile")}')
        check("native resolution %dx%d" % (ew, eh), (v.get("width"), v.get("height")) == (ew, eh),
              f'{v.get("width")}x{v.get("height")}')
        check("frame rate 24 fps", v.get("r_frame_rate") in ("24/1", "24000/1000"), str(v.get("r_frame_rate")))
        check("frame count 600", int(v.get("nb_read_frames", 0)) == args.total, str(v.get("nb_read_frames")))
        dur = float(info["format"].get("duration", 0))
        check("duration 25.0 s (+/- 0.05)", abs(dur - 25.0) <= 0.05, f"{dur:.3f}s")
        check("pixel format yuv420p", v.get("pix_fmt") == "yuv420p", str(v.get("pix_fmt")))
        check("audio codec AAC", a.get("codec_name") == "aac", str(a.get("codec_name")))
        check("audio 48000 Hz stereo", int(a.get("sample_rate", 0)) == 48000 and int(a.get("channels", 0)) == 2,
              f'{a.get("sample_rate")} Hz {a.get("channels")} ch')
        check("video bitrate >= 8 Mb/s", int(v.get("bit_rate", 0)) >= 8_000_000, f'{int(v.get("bit_rate", 0)) / 1e6:.2f} Mb/s')
        report["mp4"] = {"path": os.path.relpath(mp4, ROOT), "bytes": os.path.getsize(mp4),
                         "sha256": sha256_file(mp4), "duration": dur, "format_bit_rate": int(info["format"].get("bit_rate", 0)),
                         "video": {k: v.get(k) for k in ("codec_name", "profile", "level", "width", "height", "pix_fmt", "r_frame_rate",
                                                          "nb_read_frames", "bit_rate", "duration")},
                         "audio": {k: a.get(k) for k in ("codec_name", "profile", "sample_rate", "channels", "bit_rate", "duration")}}
        # full decode test
        t0 = datetime.datetime.now(datetime.timezone.utc)
        dec = subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-f", "null", "-"], capture_output=True, text=True)
        dt = (datetime.datetime.now(datetime.timezone.utc) - t0).total_seconds()
        check("complete FFmpeg decode test", dec.returncode == 0 and dec.stderr.strip() == "",
              f"exit={dec.returncode} stderr_bytes={len(dec.stderr.strip())} time={dt:.1f}s")
        vol = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", mp4, "-map", "0:a:0", "-af", "volumedetect", "-f", "null", "-"],
                             capture_output=True, text=True)
        mv, xv = "", ""
        for line in vol.stderr.splitlines():
            if "mean_volume:" in line:
                mv = line.split("mean_volume:")[1].strip()
            if "max_volume:" in line:
                xv = line.split("max_volume:")[1].strip()
        print(f"INFO encoded_audio mean_volume={mv} max_volume={xv}")
        report["mp4"]["audio_volume"] = {"mean": mv, "max": xv}
        report["decode_test"] = {"exit": dec.returncode, "stderr_lines": len(dec.stderr.strip().splitlines()), "seconds": round(dt, 1)}

    # ---------------- audio source ----------------
    if check("score WAV exists", os.path.exists(audio), audio):
        h = sha256_file(audio)
        check("original score preserved (SHA-256)", h == args.expect_audio_sha256, h)
        w = wave.open(audio)
        aframes, asr, ach, asw = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()
        w.close()
        check("WAV 25.0 s / 48 kHz / 16-bit stereo", aframes == 1200000 and asr == 48000 and ach == 2 and asw == 2,
              f"{aframes / asr:.2f}s {asr}Hz ch={ach} width={asw}")
        report["audio"] = {"path": os.path.relpath(audio, ROOT), "sha256": h, "bytes": os.path.getsize(audio),
                           "seconds": aframes / asr, "sample_rate": asr, "channels": ach}

    # ---------------- render worker statistics ----------------
    stats_files = sorted(glob.glob(os.path.join(frames_dir, "_worker_stats_*.jsonl")))
    if stats_files:
        per_frame = {}
        rendered_count = 0
        cfg_keys = ("res", "samples", "adaptive", "threshold", "min_samples", "denoise", "denoise_quality", "denoise_prefilter", "threads")
        cfgs = set()
        for sf in stats_files:
            for line in open(sf):
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                rendered_count += 1
                if r.get("ok"):
                    per_frame[r["frame"]] = r
                    cfgs.add(tuple(r.get(k) for k in cfg_keys))
        times = [r["seconds"] for r in per_frame.values()]
        ts = sorted(r["finished_utc"] for r in per_frame.values() if r.get("finished_utc"))
        span_h = None
        if len(ts) >= 2:
            a0 = datetime.datetime.strptime(ts[0], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
            a1 = datetime.datetime.strptime(ts[-1], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
            span_h = round((a1 - a0).total_seconds() / 3600.0, 2)
        per_shot = {}
        for nm, a, b in SHOTS:
            v = [per_frame[f]["seconds"] for f in range(a, b + 1) if f in per_frame]
            per_shot[nm] = {"frames": len(v), "avg_s": round(sum(v) / len(v), 2) if v else None,
                            "sum_s": round(sum(v), 1)}
        check("worker stats cover all 600 frames", len(per_frame) == args.total, f"{len(per_frame)} unique frames")
        check("uniform render configuration across workers", len(cfgs) == 1, f"{len(cfgs)} distinct config(s): {sorted(cfgs)[:2]}")
        cfg = dict(zip(cfg_keys, sorted(cfgs)[0])) if cfgs else {}
        report["render"] = {
            "stats_files": len(stats_files), "frame_render_records": rendered_count, "unique_frames": len(per_frame),
            "sum_frame_seconds": round(sum(times), 1), "avg_s_per_frame": round(sum(times) / len(times), 2) if times else None,
            "min_s": min(times) if times else None, "max_s": max(times) if times else None,
            "runner_hours": round(sum(times) / 3600.0, 2), "first_frame_utc": ts[0] if ts else None,
            "last_frame_utc": ts[-1] if ts else None, "span_hours": span_h,
            "config": cfg, "per_shot": per_shot,
        }
        print(f"INFO render: frames={len(per_frame)} avg={report['render']['avg_s_per_frame']}s "
              f"sum={report['render']['sum_frame_seconds']}s ({report['render']['runner_hours']} runner-hours) "
              f"span={span_h}h config={cfg}")
        for k, val in per_shot.items():
            print(f"INFO   {k}: n={val['frames']} avg={val['avg_s']}s")

    report["verified_utc"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report["result"] = "PASS" if ok else "FAIL"
    if args.json_out:
        p = abspath(args.json_out)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            json.dump(report, f, indent=2)
        print("STATS_JSON", p)
    print("VERIFY_MASTER_RESULT", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
