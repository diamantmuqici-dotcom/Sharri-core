# How to send the film without losing quality

Messaging apps never play the file you send — they re-encode it on their servers.
You cannot stop that, but you can (a) send the file instead of a link, and
(b) hand them a master that survives their encoder. That is what the files in
this folder are now tuned for.

## The single most important rule

**Send the FILE, not the GitHub link.**

If you paste the github / raw link into Viber or Snapchat, the app only shows a
web preview (a small thumbnail or a low-res inline player). That is not the
film. Download the `.mp4` to your phone first, then share it from the gallery.

## Viber

| How | Result |
|---|---|
| Attach ▸ **File** (document icon) ▸ pick `sharri_center_9x16.mp4` | **No compression at all** — receiver gets the exact file |
| Attach ▸ **Gallery / Video** ▸ pick the same file | Viber re-encodes to roughly 480–720p, ~1 Mbps — this is the "bad quality" you saw |
| Sharing a github link | Only a preview card — worst option |

If you must use Gallery (e.g. sending to a group quickly), use
`sharri_center_9x16_720.mp4`. Viber is going to end up at 720p anyway; giving it
a clean, pre-downscaled, high-bitrate 720p file looks noticeably sharper than
letting Viber smash a 1080p file down itself.

Viber → Settings ▸ Calls and messages / Media — turn on "Send original quality"
if your version has it.

## Snapchat

Snapchat always re-encodes camera-roll uploads (~1080p, 2–4 Mbps). Nothing can
be sent losslessly, so the only lever is the quality of the source:

1. Snapchat ▸ Settings ▸ (Camera roll / Upload) ▸ **HD upload = ON**.
2. Upload `sharri_center_9x16.mp4` — the new master is 1080×1920, H.264 High
   **level 4.1**, 1-second keyframes, ~7–10 Mbps, no film-grain haze. That is
   the friendliest possible input for their encoder.
3. Do not re-save / re-share the Snapchat export anywhere else — every pass
   loses another generation.

## Instagram / Facebook / TikTok

Upload the `.mp4` directly from the phone (not through a re-share). All three
accept 1080×1920 H.264 and will keep it around 1080p. Turn on "Upload at highest
quality" (Instagram ▸ Settings ▸ Media quality).

## Why the first master looked soft on phones

* It was encoded at ~4 Mbps with visible film grain. Grain is random noise on
  every pixel; when Viber or Snapchat re-encode at 1–2 Mbps the encoder spends
  its bits on the grain and turns the picture to mush. The new masters carry
  almost no grain, so their bits go into the actual image.
* It also had a 6 Mbps ceiling, so detailed flyers (fine product labels) were
  the first thing to go. New ceiling: 14 Mbps, CRF 17 for the vertical cut.
* Keyframe every 60 frames (2 s) is fine for a file, but 30 frames (1 s) is
  better for apps that stream, seek while compressing, and for their
  scene-change detection.

## Checklist for a clean send

- [ ] Download the file to the phone's Files / Downloads (tap the download icon,
      not "open in browser").
- [ ] Viber: send as **File**. Snapchat: HD upload on, upload from camera roll.
- [ ] Never forward the *received* copy — forward the original file again.
- [ ] If someone needs it for a big screen or a TV, hand them
      `sharri_center_16x9.mp4` on a USB / cloud folder, not through chat.
