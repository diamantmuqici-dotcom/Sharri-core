"""Shared timeline for the SHARRI CENTER brand film.

Everything (picture + score) is derived from these constants so that cuts,
text reveals and musical hits land on exactly the same instant.
"""

FPS = 30
DUR = 48.0                    # total length, seconds
BPM = 100.0
BEAT = 60.0 / BPM             # 0.6 s
BAR = 4 * BEAT                # 2.4 s
HALF = 2 * BEAT               # 1.2 s

BRAND_RED = (237, 27, 36)
BRAND_RED_DEEP = (150, 12, 20)
GOLD = (214, 178, 116)
GOLD_LIGHT = (245, 226, 186)
IVORY = (247, 244, 238)
INK = (10, 7, 8)

PHONE = "+383 44 170 908"
HANDLE = "@SharriCenter"
PLACE = "Komoran \u00b7 Kosov\u00eb"          # Komoran · Kosovë
FINAL_QUOTE_1 = "SHARRI CENTER \u2014"
FINAL_QUOTE_2 = "M\u00eb shum\u00eb se nj\u00eb zgjedhje, besimi juaj."
QUOTE_TAIL = "besimi juaj."

# (key, start, end, transition-into-scene, transition-length)
SCENES = [
    ("open",        0.0,  2.4,  None,          0.0),
    ("brand_intro", 2.4,  4.8,  "flash",       0.45),
    ("food",        4.8,  9.6,  "zoomthrough", 0.72),
    ("drinks",      9.6, 14.4,  "lightwipe",   0.60),
    ("nuts",       14.4, 19.2,  "slices",      0.60),
    ("sweets",     19.2, 24.0,  "radial",      0.66),
    ("hygiene",    24.0, 28.8,  "roll",        0.60),
    ("montage",    28.8, 34.8,  "whip",        0.36),
    ("statement",  34.8, 38.4,  "cutflash",    0.20),
    ("final",      38.4, 48.0,  "bloom",       1.10),
]

# camera / lighting beats used by the score as well
HITS = [2.4, 38.4]                     # logo impacts
SOFT_HITS = [34.8]                     # statement impact
WHOOSHES = [4.8, 9.6, 14.4, 19.2, 24.0, 28.8, 30.0, 31.2, 32.4, 33.6]
RISERS = [(1.2, 2.4), (27.6, 28.8), (37.2, 38.4)]
OUTRO_FADE = (46.4, 47.8)


def scene_at(t):
    for i, s in enumerate(SCENES):
        if s[1] <= t < s[2]:
            return i, s, (SCENES[i + 1] if i + 1 < len(SCENES) else None)
    last = SCENES[-1]
    return len(SCENES) - 1, last, None
