# MASALA-CINEMATIC-VFX — native 1920×1080 Cycles master

Public render-farm repository for the **cinematic 1080p master** of *MASALA*, a 25-second
Bollywood-style night car-chase VFX test: black Mercedes-AMG G 63 hero, rivals, police and
two stunt motorcycles through a wet neon Indian street, onto a curving flyover, past a stall
crash, a barrier impact and a large explosion, then back into the lit city.

**The film is unchanged.** Same scene, same 18 shots, same cameras, same choreography, same
city, same effects, same compositing and look from the original 720p cut. Nothing was
redesigned. This repository only raises the render fidelity and finishing.

## Deliverables — GitHub Releases

Tag **`v1.0-cinematic-master`** (created automatically by the workflow):

| Asset | What it is |
|---|---|
| `FINAL_MASALA_CINEMATIC_MASTER.mp4` | 25.0 s · 24 fps · 600 frames · 1920×1080 native · H.264 High (CRF 15, preset slow, tune film) + AAC 256 kb/s stereo (original score) |
| `frames_001-150.tar`, `frames_151-300.tar`, `frames_301-450.tar`, `frames_451-600.tar` | All 600 rendered PNG frames at native 1920×1080, RGB 8-bit |
| `contact_sheet.jpg`, `render_stats_qc_logs.tar.gz` | 24-tile contact sheet, 14 stills, per-frame render statistics, per-chunk logs |
| `verification.txt`, `verification.json`, `SHA256SUMS.txt` | Full verification output and checksums |

Workflow run: `Actions → MASALA Cinematic Master - distributed 1080p Cycles render`.

## How the render farm works

```
prepare  ──►  render chunk 1  ─┐
              render chunk 2  ─┤   40 chunks × 15 frames = 600 frames
              ...               ├─►  assemble
              render chunk 40 ─┘    validate 600 PNGs → encode → verify → publish Release
```

1. **prepare** (1 runner): installs the exact Blender **4.5.9 LTS** build (`download.blender.org`,
   SHA-256 verified), fetches the CC0 HDRI and five OFL fonts from pinned URLs with SHA-256
   checks, rebuilds the scene from the original scripts with all random seeds fixed
   (`scripts/build_scene.py`), regenerates the original score with `scripts/make_audio.py`
   and checks that its SHA-256 is bit-identical to the 720p cut. Publishes `masala-scene`.
2. **render** (matrix of 40 chunks × 15 frames, `max-parallel: 20` = GitHub Free's concurrent
   job limit for public repositories; GitHub-hosted `ubuntu-latest`, 4 vCPU, 16 GB RAM):
   every chunk downloads the identical scene, Blender and scripts, renders its frames with
   **one identical configuration**, retries up to 3 times (resuming already-written frames),
   validates its own 15 frames and uploads them as artifact `masala-frames-<n>` together with
   per-frame timings.
3. **assemble** (1 runner): downloads all 40 artifacts (600 frames), validates every PNG
   header (1920×1080, RGB, 8-bit), encodes the native 1080p master with FFmpeg (no upscaling),
   runs `scripts/verify_master.py` (ffprobe, full decode test, audio hash, frame checks,
   worker statistics), archives frames/QC/logs and publishes the GitHub Release.

### Final render configuration (identical for all 600 frames)

| Setting | Value |
|---|---|
| Engine | Cycles, CPU, Blender 4.5.9 LTS |
| Resolution / FPS / frames | **1920×1080** native, 24 fps, 1–600 (25.0 s) |
| Sampling | Max **96** samples, **adaptive sampling ON**, noise threshold **0.05**, min 16 samples |
| Denoising | OpenImageDenoise (OIDN), RGB + Albedo + Normal, prefilter **Accurate**, quality **High** |
| Motion blur | ON, shutter 0.20, centred |
| Light paths | max 4, diffuse 2, glossy 2, transmission 2, volume 1, transparent 12 (unchanged from the original scene) |
| Volumes / world | 1.6 volume step rate, HDRI + procedural sky, unchanged (original rain, haze, smoke, fireball volumes) |
| Colour management | AgX, Medium High Contrast, exposure +0.26 (unchanged) |
| Compositor | BLOOM glare, teal–warm balance, subtle lens distortion, vignette (unchanged) |
| Output | PNG RGB 8-bit, 1920×1080 |
| Finishing | FFmpeg: no scaling, subtle grade (`contrast 1.03 / saturation 1.04 / gamma 0.99`), light temporal grain, 0.45 s fade-in, 0.65 s fade-out from 24.35 s; x264 High@4.1 CRF 15, preset slow, tune film, keyint 48, `+faststart`; AAC 256 kb/s 48 kHz stereo |
| Audio | Original synthesized score (`renders/audio/masala_score.wav`), SHA-256 `a2b041a9…` preserved bit-for-bit before AAC encoding |

### Why not 512 samples?

Measured on the same class of 4-vCPU CPU worker (no GPU): one 1920×1080 frame of this scene
costs about **8–10 s per sample**. 512 samples would need roughly **68–85 minutes per frame**,
i.e. **~680–850 runner-hours** for 600 frames. GitHub Free allows 20 concurrent standard
runners, so a 7-hour window provides at most **140 runner-hours**. The workflow therefore
uses adaptive sampling with a 96-sample cap, OIDN High + accurate prefilter, which measured
about **10 minutes per frame** — the highest sample budget that fits the 7-hour limit with a
safe margin. No preview or reduced-resolution stage is used: every frame in the release comes
from this single configuration.

### Measured cost (single probe frame, 4 vCPU, 4 threads)

| Test (1920×1080, Cycles CPU, no denoise) | Time |
|---|---|
| 1 sample | 13.6 s |
| 8 samples | 69.5 s → ≈ 8.0 s per sample |
| Volume-heavy explosion frame, 8 samples | 83.2 s → ≈ 9.8 s per sample |
| Final config, frame 200 (max 96, adaptive 0.05, min 16, OIDN High/Accurate) | **599 s** (≈ 10.0 min) |

The scene rebuild takes ≈ 70–110 s on 4 vCPU; the score takes < 1 min; assembly ≈ 1–3 min.

## Repository layout

| Path | Purpose |
|---|---|
| `.github/workflows/cinematic-master.yml` | The 3-job render-farm workflow (prepare → 40 × render → assemble + release) |
| `scripts/build_scene.py`, `scripts/modules/*.py` | Original procedural scene builder (city, flyover, hero SUV, traffic, FX, animation, 18 cameras, compositor) |
| `scripts/render_chunk.py` | Resumable final frame renderer (resolution, sampling, adaptive, OIDN options, per-frame stats) |
| `scripts/make_audio.py` | Pure-Python score + sound-design synthesizer (seeded, deterministic) |
| `scripts/assemble_video.py` | FFmpeg finishing (native-1080p or legacy upscale mode), frame validation, contact sheet, stills |
| `scripts/verify_master.py` | Master verification: 600 PNGs, ffprobe, decode test, audio hash, worker statistics |
| `scripts/fetch_assets.sh` | CC0 HDRI + OFL fonts at pinned URLs with SHA-256 checks |
| `scripts/setup_blender.sh` | Blender 4.5.9 LTS download/extract with SHA-256 check |
| `RENDER_FARM.md` | Run history, per-chunk statistics and measurements of the production run |

## Re-run it yourself

1. **Actions → MASALA Cinematic Master - distributed 1080p Cycles render → Run workflow.**
   Defaults reproduce the delivered master (96 / 0.05 / 16 / CRF 15 / 256k / `v1.0-cinematic-master`).
2. Locally from source (same commands the workflow runs):

```bash
bash scripts/fetch_assets.sh
bash scripts/setup_blender.sh                       # or use your own Blender 4.5.9
blender -b --factory-startup -P scripts/build_scene.py -- --out MASALA_MASTER.blend
python3 scripts/make_audio.py
blender -b MASALA_MASTER.blend -P scripts/render_chunk.py -- \
  --start 1 --end 15 --res 1920x1080 --samples 96 --adaptive 1 --threshold 0.05 --min-samples 16 \
  --denoise 1 --denoise-prefilter ACCURATE --denoise-quality HIGH --motion-blur 1 --threads 4 \
  --out renders/final_frames_1080p --skip-existing 1
python3 scripts/assemble_video.py --frames renders/final_frames_1080p --audio renders/audio/masala_score.wav \
  --out FINAL_MASALA_CINEMATIC_MASTER.mp4 --res 1920x1080 --crf 15 --audio-bitrate 256k \
  --native 1 --require-res 1920x1080 --qc-prefix renders/master \
  --expect-audio-sha256 a2b041a9120ef12b973077237f7ed3e5847ae2716ac1c91e89f80c3cbb28642a
python3 scripts/verify_master.py --json-out renders/master/verification.json
```

## Film structure (unchanged, 18 shots)

| Time | Shots | Beat |
|---|---|---|
| 0–4 s | S01–S03 | Low push-in, grille/lamps close-up, wheel burnout with spray |
| 4–8 s | S04–S06 | Rival/police pack launches; front and side tracking |
| 8–12 s | S07–S09 | Overhead neon-street chase; rival hits roadside stall (crates, sparks, glass, dust); junction |
| 12–16 s | S10, S11a–c | Ramp aerial; police car hits barrier; ignition; volumetric fireball close-up; wide escape |
| 16–20 s | S12–S14 | Bike wheelie + ramp jump in slow motion, smoke gate, low wheel/spray close-up |
| 20–25 s | S15–S16 | Hero approaches and passes a static camera (21.32 s), rear tracking into the city, fade |

## Licences and credits

- Blender 4.5.9 LTS (GPL v3), Cycles (Apache-2.0), OpenImageDenoise (Apache-2.0), FFmpeg (GPL/LGPL build-dependent).
- HDRI: *Shanghai Bund 2K*, Poly Haven, **CC0** (SHA-256 `ed4be214…`).
- Fonts: Bebas Neue, Anton, Oswald, Playfair Display, Noto Sans Devanagari — **SIL OFL 1.1**, from `google/fonts` (pinned commit `d50d12f1…`); SHA-256 of each file checked by `scripts/fetch_assets.sh`.
- Audio: original procedural synthesis by `scripts/make_audio.py`; no third-party music or samples.
- Everything else (hero SUV model, rivals, police, bikes, city, flyover, FX, cameras, compositing) is original procedural Blender geometry and shading in `scripts/`.
- The hero vehicle is an original fan interpretation of a boxy luxury SUV. It is not a Mercedes-Benz model and is not affiliated with or endorsed by Mercedes-Benz/AMG. "Mercedes-AMG", "G 63" and the three-pointed star are trademarks of their owners; replace badges and names before any public or commercial use.
