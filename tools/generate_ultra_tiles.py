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
    draw = ImageDraw.Draw(im)
    # Top 10px chiseled walking surface bevel
    draw.rectangle([0, 0, 79, 4], fill=top_hi + (255,))
    draw.line([(0, 0), (79, 0)], fill=(min(255, top_hi[0]+30), min(255, top_hi[1]+30), min(255, top_hi[2]+30), 255), width=2)
    draw.line([(0, 9), (79, 9)], fill=mortar_col + (255,), width=2)

    # 3 courses of beveled ashlar stone blocks
    courses = [(10, 32, [0, 38, 80]), (33, 56, [0, 20, 60, 80]), (57, 79, [0, 42, 80])]
    for y0, y1, xs in courses:
        draw.line([(0, y1), (79, y1)], fill=mortar_col + (255,), width=2)
        for i in range(len(xs) - 1):
            x0, x1 = xs[i], xs[i + 1] - 1
            draw.line([(x1, y0), (x1, y1)], fill=mortar_col + (255,), width=2)
            # Inner highlight & shadow bevel
            draw.line([(x0 + 2, y0 + 2), (x1 - 2, y0 + 2)], fill=top_hi + (255,), width=1)
            draw.line([(x0 + 2, y0 + 2), (x0 + 2, y1 - 2)], fill=top_hi + (255,), width=1)
            draw.line([(x0 + 2, y1 - 2), (x1 - 2, y1 - 2)], fill=mortar_col + (255,), width=1)

    if moss_col:
        rng = random.Random(seed + 99)
        for mx in range(0, 80, 7):
            mh = rng.randint(3, 10)
            draw.ellipse([mx - 3, 2, mx + 5, 4 + mh], fill=moss_col + (255,))

    return add_stone_grain(im, 8, seed)


def make_ashlar_sub(base_col, mortar_col, seed=2):
    im = Image.new("RGBA", (80, 80), base_col + (255,))
    draw = ImageDraw.Draw(im)
    hi = (min(255, base_col[0]+22), min(255, base_col[1]+20), min(255, base_col[2]+18))
    courses = [(0, 26, [0, 34, 80]), (27, 53, [0, 16, 56, 80]), (54, 79, [0, 40, 80])]
    for y0, y1, xs in courses:
        draw.line([(0, y1), (79, y1)], fill=mortar_col + (255,), width=2)
        for i in range(len(xs) - 1):
            x0, x1 = xs[i], xs[i + 1] - 1
            draw.line([(x1, y0), (x1, y1)], fill=mortar_col + (255,), width=2)
            draw.line([(x0 + 2, y0 + 2), (x1 - 2, y0 + 2)], fill=hi + (255,), width=1)
    return add_stone_grain(im, 9, seed)


def make_marble_checker(col_a, col_b, gold_trim, is_sub=False):
    im = Image.new("RGBA", (80, 80), col_a + (255,))
    draw = ImageDraw.Draw(im)
    # 2x2 polished marble tiles
    for ry in range(2):
        for rx in range(2):
            c = col_a if (rx + ry) % 2 == 0 else col_b
            x0, y0 = rx * 40, ry * 40
            draw.rectangle([x0, y0, x0 + 39, y0 + 39], fill=c + (255,), outline=gold_trim + (255,))
            # Diagonal specular gleam
            draw.line([(x0 + 6, y0 + 18), (x0 + 18, y0 + 6)], fill=(255, 255, 255, 90), width=2)
    if not is_sub:
        draw.rectangle([0, 0, 79, 5], fill=gold_trim + (255,))
        draw.line([(0, 0), (79, 0)], fill=(255, 245, 185, 255), width=2)
    return add_stone_grain(im, 4, 17)


def make_ledge(top_col, body_col, trim_col, height_px=28):
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    draw.rectangle([0, 0, 79, height_px], fill=body_col + (255,), outline=(22, 18, 24, 255), width=2)
    draw.rectangle([2, 2, 77, 8], fill=top_col + (255,))
    draw.line([(2, 10), (77, 10)], fill=trim_col + (255,), width=2)
    # Decorative corbel dentils underneath
    for x in range(6, 74, 16):
        draw.rectangle([x, height_px, x + 8, height_px + 8], fill=trim_col + (255,), outline=(22, 18, 24, 255))
    return add_stone_grain(im, 6, 31)


def make_column_mid(col_light, col_mid, col_dark):
    im = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    draw.rectangle([16, 0, 63, 79], fill=col_mid + (255,))
    draw.line([(16, 0), (16, 79)], fill=(20, 16, 22, 255), width=2)
    draw.line([(63, 0), (63, 79)], fill=(20, 16, 22, 255), width=2)
    # Fluted grooves
    for fx in (23, 32, 40, 48, 56):
        draw.line([(fx, 0), (fx, 79)], fill=col_dark + (255,), width=3)
        draw.line([(fx - 2, 0), (fx - 2, 79)], fill=col_light + (255,), width=2)
    return add_stone_grain(im, 5, 55)


def make_column_head(col_light, col_mid, gold_col):
    im = make_column_mid(col_light, col_mid, (max(0, col_mid[0]-40), max(0, col_mid[1]-40), max(0, col_mid[2]-40)))
    draw = ImageDraw.Draw(im)
    # Corinthian ornate capital + abacus slab
    draw.rectangle([6, 0, 73, 14], fill=gold_col + (255,), outline=(24, 16, 12, 255), width=2)
    draw.rectangle([10, 14, 69, 28], fill=col_light + (255,), outline=(24, 16, 12, 255), width=2)
    # Volute scrolls
    draw.ellipse([8, 12, 24, 28], fill=gold_col + (255,), outline=(24, 16, 12, 255), width=2)
    draw.ellipse([55, 12, 71, 28], fill=gold_col + (255,), outline=(24, 16, 12, 255), width=2)
    return im


def make_column_base(col_light, col_mid, gold_col):
    im = make_column_mid(col_light, col_mid, (max(0, col_mid[0]-40), max(0, col_mid[1]-40), max(0, col_mid[2]-40)))
    draw = ImageDraw.Draw(im)
    draw.rectangle([10, 56, 69, 67], fill=col_light + (255,), outline=(24, 16, 12, 255), width=2)
    draw.rectangle([4, 67, 75, 79], fill=gold_col + (255,), outline=(24, 16, 12, 255), width=2)
    return im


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
    draw = ImageDraw.Draw(im)
    # Brass crossbar
    draw.rectangle([6, 2, 73, 8], fill=gold_col + (255,), outline=(28, 18, 12, 255), width=2)
    # Swallowtail crimson banner
    pts = [(12, 8), (67, 8), (67, 74), (40, 60), (12, 74)]
    draw.polygon(pts, fill=bg_col + (255,), outline=gold_col + (255,))
    # Laurel wreath emblem
    draw.ellipse([24, 20, 55, 50], outline=gold_col + (255,), width=3)
    draw.text((27, 30), "SPQR", fill=gold_col + (255,))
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
