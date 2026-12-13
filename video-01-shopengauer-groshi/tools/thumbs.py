"""Прев'ю 1280x720: кадр зі стоку + темна тепла обробка + великий текст.

python thumbs.py <clips_dir> <fonts_dir> <out_dir>
"""
import subprocess, sys
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

clips, fonts, out = sys.argv[1:4]
W, H = 1280, 720
GOLD, RED, WHITE = (240, 196, 92), (226, 52, 40), (245, 240, 230)

def frame(vid, t):
    p = f"{out}/_f_{vid}.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", f"{clips}/{vid}.mp4", "-frames:v", "1",
                    "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}", p], check=True)
    return Image.open(p).convert("RGB")

def grade(im, dark=0.62):
    im = ImageEnhance.Color(im).enhance(0.75)
    im = ImageEnhance.Contrast(im).enhance(1.25)
    im = ImageEnhance.Brightness(im).enhance(dark)
    warm = Image.new("RGB", im.size, (60, 30, 0))
    im = Image.blend(im, warm, 0.12)
    # віньєтка
    mask = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(mask)
    d.ellipse([-W * 0.25, -H * 0.35, W * 1.25, H * 1.35], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(160))
    return Image.composite(im, Image.new("RGB", im.size, (0, 0, 0)), mask)

def text_block(im, lines, x, y, font, colors, size, align="left", shadow=10):
    """lines — список рядків; colors — колір для кожного рядка."""
    f = ImageFont.truetype(font, size)
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d, ds = ImageDraw.Draw(layer), ImageDraw.Draw(sh)
    cy = y
    for ln, c in zip(lines, colors):
        w = d.textlength(ln, font=f)
        cx = x if align == "left" else (W - w) / 2 if align == "center" else W - x - w
        ds.text((cx + 4, cy + 6), ln, font=f, fill=(0, 0, 0, 255))
        d.text((cx, cy), ln, font=f, fill=c + (255,), stroke_width=3, stroke_fill=(10, 6, 2, 255))
        cy += int(size * 1.08)
    sh = sh.filter(ImageFilter.GaussianBlur(shadow))
    im = Image.alpha_composite(im.convert("RGBA"), sh)
    im = Image.alpha_composite(im, sh)
    return Image.alpha_composite(im, layer).convert("RGB")

OSW = f"{fonts}/Oswald.ttf"
PLF = f"{fonts}/PlayfairDisplay.ttf"

def make(name, vid, t, lines, colors, size, font=OSW, align="left", x=70, y=None, dark=0.62, flip=False):
    im = grade(frame(vid, t), dark)
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    if y is None:
        y = (H - int(size * 1.08) * len(lines)) // 2
    im = text_block(im, lines, x, y, font, colors, size, align)
    im.save(f"{out}/{name}.jpg", quality=92)
    print(name)

if __name__ == "__main__":
    import json
    spec = json.load(open(sys.argv[4]))
    for s in spec:
        s["colors"] = [tuple(c) for c in s["colors"]]
        make(**s)
