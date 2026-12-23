"""Прев'ю для відео «Марк Аврелій — дисципліна»: три стилі, без фото реальних людей (лише мармурові бюсти, Pexels).
A «світанок»: профіль бюста на тлі світанку в горах, тепле контурне світло. «ВСТАВАЙ. / НО РАДИ ЧЕГО?»
B «тріщина»: білий бюст на темному тлі римського форуму, червона тріщина через бюст. «ПОЧЕМУ ДИСЦИПЛИНА ТЕБЯ ЛОМАЕТ»
C «вогонь»: бюст у золотому світлі на тлі вогню. «ЧТО, ЕСЛИ БЫ ТЫ НИКОГДА НЕ СДАВАЛСЯ?»

python thumbs_ma.py <assets_dir> <fonts_dir> <out_dir>
assets: cut_11130609.png, cut_1244705.png (rembg u2net), bg_18714718.jpg (світанок), bg_6198949.jpg (форум), 5867525.jpg (вогонь)
"""
import random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

A, F, OUT = sys.argv[1:4]
W, H = 1280, 720
WHITE, YELLOW, RED, BLACK = (250, 246, 238), (255, 205, 40), (206, 22, 22), (14, 12, 10)
OSW = f"{F}/Oswald.ttf"
NAME = "— МАРК АВРЕЛИЙ"
random.seed(5)


def load_cut(name):
    im = Image.open(f"{A}/{name}").convert("RGBA")
    return im.crop(im.getbbox())


def place(base, im, h, cx, top):
    w = int(im.width * h / im.height)
    im = im.resize((w, h), Image.LANCZOS)
    base.alpha_composite(im, (int(cx - w / 2), top))
    return (int(cx - w / 2), top, w, h)


def font_fit(text, maxw, size):
    while size > 20:
        f = ImageFont.truetype(OSW, size)
        if f.getbbox(text)[2] <= maxw:
            return f
        size -= 4
    return ImageFont.truetype(OSW, size)


def text(d, xy, s, f, fill, stroke=8):
    x, y = xy
    d.text((x + 6, y + 8), s, font=f, fill=(0, 0, 0), stroke_width=stroke, stroke_fill=(0, 0, 0))
    d.text((x, y), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=BLACK)


def bar(d, x, y, s, f, bg=RED, fg=WHITE, pad=14):
    b = f.getbbox(s)
    d.rectangle([x - pad, y + b[1] - pad // 2, x + b[2] + pad, y + b[3] + pad], fill=bg)
    d.text((x, y), s, font=f, fill=fg)
    return y + b[3] + pad


def bg_photo(name, blur, bright, tint=None, tint_a=0.0, color=1.0):
    im = ImageOps.fit(Image.open(f"{A}/{name}").convert("RGB"), (W, H), Image.LANCZOS)
    im = im.filter(ImageFilter.GaussianBlur(blur))
    if tint:
        im = Image.blend(im, Image.new("RGB", im.size, tint), tint_a)
    im = ImageEnhance.Color(im).enhance(color)
    return ImageEnhance.Brightness(im).enhance(bright).convert("RGBA")


def left_shade(base, k):
    sh = Image.linear_gradient("L").rotate(90).resize((W, H)).point(lambda v: int((255 - v) * k))
    base.paste(Image.new("RGBA", (W, H), (0, 0, 0, 255)), (0, 0), sh)


def recolor(cut, bright, tint, a, contrast=1.0):
    rgb = ImageEnhance.Brightness(cut.convert("RGB")).enhance(bright)
    rgb = Image.blend(rgb, Image.new("RGB", rgb.size, tint), a)
    rgb = ImageEnhance.Contrast(rgb).enhance(contrast)
    return Image.merge("RGBA", (*rgb.split(), cut.getchannel("A")))


def glow(cut, color, grow, blur):
    g = Image.new("RGBA", cut.size, color + (0,))
    g.putalpha(cut.getchannel("A").filter(ImageFilter.MaxFilter(grow)).filter(ImageFilter.GaussianBlur(blur)))
    return g


# ---------- A: світанок ----------
def thumb_a():
    base = bg_photo("bg_18714718.jpg", 5, 0.75, (90, 40, 10), 0.15, 1.2)
    bust = load_cut("cut_11130609.png")
    b = recolor(bust, 1.9, (255, 170, 80), 0.22, 1.25)
    place(base, glow(bust, (255, 190, 90), 21, 16), 735, 950, -5)
    place(base, b, 720, 950, 10)
    left_shade(base, 0.85)
    d = ImageDraw.Draw(base)
    text(d, (50, 70), "ВСТАВАЙ.", font_fit("ВСТАВАЙ.", 600, 190), WHITE)
    text(d, (50, 290), "НО РАДИ", font_fit("НО РАДИ", 600, 150), YELLOW)
    bar(d, 64, 470, "КОГО?", ImageFont.truetype(OSW, 110))
    d.text((56, 640), NAME, font=ImageFont.truetype(OSW, 38), fill=(240, 230, 220))
    return base


# ---------- B: тріщина ----------
def thumb_b():
    base = bg_photo("bg_6198949.jpg", 6, 0.35, (20, 40, 80), 0.35, 0.4)
    bust = load_cut("cut_1244705.png")
    b = recolor(bust, 1.05, (200, 210, 230), 0.08, 1.3)
    place(base, glow(bust, (230, 30, 30), 27, 20), 740, 940, 0)
    x0, y0, bw, bh = place(base, b, 700, 940, 20)
    # червона тріщина зверху вниз через бюст (лише в межах силуету)
    crack = Image.new("L", (W, H), 0); cd = ImageDraw.Draw(crack)
    x, y = x0 + bw * 0.52, y0 + bh * 0.02
    pts = [(x, y)]
    while y < y0 + bh * 0.95:
        y += random.randint(25, 55); x += random.randint(-38, 38); pts.append((x, y))
        if random.random() < 0.3:
            bx, by = x, y
            for _ in range(3):
                bx += random.choice([-1, 1]) * random.randint(15, 40); by += random.randint(10, 30)
                cd.line([(x, y), (bx, by)], fill=255, width=4)
    cd.line(pts, fill=255, width=9)
    mask = Image.new("L", (W, H), 0)
    mask.paste(b.getchannel("A").resize((bw, bh)), (x0, y0))
    crack = Image.fromarray(np.minimum(np.array(crack), np.array(mask)))
    halo = crack.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(8))
    base.paste(Image.new("RGBA", (W, H), (255, 60, 30, 255)), (0, 0), halo.point(lambda v: v * 0.8))
    base.paste(Image.new("RGBA", (W, H), (40, 0, 0, 255)), (0, 0), crack)
    left_shade(base, 0.8)
    d = ImageDraw.Draw(base)
    text(d, (50, 60), "ТВОЯ", font_fit("ТВОЯ", 600, 170), WHITE)
    text(d, (50, 250), "ДИСЦИПЛИНА", font_fit("ДИСЦИПЛИНА", 620, 150), YELLOW)
    bar(d, 64, 460, "ЛОМАЕТ ТЕБЯ", ImageFont.truetype(OSW, 96))
    d.text((56, 640), NAME, font=ImageFont.truetype(OSW, 38), fill=(225, 225, 235))
    return base


# ---------- C: вогонь ----------
def thumb_c():
    base = bg_photo("5867525.jpg", 4, 1.05, (120, 30, 0), 0.2, 1.4)
    bust = load_cut("cut_1244705.png")
    b = recolor(bust, 1.0, (210, 140, 50), 0.35, 1.2)
    place(base, glow(bust, (255, 200, 60), 17, 12), 730, 950, 0)
    place(base, b, 710, 950, 15)
    left_shade(base, 0.6)
    d = ImageDraw.Draw(base)
    text(d, (40, -30), "3652", ImageFont.truetype(OSW, 300), YELLOW, stroke=10)
    text(d, (50, 330), "ДНЯ БЕЗ ПРОПУСКА", font_fit("ДНЯ БЕЗ ПРОПУСКА", 620, 90), WHITE)
    bar(d, 64, 470, "И ОДИН ЗВОНОК", ImageFont.truetype(OSW, 92))
    d.text((56, 640), NAME, font=ImageFont.truetype(OSW, 38), fill=(245, 232, 215))
    return base


# пари з назвами: 1 — «Что, если бы ты родился с железной волей?», 2 — «Почему железная воля делает тебя несчастным», 3 — «Если ты не умеешь остановиться, послушай это»
for name, fn in [("ma_1", thumb_c), ("ma_2", thumb_b), ("ma_3", thumb_a)]:
    fn().convert("RGB").save(f"{OUT}/{name}.jpg", quality=92)
    print(name)
