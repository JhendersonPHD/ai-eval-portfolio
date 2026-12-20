#!/usr/bin/env python3
"""Build dewey-highlight-reel-20261129.mp4 (3 x 10s stages, 1280x720, 30fps).
Real telemetry only; no L2 footage (private, owner-gated)."""
import subprocess, os, sys, tempfile
from PIL import Image, ImageDraw, ImageFont

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = tempfile.mkdtemp(prefix="dewey-reel-")
F = "/usr/share/fonts/truetype/dejavu/"
W, H, FPS, SEG = 1280, 720, 30, 10
BG = (16, 18, 24)
# zoompan crops the edges of whatever frame it is given, so the slide is
# rendered on a padded canvas with the 1280x720 design centred. MEASURED
# 2026-11-30: the old build zoomed a bare 1280x720 canvas to 1.08, which
# cropped 47.4 design px per side and cut off the "STAGE n/3" label and the
# right-hand stat card.
# The pad is exactly 16:9 (1440x810) so the scale to 2560x1440 is uniform -
# a non-16:9 pad would stretch the design by 0.06% horizontally.
# At the 1.08 zoom cap the crop loses (2560 - 2560/1.08)/2 = 94.8 canvas px
# per side = 53.3 design px per side, which is inside the 80 px bleed, so
# every pixel of the design stays on screen at every zoom level.
PAD_W, PAD_H = 1440, 810

def font(n, bold=False):
    return ImageFont.truetype(F + ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), n)

def header(img, stage, title):
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 84], fill=(28, 32, 44))
    d.text((32, 22), f"STAGE {stage}/3", font=font(30, True), fill=(235, 140, 52))
    # The title is left-aligned at x=250 and the subtitle is right-aligned at
    # x=W-420, so a long title runs under the subtitle. MEASURED 2026-11-30:
    # "PROCESSING - frame->video generation" is 679 px wide at size 30, so it
    # ended at x=929 while the subtitle starts at x=860 - the two collided.
    # Shrink the title font until it fits the gap instead of truncating the
    # text: the subtitle is 297 px wide, so the title may use 594 px.
    sub_x = W - 420
    avail = sub_x - 16 - 250
    size = 30
    while size > 20 and font(size, True).getlength(title) > avail:
        size -= 1
    d.text((250, 22 + (30 - size) // 2), title, font=font(size, True),
           fill=(235, 238, 245))
    d.text((sub_x, 30), "video pipeline \u2022 highlight reel", font=font(20), fill=(140, 150, 170))

def footer(img, n, total=3):
    d = ImageDraw.Draw(img)
    d.rectangle([0, H - 40, W, H], fill=(28, 32, 44))
    d.text((32, H - 32), "dewey \u2022 L3 portfolio \u2022 2026-11-29", font=font(17), fill=(150, 160, 180))
    d.text((W - 200, H - 32), f"{n}/{total}", font=font(17), fill=(150, 160, 180))

def mono_block(img, lines, x, y, size=21, lh=None, fill=(205, 214, 226), key=(120, 220, 160)):
    d = ImageDraw.Draw(img)
    f = font(size, True); fb = font(size)
    lh = lh or int(size * 1.65)
    for i, ln in enumerate(lines):
        if ln.startswith("$"):
            d.text((x, y + i * lh), ln, font=f, fill=key)
        else:
            d.text((x, y + i * lh), ln, font=fb, fill=fill)
    return y + len(lines) * lh

def bar(img, x, y, w, frac, label):
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x, y, x + w, y + 34], radius=8, fill=(40, 46, 60))
    d.rounded_rectangle([x, y, x + int(w * frac), y + 34], radius=8, fill=(70, 130, 240))
    d.text((x + 14, y + 5), label, font=font(20, True), fill=(240, 244, 250))

def panel(img, x, y, w, h):
    ImageDraw.Draw(img).rounded_rectangle([x, y, x + w, y + h], radius=14, fill=(24, 28, 38),
                                          outline=(52, 60, 78), width=2)

# ---- stage 1: INGEST (real batch.log + stash counts) ----------------------
s1 = Image.new("RGB", (W, H), BG)
header(s1, 1, "INGEST \u2014 source frames + captions")
d1 = ImageDraw.Draw(s1)
d1.rectangle([0, 84, W, H - 40], fill=(12, 14, 18))
mono_block(s1, [
    "$ filter stash tag h3new  \u2192  163 images pending",
    "  100 tagged for batch  \u2022  h3new queue fed 2026-09-26",
    "",
    "$ tail -f picdescriptions/batch.log",
    "00:56:48 captioning 1...",
    "OK picdescription1.txt: 7131 chars",
    "00:57:17 captioning 2...",
    "OK picdescription2.txt: 5211 chars",
    "00:57:42 captioning 3...",
    "OK picdescription3.txt: 5748 chars",
    "     ... 22 images, 0 failures ...",
    "CAPTION22 DONE  \u2014  full caption pass, ~34s/image",
], 48, 116, size=22)
bar(s1, 48, H - 130, 1184, 22 / 22, "captions 22/22 complete")
footer(s1, 1)

# ---- stage 2: PROCESSING (real model config + cadence) -------------------
s2 = Image.new("RGB", (W, H), BG)
header(s2, 2, "PROCESSING \u2014 frame\u2192video generation")
panel(s2, 40, 110, 580, 320)
mono_block(s2, [
    "$ compose generation job",
    "model : MiniMax H3 (fl2v)",
    "unet  : minimax_h3_fl2va_pruned",
    "        _int8_convrot.safetensors",
    "plan  : 3 segments \u2192 assembly",
    "fix   : concat-demuxer patch",
    "        (stash-query client filter)",
], 64, 132, size=21)
panel(s2, 660, 110, 580, 320)
mono_block(s2, [
    "$ watch clip cadence",
    "h3chain_1790408868  00:57:04",
    "h3chain_1790409448  01:01:28  \u2192 ~10-12",
    "h3chain_1790409967  01:06:07     min per",
    "h3chain_1790410477  01:14:37     15.5s",
    "     ...                ...      clip",
    "h3chain_1790459835  15:05:30",
], 684, 132, size=21)
bar(s2, 40, H - 130, 1200, 100 / 100, "100 h3chain clips rendered 2026-09-26")
footer(s2, 2)

# ---- stage 3: OUTPUT (real bank stats) -----------------------------------
s3 = Image.new("RGB", (W, H), BG)
header(s3, 3, "OUTPUT \u2014 clip bank + delivery")
mono_block(s3, [
    "$ ffprobe h3clip_1790600307.mp4",
    "  h264 544x960 + aac  \u2022  duration 15.533 s",
    "$ ls h3_clips/ | wc -l   \u2192  206 clips banked",
    "$ du -sh h3_clips/       \u2192  730 MB",
    "$ delivery \u2192 workstation:~/Desktop/MediaFactory/",
    "",
    "footage withheld: L2 private work, owner-gated publishing",
], 48, 116, size=22)
for i, (lbl, val) in enumerate([("206", "clips banked"), ("730 MB", "render output"),
                                ("2 days", "09-26 \u2192 09-28"), ("0", "audio desyncs")]):
    x = 48 + i * 305
    panel(s3, x, 420, 285, 120)
    dd = ImageDraw.Draw(s3)
    dd.text((x + 20, 436), lbl, font=font(40, True), fill=(235, 140, 52))
    dd.text((x + 20, 494), val, font=font(20), fill=(205, 214, 226))
bar(s3, 48, H - 130, 1184, 206 / 206, "bank complete \u2014 pipeline proven end-to-end")
footer(s3, 3)

for n, img in [("ingest", s1), ("processing", s2), ("output", s3)]:
    # Paste the 1280x720 design onto the padded canvas, centred, so the
    # zoompan crop can never take the design's own edges with it.
    padded = Image.new("RGB", (PAD_W, PAD_H), BG)
    padded.paste(img, ((PAD_W - W) // 2, (PAD_H - H) // 2))
    padded.save(f"{OUT}/stage_{n}.png")

# ---- encode: per-stage 10s clip (slow push-in + tone), then concat -------
def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-2000:]); sys.exit(1)
    return r.stdout

tones = [("ingest", 220), ("processing", 330), ("output", 440)]
# The push-in must not clip the design. The stage PNG is the padded canvas
# (PAD_W x PAD_H), scaled to 2560x1440 for zoompan; a 1.08 zoom crops
# (2560 - 2560/1.08)/2 = 94.8 canvas px per side = 51.9 canvas-design px
# per side, which is inside the 60 px bleed around the 1280x720 design.
# The z expression is cumulative per zoompan frame, so it is written as
# 1.0 + (on * step) to walk from 1.0 up to the 1.08 cap.
for i, (n, hz) in enumerate(tones, 1):
    sh(f'ffmpeg -y -v error -loop 1 -i {OUT}/stage_{n}.png '
       f'-f lavfi -i "sine=frequency={hz}:sample_rate=44100:duration={SEG}" '
       f'-vf "scale=2560:1440,zoompan=z=\'min(1.0+0.0008*on,1.08)\':x=\'iw/2-(iw/zoom/2)\':y=\'ih/2-(ih/zoom/2)\':d={SEG*FPS}:s={W}x{H}:fps={FPS},format=yuv420p" '
       f'-af "volume=0.25,afade=t=in:st=0:d=0.4" -t {SEG} -r {FPS} '
       f'-c:v libx264 -preset medium -crf 20 -c:a aac -b:a 128k {OUT}/seg{i}.mp4')

with open(f"{OUT}/list.txt", "w") as lf:
    for i in range(1, 4):
        lf.write(f"file 'seg{i}.mp4'\n")

REEL = os.environ.get("REEL_OUT") or os.path.join(
    os.path.dirname(REPO), "dewey-highlight-reel-20261129.mp4")
# concat yields 30.022 s (AAC priming on the audio stream). The acceptance
# criterion is exactly 30 s, so cap the video at 900 frames and trim the
# audio with the priming compensated -> container duration 30.000000.
sh(f'ffmpeg -y -v error -f concat -safe 0 -i {OUT}/list.txt '
   f'-frames:v 900 -af "atrim=0:29.9768,asetpts=PTS-STARTPTS" '
   f'-c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -r {FPS} '
   f'-c:a aac -b:a 128k -movflags +faststart {REEL}')

# pin: the published portfolio repo is the top of the portfolio section; the
# reel lives in its media/ dir beside the README pin.
pinned = os.path.join(REPO, "media", "dewey-highlight-reel-20261129.mp4")
if os.environ.get("REEL_PIN") == "0":
    pinned = REEL
else:
    os.makedirs(os.path.dirname(pinned), exist_ok=True)
    if os.path.abspath(pinned) != os.path.abspath(REEL):
        sh(f'cp {REEL} {pinned}')
print("PINNED", pinned)
print("BUILT", REEL)
