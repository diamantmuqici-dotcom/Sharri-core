# SHARRI CENTER — documentary (2000–2026)

A silent historical film: archive documents and photographs, Albanian type, slow camera, quiet music.
No narration, no interviews, no voice of any kind — the story is carried by the images, the dates and the score.

| File | What it is |
|---|---|
| [`films/sharri_historia_1080p.mp4`](films/sharri_historia_1080p.mp4) | the film · 1920 × 1080 · 30 fps · 8 min 07 s · H.264 High@4.1 · AAC 160 kb/s |
| [`films/sharri_historia_muzika.m4a`](films/sharri_historia_muzika.m4a) | the original score alone (8:07, −28 dBFS RMS) |
| [`films/poster_kryesor.jpg`](films/poster_kryesor.jpg) | title card still |
| [`films/still_2018.jpg`](films/still_2018.jpg) · [`still_2026.jpg`](films/still_2026.jpg) · [`still_logo.jpg`](films/still_logo.jpg) | chapter stills |
| [`SOURCES.md`](SOURCES.md) | **every fact, its source, and what the archive does not contain** |

## Rebuild

```sh
cd video/doc
python3 doc_timeline.py                 # prints the 28-scene schedule (487.5 s)
python3 make_doc_music.py build/score_doc.wav   # ~100 s, writes the score
python3 render_doc.py --out build/film.mp4 --audio build/score_doc.wav
python3 render_doc.py --frames 120,232,480 --dumpdir build/f   # stills only
```

`render_doc.py` needs Pillow, numpy and imageio-ffmpeg; fonts are in `fonts/`
(Playfair Display, converted from the npm package) and `../fonts/` (Montserrat).

## Structure

| # | Scene | In | Length |
|---|---|---|---|
| 1 | Cold open — title, place, period | 0:00 | 19 s |
| 2 | **I. FILLIMI** + dossier 15.06.2000 (N.T.P. «Shari», NUI 811300459) + locator card | 0:19 | 64 s |
| 3 | **II. NGA DYQANI TE QENDRA** + 2015 press reference + poster 2018 + 2018 identity | 1:13 | 92 s |
| 4 | **III. SHOQËRIA** + dossier 25.11.2019 (SHARRI QT SH.P.K., €600,000, three owners) + registered units | 2:30 | 68 s |
| 5 | **IV. DY ADRESA** — two photographs of the Komoran building | 3:29 | 49 s |
| 6 | **V. FUSHTA** — poster 2026 + the prize grid | 4:18 | 63 s |
| 7 | **VI. BRENDI DHE OFERTAT** — five offer sheets | 5:21 | 65 s |
| 8 | **VII. SOT** — addresses, range, contact, current logo | 6:26 | 33 s |
| 9 | Burimet (sources on screen) | 6:59 | 18 s |
| 10 | Final quote · logo card · «Një histori që vazhdon të ndërtohet bashkë me ju.» | 7:17 | 50 s |

## Design rules the renderer follows

- **Nothing invented.** If a photograph of the year-2000 premises does not exist, the film says so
  in the sources card instead of staging one. Conflicting sources are named, not averaged.
- **Prints, not slideshows.** Each document sits inside a paper mount with a soft shadow; the camera
  only drifts a few percent inside the print. Posters are shown whole (`zoom=1.0`) so no caption,
  date or prize is ever cropped.
- **Dates stay separate.** Registration (15.06.2000), corporate transformation (25.11.2019) and
  campaign periods (01–31.12.2018) are never merged into one «founding» story.
- **Reading time first.** No text card under 9 s, dossiers 27–29 s, two-line maximum per idea.
- **Quiet by construction.** The score is normalised to −28 dBFS RMS and peaks at 0.24 —
  roughly 10–15 % of a normal music bed.
