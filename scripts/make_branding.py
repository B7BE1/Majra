# -*- coding: utf-8 -*-
"""Regenerate Majra branding assets: app icon, README banner, GitHub social card.

Run from the project root:

    python scripts/make_branding.py

Outputs:
    app_icon.ico               Windows icon (16-256 px, used by Majra.spec)
    assets/banner.png          README header banner (1200x400)
    assets/social-preview.png  GitHub social preview card (1280x640, <1 MB)
"""
import math
import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, 'assets')

# ---------------------------------------------------------------- palette
DARK_A = (24, 21, 26)        # tile top-left
DARK_B = (11, 10, 14)        # tile bottom-right
CRIMSON = (255, 77, 90)
AMBER = (255, 176, 32)
PAPER = (244, 241, 236)
MUTED = (200, 194, 187)

FONTS = os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts')


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def linear_gradient(size, c1, c2):
    """Diagonal gradient rendered small then upscaled (fast, smooth)."""
    small = Image.new('RGB', (256, 256))
    px = small.load()
    for y in range(256):
        for x in range(256):
            t = (x + y) / 510.0
            px[x, y] = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
    return small.resize(size, Image.BICUBIC)


def radial_mask(size, center, radius, max_alpha=255):
    """Soft radial alpha mask built small then upscaled."""
    w, h = size
    sw, sh = 160, 160
    scx, scy = center[0] * sw / w, center[1] * sh / h
    sr = radius * sw / w
    small = Image.new('L', (sw, sh), 0)
    px = small.load()
    for y in range(sh):
        for x in range(sw):
            d = math.hypot(x - scx, y - scy)
            if d < sr:
                v = 1.0 - d / sr
                px[x, y] = int(max_alpha * v * v)
    return small.resize((w, h), Image.BICUBIC)


def paste_glow(base, center, radius, color, max_alpha=255):
    glow = Image.new('RGBA', base.size, color + (0,))
    glow.putalpha(radial_mask(base.size, center, radius, max_alpha))
    base.alpha_composite(glow)


def rounded_tile(size, radius, c1=DARK_A, c2=DARK_B, border=True):
    """Dark rounded tile with gradient, crimson glow and glass gloss."""
    w, h = size
    tile = linear_gradient(size, c1, c2).convert('RGBA')
    paste_glow(tile, (w * 0.5, h * 0.86), max(w, h) * 0.75, (190, 40, 55), 120)
    paste_glow(tile, (w * 0.18, h * 0.1), max(w, h) * 0.5, (255, 176, 32), 45)

    # glass gloss over the top half
    gloss = Image.new('RGBA', size, (255, 255, 255, 0))
    gpx = gloss.load()
    for y in range(h // 2):
        a = int(26 * (1 - y / (h / 2.0)))
        for x in range(w):
            gpx[x, y] = (255, 255, 255, a)
    tile.alpha_composite(gloss)

    mask = Image.new('L', size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    out = Image.new('RGBA', size, (0, 0, 0, 0))
    out.paste(tile, (0, 0), mask)

    if border:
        d = ImageDraw.Draw(out)
        d.rounded_rectangle([1, 1, w - 2, h - 2], radius=radius,
                            outline=(255, 255, 255, 26), width=max(2, w // 400))
    return out


def arrow_mask(size, thickness_ratio=0.20):
    """Bold downward-arrow alpha mask (shaft + head), centered."""
    w, h = size
    m = Image.new('L', size, 0)
    d = ImageDraw.Draw(m)
    t = int(w * thickness_ratio)          # shaft width
    cx = w // 2
    top = int(h * 0.20)
    neck = int(h * 0.56)                  # where the head starts
    half_head = int(w * 0.30)
    bottom = int(h * 0.80)
    d.rounded_rectangle([cx - t // 2, top, cx + t // 2, neck],
                        radius=t // 2, fill=255)
    d.polygon([(cx - half_head, neck - t // 3),
               (cx + half_head, neck - t // 3),
               (cx, bottom)], fill=255)
    # soften the joints a touch
    return m.filter(ImageFilter.MaxFilter(3))


def gradient_arrow(size, thickness_ratio=0.20, glow=True):
    """Arrow filled with the crimson -> amber gradient, optional outer glow."""
    w, h = size
    mask = arrow_mask(size, thickness_ratio)
    grad = linear_gradient(size, CRIMSON, AMBER).convert('RGBA')
    grad.putalpha(mask)

    canvas = Image.new('RGBA', size, (0, 0, 0, 0))
    if glow:
        g = Image.new('RGBA', size, CRIMSON + (0,))
        g.putalpha(mask.filter(ImageFilter.GaussianBlur(w * 0.05)))
        canvas.alpha_composite(g)
    canvas.alpha_composite(grad)

    # top-left specular highlight on the shaft
    hl = Image.new('RGBA', size, (255, 255, 255, 0))
    hd = ImageDraw.Draw(hl)
    t = int(w * thickness_ratio)
    cx = w // 2
    hd.rounded_rectangle([cx - t // 2 + t // 5, int(h * 0.24),
                          cx - t // 2 + 2 * t // 5, int(h * 0.5)],
                         radius=t // 6, fill=(255, 255, 255, 90))
    hl = hl.filter(ImageFilter.GaussianBlur(w * 0.008))
    hl.putalpha(Image.composite(hl.getchannel('A'), Image.new('L', size, 0), mask))
    canvas.alpha_composite(hl)
    return canvas


def make_icon(px=1024):
    tile = rounded_tile((px, px), radius=int(px * 0.215))
    mark = gradient_arrow((px, px), thickness_ratio=0.17)
    tile.alpha_composite(mark)
    return tile


def light_streams(base, seed=7):
    """Faint flowing light arcs across the background."""
    w, h = base.size
    overlay = Image.new('RGBA', base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    rnd = seed
    for i in range(7):
        rnd = (rnd * 1103515245 + 12345) % (2 ** 31)
        cy = h * (0.15 + 0.75 * ((rnd >> 8) % 1000) / 1000.0)
        r = h * (0.45 + 0.5 * ((rnd >> 16) % 1000) / 1000.0)
        color = AMBER if i % 3 == 0 else CRIMSON
        a = 26 + (i * 5) % 30
        d.arc([w * 0.5 - r, cy - r, w * 0.5 + r, cy + r],
              start=200 + i * 12, end=340 + i * 12,
              fill=color + (a,), width=max(2, h // 260))
    overlay = overlay.filter(ImageFilter.GaussianBlur(2))
    base.alpha_composite(overlay)


def drop_shadow(canvas, box, radius, blur=26, alpha=150, offset=(0, 14)):
    x0, y0, x1, y1 = box
    sh = Image.new('RGBA', canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        [x0 + offset[0], y0 + offset[1], x1 + offset[0], y1 + offset[1]],
        radius=radius, fill=(0, 0, 0, alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    canvas.alpha_composite(sh)


def chip(draw, xy, text, fnt, pad=(18, 10)):
    x, y = xy
    bbox = draw.textbbox((0, 0), text, font=fnt)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    w, h = tw + pad[0] * 2, th + pad[1] * 2
    draw.rounded_rectangle([x, y, x + w, y + h], radius=h // 2,
                           fill=(255, 255, 255, 16), outline=(255, 255, 255, 46), width=1)
    draw.text((x + pad[0], y + pad[1] - bbox[1]), text, font=fnt, fill=MUTED + (255,))
    return w


def make_banner(size=(1200, 400), social=False):
    w, h = size
    canvas = linear_gradient(size, (20, 18, 23), (46, 17, 23)).convert('RGBA')
    paste_glow(canvas, (w * 0.72, h * 0.55), max(w, h) * 0.55, (198, 42, 58), 150)
    paste_glow(canvas, (w * 0.12, h * 0.9), max(w, h) * 0.45, (255, 150, 40), 60)
    light_streams(canvas)

    # subtle vignette
    vig = Image.new('L', size, 0)
    ImageDraw.Draw(vig).ellipse([-w * 0.25, -h * 0.6, w * 1.25, h * 1.6], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(w // 8))
    from PIL import ImageOps
    dark = Image.new('RGBA', size, (0, 0, 0, 255))
    dark.putalpha(ImageOps.invert(vig).point(lambda v: int(v * 0.55)))
    canvas.alpha_composite(dark)

    # icon tile on the right (RTL reading order)
    tile_px = int(h * (0.66 if social else 0.62))
    margin = int(h * 0.2)
    tx1, ty0 = w - margin, (h - tile_px) // 2
    tx0 = tx1 - tile_px
    drop_shadow(canvas, [tx0, ty0, tx1, ty0 + tile_px], radius=int(tile_px * 0.215))
    tile = make_icon(tile_px).resize((tile_px, tile_px), Image.LANCZOS)
    canvas.alpha_composite(tile, (tx0, ty0))

    # wordmark + subtitle, right aligned to the left of the tile
    right = tx0 - int(h * 0.16)
    scale = h / 400.0
    f_title = font('Montserrat-Black.ttf', int(120 * scale))
    f_sub = font('Roboto-Medium.ttf', int(34 * scale))
    f_chip = font('Inter-SemiBold.ttf', int(22 * scale))

    title = 'Majra'
    sub = 'YouTube · TikTok · Instagram'
    meas = ImageDraw.Draw(canvas).textbbox((right, int(h * 0.40)), title, font=f_title, anchor='rs')
    title_w = meas[2] - meas[0]
    draw_text(canvas, (right, int(h * 0.40)), title, f_title, PAPER, anchor='rs')
    # accent bar under the wordmark
    d = ImageDraw.Draw(canvas)
    bar_w = int(title_w * 0.6)
    bar_y = int(h * 0.40) + int(14 * scale)
    d.rounded_rectangle([right - bar_w, bar_y, right, bar_y + int(10 * scale)],
                        radius=int(5 * scale), fill=CRIMSON + (255,))
    draw_text(canvas, (right, int(h * 0.66)), sub, f_sub, MUTED, anchor='rs')

    if social:
        chip(d, (int(w * 0.06), int(h * 0.80)), 'github.com/B7BE1/Majra', f_chip)
    return canvas


def draw_text(base, xy, text, fnt, color, anchor='la'):
    d = ImageDraw.Draw(base)
    bbox = d.textbbox(xy, text, font=fnt, anchor=anchor)
    d.text(xy, text, font=fnt, fill=color + (255,), anchor=anchor)
    return bbox


def main():
    os.makedirs(ASSETS, exist_ok=True)

    icon = make_icon(1024)
    ico_path = os.path.join(ROOT, 'app_icon.ico')
    icon.resize((256, 256), Image.LANCZOS).save(
        ico_path, format='ICO',
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print('wrote', ico_path)

    banner = make_banner((1200, 400))
    banner_path = os.path.join(ASSETS, 'banner.png')
    banner.convert('RGB').save(banner_path, optimize=True)
    print('wrote', banner_path)

    social = make_banner((1280, 640), social=True)
    social_path = os.path.join(ASSETS, 'social-preview.png')
    social.convert('RGB').save(social_path, optimize=True)
    size_mb = os.path.getsize(social_path) / 1e6
    print('wrote', social_path, f'({size_mb:.2f} MB)')


if __name__ == '__main__':
    main()
