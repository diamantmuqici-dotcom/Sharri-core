# «LOJË SHPËRBLYESE 2026/2027» — spoti i fushatës

24,6 sekonda · pa zë · muzikë instrumentale origjinale · tre prerje të përbëra
veçmas (jo të prera nga njëra-tjetra).

| Skedari | Formati | Për ku |
|---|---|---|
| [`films/sharri_loja_2027_9x16.mp4`](films/sharri_loja_2027_9x16.mp4) | 1080 × 1920 · 10,6 Mb/s | TikTok · Reels · Story |
| [`films/sharri_loja_2027_1x1.mp4`](films/sharri_loja_2027_1x1.mp4) | 1080 × 1080 · 6,3 Mb/s | feed Instagram / Facebook |
| [`films/sharri_loja_2027_16x9.mp4`](films/sharri_loja_2027_16x9.mp4) | 1920 × 1080 · 10,0 Mb/s | YouTube, ekrane në qendër, Facebook video |
| [`films/sharri_loja_2027_9x16_720p.mp4`](films/sharri_loja_2027_9x16_720p.mp4) | 720 × 1280 · 3,3 MB | dërgim me Viber / WhatsApp |
| [`films/sharri_loja_2027_muzika.m4a`](films/sharri_loja_2027_muzika.m4a) | audio | vetëm partitura |
| [`films/poster_9x16.jpg`](films/poster_9x16.jpg) · [`still_hero_9x16.jpg`](films/still_hero_9x16.jpg) · [`still_hero_16x9.jpg`](films/still_hero_16x9.jpg) | foto | kapak / postim statik |

## Rrjedha

| Koha | Çka shihet |
|---|---|
| 0:00 | titulli «2026 / 2027» → **LOJË SHPËRBLYESE** |
| 0:03.2 | posteri zyrtar + kushti: 29,99 € ose më shumë |
| 0:07.6 | **2× Škoda Kamiq 2026** — fotografi zyrtare e presës |
| 0:10.2 | **7× Samsung Galaxy A57** (120 Hz) — foto zyrtare e presës |
| 0:12.2 | **6× TV Samsung** (4K QLED) — foto zyrtare e produktit |
| 0:14.2 | **30× voucher** — 20 × 50 € dhe 10 × 100 € |
| 0:16.3 | **Delon** — 7× frigorifer · 3× enëlarëse · 2× lavatriçe · 3× furrë · 1× pllakë · 1× friz |
| 0:18.7 | brendet pjesëmarrëse |
| 0:21.5 | logoja, adresat, «Një histori që vazhdon të ndërtohet bashkë me ju.» |

## Versioni 2 — çka ndryshoi

1. **Fotografi të vërteta produkti në vend të zmadhimeve të posterit.**
   Vetura, telefoni dhe televizori tani vijnë nga fotografia zyrtare e presës
   (`assets/web/`), e prerë pastër dhe e vendosur si «print» mbi sfondin e errët —
   jo më zmadhim i një fushe të posterit. Posteri mbetet vetëm atje ku s'ka
   alternativë: kuponi i vlerave, pajisjet Delon dhe brendet.
2. **Partiturë e re.** `make_promo_music2.py` — 66 BPM, 6/8, në D, celesta + jastëk
   i ngrohtë + bas i mbytur; nuk ka asnjë lidhje me partiturën e v1-ës (96 BPM, A,
   piano «felt»). Qëllimisht e ulët: RMS ≈ −22,5 dBFS, maja ≈ −9 dB.
3. **Cilësi më e lartë teknike.** Çdo fotogram kompozohet në 1,5 × (1620 × 2880
   për 9:16) dhe shkallëzohet me Lanczos brenda `ffmpeg`-ut → skaje të tekstit dhe
   vija të holla pa dhëmbëza. Enkodim: x264 `preset slow`, `crf 15`, `maxrate 12M`,
   `aq-mode=3`, `deblock -1,-1`, `ref 4`, `yuv420p` high, etiketa bt709,
   audio AAC 192 kb/s / 48 kHz, `+faststart`.
4. **Skena «Delon» dhe «Voucher» u rindërtuan** si shirita gjithë-gjerësi me skaje
   të buta + numrat e saktë të posterit poshtë tyre.

## Prej kah vjen çdo gjë

| Elementi | Burimi |
|---|---|
| Kushti, numrat, data e fushatës | posteri zyrtar `../doc/assets/poster_2026.png` |
| Škoda Kamiq 2026 (para 3/4 dhe profil) | fotografi zyrtare e presës — `assets/web/kamiq-front-34.jpg`, `kamiq-side.jpg` |
| Samsung Galaxy A57 | foto zyrtare e presës — `assets/web/galaxy-a57-pair.jpg` |
| TV Samsung 55" QLED | foto zyrtare e produktit — `assets/web/samsung-qled-55.jpg` |
| Vouchers 50 € / 100 € | prerje nga posteri (`assets/vouch.png`) — s'ka foto bankënote pa watermark |
| Pajisjet Delon | prerje nga posteri (`assets/appliances.png`) — s'ka foto zyrtare me rezolucion |
| Brendet | prerje nga posteri (`assets/brands.png`) |
| Logoja | `assets/logo.png`, e paprekur |

Asnjë produkt i sajuar, asnjë datë e shpikur. Fotografitë e presës përfaqësojnë
modelet e përmendura në poster; numrat (2×, 7×, 6×, 20×, 10×, 7×, 3×, 2×, 3×, 1×, 1×)
janë lexuar drejtpërdrejt nga posteri.

## Rindërtimi

```sh
cd video/promo2027
python3 make_promo_music2.py                        # build/promo_score_v2.wav
python3 render_promo.py --only 9x16 --outdir build  # (--only 1x1 / 16x9)
python3 render_promo.py --still 1080x1920@8.9       # një fotogram i vetëm
```

Kodi i njëjtë i shërben tri formateve: `mode = "stack"` për 9:16, `"side"` për 1:1
dhe 16:9; madhësitë shkallëzohen me `u = min(W,H)/1080`. Futja e ngadaltë (push-in)
zbatohet si rishkallëzim i shtresës së cache-uar, që memoria të mbetet nën 400 MB
për 738 fotogramet.
