#!/usr/bin/env python3
"""
SHARRI CENTER — LOJË SHPËRBLYESE 2026/2027
Score v2 ("Drita e mëngjesit") — original, rights-free, generated from scratch.

Deliberately NOT the v1 cue: v1 was 96 BPM in A with an A–F#m7–D–E felt-piano
eighth-note pattern. This one is 66 BPM in D, 6/8 lilt, no felt piano:
  * warm detuned pad bed (sine + soft saw, slow attack)
  * celesta / music-box arpeggio in the high register
  * muted low "bass drum-less" root plucks for pulse only
  * glassy bell accents on the lift
Everything is low-passed and rolled off so it can sit far under the pictures.
"""
import os
import wave

import numpy as np

SR = 44100
DUR = 24.60
BPM = 66.0
BEAT = 60.0 / BPM          # 0.909 s -> dotted-quarter pulse (6/8 lilt)
BAR = BEAT * 3             # 2.727 s
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "build", "promo_score_v2.wav")

rng = np.random.default_rng(20262027)


def note(name):
    """'D3' -> Hz"""
    steps = {"C": -9, "C#": -8, "D": -7, "D#": -6, "E": -5, "F": -4, "F#": -3,
             "G": -2, "G#": -1, "A": 0, "A#": 1, "B": 2}
    p, oc = name[:-1], int(name[-1])
    return 440.0 * 2 ** ((steps[p] + (oc - 4) * 12) / 12.0)


def env(n, a, d, s, r, sr=SR):
    """attack / decay-to-sustain / sustain / release, sample counts"""
    e = np.zeros(n, dtype=np.float64)
    a, d, r = int(a * sr), int(d * sr), int(r * sr)
    a = max(a, 1)
    e[:a] = np.linspace(0, 1, a) ** 1.5
    dd = min(d, n - a)
    if dd > 0:
        e[a:a + dd] = 1.0 - (1.0 - s) * (np.linspace(0, 1, dd) ** 0.7)
    e[a + dd:] = s
    if r > 0:
        rr = min(r, n)
        e[n - rr:] *= np.linspace(1, 0, rr) ** 2
    return e


def lp(x, cutoff):
    """one-pole low pass, vectorised via lfilter-free recursive trick"""
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    # block-wise recursion is slow in python; use scipy-free FFT shaping instead
    n = len(x)
    Xf = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    H = 1.0 / np.sqrt(1.0 + (f / cutoff) ** 4)     # gentle 12 dB/oct
    return np.fft.irfft(Xf * H, n)


def pad(freq, dur, amp=0.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    parts = []
    for h, g, det in ((1, 1.0, 0.0), (2, 0.22, 0.15), (3, 0.10, -0.2), (4, 0.045, 0.3)):
        parts.append(g * np.sin(2 * np.pi * (freq * h + det) * t))
    x = np.sum(parts, axis=0)
    # slow movement so the pad breathes instead of sounding like a held sine
    x *= 0.85 + 0.15 * np.sin(2 * np.pi * 0.11 * t + freq)
    e = env(n, 0.9, dur * 0.5, 0.75, 1.6)
    return amp * x * e


def pluck(freq, dur, amp=0.2, bright=7):
    """hammered-string / music-box tone"""
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for h in range(1, bright + 1):
        g = 1.0 / (h ** 2.1)
        x += g * np.sin(2 * np.pi * freq * h * t + rng.uniform(0, 6.28)) * np.exp(-t * (2.2 + h * 1.4))
    e = np.minimum(1.0, t / 0.004)
    return amp * x * e


def bell(freq, dur=3.5, amp=0.12):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * freq * t) * np.exp(-t * 1.1)
         + 0.5 * np.sin(2 * np.pi * freq * 2.76 * t) * np.exp(-t * 2.4)
         + 0.22 * np.sin(2 * np.pi * freq * 5.4 * t) * np.exp(-t * 4.0))
    return amp * x * np.minimum(1.0, t / 0.01)


def add(buf, x, at):
    i = int(at * SR)
    j = min(len(buf), i + len(x))
    if i < len(buf):
        buf[i:j] += x[:j - i]


def reverb(x, wet=0.30, rt=2.4, pre=0.02):
    n_ir = int(rt * SR)
    ir = rng.normal(0, 1, n_ir) * np.exp(-np.linspace(0, 7, n_ir))
    ir = lp(ir, 5200)
    ir /= np.max(np.abs(ir))
    ir = np.concatenate([np.zeros(int(pre * SR)), ir]) * 0.5
    L = len(x) + len(ir)
    nfft = 1 << (L - 1).bit_length()
    w = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[:len(x)]
    return (1 - wet) * x + wet * w / (np.max(np.abs(w)) + 1e-9)


# ----------------------------------------------------------------------------
# harmony: D  –  Bm7  –  Gmaj7  –  A(sus)  |  one chord per bar, 9 bars
# (v1 was A – F#m7 – D – E at 96 BPM with an 8th-note piano; nothing repeats here)
CH = [
    ("D2",  ["D4", "F#4", "A4", "C#5"]),
    ("B1",  ["B3", "D4", "F#4", "A4"]),
    ("G1",  ["G3", "B3", "D4", "F#4"]),
    ("A1",  ["A3", "C#4", "E4", "G4"]),
    ("D2",  ["D4", "F#4", "A4", "E5"]),
    ("G1",  ["G3", "B3", "D4", "A4"]),
    ("B1",  ["B3", "D4", "F#4", "C#5"]),
    ("A1",  ["A3", "C#4", "E4", "B4"]),
    ("D2",  ["D4", "F#4", "A4", "D5"]),
]

n = int(DUR * SR)
voice = np.zeros(n)
bass = np.zeros(n)
spark = np.zeros(n)

for b in range(9):
    t0 = b * BAR
    if t0 >= DUR:
        break
    root, chord = CH[b]
    dur = min(BAR * 1.15, DUR - t0)
    # pad bed: chord tones, slightly staggered so it blooms
    for i, nm in enumerate(chord):
        voice_add = pad(note(nm) / 2, dur * 1.02, amp=0.055)
        add(voice, voice_add, t0 + i * 0.045)
    # low root, muted and short (pulse, never a beat)
    for k in range(3):
        add(bass, pluck(note(root) / 2, 1.5, amp=0.16, bright=4), t0 + k * BEAT + 0.02)
    # celesta arpeggio — 6 eighth-ish notes per bar, 6/8 lilt
    if b >= 1:
        pat = [chord[0], chord[2], chord[1], chord[3], chord[2], chord[0]]
        for k, nm in enumerate(pat):
            at = t0 + k * (BEAT * 0.5)
            if at > DUR - 0.6:
                break
            amp = 0.085 if b < 6 else 0.10
            add(spark, pluck(note(nm) * 2, 1.7, amp=amp, bright=6), at)
    # bell accent at the two structural moments
    if b in (1, 5):
        add(spark, bell(note(chord[3]) * 2, 3.2, 0.075), t0 + 0.05)

# soft 24 s swell so the cue starts from nothing and leaves nothing behind
sw = np.ones(n)
sw[:int(1.6 * SR)] = np.linspace(0, 1, int(1.6 * SR)) ** 1.6
sw[-int(3.0 * SR):] = np.linspace(1, 0, int(3.0 * SR)) ** 2.0

mix = 1.0 * voice + 0.85 * bass + 0.9 * spark
mix = lp(mix, 6200)          # warm, no fizz
mix *= sw

# gentle stereo: pad wide, bells centred, a touch of Haas on the arpeggio
left = reverb(mix, wet=0.34) * 1.0
right = reverb(np.roll(mix, int(0.011 * SR)) * 0.985, wet=0.34) * 1.0
lr = np.stack([left[:n], right[:n]], axis=1)

# normalise to a deliberately quiet target (RMS ~ -22.5 dBFS, peak ~ -10)
rms = np.sqrt(np.mean(lr ** 2))
lr *= 10 ** (-22.5 / 20) / max(rms, 1e-9)
pk = np.max(np.abs(lr))
if pk > 10 ** (-9.0 / 20):
    lr *= 10 ** (-9.0 / 20) / pk
fade = int(0.35 * SR)
lr[:fade] *= np.linspace(0, 1, fade)[:, None]
lr[-fade:] *= np.linspace(1, 0, fade)[:, None]

os.makedirs(os.path.dirname(OUT), exist_ok=True)
pcm = np.clip(lr, -1, 1)
pcm = (pcm * 32767).astype("<i2")
with wave.open(OUT, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("wrote", OUT, f"{len(pcm)/SR:.2f}s", f"peak {np.max(np.abs(lr)):.3f}",
      f"rms {np.sqrt(np.mean(lr**2)):.4f} ({20*np.log10(np.sqrt(np.mean(lr**2))):.1f} dBFS)")
