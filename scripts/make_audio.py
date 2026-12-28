"""Synthesize the original 25 s chase cue + sound design for FINAL_MASALA.mp4.

Pure Python (no third-party libraries). Output: renders/audio/masala_score.wav
48 kHz, 16-bit stereo. All music and effects are original and procedurally synthesized.
"""
import os
import math
import wave
import random
import array

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 48000
DUR = 25.0
NS = int(SR * DUR)
L = array.array('f', [0.0]) * NS
R = array.array('f', [0.0]) * NS
rng = random.Random(26031998)

BPM = 138.0
BEAT = 60.0 / BPM
STEP = BEAT / 4.0


def midi(n):
    return 440.0 * (2.0 ** ((n - 69) / 12.0))


# D Phrygian-dominant flavoured scale (Bollywood / Bhairav colour)
D2, Eb2, Fs2, G2, A2, Bb2, C3 = (midi(n) for n in (38, 39, 42, 43, 45, 46, 48))
D3, Eb3, F3, Fs3, G3, A3, Bb3, C4 = (midi(n) for n in (50, 51, 53, 54, 55, 57, 58, 60))
D4, Eb4, Fs4, G4, A4, Bb4, C5, D5, Eb5, E5, F5, Fs5, G5, A5 = (midi(n) for n in (62, 63, 66, 67, 69, 70, 72, 74, 75, 76, 77, 78, 79, 81))


def pan_gains(pan):
    p = max(-1.0, min(1.0, pan))
    a = (p + 1.0) * 0.25 * math.pi
    return math.cos(a), math.sin(a)


def add_tone(buf, start, dur, fn, amp=0.2, pan=0.0, sweep_to=None, sweep_dur=None):
    """fn(t, f) -> sample generator value; t local seconds. Stereo pan."""
    gl, gr = pan_gains(pan)
    i0 = int(start * SR)
    n = int(dur * SR)
    if i0 >= NS:
        return
    n = min(n, NS - i0)
    for k in range(n):
        t = k / SR
        f = fn(t, (sweep_to if sweep_to else None), (sweep_dur if sweep_dur else dur))
        L[i0 + k] += f * amp * gl
        R[i0 + k] += f * amp * gr


def noise_at(start, dur, amp=0.3, pan=0.0, color='white', env=None):
    """Filtered noise event. env(tn) -> 0..1 envelope, tn in 0..1."""
    gl, gr = pan_gains(pan)
    i0 = int(start * SR)
    n = int(dur * SR)
    if i0 >= NS:
        return
    n = min(n, NS - i0)
    prev = 0.0
    prev2 = 0.0
    lp = 0.0
    for k in range(n):
        tn = k / max(1, n - 1)
        w = rng.uniform(-1.0, 1.0)
        if color == 'white':
            y = w
        elif color == 'pink':
            lp = lp * 0.94 + w * 0.06
            y = lp * 3.2
        elif color == 'hi':
            y = w - prev * 0.92
            prev = w
        elif color == 'low':
            lp = lp * 0.985 + w * 0.015
            y = lp * 6.0
        elif color == 'crackle':
            y = (w - prev) * (0.15 + 0.85 * max(0.0, math.sin(k * 0.37 + 1.3)) ** 6)
            prev = w
        else:
            y = w
        e = env(tn) if env else (1.0 - tn) ** 2
        s = y * e * amp
        L[i0 + k] += s * gl
        R[i0 + k] += s * gr


def exp_env(t, a=0.004, d=6.0):
    if t < a:
        return t / a
    return math.exp(-(t - a) * d)


def pluck(start, freq, dur=1.3, amp=0.2, pan=0.0, bright=1.0, decay=3.6):
    """Sitar-ish additive pluck with sympathetic shimmer and a tiny pitch bend."""
    gl, gr = pan_gains(pan)
    i0 = int(start * SR)
    n = int(dur * SR)
    if i0 >= NS:
        return
    n = min(n, NS - i0)
    for k in range(n):
        t = k / SR
        bend = 1.0 + 0.006 * math.exp(-t * 18.0) + 0.0025 * math.sin(2 * math.pi * 5.6 * t) * min(1.0, t * 3.0)
        f = freq * bend
        e = min(1.0, t / 0.004) * math.exp(-t * decay)
        # shimmering jawari-like buzz: extra harmonics that bloom late
        s = 0.0
        for h, a, dcy in ((1, 1.0, 1.0), (2, 0.42 * bright, 1.5), (3, 0.30 * bright, 2.0), (4, 0.16 * bright, 2.6),
                          (5, 0.11 * bright, 3.2), (6, 0.06 * bright, 3.8)):
            s += a * math.sin(2 * math.pi * f * h * t + 0.15 * h) * math.exp(-t * (dcy - 1.0) * 1.8)
        s *= e * amp
        L[i0 + k] += s * gl
        R[i0 + k] += s * gr


def flute(start, freq, dur, amp=0.16, pan=0.0):
    gl, gr = pan_gains(pan)
    i0 = int(start * SR)
    n = int(dur * SR)
    if i0 >= NS:
        return
    n = min(n, NS - i0)
    for k in range(n):
        t = k / SR
        vib = 1.0 + 0.006 * math.sin(2 * math.pi * 5.3 * t) * min(1.0, t * 2.5)
        f = freq * vib
        a = min(1.0, t / 0.07) * min(1.0, (dur - t) / 0.14)
        s = (0.8 * math.sin(2 * math.pi * f * t) + 0.22 * math.sin(2 * math.pi * 2 * f * t) +
             0.07 * math.sin(2 * math.pi * 3 * f * t) + 0.05 * math.sin(2 * math.pi * 4 * f * t))
        s += rng.uniform(-1, 1) * 0.045 * (0.5 + 0.5 * math.sin(2 * math.pi * f * t) ** 2) * math.exp(-t * 2.0)
        s *= a * amp * (0.82 + 0.18 * math.sin(2 * math.pi * 0.9 * t + 0.4))
        L[i0 + k] += s * gl
        R[i0 + k] += s * gr


def saw_voice(start, freq, dur, amp=0.15, pan=0.0, a=0.08, r=0.2, detune=0.006, harm=5):
    gl, gr = pan_gains(pan)
    i0 = int(start * SR)
    n = int(dur * SR)
    if i0 >= NS:
        return
    n = min(n, NS - i0)
    for k in range(n):
        t = k / SR
        envp = min(1.0, t / a) * min(1.0, (dur - t) / r)
        s = 0.0
        for d in (-detune, 0.0, detune):
            f = freq * (1.0 + d)
            for h in range(1, harm + 1):
                s += math.sin(2 * math.pi * f * h * t + h) / (h ** 1.25)
        s *= envp * amp / 3.2
        L[i0 + k] += s * gl
        R[i0 + k] += s * gr


def bass(start, freq, dur, amp=0.32, pan=0.0):
    gl, gr = pan_gains(pan)
    i0 = int(start * SR)
    n = int(dur * SR)
    if i0 >= NS:
        return
    n = min(n, NS - i0)
    for k in range(n):
        t = k / SR
        e = min(1.0, t / 0.006) * math.exp(-t * 2.3) * min(1.0, (dur - t) / 0.03)
        p = 2 * math.pi * freq * t
        s = math.sin(p) + 0.45 * math.sin(2 * p) + 0.22 * math.sin(3 * p + 0.4) + 0.10 * math.sin(4 * p + 1.0)
        s = math.tanh(s * 1.4) * e * amp
        L[i0 + k] += s * gl
        R[i0 + k] += s * gr


def kick(start, amp=0.65, f0=128.0, f1=42.0, dur=0.42, pan=0.0):
    gl, gr = pan_gains(pan)
    i0 = int(start * SR)
    n = int(dur * SR)
    if i0 >= NS:
        return
    n = min(n, NS - i0)
    ph = 0.0
    for k in range(n):
        t = k / SR
        f = f1 + (f0 - f1) * math.exp(-t * 34.0)
        ph += 2 * math.pi * f / SR
        e = min(1.0, t / 0.003) * math.exp(-t * 8.5)
        click = (rng.uniform(-1, 1) * math.exp(-t * 420.0)) * 0.35
        s = (math.sin(ph) + 0.25 * math.sin(2 * ph)) * e + click * e
        L[i0 + k] += s * amp * gl
        R[i0 + k] += s * amp * gr


def tabla(start, freq=196.0, amp=0.3, dur=0.28, pan=0.15, bend=0.10):
    gl, gr = pan_gains(pan)
    i0 = int(start * SR)
    n = int(dur * SR)
    if i0 >= NS:
        return
    n = min(n, NS - i0)
    ph = 0.0
    for k in range(n):
        t = k / SR
        f = freq * (1.0 + bend * math.exp(-t * 26.0))
        ph += 2 * math.pi * f / SR
        e = min(1.0, t / 0.002) * math.exp(-t * 15.0)
        s = (math.sin(ph) + 0.35 * math.sin(2.01 * ph) + 0.18 * math.sin(3.0 * ph)) * e
        s += (rng.uniform(-1, 1)) * math.exp(-t * 180.0) * 0.28
        L[i0 + k] += s * amp * gl
        R[i0 + k] += s * amp * gr


def hat(start, amp=0.12, dur=0.055, pan=0.25, open_=False):
    noise_at(start, dur * (3.0 if open_ else 1.0), amp, pan, 'hi', lambda tn: (1 - tn) ** (1.2 if open_ else 2.6))


def snare(start, amp=0.33, pan=-0.08):
    noise_at(start, 0.16, amp * 0.9, pan, 'white', lambda tn: (1 - tn) ** 3.0)
    add_tone(None, start, 0.11, lambda t, *_: math.sin(2 * math.pi * (175 + 60 * math.exp(-t * 40)) * t) * math.exp(-t * 26), amp * 0.55, pan)


def clap(start, amp=0.22, pan=0.1):
    for dt, a in ((0.0, 0.7), (0.012, 0.8), (0.024, 1.0)):
        noise_at(start + dt, 0.11, amp * a, pan, 'hi', lambda tn: (1 - tn) ** 2.5)


def whoosh(start, dur, amp=0.22, pan=0.0, rising=True, color='pink'):
    def env(tn):
        if rising:
            return math.sin(math.pi * min(1.0, tn * 1.05)) ** 1.6 * (0.25 + 0.75 * tn)
        return math.sin(math.pi * tn) ** 1.4 * (1.0 - 0.55 * tn)
    noise_at(start, dur, amp, pan, color, env)


def metal_hit(start, amp=0.5, base=310.0, dur=0.9, pan=0.0):
    """Inharmonic metallic clang for barrier / stall impacts."""
    gl, gr = pan_gains(pan)
    i0 = int(start * SR)
    n = int(dur * SR)
    if i0 >= NS:
        return
    n = min(n, NS - i0)
    ratios = (1.0, 1.47, 2.09, 2.56, 3.18, 4.11, 5.07, 6.23, 7.9)
    phases = [rng.uniform(0, 6.28) for _ in ratios]
    for k in range(n):
        t = k / SR
        s = 0.0
        for j, rt in enumerate(ratios):
            s += math.sin(2 * math.pi * base * rt * t + phases[j]) * math.exp(-t * (3.0 + j * 1.7)) / (1.0 + j * 0.35)
        s += rng.uniform(-1, 1) * math.exp(-t * 70.0) * 1.8
        e = min(1.0, t / 0.001)
        s *= e * amp * 0.42
        L[i0 + k] += s * gl
        R[i0 + k] += s * gr


def glass_tinkle(start, dur=0.8, amp=0.12, pan=0.0, n=28):
    r2 = random.Random(771)
    for i in range(n):
        t0 = start + r2.uniform(0.0, dur)
        f = r2.uniform(2300, 7200)
        d = r2.uniform(0.06, 0.22)
        a = amp * r2.uniform(0.3, 1.0)
        p = pan + r2.uniform(-0.6, 0.6)
        add_tone(None, t0, d, lambda t, st=None, sd=None, _f=f: (math.sin(2 * math.pi * _f * t) + 0.4 * math.sin(2 * math.pi * _f * 1.51 * t)) * math.exp(-t * 38.0) * min(1.0, t / 0.001), a, p)


def sub_drop(start, f0=70.0, f1=24.0, dur=1.6, amp=0.8, pan=0.0):
    gl, gr = pan_gains(pan)
    i0 = int(start * SR)
    n = int(dur * SR)
    if i0 >= NS:
        return
    n = min(n, NS - i0)
    ph = 0.0
    for k in range(n):
        t = k / SR
        f = f1 + (f0 - f1) * math.exp(-t * 3.2)
        ph += 2 * math.pi * f / SR
        e = min(1.0, t / 0.004) * math.exp(-t * 1.9)
        s = math.tanh(1.6 * math.sin(ph)) * e * amp
        L[i0 + k] += s * gl
        R[i0 + k] += s * gr


def engine(start, dur, f_start, f_end, amp=0.22, pan=0.0, rough=0.35, harm=7):
    """Low car/bike engine growl: harmonic pulse train with sweep and noise roughness."""
    gl, gr = pan_gains(pan)
    i0 = int(start * SR)
    n = int(dur * SR)
    if i0 >= NS:
        return
    n = min(n, NS - i0)
    ph = 0.0
    lp = 0.0
    for k in range(n):
        t = k / SR
        u = t / max(1e-6, dur)
        f = f_start * ((f_end / f_start) ** u)
        f *= 1.0 + 0.018 * math.sin(2 * math.pi * 11.0 * t) + 0.008 * math.sin(2 * math.pi * 31.0 * t)
        ph += 2 * math.pi * f / SR
        s = 0.0
        for h in range(1, harm + 1):
            s += math.sin(h * ph + 0.3 * h) / (h ** 0.9)
        lp = lp * (0.72 - 0.30 * u) + s * (0.28 + 0.30 * u)
        e = min(1.0, t / 0.05) * min(1.0, (dur - t) / 0.12)
        w = rng.uniform(-1, 1)
        s = math.tanh(lp * 0.75) * (1.0 - rough) + (w * 0.5 + math.tanh(lp * 0.4) * 0.5) * rough
        s *= e * amp
        L[i0 + k] += s * gl
        R[i0 + k] += s * gr


def riser(start, dur, f0=180.0, f1=1400.0, amp=0.16, pan=0.0):
    gl, gr = pan_gains(pan)
    i0 = int(start * SR)
    n = int(dur * SR)
    if i0 >= NS:
        return
    n = min(n, NS - i0)
    ph = 0.0
    for k in range(n):
        t = k / SR
        u = t / dur
        f = f0 * ((f1 / f0) ** (u ** 1.6))
        ph += 2 * math.pi * f / SR
        e = (u ** 2.2) * min(1.0, (1.0 - u) / 0.02)
        s = (math.sin(ph) * 0.5 + math.sin(ph * 1.5) * 0.22 + rng.uniform(-1, 1) * 0.3) * e * amp
        L[i0 + k] += s * gl
        R[i0 + k] += s * gr


# ---------------------------------------------------------------------------
# 1) Intro (0 - 3.9 s): drone, sitar plucks, engine start, riser
# ---------------------------------------------------------------------------
# tanpura-like drone D
dron = [(D2, 0.10, -0.25), (A2, 0.055, 0.25), (D3, 0.05, 0.0), (D2 * 2, 0.018, 0.35)]
for f, a, p in dron:
    gl, gr = pan_gains(p)
    i0 = 0
    n = int(15.7 * SR)
    for k in range(n):
        t = k / SR
        if t > 13.9:
            break
        e = min(1.0, t / 1.6)
        e *= 0.72 + 0.28 * math.exp(-((t - 13.9) / 0.9) ** 2) if t > 11.5 else 1.0
        trem = 0.86 + 0.14 * math.sin(2 * math.pi * 0.31 * t + f * 0.01)
        s = (math.sin(2 * math.pi * f * t) + 0.28 * math.sin(2 * math.pi * 2 * f * t + 0.5) +
             0.10 * math.sin(2 * math.pi * 3 * f * t + 1.1)) * e * trem * a * 0.42
        L[k] += s * gl
        R[k] += s * gr

# slow heartbeat sub pulses in intro
for tb in (0.2, 1.05, 1.9, 2.75):
    kick(tb, 0.34, 78, 34, 0.75)
kick(3.46, 0.36, 82, 34, 0.6)

# sitar intro phrase
for tb, nb, amp in ((0.55, 62, 0.20), (0.98, 66, 0.16), (1.42, 63, 0.17), (1.88, 62, 0.19),
                    (2.35, 69, 0.16), (2.74, 70, 0.17), (3.05, 69, 0.15), (3.40, 66, 0.17)):
    pluck(tb, midi(nb), 1.2, amp, pan=-0.22 if (nb % 2) else 0.22, bright=0.9)

# engine start: starter crank, catch, idle, rev
engine(0.85, 0.34, 22, 31, 0.20, -0.15, rough=0.75, harm=5)
engine(1.21, 1.65, 35, 38, 0.20, -0.15, rough=0.45, harm=6)
engine(2.86, 1.05, 36, 92, 0.26, -0.15, rough=0.35, harm=8)
whoosh(2.95, 0.95, 0.16, 0.1, True, 'pink')
riser(2.8, 1.1, 140, 1500, 0.15, 0.0)
# ignition thump + launch hit at 3.913
snare(3.913, 0.28)
kick(3.913, 0.72, 120, 38, 0.6)
whoosh(3.9, 1.25, 0.26, 0.0, False, 'white')
noise_at(3.98, 0.5, 0.10, 0.25, 'hi', lambda tn: (1 - tn) ** 2.0)   # tyre squeal / water spray hiss
engine(3.95, 2.6, 92, 150, 0.17, -0.15, rough=0.30, harm=8)

# ---------------------------------------------------------------------------
# 2) Main groove bars from beat 8 (3.478 s) until the explosion, then resumes at beat 36
# ---------------------------------------------------------------------------
def groove_bar(bar_idx, t0, level=1.0, fill=False, hats16=True):
    # kick / dhol pattern (16 steps)
    for st, a in ((0, 1.0), (3, 0.55), (6, 0.9), (8, 0.85), (10, 0.5), (11, 0.8), (14, 0.6)):
        kick(t0 + st * STEP, 0.58 * a * level, 120 + 8 * (st % 3), 40, 0.36)
    for st, a in ((2, 0.6), (4, 1.0), (7, 0.55), (10, 0.8), (12, 0.95), (13, 0.5), (15, 0.65)):
        tabla(t0 + st * STEP, 196 if st in (4, 12, 15) else 262, 0.22 * a * level, 0.22, 0.2 if st % 2 else -0.2, 0.12)
    for st in (4, 12):
        snare(t0 + st * STEP, 0.22 * level, -0.05)
    for st in (2, 10):
        clap(t0 + st * STEP, 0.13 * level, 0.18)
    for st in range(0, 16, 2):
        hat(t0 + st * STEP, (0.085 if st % 4 else 0.07) * level, 0.045, 0.28, open_=(st == 14))
    if hats16:
        for st in range(1, 16, 2):
            noise_at(t0 + st * STEP, 0.028, 0.045 * level, -0.30, 'hi', lambda tn: (1 - tn) ** 2.0)
    if fill:
        for j, st in enumerate((12.0, 12.5, 13.0, 13.5, 14.0, 14.5, 15.0, 15.25, 15.5, 15.75)):
            tabla(t0 + st * STEP, 230 + j * 14, 0.18 * level * (0.7 + 0.04 * j), 0.18, -0.25 + 0.05 * j, 0.2)


def bass_bar(t0, idx, level=1.0):
    # 8th-note ostinato in D with Bhairav colour (D-Eb-F#-G-A-Bb-C)
    seqs = [
        [D2, D2, D2, D2, D2, D2, Fs2, D2, G2, G2, G2, Fs2, Eb2, Eb2, D2, C3],
        [D2, D2, D2, D2, Fs2, Fs2, G2, Fs2, A2, A2, Bb2, A2, G2, G2, Fs2, Eb2],
    ]
    seq = seqs[idx % 2]
    for i, nb in enumerate(seq):
        dur = STEP * 1.75 if i % 2 == 0 else STEP * 0.95
        bass(t0 + i * STEP, midi(nb - 12 if nb > 45 else nb), dur, 0.34 * level, 0.0)


def chord_pad(t0, dur, notes, amp=0.09, pan=0.0):
    for nb in notes:
        saw_voice(t0, midi(nb), dur, amp, pan + (nb % 3 - 1) * 0.25, a=0.25, r=0.4, detune=0.007, harm=5)


bars = []
for b in range(8, 33, 4):          # bars starting at beat 8, 12, ..., beat 32 = 13.913 s
    t0 = b * BEAT
    if t0 >= 13.85:
        break
    bars.append(t0)
for i, t0 in enumerate(bars):
    b = 8 + i * 4
    lvl = 0.70 if t0 < 3.9 else (0.86 if t0 < 5.2 else 1.0)
    fill = (i == len(bars) - 2)
    groove_bar(b, t0, lvl, fill=fill)
    if t0 >= 3.85:
        bass_bar(t0, i, 1.0 if t0 > 5.0 else 0.8)
    if t0 >= 6.8:
        if (i % 4) < 2:
            chord_pad(t0, 4 * BEAT, (D2 + 12, A2 + 12, D3 + 12, Fs3 + 12), 0.045, -0.2)
        else:
            chord_pad(t0, 4 * BEAT, (C3, G3, C4, E5 - 12), 0.045, 0.2)

# lead flute melody over the street chase, entering at beat 24 (10.435 s)
mel_a = [(0.0, A4, 0.9), (0.9, Bb4, 0.45), (1.35, A4, 0.45), (1.8, G4, 0.9), (2.7, Fs4, 0.45), (3.15, G4, 0.45), (3.6, A4, 0.9),
         (4.5, D5, 1.35), (5.85, C5, 0.45), (6.3, Bb4, 0.45), (6.75, A4, 0.9), (7.65, G4, 0.45), (8.1, A4, 0.45), (8.55, Fs4, 0.9)]
t_fl = 24 * BEAT
for off, f, d in mel_a:
    if t_fl + off > 13.75:
        break
    flute(t_fl + off, f, d * BEAT, 0.135, -0.15)

# rival pass-by whooshes & spray
for tw, p, a in ((4.35, 0.45, 0.12), (5.28, -0.5, 0.14), (6.15, 0.55, 0.13), (7.9, -0.4, 0.13), (8.65, 0.4, 0.12)):
    whoosh(tw, 0.5, a, p, False, 'pink')

# ---------------------------------------------------------------------------
# 3) Stall crash at 9.75 s (frame 235): car skid, wood crash, glass, sparks, dust
# ---------------------------------------------------------------------------
whoosh(9.35, 0.45, 0.20, -0.35, True, 'hi')
metal_hit(9.74, 0.62, 240, 0.85, -0.3)
sub_drop(9.74, 95, 36, 0.7, 0.62, -0.2)
noise_at(9.74, 0.55, 0.36, 0.2, 'pink', lambda tn: (1 - tn) ** 1.7)
noise_at(9.76, 0.9, 0.20, 0.2, 'crackle', lambda tn: (1 - tn) ** 1.3)
glass_tinkle(9.78, 0.85, 0.11, 0.25, 34)
for tw in (10.05, 10.22, 10.55, 10.9, 11.35):
    tabla(tw, 150 + rng.uniform(0, 90), 0.12, 0.16, rng.uniform(-0.6, 0.6), 0.3)   # bouncing crates/fruit
whoosh(10.1, 1.2, 0.10, 0.0, False, 'pink')

# ---------------------------------------------------------------------------
# 4) Ramp turn, barrier hit, big explosion (13.58 / 13.95 s)
# ---------------------------------------------------------------------------
riser(11.7, 1.85, 190, 1700, 0.16, 0.0)
whoosh(12.35, 1.2, 0.11, -0.2, True, 'hi')     # tyre scrub on the turn
engine(12.1, 1.5, 140, 105, 0.10, -0.2, rough=0.5, harm=6)
metal_hit(13.575, 0.72, 330, 1.0, 0.15)
sub_drop(13.575, 120, 45, 0.55, 0.5, 0.1)
noise_at(13.58, 0.4, 0.28, 0.1, 'white', lambda tn: (1 - tn) ** 2.0)
glass_tinkle(13.6, 0.6, 0.10, 0.1, 22)

# explosion: 13.95 s
T_EX = 13.95
sub_drop(T_EX, 82, 21, 2.4, 0.95, 0.0)
noise_at(T_EX, 0.9, 0.62, 0.0, 'low', lambda tn: (1 - tn) ** 1.4 * min(1.0, tn * 40))
noise_at(T_EX, 0.55, 0.50, 0.0, 'white', lambda tn: (1 - tn) ** 2.3 * min(1.0, tn * 60))
noise_at(T_EX, 2.6, 0.26, 0.05, 'pink', lambda tn: (min(1.0, tn * 14) * (1 - tn) ** 1.6))
noise_at(T_EX + 0.05, 2.8, 0.20, 0.15, 'crackle', lambda tn: (1 - tn) ** 1.25 * min(1.0, tn * 20))
metal_hit(T_EX + 0.02, 0.5, 190, 1.4, 0.1)
glass_tinkle(T_EX + 0.06, 1.2, 0.10, -0.1, 40)
# rolling fire / secondary pops
noise_at(T_EX + 0.25, 2.4, 0.13, -0.05, 'low', lambda tn: math.sin(math.pi * tn) ** 0.8 * (0.7 + 0.3 * math.sin(tn * 45)))
for tp, a in ((14.55, 0.36), (14.92, 0.28), (15.21, 0.22), (15.52, 0.16)):
    sub_drop(tp, 75, 32, 0.35, a, rng.uniform(-0.3, 0.3))
    noise_at(tp, 0.25, a * 0.5, 0.0, 'pink', lambda tn: (1 - tn) ** 2.0)

# slow-motion breath 13.92 - 15.62: sitar bend + suspended pad, then riser back to the chase
pluck(14.12, midi(62), 1.7, 0.20, -0.2, bright=0.8, decay=1.9)
pluck(14.34, midi(69), 1.5, 0.17, 0.25, bright=0.8, decay=1.9)
pluck(14.58, midi(66), 1.3, 0.15, -0.1, bright=0.8, decay=1.9)
chord_pad(13.95, 1.65, (D2 + 12, A2 + 12, D3 + 12, A3 + 12), 0.075, 0.0)
saw_voice(13.95, midi(65), 1.65, 0.05, 0.2, a=0.3, r=0.6, harm=4)
riser(15.15, 0.50, 220, 1600, 0.14, 0.0)
kick(15.652, 0.75, 128, 38, 0.6)
snare(15.652, 0.30)

# ---------------------------------------------------------------------------
# 5) Stunt / flyover groove from beat 36 (15.652 s) to the end
# ---------------------------------------------------------------------------
last_bar_starts = [b * BEAT for b in range(36, 60, 4)]
for i, t0 in enumerate(last_bar_starts):
    if t0 > 24.4:
        break
    lvl = 0.96 if t0 < 20.8 else 1.05
    groove_bar(40 + i, t0, lvl, fill=(i == 4), hats16=True)
    bass_bar(t0, i + 1, 1.0)

# pads for scale / lift
prog = [(36, (D2 + 12, A2 + 12, D3 + 12, Fs3 + 12)),
        (40, (C3, G3, C4, E5 - 12)),
        (44, (D2 + 12, A2 + 12, D3 + 12, Fs3 + 12)),
        (48, (Bb2 + 12, F3 + 12, Bb3 + 12, D4 + 12)),
        (52, (C3, G3, C4, E5 - 12)),
        (56, (D2 + 12, A2 + 12, D3 + 12, A3 + 12))]
for b, notes in prog:
    t0 = b * BEAT
    chord_pad(t0, min(4 * BEAT, 25.0 - t0), notes, 0.062, -0.15 if b % 8 == 0 else 0.15)

# flute/sitar melody for the stunt + finale (phrase B)
mel_b = [(0.0, D5, 0.9), (0.9, Eb5, 0.45), (1.35, D5, 0.45), (1.8, C5, 0.9), (2.7, A4, 0.45), (3.15, Bb4, 0.45),
         (3.6, A4, 0.9), (4.5, G4, 0.45), (4.95, Fs4, 0.45), (5.4, G4, 0.9), (6.3, A4, 1.35), (7.65, D5, 1.35)]
t_mb = 40 * BEAT   # 17.39 s
for off, f, d in mel_b:
    tt = t_mb + off * BEAT
    if tt > 24.1:
        break
    flute(tt, f, d * BEAT, 0.15, -0.12)
    if tt > 20.8:   # double the finale hook with sitar an octave below
        pluck(tt, f * 0.5, d * BEAT * 1.8, 0.14, 0.28, bright=1.0, decay=2.8)

# finale phrase C (top of the last 4 s)
mel_c = [(0.0, A4, 0.45), (0.45, D5, 0.45), (0.9, Eb5, 0.9), (1.8, D5, 0.45), (2.25, C5, 0.45), (2.7, D5, 1.8)]
t_mc = 52 * BEAT   # 22.61 s
for off, f, d in mel_c:
    tt = t_mc + off * BEAT
    if tt > 24.7:
        break
    flute(tt, f, d * BEAT, 0.16, 0.05)
    pluck(tt, f * 0.5, min(1.6, d * BEAT * 2.2), 0.15, -0.25, bright=1.1, decay=2.6)
kick(22.609, 0.8, 126, 36, 0.7)
sub_drop(22.609, 70, 30, 1.6, 0.42, 0.0)
# final big chord stinger
saw_voice(22.609, D2 * 2, 2.2, 0.12, 0.0, a=0.02, r=1.2, harm=6)
saw_voice(22.609, A2 * 2, 2.0, 0.09, -0.3, a=0.02, r=1.2, harm=5)
saw_voice(22.609, D4, 2.0, 0.07, 0.3, a=0.02, r=1.2, harm=5)

# bike stunt engines: Bike A wheelie 15.15-17.05, Bike B run-up + jump 17.15-18.4
engine(15.20, 1.85, 210, 300, 0.115, 0.45, rough=0.30, harm=8)
whoosh(15.25, 1.7, 0.09, 0.4, False, 'hi')
engine(16.55, 0.62, 150, 265, 0.13, 0.35, rough=0.25, harm=8)
engine(17.17, 1.20, 265, 330, 0.13, 0.3, rough=0.20, harm=9)
whoosh(17.20, 1.15, 0.10, 0.35, True, 'pink')
kick(18.35, 0.40, 105, 45, 0.3)
noise_at(18.35, 0.30, 0.13, 0.3, 'crackle', lambda tn: (1 - tn) ** 1.6)
# flyover smoke gate + hero pass-bys
whoosh(17.62, 0.35, 0.11, 0.0, False, 'pink')
whoosh(18.85, 0.30, 0.09, -0.1, False, 'pink')
engine(19.9, 1.8, 105, 132, 0.14, -0.25, rough=0.22, harm=8)
whoosh(21.02, 0.60, 0.34, 0.0, True, 'pink')      # hero rushes the camera (pass at 21.32 s)
whoosh(21.30, 0.55, 0.36, 0.0, False, 'pink')
sub_drop(21.28, 82, 34, 0.7, 0.42, 0.0)
whoosh(22.85, 0.35, 0.09, 0.2, False, 'pink')

# ---------------------------------------------------------------------------
# 6) Mix bus: subtle stereo echo, soft clip, fades, normalise, write WAV
# ---------------------------------------------------------------------------
# short stereo ping-pong echo for space (very low mix)
d1, d2 = int(0.137 * SR), int(0.211 * SR)
for i in range(NS - d2 - 1, -1, -1):
    L[i + d1] += 0.055 * R[i]
    R[i + d2] += 0.055 * L[i]

# gentle master high-pass (DC / rumble control) & fades
fade_in = int(0.35 * SR)
fade_out = int(1.05 * SR)
peak = 0.0001
for i in range(NS):
    g = 1.0
    if i < fade_in:
        g = i / fade_in
    if i > NS - fade_out:
        g = min(g, (NS - i) / fade_out)
    l = math.tanh(L[i] * 1.15) * g
    r = math.tanh(R[i] * 1.15) * g
    L[i] = l
    R[i] = r
    m = max(abs(l), abs(r))
    if m > peak:
        peak = m
norm = 0.92 / peak
outdir = os.path.join(ROOT, "renders", "audio")
os.makedirs(outdir, exist_ok=True)
outpath = os.path.join(outdir, "masala_score.wav")
pcm = array.array('h', [0]) * (NS * 2)
for i in range(NS):
    pcm[2 * i] = int(max(-1.0, min(1.0, L[i] * norm)) * 32767)
    pcm[2 * i + 1] = int(max(-1.0, min(1.0, R[i] * norm)) * 32767)
with wave.open(outpath, 'wb') as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print(f"AUDIO_WRITTEN {outpath} duration={len(pcm) // 2 / SR:.2f}s peak_before_norm={peak:.3f} norm_gain={norm:.3f}")
