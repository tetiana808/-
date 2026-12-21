"""Прев'ю v3 для відео про Мусасі — три різні стилі за зразком конкурентів у ніші «самурай»:
A «туш»: рисовий папір, велике червоне сонце, чорний силует самурая (обладунки, без обличчя), бризки туші;
B «нічний дощ»: обладунки в синьому світлі, косий дощ, червоне сяйво за шоломом;
C «вогонь»: обладунки на тлі вогню й іскор, велика цифра.
Без фото реальних людей (лише музейні обладунки, Pexels).

python thumbs_v3.py <assets_dir> <fonts_dir> <out_dir>
assets: cut2_17499977.png (обладунки, вирізані u2net), 5867525.jpg (вогонь з іскрами)
"""
import random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

A, F, OUT = sys.argv[1:4]
W, H = 1280, 720
WHITE, YELLOW, RED, BLACK = (250, 246, 238), (255, 205, 40), (206, 22, 22), (14, 12, 10)
OSW, BRUSH = f"{F}/Oswald.ttf", f"{F}/RuslanDisplay.ttf"
random.seed(7)

armor = Image.open(f"{A}/cut2_17499977.png").convert("RGBA")
armor = armor.crop(armor.getbbox())


def place(base, im, h, cx, top):
    w = int(im.width * h / im.height)
    im = im.resize((w, h), Image.LANCZOS)
    base.alpha_composite(im, (int(cx - w / 2), top))
    return base


def font_fit(path, text, maxw, size):
    while size > 20:
        f = ImageFont.truetype(path, size)
        if f.getbbox(text)[2] <= maxw:
            return f
        size -= 4
    return ImageFont.truetype(path, size)


def text(d, xy, s, f, fill, stroke=8, sc=BLACK, shadow=True):
    x, y = xy
    if shadow:
        d.text((x + 6, y + 8), s, font=f, fill=(0, 0, 0), stroke_width=stroke, stroke_fill=(0, 0, 0))
    d.text((x, y), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=sc)


def bar(d, x, y, s, f, bg=RED, fg=WHITE, pad=14):
    b = f.getbbox(s)
    d.rectangle([x - pad, y + b[1] - pad // 2, x + b[2] + pad, y + b[3] + pad], fill=bg)
    d.text((x, y), s, font=f, fill=fg)
    return y + b[3] + pad


# ---------- A: туш ----------
def thumb_a():
    paper = np.full((H, W, 3), (236, 226, 204), np.float32)
    noise = np.random.default_rng(1).normal(0, 9, (H // 4, W // 4))
    noise = np.array(Image.fromarray(noise.astype(np.float32)).resize((W, H), Image.BICUBIC))
    paper += noise[..., None]
    yy, xx = np.mgrid[0:H, 0:W]
    vign = 1 - 0.35 * (((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2) * 2.2
    paper *= vign[..., None]
    base = Image.fromarray(np.clip(paper, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(base)
    # червоне сонце з нерівним краєм
    cx, cy, r = 930, 330, 270
    sun = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sun).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    sun = sun.filter(ImageFilter.GaussianBlur(2))
    base.paste(Image.new("RGBA", (W, H), (190, 28, 24, 255)), (0, 0), sun)
    # бризки туші
    for _ in range(70):
        x = random.gauss(cx, 260); y = random.gauss(cy + 120, 200); s = abs(random.gauss(0, 7)) + 1
        d.ellipse([x - s, y - s, x + s, y + s], fill=(18, 14, 12, 255))
    # чорний силует обладунків
    sil = Image.new("RGBA", armor.size, (16, 12, 10, 255))
    sil.putalpha(armor.getchannel("A").point(lambda v: 255 if v > 90 else 0).filter(ImageFilter.GaussianBlur(1)))
    place(base, sil, 700, cx, 40)
    # мазок туші під текстом
    stroke = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(stroke)
    for i in range(40):
        y = 470 + random.randint(-4, 4)
        sd.line([(40 + random.randint(0, 20), y + i * 2), (600 + random.randint(-30, 30), y + i * 2)], fill=255, width=3)
    stroke = stroke.filter(ImageFilter.GaussianBlur(1.5))
    base.paste(Image.new("RGBA", (W, H), (18, 14, 12, 255)), (0, 0), stroke)
    d = ImageDraw.Draw(base)
    f1 = font_fit(BRUSH, "МЕНЯЙСЯ", 600, 170)
    d.text((48, 120), "МЕНЯЙСЯ", font=f1, fill=(18, 14, 12))
    f2 = font_fit(BRUSH, "МОЛЧА", 560, 190)
    d.text((48, 290), "МОЛЧА", font=f2, fill=(190, 28, 24))
    f3 = ImageFont.truetype(OSW, 46)
    d.text((70, 472), "НИКОМУ НЕ ГОВОРИ", font=f3, fill=(236, 226, 204))
    d.text((60, 600), "— МИЯМОТО МУСАСИ", font=ImageFont.truetype(OSW, 38), fill=(40, 30, 24))
    return base


# ---------- B: нічний дощ ----------
def thumb_b():
    yy, xx = np.mgrid[0:H, 0:W]
    bg = np.zeros((H, W, 3), np.float32)
    g = np.exp(-(((xx - 930) / 420) ** 2 + ((yy - 260) / 330) ** 2))
    bg[..., 0] = 8 + 150 * g; bg[..., 1] = 14 + 20 * g; bg[..., 2] = 34 + 40 * g  # червоне сяйво
    bg[..., 2] += 40 * (1 - g)
    base = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8)).convert("RGBA")
    a = armor.copy()
    rgb = ImageEnhance.Brightness(a.convert("RGB")).enhance(1.15)
    rgb = Image.blend(rgb, Image.new("RGB", rgb.size, (40, 80, 160)), 0.28)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.3)
    a = Image.merge("RGBA", (*rgb.split(), a.getchannel("A")))
    # червона обводка
    glow = Image.new("RGBA", a.size, (230, 30, 30, 0)); glow.putalpha(a.getchannel("A").filter(ImageFilter.MaxFilter(25)).filter(ImageFilter.GaussianBlur(18)))
    place(base, glow, 740, 930, 10)
    place(base, a, 720, 930, 20)
    # дощ
    rain = Image.new("RGBA", (W, H), (0, 0, 0, 0)); rd = ImageDraw.Draw(rain)
    for _ in range(900):
        x = random.randint(-200, W); y = random.randint(-100, H); l = random.randint(25, 60)
        rd.line([(x, y), (x + l * 0.35, y + l)], fill=(210, 225, 255, random.randint(90, 170)), width=2)
    base.alpha_composite(rain.filter(ImageFilter.GaussianBlur(0.6)))
    # затемнення зліва
    sh = Image.linear_gradient("L").rotate(90).resize((W, H)).point(lambda v: int((255 - v) * 0.75))
    base.paste(Image.new("RGBA", (W, H), (0, 0, 0, 255)), (0, 0), sh)
    d = ImageDraw.Draw(base)
    f1 = font_fit(OSW, "ПОЧЕМУ ТЫ", 600, 150)
    text(d, (50, 90), "ПОЧЕМУ ТЫ", f1, WHITE)
    f2 = font_fit(OSW, "ПРОИГРЫВАЕШЬ", 640, 150)
    text(d, (50, 255), "ПРОИГРЫВАЕШЬ", f2, YELLOW)
    f3 = ImageFont.truetype(OSW, 80)
    bar(d, 64, 450, "ЕЩЁ ДО БОЯ", f3)
    d.text((56, 610), "— МИЯМОТО МУСАСИ", font=ImageFont.truetype(OSW, 38), fill=(220, 220, 230))
    return base


# ---------- C: вогонь ----------
def thumb_c():
    fire = ImageOps.fit(Image.open(f"{A}/5867525.jpg").convert("RGB"), (W, H), Image.LANCZOS)
    fire = fire.filter(ImageFilter.GaussianBlur(7))
    fire = Image.blend(fire, Image.new("RGB", fire.size, (120, 30, 0)), 0.35)
    fire = ImageEnhance.Brightness(fire).enhance(0.8)
    fire = ImageEnhance.Color(fire).enhance(1.3)
    base = fire.convert("RGBA")
    a = armor.copy()
    rgb = ImageEnhance.Brightness(a.convert("RGB")).enhance(1.2)
    rgb = Image.blend(rgb, Image.new("RGB", rgb.size, (160, 60, 10)), 0.18)
    a = Image.merge("RGBA", (*rgb.split(), a.getchannel("A")))
    glow = Image.new("RGBA", a.size, (255, 190, 40, 0)); glow.putalpha(a.getchannel("A").filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(10)))
    place(base, glow, 735, 940, 5)
    place(base, a, 720, 940, 15)
    sh = Image.linear_gradient("L").rotate(90).resize((W, H)).point(lambda v: int((255 - v) * 0.8))
    base.paste(Image.new("RGBA", (W, H), (0, 0, 0, 255)), (0, 0), sh)
    d = ImageDraw.Draw(base)
    f0 = ImageFont.truetype(OSW, 330)
    text(d, (40, -40), "13", f0, YELLOW, stroke=10)
    f1 = font_fit(OSW, "ПРИВЫЧЕК", 330, 120)
    text(d, (330, 70), "ПРИВЫЧЕК,", font_fit(OSW, "ПРИВЫЧЕК,", 330, 120), WHITE)
    text(d, (330, 200), "ЧТОБЫ", font_fit(OSW, "ЧТОБЫ", 330, 120), WHITE)
    f3 = ImageFont.truetype(OSW, 72)
    y = bar(d, 64, 400, "СТАТЬ", f3)
    bar(d, 64, y + 14, "НЕУЗНАВАЕМЫМ", f3)
    d.text((56, 640), "— МИЯМОТО МУСАСИ", font=ImageFont.truetype(OSW, 38), fill=(240, 230, 220))
    return base


for name, fn in [("v2_A", thumb_a), ("v2_B", thumb_b), ("v2_C", thumb_c)]:
    fn().convert("RGB").save(f"{OUT}/{name}.jpg", quality=92)
    print(name)
