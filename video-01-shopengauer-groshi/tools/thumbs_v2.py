"""Прев'ю v2 у стилі конкурентів: вирізаний персонаж з обводкою + темний фон-сцена +
великий текст (білий/жовтий) + червона плашка під ключовим словом + ім'я філософа.

python thumbs_v2.py <spec.json> <out_dir>
spec: список {name, bg:[png, blur, bright], subject:[png_cutout, height_frac, x_frac, y_off_frac, flip],
              outline:[r,g,b], lines:[[text, style]], name_tag, text_x, text_w}
style: "w" білий, "y" жовтий, "bar" білий на червоній плашці, "ybar" чорний на жовтій плашці
"""
import json, sys
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

W, H = 1280, 720
FONT = "/tmp/claude-0/s/069222188777/scratchpad/fonts/Oswald.ttf"
WHITE, YELLOW, RED, BLACK = (250, 246, 238), (255, 205, 40), (214, 30, 30), (12, 10, 8)

def cover(im, w, h):
    return ImageOps.fit(im, (w, h), Image.LANCZOS)

def background(path, blur, bright):
    im = cover(Image.open(path).convert("RGB"), W, H).filter(ImageFilter.GaussianBlur(blur))
    im = ImageEnhance.Color(im).enhance(0.8)
    im = ImageEnhance.Brightness(im).enhance(bright)
    im = Image.blend(im, Image.new("RGB", im.size, (70, 35, 0)), 0.15)
    # затемнення зліва під текст + віньєтка
    grad = Image.linear_gradient("L").rotate(90).resize((W, H))  # світліше справа
    grad = grad.point(lambda v: int(70 + v * 0.72))
    return Image.composite(im, Image.new("RGB", im.size, (0, 0, 0)), grad)

def subject(path, hfrac, xfrac, yoff, flip, outline):
    s = Image.open(path).convert("RGBA")
    s = s.crop(s.getbbox())
    if flip:
        s = ImageOps.mirror(s)
    sh = int(H * hfrac); sw = int(s.width * sh / s.height)
    s = s.resize((sw, sh), Image.LANCZOS)
    rgb = s.convert("RGB")
    rgb = ImageEnhance.Contrast(rgb).enhance(1.25)
    rgb = ImageEnhance.Color(rgb).enhance(0.85)
    rgb = Image.blend(rgb, Image.new("RGB", rgb.size, (90, 50, 10)), 0.10)
    a = s.getchannel("A")
    s = Image.merge("RGBA", (*rgb.split(), a))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x = int(W * xfrac); y = H - sh + int(H * yoff)
    # обводка + світіння
    if outline:
        big = a.filter(ImageFilter.MaxFilter(13))
        glow = a.filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.GaussianBlur(14))
        gl = Image.new("RGBA", s.size, tuple(outline) + (0,)); gl.putalpha(glow.point(lambda v: int(v * 0.6)))
        ol = Image.new("RGBA", s.size, tuple(outline) + (255,)); ol.putalpha(big)
        layer.alpha_composite(gl, (x, y)); layer.alpha_composite(ol, (x, y))
    layer.alpha_composite(s, (x, y))
    return layer

def fit_font(text, maxw, maxsize):
    size = maxsize
    while size > 30:
        f = ImageFont.truetype(FONT, size)
        if ImageDraw.Draw(Image.new("L", (1, 1))).textlength(text, font=f) <= maxw:
            return f, size
        size -= 4
    return ImageFont.truetype(FONT, size), size

def draw_text(base, lines, x0, maxw, maxsize, name_tag):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d, ds = ImageDraw.Draw(layer), ImageDraw.Draw(shadow)
    fonts = [fit_font(t, maxw - (30 if st in ("bar", "ybar") else 0), maxsize) for t, st in lines]
    # однаковий розмір для рядків без плашок — візуально рівний блок
    heights = [int(sz * 1.18) + (14 if st in ("bar", "ybar") else 0) for (_, sz), (_, st) in zip(fonts, lines)]
    tag_h = 56 if name_tag else 0
    y = (H - sum(heights) - tag_h) // 2
    for (t, st), (f, sz), hh in zip(lines, fonts, heights):
        tw = d.textlength(t, font=f)
        top_off = f.getbbox(t)[1]
        if st in ("bar", "ybar"):
            col = RED if st == "bar" else YELLOW
            pad = 14
            d.rectangle([x0 - pad, y + 4, x0 + tw + pad, y + sz + 8], fill=col + (255,))
            d.text((x0, y + 6 - top_off * 0.5), t, font=f, fill=(WHITE if st == "bar" else BLACK) + (255,))
        else:
            col = WHITE if st == "w" else YELLOW
            ds.text((x0 + 5, y + 7), t, font=f, fill=(0, 0, 0, 255))
            d.text((x0, y), t, font=f, fill=col + (255,), stroke_width=4, stroke_fill=BLACK + (255,))
        y += hh
    if name_tag:
        f = ImageFont.truetype(FONT, 40)
        ds.text((x0 + 3, y + 12), name_tag, font=f, fill=(0, 0, 0, 255))
        d.text((x0, y + 10), name_tag, font=f, fill=(230, 225, 215, 255), stroke_width=2, stroke_fill=BLACK + (255,))
    shadow = shadow.filter(ImageFilter.GaussianBlur(8))
    base.alpha_composite(shadow); base.alpha_composite(shadow); base.alpha_composite(layer)
    return base

def make(spec, out):
    bg = background(*spec["bg"])
    base = bg.convert("RGBA")
    base.alpha_composite(subject(*spec["subject"], spec.get("outline")))
    base = draw_text(base, spec["lines"], spec.get("text_x", 60), int(W * spec.get("text_w", 0.56)),
                     spec.get("max_size", 150), spec.get("name_tag"))
    base.convert("RGB").save(f"{out}/{spec['name']}.jpg", quality=93)
    print(spec["name"])

if __name__ == "__main__":
    for s in json.load(open(sys.argv[1])):
        make(s, sys.argv[2])
