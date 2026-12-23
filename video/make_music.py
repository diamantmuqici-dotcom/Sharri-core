"""Original cinematic score for the SHARRI CENTER brand film.

Everything here is synthesised from scratch (oscillators + noise + convolution
reverb) so the finished advert carries no third-party audio rights at all --
safe for TikTok / Instagram / Facebook.

100 BPM, D minor, 48 s.  Cuts in timeline.py are all on the beat grid.
"""
import math
import wave

import numpy as np

import timeline as TL

SR = 44100
N = int(SR * TL.DUR)
BEAT = TL.BEAT          # 0.6
BAR = TL.BAR            # 2.4
rng = np.random.default_rng(20261223)

TAU = 2.0 * math.pi


# ----------------------------------------------------------------- helpers
def m2f(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def zeros():
    return np.zeros(N, dtype=np.float64)


def place(buf, sig, at, gain=1.0):
    """Mix a mono/stereo signal into the stereo bus at time `at`."""
    i = int(round(at * SR))
    if i >= N:
        return
    n = min(len(sig), N - i)
    if sig.ndim == 1:
        buf[i:i + n, 0] += sig[:n] * gain
        buf[i:i + n, 1] += sig[:n] * gain
    else:
        buf[i:i + n] += sig[:n] * gain


def env_ar(n, a, r_shape=3.0):
    """attack / exponential decay envelope of n samples."""
    a = max(1, int(a * SR))
    e = np.ones(n)
    e[:min(n, a)] = np.linspace(0.0, 1.0, min(n, a)) ** 0.7
    d = np.linspace(0.0, 1.0, n) ** r_shape
    return e * (1.0 - d) + e * 0.0


def decay(n, tau):
    return np.exp(-np.arange(n) / (tau * SR))


def saw(freq, n, harmonics=14, tilt=1.0):
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k in range(1, harmonics + 1):
        if freq * k > SR * 0.45:
            break
        out += np.sin(TAU * freq * k * t) / (k ** tilt)
    return out * 0.55


def fft_filter(x, lo=None, hi=None, lo_soft=0.6, hi_soft=0.6):
    """Smooth band filter in the frequency domain (no scipy needed)."""
    n = len(x)
    if n < 512:
        return x
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    m = np.ones_like(f)
    if lo:
        m *= 1.0 / (1.0 + (lo / np.maximum(f, 1e-6)) ** (4 * lo_soft * 4))
    if hi:
        m *= 1.0 / (1.0 + (f / hi) ** (4 * hi_soft * 4))
    return np.fft.irfft(X * m, n)


def noise(n):
    return rng.standard_normal(n) * 0.5


def reverb(x, rt=2.2, mix=0.32, pre=0.02):
    """Convolution reverb with a generated stereo impulse response."""
    n_ir = int(rt * SR)
    t = np.arange(n_ir) / SR
    ir = np.zeros((n_ir, 2))
    for ch in range(2):
        nz = rng.standard_normal(n_ir)
        nz = fft_filter(nz, lo=180, hi=6800)
        ir[:, ch] = nz * np.exp(-t / (rt * 0.42))
        ir[:int(pre * SR), ch] = 0.0
        # a few early reflections so it reads like a hall, not a plate
        for d, g in ((0.031, 0.5), (0.047, 0.38), (0.071, 0.26), (0.103, 0.18)):
            j = int((pre + d) * SR)
            if j < n_ir:
                ir[j, ch] += g * (1 if ch == 0 else -1) * 3.0
    ir /= np.abs(ir).max() * 6.0

    wet = np.zeros((len(x), 2))
    for ch in range(2):
        L = len(x) + n_ir
        nfft = 1 << (L - 1).bit_length()
        Xf = np.fft.rfft(x[:, ch], nfft)
        If = np.fft.rfft(ir[:, ch], nfft)
        wet[:, ch] = np.fft.irfft(Xf * If, nfft)[:len(x)]
    return x * (1.0 - mix) + wet * (mix * 6.0)


# ---------------------------------------------------------------- voices
def kick(gain=1.0, dur=0.42):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 118.0 * np.exp(-t / 0.045) + 44.0
    body = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / 0.16)
    click = noise(int(0.006 * SR)) * np.linspace(1, 0, int(0.006 * SR))
    body[:len(click)] += click * 0.35
    return np.tanh(body * 1.6) * gain


def sub(freq, dur, gain=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    e = np.minimum(1.0, t / 0.02) * np.exp(-t / (dur * 0.55))
    return np.sin(TAU * freq * t) * e * gain


def hat(dur=0.06, gain=1.0):
    n = int(dur * SR)
    h = fft_filter(noise(n), lo=7200.0, hi=15000.0)
    return h * decay(n, dur * 0.32) * gain


def shaker(gain=1.0, dur=0.05):
    n = int(dur * SR)
    h = fft_filter(noise(n), lo=8500.0, hi=15500.0)
    return h * decay(n, dur * 0.30) * gain


def snare(gain=1.0):
    n = int(0.22 * SR)
    nz = fft_filter(noise(n), lo=1200.0, hi=8200.0) * decay(n, 0.075)
    t = np.arange(n) / SR
    tone = np.sin(TAU * 186 * t) * decay(n, 0.055) * 0.5
    return (nz * 1.5 + tone) * gain


def clap(gain=1.0):
    n = int(0.26 * SR)
    out = np.zeros(n)
    for i, d in enumerate((0.0, 0.011, 0.023, 0.036)):
        j = int(d * SR)
        seg = fft_filter(noise(n - j), lo=900.0, hi=6000.0) * decay(n - j, 0.055)
        out[j:] += seg * (0.9 if i == 0 else 0.55)
    return out * gain


def bell(midi, dur=2.2, gain=1.0, bright=1.0):
    f = m2f(midi)
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k, (mul, amp, dd) in enumerate(
            ((1.0, 1.0, 1.0), (2.001, 0.45, 0.62), (3.004, 0.22, 0.42),
             (4.21, 0.11, 0.30), (5.43, 0.06 * bright, 0.22))):
        out += np.sin(TAU * f * mul * t + rng.random() * 0.4) * amp * np.exp(-t / (dur * 0.26 * dd))
    out *= np.minimum(1.0, t / 0.004)
    # soft hammer
    out[:int(0.01 * SR)] += noise(int(0.01 * SR)) * 0.05
    return out * gain * 0.5


def pad_chord(midis, dur, gain=1.0, cutoff=2100.0, attack=0.35):
    n = int(dur * SR)
    left = np.zeros(n)
    right = np.zeros(n)
    for m in midis:
        f = m2f(m)
        for det, ch in ((-0.35, 0), (0.31, 1), (0.0, 0), (0.55, 1)):
            v = saw(f * 2 ** (det / 1200.0), n, harmonics=12, tilt=1.15)
            if ch == 0:
                left += v
            else:
                right += v
    left = fft_filter(left, lo=70.0, hi=cutoff)
    right = fft_filter(right, lo=70.0, hi=cutoff)
    # keep the bed mono-compatible: strong centre, gentle width
    mid = (left + right) * 0.5
    left = mid * 0.95 + left * 0.33
    right = mid * 0.95 + right * 0.33
    t = np.arange(n) / SR
    a = np.minimum(1.0, t / attack) ** 1.6
    r = np.clip((dur - t) / 0.45, 0.0, 1.0)
    e = a * r
    lfo = 1.0 + 0.04 * np.sin(TAU * 0.23 * t)
    g = gain / (len(midis) * 3.0)
    return np.stack([left * e * lfo * g, right * e * lfo * g], 1)


def whoosh(dur=0.75, gain=1.0, up=True):
    n = int(dur * SR)
    t = np.arange(n) / SR
    src = noise(n)
    bands = 6
    out = np.zeros(n)
    for b in range(bands):
        c0 = 380 * (7.0 ** (b / (bands - 1)))
        seg = fft_filter(src, lo=c0 * 0.55, hi=c0 * 1.8)
        w = np.exp(-((t / dur - (b / (bands - 1))) ** 2) / 0.055)
        out += seg * w
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.4
    if up:
        out = out * np.linspace(0.25, 1.0, n)
    return out * env * gain * 0.5


def riser(dur=1.2, gain=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    nz = fft_filter(noise(n), lo=600.0, hi=11000.0)
    sweep = np.linspace(320.0, 2600.0, n)
    tone = np.sin(TAU * np.cumsum(sweep) / SR) * 0.25
    env = (t / dur) ** 2.2
    return (nz * 0.8 + tone) * env * gain


def impact(gain=1.0, dur=2.4):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 92.0 * np.exp(-t / 0.10) + 29.0
    boom = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / 0.55)
    body = np.tanh(boom * 1.8) * 1.0
    crash = fft_filter(noise(n), lo=2600.0, hi=12000.0) * decay(n, 0.42) * 0.16
    low = fft_filter(noise(n), lo=40.0, hi=260.0) * decay(n, 0.30) * 0.25
    return (body + crash + low) * gain


def shimmer(dur=3.0, gain=1.0, base=74):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2))
    for m in (base, base + 7, base + 12, base + 19, base + 24):
        f = m2f(m)
        trem = 0.55 + 0.45 * np.sin(TAU * (2.1 + rng.random()) * t + rng.random() * 6)
        v = np.sin(TAU * f * t) * trem
        pan = rng.random()
        out[:, 0] += v * (1 - pan)
        out[:, 1] += v * pan
    e = (np.minimum(1.0, t / 0.5) * np.exp(-t / (dur * 0.5)))[:, None]
    return out * e * gain * 0.08


def shelf_eq(x, kind, freq, gain_db, order=2.0):
    """Smooth shelving / peaking EQ applied in the frequency domain."""
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    g = 10 ** (gain_db / 20.0) - 1.0
    if kind == "low":
        w = 1.0 / (1.0 + (f / freq) ** order)
    elif kind == "high":
        w = 1.0 / (1.0 + (freq / np.maximum(f, 1e-6)) ** order)
    else:  # peak
        w = np.exp(-((np.log(np.maximum(f, 1.0) / freq)) ** 2) / (2 * 0.45 ** 2))
    return np.fft.irfft(X * (1.0 + g * w), n)


def master_eq(mix):
    out = np.empty_like(mix)
    for ch in range(2):
        x = mix[:, ch]
        x = fft_filter(x, lo=30.0, hi=17000.0)
        x = shelf_eq(x, "low", 110.0, 3.4, order=1.6)
        x = shelf_eq(x, "low", 62.0, 5.0, order=1.4)
        x = shelf_eq(x, "peak", 300.0, -3.0)
        x = shelf_eq(x, "peak", 2400.0, 1.6)
        x = shelf_eq(x, "high", 7000.0, 5.5, order=1.6)
        out[:, ch] = x
    mid = (out[:, 0] + out[:, 1]) * 0.5
    side = (out[:, 0] - out[:, 1]) * 0.5 * 0.68
    out[:, 0] = mid + side
    out[:, 1] = mid - side
    return out


def limiter(x, thresh=0.55, ceil=0.90):
    a = np.abs(x)
    over = a > thresh
    y = x.copy()
    y[over] = np.sign(x[over]) * (thresh + (ceil - thresh) * np.tanh((a[over] - thresh) / (ceil - thresh)))
    return np.clip(y, -ceil, ceil)


# ------------------------------------------------------------------ score
CH = {
    "Dm":    dict(bass=38, pad=[57, 62, 65, 69], arp=[62, 65, 69, 74, 77]),
    "Bb":    dict(bass=34, pad=[53, 58, 62, 65], arp=[58, 62, 65, 70, 74]),
    "F":     dict(bass=41, pad=[53, 57, 60, 65], arp=[57, 60, 65, 69, 72]),
    "C":     dict(bass=36, pad=[55, 60, 64, 67], arp=[60, 64, 67, 72, 76]),
    "Dm9":   dict(bass=38, pad=[57, 62, 65, 69, 76], arp=[62, 65, 69, 74, 76]),
    "Dmaj":  dict(bass=38, pad=[57, 62, 66, 69, 74], arp=[62, 66, 69, 74, 78]),
}

N_BARS = int(round(TL.DUR / BAR))


def chord_for(bar, t):
    if t >= 44.4:
        return "Dmaj"
    if t >= 38.4:
        return "Dm9"
    if bar < 2:
        return "Dm"
    if bar >= 15:
        return "Dm9"
    return ["Bb", "F", "C", "Dm"][(bar - 2) % 4]


def build():
    music = np.zeros((N, 2))
    fx = np.zeros((N, 2))

    # ---------------- intro: dark drone + air
    d = np.zeros((N, 2))
    n_intro = int(4.9 * SR)
    t = np.arange(n_intro) / SR
    drone = (np.sin(TAU * m2f(38) * t) * 0.55 +
             np.sin(TAU * m2f(45) * t) * 0.18 +
             np.sin(TAU * m2f(50) * t) * 0.12)
    drone *= np.minimum(1.0, t / 1.6) * np.exp(-t / 9.0)
    d[:n_intro, 0] += drone * 0.34
    d[:n_intro, 1] += drone * 0.34
    air = fft_filter(noise(n_intro), lo=2200, hi=9000) * np.minimum(1.0, t / 2.0) * 0.05
    d[:n_intro, 0] += air
    d[:n_intro, 1] += air * 0.8
    music += d

    # high "air" bed for cinematic sparkle (kept very low)
    air = fft_filter(noise(N), lo=7000.0, hi=14500.0)
    aenv = np.ones(N)
    aenv[:int(2.0 * SR)] = np.linspace(0, 1, int(2.0 * SR))
    aenv[int(44.0 * SR):] = np.linspace(1, 0, N - int(44.0 * SR))
    music[:, 0] += air * aenv * 0.022
    music[:, 1] += np.roll(air, 977) * aenv * 0.022
    place(fx, shimmer(4.0, 1.0, base=74), 1.4)
    place(fx, riser(1.2, 0.55), 1.2)

    # ---------------- pads through the whole film
    for bar in range(N_BARS):
        t0 = bar * BAR
        name = chord_for(bar, t0)
        c = CH[name]
        dur = BAR + 0.55
        if bar >= 14:
            dur = 2.2
        if t0 >= 44.4:
            dur = 4.2
        p = pad_chord(c["pad"], dur, gain=0.55 if t0 >= 4.8 else 0.42,
                      cutoff=1500.0 + 900.0 * min(1.0, t0 / 30.0),
                      attack=0.28 if t0 > 0 else 0.9)
        place(music, p, t0, 1.0)

    # ---------------- bass pulse + kick / percussion
    for bar in range(N_BARS):
        t0 = bar * BAR
        if t0 < 4.8:
            continue
        c = CH[chord_for(bar, t0)]
        drove = t0 >= 28.8
        if t0 >= 44.4:
            break
        # kick
        pattern = [0, 2] if t0 < 28.8 else [0, 1, 2, 3]
        if t0 >= 36.0 and t0 < 38.4:
            pattern = []
        for b in pattern:
            place(music, kick(0.8), t0 + b * BEAT)
        if 19.2 <= t0 < 36.0:
            for b in (1, 3):
                place(fx, snare(0.42), t0 + b * BEAT)
        if 24.0 <= t0 < 36.0:
            for b in (1, 3):
                place(fx, clap(0.34), t0 + b * BEAT)
        # hats
        for i in range(8 if t0 < 28.8 else 16):
            at = t0 + i * BEAT / (2 if t0 < 28.8 else 4)
            g = 0.25 if i % 2 == 0 else 0.16
            place(fx, hat(0.05, 1.0), at, g)
        if t0 >= 28.8:
            for b in range(8):
                place(fx, hat(0.16, 1.0), t0 + b * BEAT / 2 + BEAT / 4, 0.07)
        if 9.6 <= t0 < 44.4:
            for i in range(16):
                at = t0 + i * BEAT / 4
                g = 0.13 if i % 4 == 0 else (0.085 if i % 2 == 0 else 0.05)
                place(fx, shaker(1.0), at, g)
        # bass 8ths, side-chained feel
        for i in range(8):
            at = t0 + i * BEAT / 2
            f = m2f(c["bass"])
            s = sub(f, 0.26, 1.0)
            s *= (0.55 + 0.45 * (i % 2 == 0))
            place(music, s, at, 0.34 if t0 < 28.8 else 0.40)

    # ---------------- arpeggio / bell motif
    for bar in range(N_BARS):
        t0 = bar * BAR
        if t0 < 4.8 or t0 >= 44.4:
            continue
        c = CH[chord_for(bar, t0)]
        arp = c["arp"]
        if t0 < 14.4:
            idx = [0, 2, 1, 3]
            step = BEAT
        elif t0 < 28.8:
            idx = [0, 2, 3, 1, 4, 2, 3, 1]
            step = BEAT / 2
        else:
            idx = [0, 2, 4, 3, 1, 3, 4, 2, 0, 2, 4, 2, 1, 3, 4, 3]
            step = BEAT / 4
        for i, k in enumerate(idx):
            at = t0 + i * step
            if at >= 44.4:
                break
            m = arp[k]
            g = 0.20 if t0 < 28.8 else 0.15
            place(fx, bell(m + 12, 1.1, 1.0, bright=0.8), at, g * (0.85 + 0.15 * (i % 4 == 0)))

    # ---------------- statement + finale lead line
    lead = [(36.0, 65, 1.6), (37.2, 69, 1.5), (38.4, 74, 2.6),
            (40.2, 77, 1.4), (41.4, 76, 1.4), (42.6, 74, 3.4), (44.4, 69, 2.0)]
    for at, m, d in lead:
        place(fx, bell(m, d, 1.0, bright=1.15), at, 0.26)

    # ---------------- transitions / impacts
    for at in TL.WHOOSHES:
        place(fx, whoosh(0.7, 0.85), at - 0.34)
    for a, b in TL.RISERS:
        place(fx, riser(b - a, 0.6), a)
    for at in TL.HITS:
        place(music, impact(1.0), at, 0.62)
        place(fx, shimmer(3.4, 1.0, base=69), at + 0.05)
    place(music, impact(0.55), TL.SOFT_HITS[0], 0.40)

    # montage micro-hits on each quick cut
    for at in (30.0, 31.2, 32.4, 33.6):
        place(fx, whoosh(0.34, 0.7), at - 0.16)
        place(fx, kick(0.5), at, 0.22)

    # ---------------- mix bus
    music = reverb(music, rt=2.4, mix=0.26)
    fx = reverb(fx, rt=2.2, mix=0.34)

    mix = music * 1.0 + fx * 0.85
    mix = master_eq(mix)
    rms = np.sqrt((mix ** 2).mean())
    mix *= 10 ** (-15.0 / 20.0) / max(rms, 1e-9)
    mix = limiter(mix, thresh=0.55, ceil=0.90)

    # fades
    fin = int(0.25 * SR)
    mix[:fin] *= np.linspace(0, 1, fin)[:, None]
    fo0, fo1 = TL.OUTRO_FADE
    a, b = int(fo0 * SR), int(fo1 * SR)
    mix[a:b] *= np.linspace(1, 0, b - a)[:, None] ** 1.4
    mix[b:] = 0.0

    # tiny dc / rumble cleanup
    for ch in range(2):
        mix[:, ch] = fft_filter(mix[:, ch], lo=26.0, hi=15500.0)
    mix = np.clip(mix, -1.0, 1.0)
    return mix


def write_wav(path, data):
    pcm = (data * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "build/score.wav"
    mix = build()
    write_wav(out, mix)
    rms = np.sqrt((mix ** 2).mean())
    print(f"wrote {out}  dur={len(mix)/SR:.2f}s  peak={np.abs(mix).max():.3f} "
          f"rms={20*np.log10(rms):.1f} dBFS")
