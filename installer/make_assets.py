"""Generate icon.ico + Inno wizard images (modern style) from the app's own logo."""
import os, sys
sys.path.insert(0, r"C:/Users/Hassan/Desktop/ytdl-app")
from PIL import Image, ImageDraw
import app

OUT = os.path.dirname(os.path.abspath(__file__))
logo = app.make_icon(256)
logo.save(os.path.join(OUT, "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


def gradient(w, h, c1=(10, 14, 24), c2=(31, 41, 59), c3=(75, 85, 99)):
    im = Image.new("RGB", (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            t = (x / w * 0.35 + y / h * 0.65)
            if t < .5:
                u = t / .5; c = tuple(int(c1[i] + (c2[i] - c1[i]) * u) for i in range(3))
            else:
                u = (t - .5) / .5; c = tuple(int(c2[i] + (c3[i] - c2[i]) * u) for i in range(3))
            px[x, y] = c
    return im


# big side image (164x314 @ 100% — ship 2x for hi-dpi, Inno picks by DPI)
for scale, name in ((1, "wizard.bmp"), (2, "wizard@2x.bmp")):
    w, h = 164 * scale, 314 * scale
    im = gradient(w, h)
    big = logo.resize((96 * scale, 96 * scale), Image.LANCZOS)
    im.paste(big, ((w - big.width) // 2, 70 * scale), big)
    # soft circles for depth
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.ellipse([-60 * scale, 220 * scale, 120 * scale, 400 * scale], fill=(255, 255, 255, 22))
    d.ellipse([60 * scale, 180 * scale, 220 * scale, 340 * scale], fill=(255, 255, 255, 16))
    im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
    im.save(os.path.join(OUT, name))

# small top-right image (55x55)
for scale, name in ((1, "small.bmp"), (2, "small@2x.bmp")):
    s = 55 * scale
    im = Image.new("RGB", (s, s), (255, 255, 255))
    lg = logo.resize((44 * scale, 44 * scale), Image.LANCZOS)
    im.paste(lg, ((s - lg.width) // 2, (s - lg.height) // 2), lg)
    im.save(os.path.join(OUT, name))
print(sorted(os.listdir(OUT)))
