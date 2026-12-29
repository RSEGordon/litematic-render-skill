# Litematic Render | RSEGordon / Mcoo
"""White linework and sheet annotations for the 2.0.1 client assembler."""
from functools import lru_cache
import math

import numpy as np
from PIL import Image, ImageChops, ImageFilter
from scipy import ndimage as ndi


def _blueprint_strip(img, *, overview=False, dense=None):
    """Work in premultiplied colour. Transparent RGB never contributes a line."""
    colour = img.convert("RGBa")
    if dense is not None and dense.getbbox():
        # Prefer larger colour contours where individual steps merge into a
        # solid white patch. Keep the original alpha for silhouette and glass.
        colour.paste(colour.filter(ImageFilter.GaussianBlur(2.2)), mask=dense)
    pix = np.asarray(colour, dtype=np.float32)
    alpha = np.asarray(img.getchannel("A"), dtype=np.float32)

    def slope(channel, sigma):
        channel = ndi.gaussian_filter(channel, sigma, truncate=3)
        return ndi.sobel(channel, axis=1)/4, ndi.sobel(channel, axis=0)/4

    # A glass edge may differ only in opacity, or in colour at equal brightness.
    # Keep the strongest gradient and its direction at each sample.
    dx, dy = slope(alpha, .78)
    magnitude = np.hypot(dx, dy)
    horizontal = np.abs(dx) >= np.abs(dy)
    sigma = 1.05 if overview else 1.15
    for channel in range(3):
        dx, dy = slope(pix[..., channel], sigma)
        strength = np.hypot(dx, dy)
        horizontal = np.where(strength > magnitude, np.abs(dx) >= np.abs(dy), horizontal)
        np.maximum(magnitude, strength, out=magnitude)

    # Taper across the line, not along it. Outlines stay heavier than internal
    # seams. Soft thresholds keep light blocks visible without binarizing texture.
    peak = np.where(horizontal, ndi.maximum_filter1d(magnitude, 3, axis=1),
                    ndi.maximum_filter1d(magnitude, 3, axis=0))
    weak, full = (5., 29.) if overview else (6., 36.)
    seam = np.clip((magnitude-weak)/(full-weak), 0., 1.)**.58
    seam *= ((magnitude+.5)/(peak+.5))**2.5
    sx, sy = slope((alpha > 20).astype(np.float32), .96)
    outline = np.minimum(1., 2.12*np.hypot(sx, sy))
    opacity = np.maximum(outline, .93*seam)
    result = Image.new("RGBA", img.size, "white")
    result.putalpha(Image.fromarray((opacity*255+.5).astype(np.uint8)))
    return result


def blueprint_effect(img, *, overview=False, depth=None):
    """Keep the exact native grid for transparent overlays. Limit 4K memory."""
    dense = None
    if depth is not None:
        # Measure actual coverage before compensating for downsampling. In a
        # 25 px window, fade detail from half covered to three quarters covered.
        factor = depth.width / img.width
        if depth.size != img.size:
            depth = depth.resize(img.size, Image.Resampling.BILINEAR)
        dense = depth.filter(ImageFilter.BoxBlur(12)).point(lambda v: max(0, min(255, 4*(v-128))))
        weight = max(1., factor) * .95
        depth = depth.point(lambda v: min(238, round(weight*v)))
        depth.paste(0, mask=dense)

    result = Image.new("RGBA", img.size)
    for y in range(0, img.height, 384):
        end = min(img.height, y+384)
        # Extra rows cover both Gaussian filters, Sobel and local peak support.
        a, b = max(0, y-16), min(img.height, end+16)
        box = (-3, a-3, img.width+3, b+3)
        strip = _blueprint_strip(img.crop(box), overview=overview,
                                 dense=dense.crop(box) if dense is not None else None)
        result.paste(strip.crop((3, y-a+3, img.width+3, end-a+3)), (0, y))
    if depth is not None:
        result.putalpha(ImageChops.lighter(result.getchannel("A"), depth))
    return result


def sheet_view(source, size, background, depth=None):
    """Choose stroke width in sheet pixels, independently of capture resolution."""
    work = source.resize((size[0]*2, size[1]*2), Image.Resampling.BICUBIC)
    lines = blueprint_effect(work, overview=True, depth=depth)
    # Attenuate grid lines behind occupied pixels only.
    backing = Image.new("RGBA", work.size, background)
    backing.putalpha(work.getchannel("A").point(lambda v: round(.82*v)))
    backing.alpha_composite(lines)
    return backing.resize(size, Image.Resampling.LANCZOS)


# The labels specify the observer's side, not the direction of the sight ray.
# At rotation zero the camera is south (+Z), at 90 degrees it is west (-X).
LABELS = {
    "front": ("东立面", "+X"), "back": ("西立面", "−X"),
    "left": ("北立面", "−Z"), "right": ("南立面", "+Z"),
    "top": ("俯视图", "+Y"), "bottom": ("仰视图", "−Y"),
    "axon_ul": ("东南轴测", "+X +Z"), "axon_ur": ("西南轴测", "−X +Z"),
    "axon_ll": ("东北轴测", "+X −Z"), "axon_lr": ("西北轴测", "−X −Z"),
}


DIM = (158, 215, 247)
INK = (243, 249, 255)


def _overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


@lru_cache(maxsize=2048)
def _ink_box(font, text):
    """Bounds of visible strokes relative to Pillow's default text origin."""
    mask, (x, y) = font.getmask2(text, mode="L")
    if not mask.getbbox():
        return (0, 0, 0, 0)
    # Ignore faint antialias fringes and full-width punctuation side bearings.
    ink = Image.frombytes("L", mask.size, bytes(mask)).point([0]*96+[255]*160)
    l, t, r, b = ink.getbbox() or mask.getbbox()
    return x+l, y+t, x+r, y+b


def ink_width(font, text):
    left, _, right, _ = _ink_box(font, text)
    return right-left


def draw_ink(draw, xy, text, font, fill, align="left"):
    """Place mixed fonts by their visible centre line and chosen horizontal edge."""
    left, top, right, bottom = _ink_box(font, text)
    anchor = {"left": left, "center": (left+right)/2, "right": right}[align]
    x, y = xy
    draw.text((round(x-anchor), round(y-(top+bottom)/2)), text, font=font, fill=fill)


def _caption_row(draw, row, occupied, limit, fonts, cut):
    """Fit the entire row before drawing, so differently cropped views stay aligned."""
    cjk, latin = fonts
    top = min(y for _, y, _, _ in row.values())
    bottom = max(y+h for _, y, _, h in row.values())
    for size, signs in ((26, True), (22, True), (21, False), (17, True), (17, False), (15, False)):
        label, axis = cjk(size, True), latin(round(size*.84), True)
        gap = 25 if size > 21 else (20 if size > 17 else 17)
        items = {}
        for key, (x, _, w, _) in row.items():
            name, sign = LABELS[key]
            if cut and key == "axon_ul":
                name = "局部剖视"
            lw = ink_width(label, name)
            width = lw + (29 + ink_width(axis, sign) if signs else 0)
            x0 = max(limit[0]+5, min(limit[2]-5-width, round(x+(w-width)/2)))
            items[key] = x0, width, name, lw, sign
        for cy in (bottom+gap, top-gap, bottom+51, top-51):
            boxes = {}
            for key, (x0, width, name, lw, sign) in items.items():
                half = math.ceil(size/2)+4
                r = (x0-5, cy-half, x0+width+5, cy+half)
                if (r[0] < limit[0] or r[1] < limit[1] or r[2] > limit[2] or r[3] > limit[3]
                        or any(_overlap(r, q) for q in occupied)
                        or any(_overlap(r, q) for q in boxes.values())):
                    break
                boxes[key] = r
            else:
                for x0, _, name, lw, sign in items.values():
                    draw_ink(draw, (x0, cy), name, label, INK)
                    if signs:
                        split = x0+lw+14
                        draw.line((split, cy-8, split, cy+7), fill=DIM, width=1)
                        draw_ink(draw, (split+15, cy), sign, axis, DIM)
                return boxes
    return {}


def _dimension(draw, a, b, edge, axis, value, font, vertical=False):
    # Dimension the nominal projected envelope, never measure a cropped PNG.
    text = str(int(value))
    center = (a+b)//2
    def point(u, v):
        return (v, u) if vertical else (u, v)
    l, t, r, btm = _ink_box(font, text)
    half = math.ceil(((btm-t) if vertical else (r-l))/2)+8
    for end, sign in ((a, 1), (b, -1)):
        draw.line([point(end, edge-4), point(end, axis-6)], fill=DIM, width=1)
        lo, hi = sorted((end, center-sign*half))
        draw.rectangle([point(lo, axis-1), point(hi, axis)], fill=DIM)
        draw.polygon([point(end, axis), point(end+sign*12, axis-3),
                      point(end+sign*12, axis+3)], fill=DIM)
    draw_ink(draw, point(center, axis), text, font, DIM, "center")


def header_space(width):
    """Reserve space to the right of the title and author on blue sheets."""
    return min(440, (width-160)//2)


def annotate(draw, sheet, fonts, bar_end, title_y=116):
    placements, bottom = sheet["placements"], sheet["drawing_bottom"]
    occupied = [(x-3, y-3, x+w+3, y+h+3) for x, y, w, h in placements.values()]
    occupied.append((66, bottom+42, bar_end+10, bottom+98))
    limits = (38, 174, sheet["canvas_w"]-38, bottom+96)
    labels = {}
    rows = (("left", "front", "right", "back"), ("top",), ("bottom",),
            ("axon_ul", "axon_ur"), ("axon_ll", "axon_lr"))
    for keys in rows:
        row = {k: placements[k] for k in keys if k in placements}
        if not row:
            continue
        boxes = _caption_row(draw, row, occupied, limits, fonts, "cutaway" in sheet)
        if not boxes and len(row) > 1:
            # Extreme proportions can leave space on opposite sides of the views.
            for key, box in row.items():
                boxes.update(_caption_row(draw, {key: box}, occupied+list(boxes.values()),
                                          limits, fonts, "cutaway" in sheet))
        occupied.extend(boxes.values())
        labels.update(boxes)
    dims = sheet.get("dims")
    if not dims:
        return labels
    sx, sy, sz = dims
    cjk, latin = fonts
    # Use a single set of three dimensions. For very thin projections the
    # arrowheads do not fit, so put the extents in the header instead.
    x, y, w, h = placements["left"]
    u, v, _, _ = placements["front"]
    # Keep the Z dimension away from the underside caption above the east view.
    z, t, d, _ = placements["back"]
    channels = [(x-1, y-40, x+w+1, y-5), (z-1, t-40, z+d+1, t-5),
                (u-56, v, u-5, v+h)]
    if min(w, h, d) >= 120 and not any(_overlap(r, q) for r in channels for q in occupied):
        font = latin(24, True)
        _dimension(draw, x, x+w, y, y-23, sx, font)
        _dimension(draw, z, z+d, t, t-23, sz, font)
        _dimension(draw, v, v+h, u, u-30, sy, font, True)
        title = "外廓尺寸（格）"
    else:
        title = f"外廓  X {sx:g}  ×  Y {sy:g}  ×  Z {sz:g}  格"
    width = sheet["canvas_w"]
    room = header_space(width) - 20
    size = min(24, math.floor(24*room/draw.textlength(title, cjk(24))))
    draw_ink(draw, (width-80, title_y), title, cjk(max(size, 10)), DIM, "right")
    return labels
