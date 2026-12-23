# SHARRI CENTER — brand film

> Looking for the **give-away spot** (2026/2027, 24 s, 9:16 · 1:1 · 16:9)? It lives in
> [`promo2027/`](promo2027).
>
> Looking for the **historical documentary** (2000–2026, 8 min, silent)? It lives in [`doc/`](doc) —
> film in [`doc/films/`](doc/films), sources in [`doc/SOURCES.md`](doc/SOURCES.md).


The finished commercial spots live in [`films/`](films):

| File | Format | Use |
|---|---|---|
| `sharri_center_9x16.mp4` | 1080 × 1920 (9:16) | TikTok · Instagram Reels · Facebook Reels (primary cut) |
| `sharri_center_1x1.mp4` | 1080 × 1080 (1:1) | Instagram / Facebook feed, ads |
| `sharri_center_16x9.mp4` | 1920 × 1080 (16:9) | YouTube, Facebook video, in-store screens |
| `sharri_center_9x16_720p.mp4` | 720 × 1280 | WhatsApp / Viber when the app forces 720p anyway |

Sending it through Viber or Snapchat? Read **[SHARING.md](SHARING.md)** first —
those apps re-encode everything, and the way you attach the file decides whether
it arrives sharp or mushy.

48 seconds · 30 fps · H.264 High profile **level 4.1** / yuv420p · AAC 192 kb/s stereo ·
faststart · 1-second keyframes (GOP 30) · vertical cut encoded at ~7.4 Mbps (CRF 17)
so messaging apps have real headroom before they crush it.

Every frame is generated from the seven photographs supplied by the client
(`assets/`), inside a virtual 3-D camera — no stock footage, no invented
products, no AI "look-alike" imagery. The three versions are re-composed for
their aspect ratio (different card sizes, type columns and camera framing),
not cropped from the vertical cut.

---

## Shot list

| Time | Shot | Camera / motion | Albanian on screen |
|---|---|---|---|
| 0:00 | Cold open | dust in the dark, gold hairline opens | — |
| 0:02.4 | Brand reveal | logo swings in on a 3-D yaw, red bloom, specular pass | `Komoran · Kosovë` |
| 0:04.8 | Ushqim (food flyer) | hero panel, perspective push-in, light pass | `Gjithçka që ju nevojitet, në një vend.` |
| 0:09.6 | Pije (drinks flyer) | floating card, 3-D yaw, glass reflection, bokeh | `Më shumë zgjedhje. Më shumë vlerë.` |
| 0:14.4 | Arra (nuts flyer) | tilted editorial card, spotlight set, gold light leak | `Cilësi, zgjedhje dhe përkushtim ndaj klientëve tanë.` |
| 0:19.2 | Ëmbëlsira (sweets flyer) | card whips in from the right, hard light land | `Për çdo ditë, për çdo rast.` |
| 0:24.0 | Higjienë (hygiene flyer) | long dolly, card rises to camera | `Sharri Center — Zgjedhja e duhur për çdo ditë.` |
| 0:28.8 | Montage | five beat-cut punch-ins, whip blur | brand mark |
| 0:34.8 | Statement | dark red set, letter-by-letter type | `Më shumë se një zgjedhje.` |
| 0:38.4 | Final brand scene | logo reveal + bloom, phone pill, quote, musical resolve | `+383 44 170 908` · `@SharriCenter` · `SHARRI CENTER — Më shumë se një zgjedhje, besimi juaj.` |

Transitions are all different: light flash, lens push-through, diagonal light
wipe, animated slice wipe, radial bloom, vertical roll, whip cuts, hard
cut-flash and a slow bloom into the end card.

## Music

`make_music.py` composes the score from scratch — oscillators, filtered noise
and a generated convolution reverb. Nothing third-party is used, so the track
can be published on TikTok, Instagram and Facebook without a music-rights
claim. 100 BPM in D minor (i–VI–III–VII lilt), 80 beats: every cut, text
reveal and impact in `timeline.py` lands on that grid, and the film resolves
on a D major chord under the final logo.

## Safe areas

All type, the logo and the phone number sit inside the central safe band
(top 10% / bottom 16% are kept free of essential content), so TikTok and Reels
UI never covers the message.

## Rebuilding

```bash
pip install pillow numpy imageio imageio-ffmpeg
python3 make_music.py build/score.wav
python3 render.py --aspect tall   --out films/sharri_center_9x16.mp4
python3 render.py --aspect square --out films/sharri_center_1x1.mp4
python3 render.py --aspect wide   --out films/sharri_center_16x9.mp4
```

`render.py` pipes raw frames straight into the bundled ffmpeg — no external
ffmpeg install needed. `--frames 7.4,42.5` dumps stills for review.

## Typography

Montserrat (SIL Open Font License 1.1) — full Albanian coverage: **Ë ë Ç ç**.

## Assets

* `assets/IMG_0601.jpeg` — Higjienë flyer
* `assets/IMG_0602.jpeg` — Ëmbëlsira flyer
* `assets/IMG_0603.jpeg` — Arra / snacks flyer
* `assets/IMG_0604.jpeg` — Ushqim flyer
* `assets/IMG_0605.jpeg` — Pije flyer
* `assets/IMG_0606.jpeg` — Instagram profile (source of the phone number)
* `assets/IMG_0608.jpeg` — official logo (used unmodified)

Contact details on screen come only from the supplied material:
**+383 44 170 908** · Komoran, Kosovë · **@SharriCenter**.
