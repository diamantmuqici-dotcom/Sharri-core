# «LOJË SHPËRBLYESE 2026/2027» — spoti i fushatës

24,6 sekonda · pa zë · muzikë instrumentale origjinale · tre prerje të përbëra
veçmas (jo të prera nga njëra-tjetra).

| Skedari | Formati | Për ku |
|---|---|---|
| [`films/sharri_loja_2027_9x16.mp4`](films/sharri_loja_2027_9x16.mp4) | 1080 × 1920 | TikTok · Reels · Story |
| [`films/sharri_loja_2027_1x1.mp4`](films/sharri_loja_2027_1x1.mp4) | 1080 × 1080 | feed Instagram / Facebook |
| [`films/sharri_loja_2027_16x9.mp4`](films/sharri_loja_2027_16x9.mp4) | 1920 × 1080 | YouTube, ekrane në qendër, Facebook video |
| [`films/sharri_loja_2027_9x16_720p.mp4`](films/sharri_loja_2027_9x16_720p.mp4) | 720 × 1280 | dërgim me Viber / WhatsApp |
| [`films/sharri_loja_2027_muzika.m4a`](films/sharri_loja_2027_muzika.m4a) | audio | vetëm partitura |

## Rrjedha

| Koha | Çka shihet |
|---|---|
| 0:00 | titulli «2026 / 2027» → **LOJË SHPËRBLYESE** |
| 0:03.2 | posteri zyrtar + kushti: 29,99 € ose më shumë |
| 0:07.6 | **2× Skoda Kamiq 2026** |
| 0:09.9 | **7× Samsung Galaxy A57** (120 Hz) |
| 0:11.9 | **6× TV Samsung** |
| 0:13.9 | **30× voucher** — 20 × 50 € dhe 10 × 100 € |
| 0:15.9 | **Delon** — frigoriferë, lavatriçe, enëlarëse, furra |
| 0:18.2 | brendet pjesëmarrëse |
| 0:21.0 | logoja, adresat, «Një histori që vazhdon të ndërtohet bashkë me ju.» |

## Prej kah vjen çdo gjë

Të gjitha imazhet janë prerje nga **posteri zyrtar i fushatës** (`assets/poster_2026.png`
→ `assets/{cars,phone,tv,vouch,appliances,brands,logo}.png`). Asnjë foto stock, asnjë
produkt i sajuar, asnjë datë e shpikur. Numrat (2×, 7×, 6×, 20×, 10×) janë lexuar
drejtpërdrejt nga posteri; «30× voucher» është 20 + 10 e të njëjtit poster dhe shpjegohet
në ekran poshtë tij.

## Rindërtimi

```sh
cd video/promo2027
python3 make_promo_music.py build/promo_score.wav 24.6
python3 render_promo.py --outdir build            # të tria formatet
python3 render_promo.py --still 1080x1920@5.6     # një fotogram i vetëm
```

Kodi i njëjtë i shërben tri formateve: `mode = "stack"` për 9:16 dhe 1:1, `"side"` për 16:9;
madhësitë shkallëzohen me `u = min(W,H)/1080`.
