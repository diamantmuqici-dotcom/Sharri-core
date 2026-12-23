"""Score for the 2026/2027 give-away spot -- original, gentle, no drums.

Felt piano ostinato + warm pad + soft sub, 96 BPM, A major -> F#m7 -> D -> E.
Normalised to about -22 dBFS RMS: present, never louder than the picture.
"""
import sys
import wave

import numpy as np

SR = 44100
BPM = 96.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT
DUR = float(sys.argv[2]) if len(sys.argv) > 2 else 24.6
OUT = sys.argv[1] if len(sys.argv) > 1 else "build/promo_score.wav"
rng = np.random.default_rng(4)

n = int(DUR * SR)
mix = np.zeros((n, 2), dtype=np.float32)
t_all = np.arange(n) / SR


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


def env(ns, a, d, s, r, sus=0.6):
    a_n, d_n, r_n = int(a * SR), int(d * SR), int(r * SR)
    s_n = max(0, ns - a_n - d_n - r_n)
    e = np.concatenate([
        np.linspace(0, 1, max(1, a_n), dtype=np.float32),
        np.linspace(1, sus, max(1, d_n), dtype=np.float32),
        np.full(s_n, sus, dtype=np.float32),
        np.linspace(sus, 0, max(1, r_n), dtype=np.float32),
    ])
    return e[:ns]


def piano(midi, dur, vel=1.0):
    """felt piano: soft attack, few harmonics, slight detune"""
    f = hz(midi)
    ns = int(dur * SR)
    t = np.arange(ns) / SR
    out = np.zeros(ns, dtype=np.float32)
    for k, amp in ((1, 1.0), (2, 0.30), (3, 0.13), (4, 0.05)):
        det = 1 + rng.normal(0, 0.0006)
        out += amp * np.sin(2 * np.pi * f * k * det * t) * np.exp(-t * (1.4 + 0.7 * k))
    out += 0.06 * rng.normal(0, 1, ns) * np.exp(-t * 45)          # felt hammer
    a = int(0.012 * SR)
    out[:a] *= np.linspace(0, 1, a)
    return (out * vel * 0.5).astype(np.float32)


def pad(midis, dur, vel=0.5):
    ns = int(dur * SR)
    t = np.arange(ns) / SR
    out = np.zeros(ns, dtype=np.float32)
    for m in midis:
        f = hz(m)
        for det in (0.9965, 1.0, 1.0035):
            out += np.sin(2 * np.pi * f * det * t + rng.uniform(0, 6.28)) * 0.33
    out /= max(1, len(midis) * 3)
    e = env(ns, 0.5, 0.6, 0.75, 0.9, sus=0.75)
    return (out * e * vel).astype(np.float32)


def place(buf, sig, at, gain=1.0):
    i = int(at * SR)
    j = min(len(buf), i + len(sig))
    if i >= len(buf):
        return
    buf[i:j, 0] += sig[: j - i] * gain
    buf[i:j, 1] += sig[: j - i] * gain


# A  F#m7  D  E   (2 bars each round)
CH = {
    "A":  ([57, 61, 64, 69], [45]),
    "F#m": ([54, 57, 61, 64], [42]),
    "D":  ([50, 54, 57, 62], [38]),
    "E":  ([52, 56, 59, 64], [40]),
}
ORDER = ["A", "F#m", "D", "E", "A", "F#m", "D", "E", "A", "F#m", "D", "E"]

bars = int(np.ceil(DUR / BAR)) + 1
for b in range(bars):
    chord = CH[ORDER[b % len(ORDER)]]
    start = b * BAR
    if start > DUR:
        break
    # pad
    p = pad(chord[0], BAR * 1.05, 0.30)
    place(mix, p, start, 0.95)
    # sub
    ns = int(BAR * SR)
    tb = np.arange(ns) / SR
    sub = np.sin(2 * np.pi * hz(chord[1][0]) * tb) * env(ns, 0.06, 0.2, 0.7, 0.3, 0.55)
    place(mix, (sub * 0.22).astype(np.float32), start, 1.0)
    # piano ostinato: 8 eighth notes, arpeggio through the chord
    for i in range(8):
        if rng.random() < 0.14:
            continue
        note = chord[0][i % len(chord[0])] + (12 if i in (3, 6) else 0)
        vel = 0.55 + 0.25 * (i % 2 == 0) + rng.normal(0, 0.04)
        place(mix, piano(note, BEAT * 2.2, vel), start + i * BEAT / 2, 0.55)
    # sparkle on the second half
    if b % 2 == 1:
        place(mix, piano(chord[0][-1] + 12, BEAT * 3, 0.30), start + 2.5 * BEAT, 0.45)

# soft air / room tone hiss
air = rng.normal(0, 1, n).astype(np.float32)
air = np.convolve(air, np.ones(70, dtype=np.float32) / 70, mode="same") * 0.010
mix[:, 0] += air
mix[:, 1] += np.roll(air, 311)

# gentle low-pass to keep it warm
k = np.hanning(9) / np.hanning(9).sum()
for ch in range(2):
    mix[:, ch] = np.convolve(mix[:, ch], k, mode="same")

# fades
fi = int(0.5 * SR)
mix[:fi] *= np.linspace(0, 1, fi)[:, None]
fo = int(2.2 * SR)
mix[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 1.4

# loudness: quiet but audible
rms = np.sqrt(np.mean(mix ** 2))
target = 10 ** (-22 / 20)
mix *= target / rms
peak = np.abs(mix).max()
if peak > 0.5:
    mix *= 0.5 / peak

stereo = np.stack([mix[:, 0], mix[:, 1]], axis=1)
pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
with wave.open(OUT, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print(f"{OUT}  {len(stereo)/SR:.2f}s  peak {np.abs(stereo).max():.3f}  rms {20*np.log10(np.sqrt(np.mean(stereo**2))):.1f} dBFS")
