#!/usr/bin/env python3
"""
Generates crisp 80x80 (5x HD supersampled for 16x16 logical tiles) CPS-2 pixel-art
architectural & floor tiles for all 13 stages of Nazarene: Way of the Cross ULTRA,
plus updates TitleImageBytes.h with the embedded PNG bytes of the stylized ULTRA splash!
"""
import os
import math
import random
from PIL import Image, ImageDraw

ROOT = r"c:\Users\adam\code\Nazarene"
TILE_DIR = os.path.join(ROOT, "assets", "ultra", "tiles")
os.makedirs(TILE_DIR, exist_ok=True)


def add_stone_grain(im, strength=10, seed=42):
    rng = random.Random(seed)
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            d = rng.randint(-strength, strength)
            px[x, y] = (
                max(0, min(255, r + d)),
                max(0, min(255, g + d)),
                max(0, min(255, b + d)),
                a,
            )
    return im


def make_ashlar_surface(top_hi, base_col, mortar_col, moss_col=None, seed=1):
    im = Image.new("RGBA", (80, 80), base_col + (255,))
    px = im.load()
    # Vertical depth shading across full 80px tile
    for y in range(80):
        shade = 1.08 - 0.22 * (y / 79.0)
        for x in range(80):
            px[x, y] = (
                max(0, min(255, int(base_col[0] * shade))),
                max(0, min(255, int(base_col[1] * shade))),
                max(0, min(255, int(base_col[2] * shade))),
                255,
            )
    draw = ImageDraw.Draw(im)
    # Top 11px chiseled walking flagstones with specular rim & warm shadow lip
    for x0, x1 in [(0, 26), (27, 54), (55, 79)]:
        draw.rectangle([x0, 0, x1, 9], fill=top_hi + (255,))
        draw.line([(x0 + 1, 1), (x1 - 1, 1)], fill=(min(255, top_hi[0] + 32), min(255, top_hi[1] + 28), min(255, top_hi[2] + 22), 255), width=2)
        draw.line([(x1, 0), (x1, 9)], fill=mortar_col + (255,), width=2)
    draw.line([(0, 10), (79, 10)], fill=mortar_col + (255,), width=2)

    # 3 courses of 3D beveled ashlar stone blocks
    courses = [(11, 33, [0, 38, 80]), (34, 56, [0, 20, 60, 80]), (57, 79, [0, 42, 80])]
    rng = random.Random(seed + 11)
    for y0, y1, xs in courses:
        draw.line([(0, y1), (79, y1)], fill=mortar_col + (255,), width=2)
        for i in range(len(xs) - 1):
            x0, x1 = xs[i], xs[i + 1] - 1
            tint = rng.randint(-8, 8)
            blk = (
                max(0, min(255, base_col[0] + tint)),
                max(0, min(255, base_col[1] + tint)),
                max(0, min(255, base_col[2] + tint)),
                255,
            )
            draw.rectangle([x0 + 1, y0 + 1, x1 - 1, y1 - 1], fill=blk)
            draw.line([(x1, y0), (x1, y1)], fill=mortar_col + (255,), width=2)
            # Soft 3D top/left highlight & bottom/right shadow bevel
            draw.line([(x0 + 2, y0 + 2), (x1 - 2, y0 + 2)], fill=top_hi + (210,), width=2)
            draw.line([(x0 + 2, y0 + 2), (x0 + 2, y1 - 2)], fill=top_hi + (170,), width=2)
            draw.line([(x0 + 2, y1 - 2), (x1 - 2, y1 - 2)], fill=mortar_col + (210,), width=2)

    if moss_col:
        rng_m = random.Random(seed + 99)
        for mx in range(0, 80, 7):
            mh = rng_m.randint(3, 10)
            draw.ellipse([mx - 3, 2, mx + 5, 4 + mh], fill=moss_col + (255,))

    return add_stone_grain(im, 7, seed)


def make_ashlar_sub(base_col, mortar_col, seed=2):
    im = Image.new("RGBA", (80, 80), base_col + (255,))
    draw = ImageDraw.Draw(im)
    hi = (min(255, base_col[0] + 24), min(255, base_col[1] + 22), min(255, base_col[2] + 18))
    courses = [(0, 26, [0, 34, 80]), (27, 53, [0, 16, 56, 80]), (54, 79, [0, 40, 80])]
    rng = random.Random(seed + 37)
    for y0, y1, xs in courses:
        draw.line([(0, y1), (79, y1)], fill=mortar_col + (255,), width=2)
        for i in range(len(xs) - 1):
            x0, x1 = xs[i], xs[i + 1] - 1
            t = rng.randint(-7, 7)
            blk = (max(0, min(255, base_col[0] + t)), max(0, min(255, base_col[1] + t)), max(0, min(255, base_col[2] + t)), 255)
            draw.rectangle([x0 + 1, y0 + 1, x1 - 1, y1 - 1], fill=blk)
            draw.line([(x1, y0), (x1, y1)], fill=mortar_col + (255,), width=2)
            draw.line([(x0 + 2, y0 + 2), (x1 - 2, y0 + 2)], fill=hi + (195,), width=2)
            draw.line([(x0 + 2, y1 - 2), (x1 - 2, y1 - 2)], fill=mortar_col + (195,), width=2)
    return add_stone_grain(im, 8, seed)


def make_marble_checker(col_a, col_b, gold_trim, is_sub=False):
    im = Image.new("RGBA", (80, 80), col_a + (255,))
    px = im.load()
    # Harmonize harsh dark squares slightly warmer so floor blends with painted sanctuary
    warm_b = (min(255, col_b[0] + 22), min(255, col_b[1] + 18), min(255, col_b[2] + 14))
    for ry in range(2):
        for rx in range(2):
            c = col_a if (rx + ry) % 2 == 0 else warm_b
            x0, y0 = rx * 40, ry * 40
            for y in range(y0, y0 + 40):
                for x in range(x0, x0 + 40):
                    # Subtle organic marble veining wave (no stark diagonal ticks)
                    vein = math.sin((x * 0.13 + y * 0.09) + math.sin(y * 0.17) * 1.4)
                    v_amt = int(9 * (vein ** 3))
                    grad = 1.04 - 0.10 * ((y - y0) / 39.0)
                    px[x, y] = (
                        max(0, min(255, int(c[0] * grad + v_amt))),
                        max(0, min(255, int(c[1] * grad + v_amt))),
                        max(0, min(255, int(c[2] * grad + v_amt))),
                        255,
                    )
    draw = ImageDraw.Draw(im)
    for ry in range(2):
        for rx in range(2):
            x0, y0 = rx * 40, ry * 40
            draw.rectangle([x0, y0, x0 + 39, y0 + 39], outline=(gold_trim[0], gold_trim[1], gold_trim[2], 155))
    if not is_sub:
        draw.rectangle([0, 0, 79, 6], fill=gold_trim + (255,))
        draw.line([(0, 0), (79, 0)], fill=(255, 246, 192, 255), width=2)
        draw.line([(0, 6), (79, 6)], fill=(64, 44, 18, 255), width=2)
    return add_stone_grain(im, 4, 17)


def make_ledge(top_col, body_col, trim_col, height_px=28):
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    px = im.load()
    # Smooth shaded entablature slab
    for y in range(2, height_px):
        t = (y - 2) / max(1, height_px - 3)
        sh = 1.12 - 0.34 * t
        for x in range(1, 79):
            c = top_col if y < 9 else body_col
            px[x, y] = (
                max(0, min(255, int(c[0] * sh))),
                max(0, min(255, int(c[1] * sh))),
                max(0, min(255, int(c[2] * sh))),
                255,
            )
    draw = ImageDraw.Draw(im)
    outline = (32, 22, 18, 255)
    draw.rectangle([0, 1, 79, height_px], outline=outline, width=2)
    draw.line([(2, 2), (77, 2)], fill=(min(255, top_col[0] + 35), min(255, top_col[1] + 30), min(255, top_col[2] + 25), 255), width=2)
    draw.line([(2, 9), (77, 9)], fill=trim_col + (255,), width=2)
    draw.line([(2, 11), (77, 11)], fill=outline, width=1)
    # Sculpted corbel dentils with warm shadow
    for x in range(5, 75, 16):
        draw.rectangle([x, height_px, x + 9, height_px + 8], fill=trim_col + (255,), outline=outline)
        draw.line([(x + 2, height_px + 1), (x + 7, height_px + 1)], fill=(255, 245, 190, 220), width=1)
    return add_stone_grain(im, 5, 31)


def make_column_mid(col_light, col_mid, col_dark):
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    px = im.load()
    # True 3D cylindrical illumination + 5 softly carved classical flutes
    x_left, x_right = 15, 64
    span = float(x_right - x_left)
    for x in range(x_left, x_right + 1):
        u = (x - x_left) / span  # 0..1 across cylinder
        # Cylindrical normal lighting peaking around u = 0.32 (warm sunlit left-front)
        cyl = math.cos((u - 0.32) * 2.15)
        cyl = max(0.0, min(1.0, 0.52 + 0.48 * cyl))
        # Soft classical fluting (concave grooves inside interior of shaft)
        flute = 0.0
        if 0.10 < u < 0.90:
            flute = 0.11 * math.sin((u - 0.10) / 0.80 * math.pi * 5.0 * 2.0)
        k = max(0.0, min(1.0, cyl + flute))
        if k >= 0.5:
            t = (k - 0.5) * 2.0
            rc = int(col_mid[0] + (col_light[0] - col_mid[0]) * t)
            gc = int(col_mid[1] + (col_light[1] - col_mid[1]) * t)
            bc = int(col_mid[2] + (col_light[2] - col_mid[2]) * t)
        else:
            t = k * 2.0
            rc = int(col_dark[0] + (col_mid[0] - col_dark[0]) * t)
            gc = int(col_dark[1] + (col_mid[1] - col_dark[1]) * t)
            bc = int(col_dark[2] + (col_mid[2] - col_dark[2]) * t)
        for y in range(80):
            px[x, y] = (max(0, min(255, rc)), max(0, min(255, gc)), max(0, min(255, bc)), 255)
    draw = ImageDraw.Draw(im)
    outline = (42, 32, 24, 235)
    draw.line([(x_left, 0), (x_left, 79)], fill=outline, width=2)
    draw.line([(x_right, 0), (x_right, 79)], fill=outline, width=2)
    return add_stone_grain(im, 4, 55)


def make_column_head(col_light, col_mid, gold_col):
    col_dk = (max(0, col_mid[0] - 58), max(0, col_mid[1] - 58), max(0, col_mid[2] - 56))
    im = make_column_mid(col_light, col_mid, col_dk)
    draw = ImageDraw.Draw(im)
    outline = (38, 26, 16, 255)
    gold_dk = (max(0, gold_col[0] - 65), max(0, gold_col[1] - 58), max(0, gold_col[2] - 25), 255)
    gold_hi = (min(255, gold_col[0] + 25), min(255, gold_col[1] + 30), min(255, gold_col[2] + 65), 255)
    # Stepped gilded abacus crown
    draw.rectangle([5, 1, 74, 11], fill=gold_col + (255,), outline=outline, width=2)
    draw.line([(7, 3), (72, 3)], fill=gold_hi, width=2)
    # Echinus necking & acanthus leaf bell
    draw.polygon([(9, 11), (70, 11), (64, 30), (15, 30)], fill=gold_dk, outline=outline)
    for lx in (20, 33, 46, 58):
        draw.ellipse([lx - 6, 14, lx + 6, 29], fill=gold_col + (255,), outline=outline)
    # Twin Ionic/Corinthian spiral volutes
    for vx in (13, 66):
        draw.ellipse([vx - 8, 9, vx + 8, 25], fill=gold_col + (255,), outline=outline, width=2)
        draw.ellipse([vx - 4, 13, vx + 4, 21], fill=gold_hi, outline=outline)
    # Astragal collar ring
    draw.rectangle([13, 29, 66, 34], fill=gold_col + (255,), outline=outline)
    return add_stone_grain(im, 3, 56)


def make_column_base(col_light, col_mid, gold_col):
    col_dk = (max(0, col_mid[0] - 58), max(0, col_mid[1] - 58), max(0, col_mid[2] - 56))
    im = make_column_mid(col_light, col_mid, col_dk)
    draw = ImageDraw.Draw(im)
    outline = (38, 26, 16, 255)
    gold_hi = (min(255, gold_col[0] + 25), min(255, gold_col[1] + 30), min(255, gold_col[2] + 65), 255)
    # Upper torus molding
    draw.rounded_rectangle([11, 52, 68, 61], radius=4, fill=col_light + (255,), outline=outline, width=2)
    # Lower gilded torus & square plinth
    draw.rounded_rectangle([8, 60, 71, 69], radius=4, fill=gold_col + (255,), outline=outline, width=2)
    draw.line([(12, 62), (67, 62)], fill=gold_hi, width=2)
    draw.rectangle([4, 68, 75, 79], fill=col_mid + (255,), outline=outline, width=2)
    draw.line([(6, 70), (73, 70)], fill=col_light + (255,), width=2)
    return add_stone_grain(im, 3, 57)


def make_gate_bars():
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    # Heavy wrought-iron portcullis bars + cross-straps with rivets
    for bx in (10, 28, 48, 66):
        draw.rectangle([bx, 0, bx + 6, 79], fill=(85, 92, 108, 255), outline=(18, 20, 26, 255))
        draw.line([(bx + 2, 0), (bx + 2, 79)], fill=(175, 188, 208, 255), width=1)
    for by in (18, 56):
        draw.rectangle([0, by, 79, by + 8], fill=(68, 74, 88, 255), outline=(18, 20, 26, 255))
        for bx in (12, 30, 50, 68):
            draw.ellipse([bx, by + 2, bx + 4, by + 6], fill=(235, 195, 65, 255))
    return im


def make_spqr_banner(bg_col=(185, 24, 34), gold_col=(245, 200, 55)):
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    px = im.load()
    # Rich pleated velvet banner cloth
    for y in range(8, 74):
        v = (y - 8) / 66.0
        # Swallowtail V-cutout at bottom
        notch_y = 73 - int(abs(40 - 40) * 0.5)
        for x in range(13, 67):
            limit_y = 60 + int(abs(x - 40) * 0.52)
            if y > limit_y:
                continue
            pleat = 0.86 + 0.22 * math.sin((x - 13) * 0.36) - 0.12 * v
            px[x, y] = (
                max(0, min(255, int(bg_col[0] * pleat))),
                max(0, min(255, int(bg_col[1] * pleat))),
                max(0, min(255, int(bg_col[2] * pleat))),
                255,
            )
    draw = ImageDraw.Draw(im)
    outline = (28, 16, 14, 255)
    # Brass spear-tipped crossbar
    draw.rectangle([6, 2, 73, 8], fill=gold_col + (255,), outline=outline, width=2)
    pts = [(13, 8), (66, 8), (66, 73), (40, 60), (13, 73)]
    draw.polygon(pts, outline=gold_col + (255,), width=2)
    # Golden laurel wreath + embroidered star/eagle crest (no tiny raw text font)
    draw.ellipse([24, 20, 55, 50], outline=gold_col + (255,), width=3)
    draw.polygon([(28, 34), (52, 34), (40, 24)], fill=gold_col + (255,))
    draw.polygon([(33, 34), (47, 34), (40, 45)], fill=gold_col + (255,))
    # Gold tassels at tips
    draw.ellipse([11, 71, 16, 77], fill=gold_col + (255,), outline=outline)
    draw.ellipse([63, 71, 68, 77], fill=gold_col + (255,), outline=outline)
    return add_stone_grain(im, 4, 63)


def make_tripod_brazier(metal_hi=(235, 185, 72), metal_mid=(155, 108, 38), coal_col=(255, 115, 25)):
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    outline = (22, 14, 12, 255)
    # Tripod legs
    draw.polygon([(36, 34), (42, 34), (20, 78), (12, 78)], fill=metal_mid + (255,), outline=outline)
    draw.polygon([(38, 34), (44, 34), (68, 78), (60, 78)], fill=metal_mid + (255,), outline=outline)
    draw.rectangle([37, 34, 43, 78], fill=metal_hi + (255,), outline=outline)
    draw.rectangle([22, 56, 58, 61], fill=metal_hi + (255,), outline=outline)
    # Glowing coal bed
    draw.ellipse([16, 12, 64, 30], fill=coal_col + (255,), outline=(255, 220, 90, 255), width=2)
    # Ornate bronze fire bowl
    draw.polygon([(10, 20), (70, 20), (58, 38), (22, 38)], fill=metal_mid + (255,), outline=outline)
    draw.rectangle([8, 17, 72, 23], fill=metal_hi + (255,), outline=outline)
    return im


def make_menorah():
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    gold_hi = (255, 232, 95, 255)
    gold_mid = (218, 168, 38, 255)
    outline = (32, 20, 10, 255)
    # Stepped pedestal
    draw.rectangle([18, 70, 62, 78], fill=gold_mid, outline=outline, width=2)
    draw.rectangle([26, 63, 54, 71], fill=gold_hi, outline=outline, width=2)
    # Central stem
    draw.rectangle([37, 16, 43, 64], fill=gold_hi, outline=outline, width=2)
    # 3 concentric U-branches
    for r, y_top in [(30, 18), (21, 22), (12, 26)]:
        draw.arc([40 - r, y_top, 40 + r, 56], start=0, end=180, fill=gold_hi, width=5)
        draw.ellipse([40 - r - 3, y_top - 4, 40 - r + 3, y_top + 3], fill=(255, 160, 40, 255), outline=outline)
        draw.ellipse([40 + r - 3, y_top - 4, 40 + r + 3, y_top + 3], fill=(255, 160, 40, 255), outline=outline)
    draw.ellipse([37, 12, 43, 19], fill=(255, 180, 50, 255), outline=outline)
    return im


def make_horned_altar():
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    gold_hi = (250, 215, 78, 255)
    gold_mid = (195, 145, 36, 255)
    crimson = (165, 22, 36, 255)
    outline = (28, 18, 12, 255)
    # Altar horns
    draw.polygon([(8, 22), (18, 10), (22, 22)], fill=gold_hi, outline=outline)
    draw.polygon([(72, 22), (62, 10), (58, 22)], fill=gold_hi, outline=outline)
    # Body & crimson veil inlay
    draw.rectangle([10, 22, 70, 78], fill=gold_mid, outline=outline, width=2)
    draw.rectangle([18, 32, 62, 68], fill=crimson, outline=gold_hi, width=2)
    draw.rectangle([6, 20, 74, 28], fill=gold_hi, outline=outline, width=2)
    draw.rectangle([6, 70, 74, 78], fill=gold_hi, outline=outline, width=2)
    return im


def make_arch_spandrel(is_right=False):
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    stone = (182, 168, 142, 255)
    trim = (228, 214, 186, 255)
    outline = (36, 28, 24, 255)
    if not is_right:
        draw.polygon([(0, 0), (79, 0), (0, 79)], fill=stone, outline=outline)
        draw.arc([-20, 0, 140, 150], start=180, end=270, fill=trim, width=7)
    else:
        draw.polygon([(0, 0), (79, 0), (79, 79)], fill=stone, outline=outline)
        draw.arc([-60, 0, 100, 150], start=270, end=360, fill=trim, width=7)
    return add_stone_grain(im, 6, 71 if not is_right else 72)


def make_wall_torch():
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    outline = (18, 14, 16, 255)
    # Iron wall sconce plate
    draw.rectangle([32, 42, 48, 72], fill=(74, 78, 92, 255), outline=outline, width=2)
    # Angled wooden pitch torch shaft & iron cage
    draw.polygon([(36, 62), (44, 62), (50, 22), (30, 22)], fill=(124, 78, 40, 255), outline=outline)
    draw.rectangle([26, 16, 54, 25], fill=(92, 98, 112, 255), outline=outline, width=2)
    draw.ellipse([28, 10, 52, 20], fill=(255, 130, 30, 255), outline=(255, 220, 90, 255))
    return im


def make_hanging_lantern():
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    outline = (22, 16, 12, 255)
    gold = (232, 188, 58, 255)
    draw.line([(40, 0), (40, 18)], fill=gold, width=3)
    draw.polygon([(24, 24), (56, 24), (40, 14)], fill=gold, outline=outline)
    draw.rectangle([25, 24, 55, 58], fill=(255, 198, 72, 235), outline=outline, width=2)
    draw.line([(40, 24), (40, 58)], fill=outline, width=2)
    draw.polygon([(22, 58), (58, 58), (40, 70)], fill=gold, outline=outline)
    return im


def make_roman_medallion():
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    gold = (238, 195, 62, 255)
    crimson = (168, 24, 34, 255)
    outline = (26, 18, 14, 255)
    draw.ellipse([14, 14, 66, 66], fill=crimson, outline=gold, width=4)
    draw.ellipse([22, 22, 58, 58], outline=outline, width=2)
    # Winged eagle crest
    draw.polygon([(24, 38), (56, 38), (40, 26)], fill=gold, outline=outline)
    draw.rectangle([36, 36, 44, 52], fill=gold, outline=outline)
    return im


def make_fountain():
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    marble = (238, 236, 230, 255)
    water = (75, 205, 245, 235)
    outline = (32, 34, 42, 255)
    # Base basin
    draw.rectangle([8, 56, 72, 78], fill=marble, outline=outline, width=2)
    draw.ellipse([10, 50, 70, 62], fill=water, outline=marble, width=2)
    # Pedestal & upper bowl
    draw.rectangle([33, 30, 47, 56], fill=marble, outline=outline, width=2)
    draw.ellipse([20, 24, 60, 36], fill=water, outline=marble, width=2)
    # Sparkling water plume
    draw.arc([24, 6, 42, 30], start=180, end=360, fill=(195, 245, 255, 235), width=3)
    draw.arc([38, 6, 56, 30], start=180, end=360, fill=(195, 245, 255, 235), width=3)
    return im


def make_olive_trunk():
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    bark_mid = (96, 76, 58, 255)
    bark_hi = (134, 112, 88, 255)
    bark_dk = (48, 36, 28, 255)
    draw.polygon([(18, 0), (62, 0), (68, 79), (12, 79)], fill=bark_mid, outline=(22, 16, 14, 255))
    for gx in (26, 38, 50):
        draw.line([(gx, 0), (gx - 4, 79)], fill=bark_dk, width=4)
        draw.line([(gx + 3, 0), (gx - 1, 79)], fill=bark_hi, width=2)
    return add_stone_grain(im, 7, 81)


def make_olive_leaves(with_branch=False):
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    if with_branch:
        draw.polygon([(0, 46), (79, 34), (79, 52), (0, 62)], fill=(96, 74, 54, 255), outline=(26, 18, 14, 255))
    clusters = [(22, 28, 20), (54, 24, 22), (40, 44, 24), (18, 52, 18), (62, 50, 18)]
    for cx, cy, r in clusters:
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(46, 92, 64, 245), outline=(20, 44, 30, 255))
        draw.ellipse([cx - r + 4, cy - r + 3, cx + r - 4, cy], fill=(96, 152, 110, 245))
    return im


def make_cenacle_table(with_chalices=False):
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    outline = (28, 18, 14, 255)
    # Carved oak legs
    draw.rectangle([10, 38, 20, 79], fill=(108, 68, 36, 255), outline=outline, width=2)
    draw.rectangle([60, 38, 70, 79], fill=(108, 68, 36, 255), outline=outline, width=2)
    # White Passover linen tablecloth with crimson-gold fringe
    draw.rectangle([0, 22, 79, 50], fill=(244, 240, 232, 255), outline=outline, width=2)
    draw.rectangle([0, 44, 79, 50], fill=(175, 28, 38, 255))
    draw.line([(0, 44), (79, 44)], fill=(242, 198, 58, 255), width=2)
    if with_chalices:
        for gx in (20, 56):
            draw.polygon([(gx - 6, 8), (gx + 6, 8), (gx + 2, 18), (gx - 2, 18)], fill=(248, 208, 62, 255), outline=outline)
            draw.rectangle([gx - 4, 18, gx + 4, 22], fill=(248, 208, 62, 255), outline=outline)
        # Unleavened bread loaf in silver dish
        draw.ellipse([30, 13, 50, 23], fill=(222, 168, 92, 255), outline=outline)
    return im


def make_moon_window():
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    outline = (24, 18, 22, 255)
    draw.rounded_rectangle([10, 6, 70, 74], radius=24, fill=(22, 32, 68, 255), outline=(158, 144, 126, 255), width=5)
    draw.ellipse([34, 18, 56, 40], fill=(255, 248, 210, 255))
    draw.line([(40, 8), (40, 72)], fill=outline, width=3)
    draw.line([(12, 44), (68, 44)], fill=outline, width=3)
    return im


def make_gold_eagle_pedestal():
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    gold = (248, 205, 58, 255)
    outline = (28, 18, 12, 255)
    # Marble SPQR plinth
    draw.rectangle([16, 46, 64, 78], fill=(228, 222, 212, 255), outline=outline, width=2)
    draw.rectangle([22, 52, 58, 72], fill=(168, 26, 36, 255), outline=gold, width=2)
    draw.text((26, 57), "SPQR", fill=gold)
    # Outspread Imperial Golden Eagle
    draw.polygon([(8, 16), (34, 28), (24, 40)], fill=gold, outline=outline)
    draw.polygon([(72, 16), (46, 28), (56, 40)], fill=gold, outline=outline)
    draw.ellipse([32, 18, 48, 46], fill=gold, outline=outline, width=2)
    draw.ellipse([35, 10, 45, 20], fill=gold, outline=outline, width=2)
    return im


def make_pilate_basin():
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    gold = (242, 198, 58, 255)
    marble = (240, 236, 228, 255)
    outline = (26, 18, 16, 255)
    draw.rectangle([22, 70, 58, 78], fill=gold, outline=outline, width=2)
    draw.rectangle([32, 36, 48, 70], fill=marble, outline=outline, width=2)
    draw.polygon([(12, 24), (68, 24), (54, 38), (26, 38)], fill=gold, outline=outline)
    draw.ellipse([12, 18, 68, 28], fill=(115, 215, 250, 255), outline=gold, width=2)
    return im


def generate_all_hd_tiles():
    tiles = {
        # Stage 1: Jerusalem Roman Road & Aqueduct
        "tile_ground_surface.png":      make_ashlar_surface((225, 210, 182), (178, 162, 136), (68, 58, 48), seed=1),
        "tile_ground_subsurface.png":   make_ashlar_sub((148, 132, 108), (58, 48, 40), seed=2),
        "tile_balcony_platform.png":    make_ledge((235, 222, 195), (180, 165, 140), (225, 185, 55)),
        "tile_aqueduct_top.png":        make_ledge((220, 208, 185), (165, 152, 130), (120, 108, 92)),
        "tile_column_head.png":         make_column_head((240, 232, 215), (195, 184, 165), (235, 195, 60)),
        "tile_column_mid.png":          make_column_mid((240, 232, 215), (195, 184, 165), (138, 128, 112)),
        "tile_column_base.png":         make_column_base((240, 232, 215), (195, 184, 165), (235, 195, 60)),
        "tile_gate_frame.png":          make_ashlar_sub((92, 86, 96), (34, 30, 38), seed=9),
        "tile_gate_bars.png":           make_gate_bars(),
        "tile_spqr_banner.png":         make_spqr_banner((190, 24, 34), (245, 200, 55)),

        # Stage 2: Temple Interior
        "tile_temple_floor_checker.png": make_marble_checker((244, 240, 232), (46, 44, 54), (235, 195, 55), False),
        "tile_temple_floor_sub.png":     make_marble_checker((180, 174, 165), (34, 32, 42), (165, 132, 35), True),
        "tile_temple_balcony_1.png":     make_ledge((255, 232, 120), (210, 165, 45), (255, 245, 180)),
        "tile_temple_balcony_2.png":     make_ledge((248, 244, 236), (195, 188, 175), (240, 198, 55)),
        "tile_temple_column_head.png":   make_column_head((252, 248, 240), (218, 212, 200), (250, 210, 55)),
        "tile_temple_column_mid.png":    make_column_mid((252, 248, 240), (218, 212, 200), (165, 158, 148)),
        "tile_temple_column_base.png":   make_column_base((252, 248, 240), (218, 212, 200), (250, 210, 55)),
        "tile_temple_drapery_purple.png": make_spqr_banner((105, 24, 125), (250, 210, 60)),

        # Stage 3: Golgotha Citadel
        "tile_golgotha_rock_surface.png": make_ashlar_surface((148, 136, 145), (98, 88, 98), (42, 36, 44), seed=3),
        "tile_golgotha_rock_sub.png":     make_ashlar_sub((76, 68, 78), (34, 28, 36), seed=4),
        "tile_golgotha_ledge_1.png":      make_ledge((165, 152, 160), (110, 98, 108), (195, 40, 48)),
        "tile_golgotha_ledge_2.png":      make_ledge((175, 164, 170), (120, 108, 118), (225, 180, 50)),

        # Stage 4: Kidron Valley
        "tile_kidron_rock_surface.png":   make_ashlar_surface((108, 118, 135), (68, 74, 90), (28, 30, 42), moss_col=(48, 105, 62), seed=5),
        "tile_kidron_rock_sub.png":       make_ashlar_sub((48, 52, 66), (22, 24, 34), seed=6),
        "tile_kidron_bridge_wood.png":    make_ledge((168, 118, 68), (118, 78, 42), (72, 46, 24), 22),
        "tile_kidron_ledge.png":          make_ledge((118, 132, 148), (74, 82, 98), (58, 120, 72)),

        # Stage 5: Cypress Hedge Maze
        "tile_hedge_top.png":             make_ashlar_surface((72, 168, 88), (36, 108, 52), (16, 56, 28), moss_col=(92, 195, 105), seed=7),
        "tile_hedge_mid.png":             make_ashlar_sub((28, 86, 42), (14, 46, 22), seed=8),
        "tile_hedge_ledge_1.png":         make_ledge((88, 185, 102), (42, 118, 58), (235, 232, 225)),
        "tile_hedge_ledge_2.png":         make_ledge((238, 236, 230), (192, 188, 182), (82, 168, 96)),

        # Stage 6: Gethsemane
        "tile_gethsemane_earth_surface.png": make_ashlar_surface((112, 124, 104), (74, 66, 58), (36, 32, 28), moss_col=(68, 118, 72), seed=11),
        "tile_gethsemane_earth_sub.png":     make_ashlar_sub((56, 48, 42), (28, 24, 20), seed=12),
        "tile_gethsemane_ledge.png":         make_ledge((132, 102, 68), (92, 68, 44), (138, 168, 132)),

        # Stage 7: Siloam Bazaar
        "tile_bazaar_stone_surface.png":  make_ashlar_surface((218, 188, 148), (172, 142, 106), (78, 58, 42), seed=13),
        "tile_bazaar_stone_sub.png":      make_ashlar_sub((138, 112, 82), (62, 46, 32), seed=14),
        "tile_bazaar_awning_red.png":     make_ledge((235, 65, 55), (178, 34, 32), (248, 205, 65)),
        "tile_bazaar_awning_gold.png":    make_ledge((250, 210, 68), (195, 145, 32), (195, 38, 38)),
        "tile_bazaar_ledge.png":          make_ledge((205, 165, 118), (152, 115, 76), (235, 185, 55)),

        # Stage 8: Palace of Caiaphas
        "tile_caiaphas_marble_surface.png": make_marble_checker((52, 46, 62), (28, 24, 36), (235, 192, 55), False),
        "tile_caiaphas_marble_sub.png":     make_marble_checker((36, 32, 44), (20, 18, 26), (155, 122, 35), True),
        "tile_caiaphas_balustrade.png":     make_ledge((242, 236, 228), (188, 180, 172), (240, 195, 55)),

        # Stage 9: Upper Room Cenacle
        "tile_cenacle_wood_floor.png":    make_ashlar_surface((168, 116, 68), (124, 82, 46), (56, 34, 18), seed=19),
        "tile_cenacle_wood_sub.png":      make_ashlar_sub((94, 60, 34), (44, 26, 14), seed=20),
        "tile_cenacle_beam_arch.png":     make_ledge((178, 126, 76), (128, 86, 48), (235, 192, 62)),

        # Stage 10: Via Dolorosa
        "tile_dolorosa_stone_surface.png": make_ashlar_surface((196, 186, 172), (148, 138, 126), (62, 56, 50), seed=21),
        "tile_dolorosa_stone_sub.png":     make_ashlar_sub((118, 110, 100), (48, 44, 38), seed=22),
        "tile_dolorosa_balcony.png":       make_ledge((210, 198, 182), (158, 148, 135), (195, 32, 38)),

        # Stage 11: Gabbatha Court
        "tile_court_mosaic_surface.png":  make_marble_checker((238, 228, 208), (168, 38, 46), (228, 188, 58), False),
        "tile_court_mosaic_sub.png":      make_marble_checker((182, 172, 156), (118, 26, 32), (158, 128, 38), True),
        "tile_court_balustrade.png":      make_ledge((245, 240, 232), (196, 190, 182), (232, 190, 55)),

        # Stage 12: Praetorium Throne
        "tile_throne_marble_surface.png": make_marble_checker((246, 242, 238), (132, 28, 52), (242, 200, 58), False),
        "tile_throne_marble_sub.png":     make_marble_checker((188, 182, 178), (92, 18, 36), (168, 136, 38), True),
        "tile_throne_dais_step.png":      make_ledge((250, 246, 240), (205, 198, 190), (245, 205, 62)),
        "tile_throne_velvet_canopy.png":  make_ledge((148, 28, 118), (98, 16, 78), (250, 210, 62)),

        # Stage 13: Golgotha Summit
        "tile_summit_rock_surface.png":   make_ashlar_surface((112, 98, 110), (68, 58, 68), (26, 20, 28), seed=25),
        "tile_summit_rock_sub.png":       make_ashlar_sub((48, 40, 48), (20, 16, 22), seed=26),
        "tile_summit_crag_ledge.png":     make_ledge((128, 112, 124), (78, 66, 76), (42, 34, 44)),

        # HD CPS-2 Decorative & Interactive Stage Props (replaces all remaining 16x16 procedural tiles!)
        "tile_oil_lamp.png":              make_tripod_brazier((235, 185, 72), (155, 108, 38), (255, 115, 25)),
        "tile_iron_brazier.png":          make_tripod_brazier((118, 124, 138), (62, 66, 78), (255, 95, 20)),
        "tile_aqueduct_arch_l.png":       make_arch_spandrel(False),
        "tile_aqueduct_arch_r.png":       make_arch_spandrel(True),
        "tile_stone_window.png":          make_roman_medallion(),
        "tile_temple_menorah.png":        make_menorah(),
        "tile_temple_altar.png":          make_horned_altar(),
        "tile_wall_torch.png":            make_wall_torch(),
        "tile_hanging_lantern.png":       make_hanging_lantern(),
        "tile_hedge_arch_l.png":          make_olive_leaves(False),
        "tile_hedge_fountain.png":        make_fountain(),
        "tile_olive_trunk.png":           make_olive_trunk(),
        "tile_olive_branch.png":          make_olive_leaves(True),
        "tile_olive_leaves.png":          make_olive_leaves(False),
        "tile_cenacle_table.png":         make_cenacle_table(False),
        "tile_cenacle_chalices.png":      make_cenacle_table(True),
        "tile_cenacle_moon_window.png":   make_moon_window(),
        "tile_gold_eagle_pedestal.png":   make_gold_eagle_pedestal(),
        "tile_pilate_basin.png":          make_pilate_basin(),
    }

    for fn, img in tiles.items():
        img.save(os.path.join(TILE_DIR, fn), "PNG", optimize=True)
    print(f"Generated {len(tiles)} HD 80x80 tiles in {TILE_DIR}")


def update_title_image_header():
    title_png = os.path.join(ROOT, "assets", "title.png")
    # Compress a clean 960x540 PNG for embedded fallback header so binary stays fast & compact
    im = Image.open(title_png).convert("RGB").resize((960, 540), Image.Resampling.LANCZOS)
    import io
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    raw = buf.getvalue()

    hdr_path = os.path.join(ROOT, "src", "TitleImageBytes.h")
    lines = [
        "#pragma once",
        "// Embedded PNG fallback for Nazarene: Way of the Cross ULTRA splash screen",
        f"static const unsigned int TITLE_IMAGE_PNG_SIZE = {len(raw)}u;",
        "static const unsigned char TITLE_IMAGE_PNG_DATA[] = {",
    ]
    row = []
    for i, b in enumerate(raw):
        row.append(f"0x{b:02x}")
        if len(row) == 20:
            lines.append("    " + ", ".join(row) + ",")
            row = []
    if row:
        lines.append("    " + ", ".join(row))
    lines.append("};")
    with open(hdr_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Updated {hdr_path} ({len(raw)} bytes)")


if __name__ == "__main__":
    generate_all_hd_tiles()
    update_title_image_header()
