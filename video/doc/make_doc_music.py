"""Quiet original score for the SHARRI CENTER history film.

Felt-piano arpeggios, soft strings, long reverb. No drums, no bass hits,
no risers. Deliberately mixed very low (about -28 dBFS RMS) so it sits far
under the photographs and the Albanian text.
"""
import math
import wave

import numpy as np

import doc_timeline as T

SR = 44100
DUR = T.DUR
N = int(SR * DUR)
rng = np.random.default_rng(2000)
TAU = 2 * math.pi


def m2f(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def decay(n, tau):
    return np.exp(-np.arange(n) / (tau * SR))


def fft_filter(x, lo=None, hi=None):
    n = len(x)
    if n < 512:
        return x
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    m = np.ones_like(f)
    if lo:
        m *= 1.0 / (1.0 + (lo / np.maximum(f, 1e-6)) ** 14.0)
    if hi:
        m *= 1.0 / (1.0 + (f / hi) ** 14.0)
    return np.fft.irfft(X * m, n)


def saw(freq, n, harmonics=10, tilt=1.25):
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k in range(1, harmonics + 1):
        if freq * k > SR * 0.42:
            break
        out += np.sin(TAU * freq * k * t + rng.random() * 0.5) / (k ** tilt)
    return out * 0.5


def piano(midi, dur=3.4, gain=1.0, vel=0.55):
    """soft felt piano: few partials, quick attack, long even decay"""
    f = m2f(midi)
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for mul, amp, dec in ((1.0, 1.0, 1.0), (2.0, 0.30, 0.55), (3.0, 0.12, 0.38),
                          (4.02, 0.05, 0.26), (5.4, 0.02, 0.18)):
        out += np.sin(TAU * f * mul * t + rng.random()) * amp * np.exp(-t / (dur * 0.34 * dec))
    out *= np.minimum(1.0, t / 0.008)
    out *= (1.0 - 0.25 * np.exp(-t / 0.05))          # softer hammer
    body = np.sin(TAU * f * 0.5 * t) * np.exp(-t / 1.1) * 0.05
    return (out + body) * gain * vel * 0.30


def strings(midis, dur, gain=1.0, cutoff=1500.0):
    n = int(dur * SR)
    L = np.zeros(n)
    R = np.zeros(n)
    for m in midis:
        f = m2f(m)
        for det, ch in ((-0.22, 0), (0.19, 1), (0.0, 0), (0.34, 1)):
            v = saw(f * 2 ** (det / 1200.0), n)
            if ch == 0:
                L += v
            else:
                R += v
    L = fft_filter(L, lo=80.0, hi=cutoff)
    R = fft_filter(R, lo=80.0, hi=cutoff)
    mid = (L + R) * 0.5
    L = mid * 0.9 + L * 0.3
    R = mid * 0.9 + R * 0.3
    t = np.arange(n) / SR
    e = np.minimum(1.0, t / 2.2) ** 1.4 * np.clip((dur - t) / 2.4, 0, 1)
    lfo = 1.0 + 0.05 * np.sin(TAU * 0.09 * t)
    g = gain * e * lfo / (len(midis) * 7.0)
    return np.stack([L * g, R * g], 1)


def place(buf, sig, at, gain=1.0, pan=0.0):
    i = int(round(at * SR))
    if i >= N:
        return
    n = min(len(sig), N - i)
    if sig.ndim == 1:
        l = 0.5 * (1 - pan) + 0.5
        r = 0.5 * (1 + pan) + 0.5
        buf[i:i + n, 0] += sig[:n] * gain * l * 0.7
        buf[i:i + n, 1] += sig[:n] * gain * r * 0.7
    else:
        buf[i:i + n] += sig[:n] * gain


def reverb(x, rt=3.4, mix=0.45):
    n_ir = int(rt * SR)
    t = np.arange(n_ir) / SR
    wet = np.zeros_like(x)
    for ch in range(2):
        nz = fft_filter(rng.standard_normal(n_ir), lo=140.0, hi=6500.0)
        ir = nz * np.exp(-t / (rt * 0.40))
        ir /= np.abs(ir).max() * 5.5
        L = len(x) + n_ir
        nf = 1 << (L - 1).bit_length()
        wet[:, ch] = np.fft.irfft(np.fft.rfft(x[:, ch], nf) * np.fft.rfft(ir, nf), nf)[:len(x)]
    return x * (1 - mix) + wet * mix * 5.5


# D major: Dmaj7 - Bm7 - Gmaj7 - A  (one chord per bar, 68 BPM)
BAR = 4 * 60.0 / 68.0
CHORDS = [
    dict(root=50, pad=[57, 62, 66, 69], arp=[62, 66, 69, 74, 78]),
    dict(root=47, pad=[54, 57, 62, 66], arp=[59, 62, 66, 71, 74]),
    dict(root=43, pad=[55, 59, 62, 66], arp=[55, 59, 62, 67, 71]),
    dict(root=45, pad=[57, 61, 64, 69], arp=[57, 61, 64, 69, 73]),
]
SCALE = [62, 64, 66, 69, 71, 74, 76, 78]


def energy(t):
    """how full the arrangement is at time t (0..1)"""
    pts = [(0, 0.25), (28, 0.45), (150, 0.55), (260, 0.62),
           (320, 0.70), (420, 0.55), (470, 0.75), (DUR, 0.2)]
    for (t0, e0), (t1, e1) in zip(pts, pts[1:]):
        if t0 <= t <= t1:
            k = (t - t0) / max(1e-6, t1 - t0)
            k = k * k * (3 - 2 * k)
            return e0 + (e1 - e0) * k
    return 0.4


def build():
    out = np.zeros((N, 2))
    nbars = int(DUR / BAR) + 1

    for b in range(nbars):
        t0 = b * BAR
        if t0 >= DUR:
            break
        ch = CHORDS[b % 4]
        e = energy(t0)

        # strings pad, very soft, on most bars
        if e > 0.35 and (b % 2 == 0):
            dur = BAR * 2 + 1.4
            out_s = strings(ch["pad"], dur, gain=0.5 * e, cutoff=1250 + 450 * e)
            place(out, out_s, t0, 1.0)

        # piano arpeggio: 8 gentle 8ths, some rests
        notes = ch["arp"]
        pattern = [0, 2, 1, 3, 2, 4, 1, 2]
        for i, k in enumerate(pattern):
            if rng.random() < 0.22:
                continue
            at = t0 + i * BAR / 8.0
            if at >= DUR:
                break
            m = notes[k % len(notes)]
            vel = (0.55 + 0.45 * (i % 2 == 0)) * (0.55 + 0.45 * e)
            place(out, piano(m, 3.6, 1.0, vel), at,
                  0.55 + 0.25 * rng.random(), pan=(rng.random() - 0.5) * 0.5)

        # sparse melody in the upper register, every other phrase
        if b % 4 in (1, 2) and rng.random() < 0.55:
            m = SCALE[int(rng.integers(0, len(SCALE)))]
            place(out, piano(m + 12, 4.2, 1.0, 0.5), t0 + BAR * 0.5,
                  0.40, pan=(rng.random() - 0.5) * 0.35)
        if b % 8 in (5, 6):
            place(out, piano(SCALE[2] + 12, 5.0, 1.0, 0.45), t0 + BAR * 0.25, 0.34)

    # long resolve under the logo
    final = [50, 57, 62, 66, 69, 74]
    place(out, strings(final, min(26.0, DUR - 467.5 + 6), gain=0.75, cutoff=1600),
          467.5, 1.0)
    for i, m in enumerate([74, 78, 81, 86]):
        place(out, piano(m, 7.0, 1.0, 0.5), 469.5 + i * 1.4, 0.5,
              pan=(0.25 if i % 2 else -0.25))

    out = reverb(out, rt=3.6, mix=0.46)

    # gentle master: no limiting needed at this level
    rms = np.sqrt((out ** 2).mean())
    out *= 10 ** (-28.0 / 20.0) / max(rms, 1e-9)

    # fades
    fi = int(4.0 * SR)
    out[:fi] *= np.linspace(0, 1, fi)[:, None] ** 1.5
    fo = int(7.0 * SR)
    out[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 1.6
    out = np.clip(out, -0.5, 0.5)
    return out


def write_wav(path, data):
    pcm = (data * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    import sys
    p = sys.argv[1] if len(sys.argv) > 1 else "build/score_doc.wav"
    mix = build()
    write_wav(p, mix)
    print(f"{p}  {len(mix)/SR:.1f}s  peak {np.abs(mix).max():.3f} "
          f"rms {20*np.log10(np.sqrt((mix**2).mean())):.1f} dBFS")
