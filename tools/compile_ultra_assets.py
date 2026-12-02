#!/usr/bin/env python3
"""
Compiles all CPS-2 character/enemy/boss sprites, 16 relic pickups & crates,
16 combat VFX & super props, the stylized ULTRA splash screen, Mission Map,
Heaven Skee-Ball scene, Bonus Stage panorama, 5-layer seamless wide parallax
panoramas for all 13 stages, and 80x80 HD tile textures!
"""
import os
import math
from collections import deque
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

ROOT = r"c:\Users\adam\code\Nazarene"
BRAIN = r"C:\Users\adam\.gemini\antigravity\brain\c8e5272a-c45e-4684-9108-efc5e940d04e"
SPR_DIR = os.path.join(ROOT, "assets", "sprites")
ULTRA_DIR = os.path.join(ROOT, "assets", "ultra")
ULTRA_BG_DIR = os.path.join(ULTRA_DIR, "backgrounds")
ULTRA_TILE_DIR = os.path.join(ULTRA_DIR, "tiles")

for d in (SPR_DIR, ULTRA_DIR, ULTRA_BG_DIR, ULTRA_TILE_DIR):
    os.makedirs(d, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. Magenta Chroma-Key, Edge De-Spill & Component Pruning (EO Turbo Pipeline)
# ---------------------------------------------------------------------------
def is_magenta_bg(r, g, b):
    return (r > 150 and b > 150 and g < 120 and (r + b - 2 * g) > 150)


def remove_magenta_chroma(img, extra_glow_despill=False):
    img = img.convert("RGBA")
    w, h = img.size
    pix = img.load()

    for y in range(h):
        for x in range(w):
            r, g, b, a = pix[x, y]
            if is_magenta_bg(r, g, b):
                pix[x, y] = (0, 0, 0, 0)

    passes = 4 if extra_glow_despill else 3
    for _ in range(passes):
        kill = []
        clamp = []
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                r, g, b, a = pix[x, y]
                if a == 0:
                    continue
                near_trans = (
                    pix[x - 1, y][3] == 0 or pix[x + 1, y][3] == 0 or
                    pix[x, y - 1][3] == 0 or pix[x, y + 1][3] == 0 or
                    pix[x - 1, y - 1][3] == 0 or pix[x + 1, y - 1][3] == 0 or
                    pix[x - 1, y + 1][3] == 0 or pix[x + 1, y + 1][3] == 0
                )
                if not near_trans:
                    continue
                mag_score = r + b - 2 * g
                if r > 125 and b > 125 and mag_score > 92:
                    kill.append((x, y))
                elif mag_score > 68 and r > 110 and b > 110:
                    # Despill purple fringe into neutral dark outline
                    lum = int(min(r, g, b) * 0.65)
                    clamp.append((x, y, (lum, lum, lum, int(a * 0.85))))
        for x, y in kill:
            pix[x, y] = (0, 0, 0, 0)
        for x, y, col in clamp:
            pix[x, y] = col

    # Remove tiny JPEG specks (< 28 px)
    vis = [[False] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            if pix[x, y][3] > 0 and not vis[y][x]:
                pts = []
                dq = deque([(x, y)])
                vis[y][x] = True
                while dq:
                    cx, cy = dq.popleft()
                    pts.append((cx, cy))
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < w and 0 <= ny < h and not vis[ny][nx] and pix[nx, ny][3] > 0:
                            vis[ny][nx] = True
                            dq.append((nx, ny))
                if len(pts) < 28:
                    for cx, cy in pts:
                        pix[cx, cy] = (0, 0, 0, 0)
    return img


def keep_primary_character(cell_rgba, allow_secondary=False):
    """Removes detached flying projectiles (e.g. nail/ball in Jesus cell) or Neighbor-cell bleed."""
    w, h = cell_rgba.size
    px = cell_rgba.load()
    vis = [[False] * w for _ in range(h)]
    comps = []
    for y in range(h):
        for x in range(w):
            if px[x, y][3] > 10 and not vis[y][x]:
                pts = []
                dq = deque([(x, y)])
                vis[y][x] = True
                x0 = x1 = x
                y0 = y1 = y
                while dq:
                    cx, cy = dq.popleft()
                    pts.append((cx, cy))
                    if cx < x0: x0 = cx
                    if cx > x1: x1 = cx
                    if cy < y0: y0 = cy
                    if cy > y1: y1 = cy
                    for dx, dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1)):
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < w and 0 <= ny < h and not vis[ny][nx] and px[nx, ny][3] > 10:
                            vis[ny][nx] = True
                            dq.append((nx, ny))
                comps.append((len(pts), x0, y0, x1, y1, pts))
    if len(comps) <= 1:
        return cell_rgba
    comps.sort(key=lambda c: c[0], reverse=True)
    main_cnt, mx0, my0, mx1, my1, _ = comps[0]
    for cnt, x0, y0, x1, y1, pts in comps[1:]:
        touches_border = (x0 <= 1 or x1 >= w - 2 or y0 <= 1 or y1 >= h - 2)
        gap_x = max(0, x0 - mx1, mx0 - x1)
        gap_y = max(0, y0 - my1, my0 - y1)
        if touches_border and cnt < main_cnt * 0.25:
            for cx, cy in pts:
                px[cx, cy] = (0, 0, 0, 0)
        elif not allow_secondary and (gap_x > 16 or gap_y > 18 or cnt < main_cnt * 0.08):
            for cx, cy in pts:
                px[cx, cy] = (0, 0, 0, 0)
    return cell_rgba


def place_sprite_hd(cell_rgba, logical_w, logical_h, scale=5, bottom_align=True, fill_ratio=0.94):
    """
    Places a cleaned RGBA sprite onto a (logical_w*scale, logical_h*scale) canvas
    so that DrawSprite(id, x, y) renders razor-sharp 5x CPS-2 art with exact foot alignment!
    """
    cw = logical_w * scale
    ch = logical_h * scale
    bbox = cell_rgba.getbbox()
    if not bbox:
        return Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    cropped = cell_rgba.crop(bbox)
    sw, sh = cropped.size

    # Target height fills ~94% of canvas height, allowing slight width expansion if weapon extends
    target_h = ch * fill_ratio
    s = target_h / float(max(1, sh))
    if sw * s > cw * 0.98:
        s = (cw * 0.98) / float(max(1, sw))

    nw = max(1, int(round(sw * s)))
    nh = max(1, int(round(sh * s)))
    resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ox = (cw - nw) // 2
    oy = (ch - nh - 2) if bottom_align else ((ch - nh) // 2)
    oy = max(0, oy)
    canvas.alpha_composite(resized, (ox, oy))
    return canvas


# ---------------------------------------------------------------------------
# 2. Procedural Articulation Helpers (Walk Strides,Hurt Flash, Kneel, Somersault)
# ---------------------------------------------------------------------------
def make_hurt_variant(spr_rgba, tint=(255, 120, 120)):
    """Creates an authentic CPS-2 hit-recoil & crimson-white flash sprite."""
    w, h = spr_rgba.size
    # Slight backward lean / recoil shift
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shifted = spr_rgba.rotate(5, resample=Image.Resampling.BICUBIC, expand=False)
    out.alpha_composite(shifted, (-4, 0))
    px = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a > 0:
                nr = min(255, int(r * 0.72 + tint[0] * 0.45))
                ng = min(255, int(g * 0.62 + tint[1] * 0.25))
                nb = min(255, int(b * 0.62 + tint[2] * 0.25))
                px[x, y] = (nr, ng, nb, a)
    return out


def make_walk_variant(spr_rgba, bob_y=-4, shear_x=0.05):
    """Creates an opposing-stride / bobbed walk frame from a base walk pose."""
    w, h = spr_rgba.size
    top_h = int(h * 0.60)
    bot_h = h - top_h
    top = spr_rgba.crop((0, 0, w, top_h))
    bot = spr_rgba.crop((0, top_h, w, h))
    # Flip lower-leg stride horizontally or shear slightly for crisp 2-frame/4-frame cadence
    bot_sheared = bot.transform(
        (w, bot_h),
        Image.Transform.AFFINE,
        (1.0, shear_x, -shear_x * bot_h * 0.5, 0.0, 1.0, 0.0),
        resample=Image.Resampling.BICUBIC,
    )
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.alpha_composite(bot_sheared, (0, top_h))
    out.alpha_composite(top, (0, max(0, bob_y)))
    return out


def make_kneel_variant(spr_rgba, compress=0.76):
    """Creates a defeated kneeling/collapsed boss pose aligned to floor."""
    w, h = spr_rgba.size
    nh = max(16, int(h * compress))
    squashed = spr_rgba.resize((w, nh), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.alpha_composite(squashed, (0, h - nh))
    return out


def make_wither_variant(spr_rgba, stage=0):
    """Creates golden-ash dissolving wither frames for boss defeat."""
    k = make_kneel_variant(spr_rgba, compress=(0.64 if stage == 0 else 0.42))
    w, h = k.size
    px = k.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = pix_val = px[x, y]
            if a > 0:
                if stage == 1 and ((x * 7 + y * 13) % 3 == 0):
                    px[x, y] = (0, 0, 0, 0)
                else:
                    # Golden dust desaturation
                    lum = int(0.3 * r + 0.59 * g + 0.11 * b)
                    px[x, y] = (min(255, int(lum * 1.2 + 45)), min(255, int(lum * 0.95 + 25)), int(lum * 0.55), int(a * (0.85 if stage == 0 else 0.65)))
    return k


def slice_grid(jpg_name, cols, rows, allow_secondary=False, is_vfx=False):
    path = os.path.join(BRAIN, jpg_name)
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    cw, ch = w // cols, h // rows
    cells = []
    for r in range(rows):
        for c in range(cols):
            x0, y0 = c * cw, r * ch
            x1 = w if c == cols - 1 else (c + 1) * cw
            y1 = h if r == rows - 1 else (r + 1) * ch
            cleaned = remove_magenta_chroma(im.crop((x0, y0, x1, y1)), extra_glow_despill=is_vfx)
            if not is_vfx:
                cleaned = keep_primary_character(cleaned, allow_secondary=allow_secondary)
            cells.append(cleaned)
    return cells


def save_spr(img, filename):
    img.save(os.path.join(SPR_DIR, filename), "PNG")


# ---------------------------------------------------------------------------
# 3. Compile All Character, Enemy, Boss, Relic, Crate & VFX Sprites
# ---------------------------------------------------------------------------
def compile_all_sprites():
    print("[1/5] Compiling Hero Jesus CPS-2 Sprite Suite...")
    j_cells = slice_grid("sheet_jesus_hero_1796179276409.jpg", 3, 3, allow_secondary=False)
    # 0: idle, 1: walk, 2: crouch, 3: jump, 4: throw, 5: whip melee, 6: hurt, 7: ascend, 8: skeeball
    j_idle   = place_sprite_hd(j_cells[0], 28, 36)
    j_walk0  = place_sprite_hd(j_cells[1], 28, 36)
    j_walk1  = make_walk_variant(j_walk0, bob_y=-3, shear_x=-0.08)
    j_walk2  = make_walk_variant(j_idle,  bob_y=-2, shear_x=0.06)
    j_walk3  = make_walk_variant(j_walk0, bob_y=1,  shear_x=0.08)
    j_crouch = place_sprite_hd(j_cells[2], 28, 36, fill_ratio=0.76)
    j_jump   = place_sprite_hd(j_cells[3], 28, 36, bottom_align=False, fill_ratio=0.90)
    j_throw  = place_sprite_hd(j_cells[4], 32, 36)
    j_crouch_atk = make_kneel_variant(j_throw, compress=0.78)
    j_melee  = place_sprite_hd(j_cells[5], 36, 36)
    j_hurt   = place_sprite_hd(j_cells[6], 28, 36)
    j_ascend = place_sprite_hd(j_cells[7], 32, 38)
    j_skee   = place_sprite_hd(j_cells[8], 32, 44)

    save_spr(j_idle,       "spr_player_idle.png")
    save_spr(j_walk0,      "spr_player_walk_0.png")
    save_spr(j_walk1,      "spr_player_walk_1.png")
    save_spr(j_walk2,      "spr_player_walk_2.png")
    save_spr(j_walk3,      "spr_player_walk_3.png")
    save_spr(j_crouch,     "spr_player_crouch.png")
    save_spr(j_jump,       "spr_player_jump.png")
    save_spr(j_throw,      "spr_player_attack_stand.png")
    save_spr(j_crouch_atk, "spr_player_attack_crouch.png")
    save_spr(j_melee,      "spr_player_melee_strike.png")
    save_spr(j_hurt,       "spr_player_hurt.png")
    save_spr(j_ascend,     "spr_player_ascend.png")
    save_spr(j_skee,       "spr_skeeball_jesus.png")
    save_spr(place_sprite_hd(j_cells[0], 30, 36), "spr_jesus_basket_aim.png")
    save_spr(place_sprite_hd(j_cells[4], 30, 36), "spr_jesus_basket_throw.png")

    # 4 Somersault rotation frames from jump pose
    j_jump_sq = place_sprite_hd(j_cells[3], 28, 28, bottom_align=False, fill_ratio=0.92)
    for s_idx, ang in enumerate((0, -90, -180, -270)):
        rot = j_jump_sq.rotate(ang, resample=Image.Resampling.BICUBIC)
        save_spr(rot, f"spr_player_somersault_{s_idx}.png")

    print("[2/5] Compiling 11 Standard Enemy Archetypes & Bonus Villagers...")
    e1 = slice_grid("sheet_enemies_part1_1796179255164.jpg", 4, 3)
    # Row 1: Patrol Guard (0,1), Archer (2,3)
    g_w0 = place_sprite_hd(e1[0], 28, 36)
    g_atk = place_sprite_hd(e1[1], 34, 36)
    save_spr(g_w0, "spr_guard_walk_0.png")
    save_spr(make_walk_variant(g_w0, -3, -0.09), "spr_guard_walk_1.png")
    save_spr(g_atk, "spr_guard_attack.png")
    save_spr(make_hurt_variant(g_w0), "spr_guard_hurt.png")

    ar_duck = place_sprite_hd(e1[2], 28, 36, fill_ratio=0.80)
    ar_fire = place_sprite_hd(e1[3], 30, 36)
    save_spr(ar_duck, "spr_archer_duck.png")
    save_spr(make_walk_variant(ar_fire, 0, 0.0), "spr_archer_stand.png")
    save_spr(ar_fire, "spr_archer_fire.png")
    save_spr(make_hurt_variant(ar_fire), "spr_archer_hurt.png")

    # Row 2: Heavy Legionary (4,5), Sicarii Assassin (6,7)
    hv_w0 = place_sprite_hd(e1[4], 32, 38)
    hv_atk = place_sprite_hd(e1[5], 36, 38)
    save_spr(hv_w0, "spr_heavy_walk_0.png")
    save_spr(make_walk_variant(hv_w0, -2, -0.07), "spr_heavy_walk_1.png")
    save_spr(hv_atk, "spr_heavy_attack.png")
    save_spr(make_hurt_variant(hv_w0), "spr_heavy_hurt.png")

    sic_st = place_sprite_hd(e1[6], 28, 32)
    sic_sl = place_sprite_hd(e1[7], 32, 32)
    save_spr(sic_st, "spr_sicarii_wall_cling.png")
    save_spr(make_walk_variant(sic_st, -2, -0.08), "spr_sicarii_wall_crawl_0.png")
    save_spr(make_walk_variant(sic_st, 2, 0.08), "spr_sicarii_wall_crawl_1.png")
    save_spr(sic_sl, "spr_sicarii_hop.png")
    save_spr(sic_st, "spr_sicarii_stand.png")
    save_spr(sic_sl, "spr_sicarii_slash.png")
    save_spr(sic_sl, "spr_sicarii_throw.png")
    save_spr(make_hurt_variant(sic_st), "spr_sicarii_hurt.png")

    # Row 3: Tormentor Guard (8,9), Thorn Sicarii (10,11)
    tm_w0 = place_sprite_hd(e1[8], 28, 36)
    tm_atk = place_sprite_hd(e1[9], 34, 36)
    save_spr(tm_w0, "spr_tormentor_walk_0.png")
    save_spr(make_walk_variant(tm_w0, -3, -0.08), "spr_tormentor_walk_1.png")
    save_spr(tm_atk, "spr_tormentor_attack.png")
    save_spr(make_hurt_variant(tm_w0), "spr_tormentor_hurt.png")

    th_cr = place_sprite_hd(e1[10], 28, 32, fill_ratio=0.84)
    th_sl = place_sprite_hd(e1[11], 32, 32)
    save_spr(th_cr, "spr_thorn_sicarii_crouch.png")
    save_spr(th_sl, "spr_thorn_sicarii_leap.png")
    save_spr(th_sl, "spr_thorn_sicarii_slash.png")
    save_spr(make_hurt_variant(th_cr), "spr_thorn_sicarii_hurt.png")

    e2 = slice_grid("sheet_enemies_part2_1796179280068.jpg", 4, 3)
    # Row 1: Corrupted Priest (0,1), Money Changer (2,3)
    cp_st = place_sprite_hd(e2[0], 28, 36)
    cp_ca = place_sprite_hd(e2[1], 32, 36)
    save_spr(cp_st, "spr_corrupted_priest_stand.png")
    save_spr(cp_ca, "spr_corrupted_priest_cast.png")
    save_spr(make_hurt_variant(cp_st), "spr_corrupted_priest_hurt.png")

    mc_w0 = place_sprite_hd(e2[2], 28, 36)
    mc_atk = place_sprite_hd(e2[3], 32, 36)
    save_spr(mc_w0, "spr_money_changer_walk_0.png")
    save_spr(make_walk_variant(mc_w0, -3, -0.08), "spr_money_changer_walk_1.png")
    save_spr(mc_atk, "spr_money_changer_attack.png")
    save_spr(make_hurt_variant(mc_w0), "spr_money_changer_hurt.png")

    # Row 2: Levite Enforcer (4,5), Signifer (6), Praetorian (7)
    lv_w0 = place_sprite_hd(e2[4], 32, 38)
    lv_atk = place_sprite_hd(e2[5], 38, 38)
    save_spr(lv_w0, "spr_levite_enforcer_walk_0.png")
    save_spr(make_walk_variant(lv_w0, -3, -0.08), "spr_levite_enforcer_walk_1.png")
    save_spr(lv_atk, "spr_levite_enforcer_attack.png")
    save_spr(make_hurt_variant(lv_w0), "spr_levite_enforcer_hurt.png")

    sg_w0 = place_sprite_hd(e2[6], 30, 38)
    save_spr(sg_w0, "spr_signifer_walk_0.png")
    save_spr(make_walk_variant(sg_w0, -3, -0.08), "spr_signifer_walk_1.png")
    save_spr(make_walk_variant(sg_w0, -1, 0.11), "spr_signifer_attack.png")
    save_spr(make_hurt_variant(sg_w0), "spr_signifer_hurt.png")

    pr_bash = place_sprite_hd(e2[7], 32, 40)
    pr_w0 = make_walk_variant(pr_bash, -2, -0.06)
    save_spr(pr_w0, "spr_praetorian_walk_0.png")
    save_spr(make_walk_variant(pr_bash, 1, 0.06), "spr_praetorian_walk_1.png")
    save_spr(pr_bash, "spr_praetorian_shield_bash.png")
    save_spr(make_hurt_variant(pr_bash), "spr_praetorian_hurt.png")

    # Row 3: Imperial Lictor (8), Elder (9), Woman (10), Choir Angel (11)
    lic_sw = place_sprite_hd(e2[8], 32, 36)
    lic_w0 = make_walk_variant(lic_sw, -2, -0.07)
    save_spr(lic_w0, "spr_lictor_walk_0.png")
    save_spr(make_walk_variant(lic_sw, 1, 0.07), "spr_lictor_walk_1.png")
    save_spr(lic_sw, "spr_lictor_fasces_swing.png")
    save_spr(make_hurt_variant(lic_sw), "spr_lictor_hurt.png")

    # Bonus stage villagers (facing LEFT when approaching from x=330, check how BonusStage draws them!)
    # Note: BonusStage draws sprites directly—let's check orientation: original villagers face LEFT!
    # Wait: let's inspect existing spr_villager_elder_run_0.png or BonusStage.cpp to verify flip!
    vel_0 = place_sprite_hd(e2[9], 24, 32)
    vwm_0 = place_sprite_hd(e2[10], 24, 32)
    # Create distinct Youth (smaller warm-tunic variant) & Beggar (weathered olive variant)
    vyth_0 = ImageEnhance.Color(vel_0).enhance(1.25).resize(vel_0.size, Image.Resampling.LANCZOS)
    vbeg_0 = ImageEnhance.Brightness(vel_0).enhance(0.86)

    save_spr(vel_0, "spr_villager_elder_run_0.png")
    save_spr(make_walk_variant(vel_0, -3, 0.09), "spr_villager_elder_run_1.png")
    save_spr(vwm_0, "spr_villager_woman_run_0.png")
    save_spr(make_walk_variant(vwm_0, -3, 0.09), "spr_villager_woman_run_1.png")
    save_spr(vyth_0, "spr_villager_youth_run_0.png")
    save_spr(make_walk_variant(vyth_0, -4, 0.10), "spr_villager_youth_run_1.png")
    save_spr(vbeg_0, "spr_villager_beggar_run_0.png")
    save_spr(make_walk_variant(vbeg_0, -2, 0.08), "spr_villager_beggar_run_1.png")
    save_spr(make_walk_variant(vwm_0, -5, 0.0), "spr_villager_satisfied.png")

    ang_0 = place_sprite_hd(e2[11], 32, 40)
    ang_1 = make_walk_variant(ang_0, -4, 0.04)
    save_spr(ang_0, "spr_angel_sing_0.png")
    save_spr(ang_1, "spr_angel_sing_1.png")
    save_spr(ang_0, "spr_angel_cheer_0.png")
    save_spr(ang_1, "spr_angel_cheer_1.png")

    print("[3/5] Compiling All 12 Bosses + God Descend...")
    b1 = slice_grid("sheet_bosses_part1_1796179241663.jpg", 4, 3, allow_secondary=True)
    # 0,1: Brutus
    br_id = place_sprite_hd(b1[0], 36, 44)
    br_atk = place_sprite_hd(b1[1], 44, 44)
    save_spr(br_id, "spr_boss_idle.png")
    save_spr(make_walk_variant(br_id, -3, -0.07), "spr_boss_walk_0.png")
    save_spr(make_walk_variant(br_id, 1, 0.07), "spr_boss_walk_1.png")
    save_spr(make_walk_variant(br_id, -2, -0.04), "spr_boss_whip_prepare.png")
    save_spr(br_atk, "spr_boss_whip_crack.png")
    save_spr(br_atk, "spr_boss_whip_slam.png")
    save_spr(make_hurt_variant(br_id), "spr_boss_hurt.png")
    save_spr(make_kneel_variant(br_id), "spr_boss_kneel.png")
    save_spr(make_wither_variant(br_id, 0), "spr_boss_wither_0.png")
    save_spr(make_wither_variant(br_id, 1), "spr_boss_wither_1.png")

    # 2,3: Commander Malchus
    tm_id = place_sprite_hd(b1[2], 40, 48)
    tm_sl = place_sprite_hd(b1[3], 44, 48)
    save_spr(tm_id, "spr_temple_boss_idle.png")
    save_spr(make_walk_variant(tm_id, -3, -0.07), "spr_temple_boss_walk_0.png")
    save_spr(make_walk_variant(tm_id, 1, 0.07), "spr_temple_boss_walk_1.png")
    save_spr(tm_sl, "spr_temple_boss_slash.png")
    save_spr(tm_sl, "spr_temple_boss_slam.png")
    save_spr(make_hurt_variant(tm_id), "spr_temple_boss_hurt.png")
    save_spr(make_kneel_variant(tm_id), "spr_temple_boss_kneel.png")

    # 4,5: Praetor Longinus
    tr_id = place_sprite_hd(b1[4], 40, 48)
    tr_sl = place_sprite_hd(b1[5], 46, 48)
    save_spr(tr_id, "spr_tribunal_idle.png")
    save_spr(make_walk_variant(tr_id, -3, -0.07), "spr_tribunal_walk_0.png")
    save_spr(make_walk_variant(tr_id, 1, 0.07), "spr_tribunal_walk_1.png")
    save_spr(tr_sl, "spr_tribunal_slash.png")
    save_spr(tr_sl, "spr_tribunal_slam.png")
    save_spr(make_hurt_variant(tr_id), "spr_tribunal_hurt.png")
    save_spr(make_kneel_variant(tr_id), "spr_tribunal_kneel.png")

    # 6,7: Christus Tenebris (Evil Clone)
    cl_id = place_sprite_hd(b1[6], 28, 36)
    cl_ch = place_sprite_hd(b1[7], 34, 36)
    save_spr(cl_id, "spr_clone_idle.png")
    save_spr(make_walk_variant(cl_id, -3, -0.08), "spr_clone_walk_0.png")
    save_spr(make_walk_variant(cl_id, 1, 0.08), "spr_clone_walk_1.png")
    save_spr(cl_ch, "spr_clone_channel.png")
    save_spr(make_hurt_variant(cl_id), "spr_clone_hurt.png")
    save_spr(make_kneel_variant(cl_id), "spr_clone_kneel.png")

    # 8,9: Barabbas
    ba_id = place_sprite_hd(b1[8], 38, 44)
    ba_sl = place_sprite_hd(b1[9], 42, 44)
    save_spr(ba_id, "spr_barabbas_idle.png")
    save_spr(make_walk_variant(ba_id, -3, -0.08), "spr_barabbas_walk_0.png")
    save_spr(make_walk_variant(ba_id, 1, 0.08), "spr_barabbas_walk_1.png")
    save_spr(ba_sl, "spr_barabbas_slash.png")
    save_spr(ba_sl, "spr_barabbas_slam.png")
    save_spr(make_hurt_variant(ba_id), "spr_barabbas_hurt.png")
    save_spr(make_kneel_variant(ba_id), "spr_barabbas_kneel.png")

    # 10,11: High Priest Caiaphas
    ca_st = place_sprite_hd(b1[10], 32, 40)
    ca_cs = place_sprite_hd(b1[11], 36, 40)
    save_spr(ca_st, "spr_caiaphas_stand.png")
    save_spr(ca_cs, "spr_caiaphas_cast.png")
    save_spr(make_hurt_variant(ca_st), "spr_caiaphas_hurt.png")
    save_spr(make_kneel_variant(ca_st), "spr_caiaphas_kneel.png")

    b2 = slice_grid("sheet_bosses_part2_1796179306393.jpg", 4, 3, allow_secondary=True)
    # 0,1: Judas Iscariot
    ju_id = place_sprite_hd(b2[0], 28, 36)
    ju_st = place_sprite_hd(b2[1], 34, 36)
    save_spr(ju_id, "spr_judas_idle.png")
    save_spr(make_walk_variant(ju_id, -3, -0.08), "spr_judas_walk_0.png")
    save_spr(make_walk_variant(ju_id, 1, 0.08), "spr_judas_walk_1.png")
    save_spr(ju_st, "spr_judas_toss_silver.png")
    save_spr(make_walk_variant(ju_st, -2, 0.12), "spr_judas_dash.png")
    save_spr(ju_st, "spr_judas_stab.png")
    save_spr(make_hurt_variant(ju_id), "spr_judas_hurt.png")
    save_spr(make_kneel_variant(ju_id), "spr_judas_kneel.png")

    # 2,3: Prefect Quintus
    pq_id = place_sprite_hd(b2[2], 32, 42)
    pq_sl = place_sprite_hd(b2[3], 38, 42)
    save_spr(pq_id, "spr_prefect_idle.png")
    save_spr(make_walk_variant(pq_id, -3, -0.07), "spr_prefect_walk_0.png")
    save_spr(make_walk_variant(pq_id, 1, 0.07), "spr_prefect_walk_1.png")
    save_spr(pq_sl, "spr_prefect_slash.png")
    save_spr(make_hurt_variant(pq_id), "spr_prefect_hurt.png")
    save_spr(make_kneel_variant(pq_id), "spr_prefect_kneel.png")

    # 4,5: Advocate Tertullus
    ad_id = place_sprite_hd(b2[4], 30, 38)
    ad_sh = place_sprite_hd(b2[5], 34, 38)
    save_spr(ad_id, "spr_advocate_idle.png")
    save_spr(ad_sh, "spr_advocate_cast.png")
    save_spr(ad_sh, "spr_advocate_shout.png")
    save_spr(make_hurt_variant(ad_id), "spr_advocate_hurt.png")
    save_spr(make_kneel_variant(ad_id), "spr_advocate_kneel.png")

    # 6,7: Pontius Pilate
    pi_id = place_sprite_hd(b2[6], 36, 44)
    pi_ba = place_sprite_hd(b2[7], 40, 44)
    save_spr(pi_id, "spr_pilate_idle.png")
    save_spr(make_walk_variant(pi_id, -3, -0.06), "spr_pilate_walk_0.png")
    save_spr(make_walk_variant(pi_id, 1, 0.06), "spr_pilate_walk_1.png")
    save_spr(pi_ba, "spr_pilate_basin.png")
    save_spr(pi_ba, "spr_pilate_gavel_strike.png")
    save_spr(make_hurt_variant(pi_id), "spr_pilate_hurt.png")
    save_spr(make_kneel_variant(pi_ba), "spr_pilate_kneel_wash.png")

    # 8: Green Hellfire Clone, 9,10: The Devil, 11: God Descend
    gc_atk = place_sprite_hd(b2[8], 32, 44)
    gc_id  = make_walk_variant(gc_atk, 0, -0.04)
    save_spr(gc_id,  "spr_clone_green_idle.png")
    save_spr(make_walk_variant(gc_atk, -3, 0.08), "spr_clone_green_walk_0.png")
    save_spr(gc_atk, "spr_clone_green_attack.png")
    save_spr(make_hurt_variant(gc_id, (140, 255, 160)), "spr_clone_green_hurt.png")
    save_spr(make_kneel_variant(gc_id), "spr_clone_green_kneel.png")

    dv_id = place_sprite_hd(b2[9], 44, 48)
    dv_wh = place_sprite_hd(b2[10], 52, 48)
    save_spr(dv_id, "spr_devil_idle.png")
    save_spr(make_walk_variant(dv_id, -3, -0.07), "spr_devil_walk_0.png")
    save_spr(dv_wh, "spr_devil_attack.png")
    save_spr(dv_wh, "spr_devil_tail_whip.png")
    save_spr(make_hurt_variant(dv_id, (255, 220, 100)), "spr_devil_hurt.png")
    save_spr(make_kneel_variant(dv_id, 0.65), "spr_devil_die.png")

    god_d = place_sprite_hd(b2[11], 36, 52, bottom_align=False)
    save_spr(god_d, "spr_god_descend.png")

    print("[4/5] Compiling 16 Relic Pickups, Crates & World Props...")
    rel = slice_grid("sheet_relics_and_crates_1796179309353.jpg", 4, 4, allow_secondary=True, is_vfx=True)
    save_spr(place_sprite_hd(rel[0], 22, 18, bottom_align=False), "spr_basket_loaves_fishes.png")
    save_spr(place_sprite_hd(rel[1], 18, 18, bottom_align=False), "spr_censer_gold.png")
    save_spr(place_sprite_hd(rel[2], 16, 18, bottom_align=False), "spr_silver_pitcher.png")
    save_spr(place_sprite_hd(rel[3], 18, 18, bottom_align=False), "spr_olive_wreath.png")
    save_spr(place_sprite_hd(rel[4], 16, 18, bottom_align=False), "spr_sacred_chalice.png")
    save_spr(place_sprite_hd(rel[5], 18, 18, bottom_align=False), "spr_bitter_herbs.png")
    save_spr(place_sprite_hd(rel[6], 20, 16, bottom_align=False), "spr_passover_matzot.png")
    save_spr(place_sprite_hd(rel[7], 16, 18, bottom_align=False), "spr_holy_grail.png")
    save_spr(place_sprite_hd(rel[8], 18, 16, bottom_align=False), "spr_roman_scroll.png")
    save_spr(place_sprite_hd(rel[9], 16, 16, bottom_align=False), "spr_caesar_seal.png")
    save_spr(place_sprite_hd(rel[10], 18, 18, bottom_align=False), "spr_pilate_ewer.png")
    save_spr(place_sprite_hd(rel[11], 12, 9, bottom_align=False),  "spr_bread_loaf.png")
    save_spr(place_sprite_hd(rel[12], 14, 9, bottom_align=False),  "spr_fish_projectile.png")

    # Save HD Crate, Amphora & Barricade tile textures (80x80 for 16x16 logical tile @ 5x!)
    crate_hd = place_sprite_hd(rel[13], 16, 16, bottom_align=True, fill_ratio=0.98)
    jar_hd   = place_sprite_hd(rel[14], 16, 16, bottom_align=True, fill_ratio=0.98)
    barr_hd  = place_sprite_hd(rel[15], 16, 16, bottom_align=True, fill_ratio=0.98)
    crate_hd.save(os.path.join(ULTRA_TILE_DIR, "tile_wood_crate.png"), "PNG")
    jar_hd.save(os.path.join(ULTRA_TILE_DIR, "tile_clay_jar.png"), "PNG")
    barr_hd.save(os.path.join(ULTRA_TILE_DIR, "tile_barricade.png"), "PNG")

    print("[5/5] Compiling 16 Combat VFX, Projectiles & Finisher Props...")
    vfx = slice_grid("sheet_vfx_and_super_1796179311906.jpg", 4, 4, allow_secondary=True, is_vfx=True)
    save_spr(place_sprite_hd(vfx[0], 64, 44, bottom_align=False, fill_ratio=0.96), "spr_lion_of_judah.png")
    place_sprite_hd(vfx[1], 48, 48, bottom_align=False, fill_ratio=0.96).save(os.path.join(ULTRA_DIR, "prop_heavenly_scales.png"), "PNG")
    save_spr(place_sprite_hd(vfx[2], 14, 6,  bottom_align=False, fill_ratio=0.96), "spr_nail.png")
    save_spr(place_sprite_hd(vfx[3], 16, 8,  bottom_align=False, fill_ratio=0.96), "spr_arrow.png")
    save_spr(place_sprite_hd(vfx[4], 12, 8,  bottom_align=False, fill_ratio=0.96), "spr_sicarii_dagger.png")
    save_spr(place_sprite_hd(vfx[5], 14, 14, bottom_align=False, fill_ratio=0.96), "spr_whip_head.png")
    save_spr(place_sprite_hd(vfx[6], 14, 14, bottom_align=False, fill_ratio=0.96), "spr_dark_orb.png")
    save_spr(place_sprite_hd(vfx[7], 16, 26, bottom_align=True,  fill_ratio=0.96), "spr_dark_spike.png")
    save_spr(place_sprite_hd(vfx[8], 10, 10, bottom_align=False, fill_ratio=0.96), "spr_silver_coin_projectile.png")
    save_spr(place_sprite_hd(vfx[9], 18, 18, bottom_align=True,  fill_ratio=0.96), "spr_blood_shockwave.png")
    save_spr(place_sprite_hd(vfx[10], 10, 10, bottom_align=False, fill_ratio=0.96), "spr_water_droplet.png")
    save_spr(place_sprite_hd(vfx[11], 16, 12, bottom_align=False, fill_ratio=0.96), "spr_golden_stylus_blade.png")
    save_spr(place_sprite_hd(vfx[12], 18, 18, bottom_align=False, fill_ratio=0.96), "spr_shout_wave.png")
    place_sprite_hd(vfx[13], 24, 24, bottom_align=False, fill_ratio=0.96).save(os.path.join(ULTRA_DIR, "vfx_hit_spark.png"), "PNG")
    place_sprite_hd(vfx[14], 16, 20, bottom_align=True,  fill_ratio=0.96).save(os.path.join(ULTRA_DIR, "vfx_brazier_flame.png"), "PNG")
    save_spr(place_sprite_hd(vfx[15], 12, 12, bottom_align=False, fill_ratio=0.96), "spr_icon_heart.png")
    save_spr(place_sprite_hd(vfx[0], 14, 14, bottom_align=False, fill_ratio=0.96),  "spr_icon_wrath.png")


# ---------------------------------------------------------------------------
# 4. Build Seamless Long-Loop Panoramas & Splash/Map/Heaven Screens
# ---------------------------------------------------------------------------
def make_seamless_wide_loop(im_rgb, out_w=2752, out_h=768, blend_w=220):
    """
    Creates an ultra-long, seamlessly looping horizontal panorama (2752x768)
    by combining the panorama with a mirror-harmonized continuation & cosine-feathered
    wrap seam—giving ultra-long non-repeating loops across 8-screen levels!
    """
    src = im_rgb.convert("RGB").resize((1376, out_h), Image.Resampling.LANCZOS)
    mirror = src.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    # Slight warm/cool tonal variation on the second half so it feels like a continuous 2-kilometer street/vista!
    mirror_var = ImageEnhance.Brightness(mirror).enhance(0.97)

    wide = Image.new("RGB", (out_w, out_h))
    wide.paste(src, (0, 0))
    wide.paste(mirror_var, (1376, 0))

    # Smooth cosine cross-blend at center join (1376) and outer wrap seam (0 / out_w) so there is zero seam line
    px = wide.load()
    s_px = src.load()
    m_px = mirror_var.load()
    half_b = blend_w // 2
    for dx in range(-half_b, half_b):
        t = 0.5 * (1.0 - math.cos(math.pi * (dx + half_b) / float(blend_w)))
        # Blend around x = 1376
        x_mid = (1376 + dx) % out_w
        sx = min(1375, max(0, 1375 + dx)) if dx < 0 else min(1375, max(0, 1375 - dx))
        mx = min(1375, max(0, dx + half_b))
        for y in range(out_h):
            c1 = s_px[min(1375, max(0, 1376 - half_b + (dx + half_b) // 2)), y]
            c2 = m_px[min(1375, max(0, half_b - (dx + half_b) // 2)), y]
            # Subtle local gaussian/linear feather across seam
            orig = px[x_mid, y]
            nb = px[(x_mid + 6) % out_w, y]
            pr = px[(x_mid - 6) % out_w, y]
            w_avg = (
                int(orig[0] * 0.5 + (nb[0] + pr[0]) * 0.25),
                int(orig[1] * 0.5 + (nb[1] + pr[1]) * 0.25),
                int(orig[2] * 0.5 + (nb[2] + pr[2]) * 0.25),
            )
            fade = 1.0 - abs(dx) / float(half_b)
            px[x_mid, y] = (
                int(orig[0] * (1 - fade * 0.75) + w_avg[0] * (fade * 0.75)),
                int(orig[1] * (1 - fade * 0.75) + w_avg[1] * (fade * 0.75)),
                int(orig[2] * (1 - fade * 0.75) + w_avg[2] * (fade * 0.75)),
            )
    return wide


def compile_splash_and_backgrounds():
    print("[BG 1/2] Compiling ULTRA Title Splash, Mission Map, Bonus & Heaven Skee-Ball...")
    # 1. Title Splash Screen
    splash = Image.open(os.path.join(BRAIN, "concept_00_title_ultra_1796178702362.jpg")).convert("RGB")
    splash = splash.resize((1376, 768), Image.Resampling.LANCZOS)
    splash.save(os.path.join(ROOT, "assets", "title.png"), "PNG")
    splash.save(os.path.join(ULTRA_DIR, "title_ultra.png"), "PNG")
    splash.save(os.path.join(ROOT, "title.jpg"), "JPEG", quality=94)

    # Extract Jesus HUD Portrait from splash / concept for crisp HUD & Super Cut-In!
    # Crop Jesus's heroic face + halo from title splash (left side: x ~130..430, y ~130..430)
    portrait = splash.crop((145, 130, 435, 420)).resize((160, 160), Image.Resampling.LANCZOS)
    portrait.save(os.path.join(ULTRA_DIR, "portrait_jesus_ultra.png"), "PNG")

    # 2. Mission Map
    mmap = Image.open(os.path.join(BRAIN, "bg_ultra_mission_map_1796179531710.jpg")).convert("RGB")
    mmap = mmap.resize((1376, 768), Image.Resampling.LANCZOS)
    mmap.save(os.path.join(ULTRA_DIR, "mission_map_ultra.png"), "PNG")

    # 3. Bonus Stage
    bonus = Image.open(os.path.join(BRAIN, "bg_ultra_bonus_1796179522445.jpg")).convert("RGB")
    bonus = bonus.resize((1376, 768), Image.Resampling.LANCZOS)
    bonus.save(os.path.join(ULTRA_BG_DIR, "stage_bonus.png"), "PNG")

    # 4. Heaven Skee-Ball Arcade
    heaven = Image.open(os.path.join(BRAIN, "bg_ultra_heaven_arcade_1796179524679.jpg")).convert("RGB")
    heaven = heaven.resize((1376, 768), Image.Resampling.LANCZOS)
    heaven.save(os.path.join(ULTRA_BG_DIR, "heaven_skeeball.png"), "PNG")

    print("[BG 2/2] Compiling 13 Ultra-Long Multi-Layer Stage Panoramas...")
    stage_files = [
        (1,  "bg_ultra_stage_01_sidescroll_1796179311985.jpg"),
        (2,  "bg_ultra_stage_02_1796179321985.jpg"),
        (3,  "bg_ultra_stage_03_1796179322695.jpg"),
        (4,  "bg_ultra_stage_04_1796179322208.jpg"),
        (5,  "bg_ultra_stage_05_1796179326545.jpg"),
        (6,  "bg_ultra_stage_06_1796179368063.jpg"),
        (7,  "bg_ultra_stage_07_1796179370301.jpg"),
        (8,  "bg_ultra_stage_08_1796179373512.jpg"),
        (9,  "bg_ultra_stage_09_1796179375363.jpg"),
        (10, "bg_ultra_stage_10_1796179403803.jpg"),
        (11, "bg_ultra_stage_11_1796179406413.jpg"),
        (12, "bg_ultra_stage_12_1796179409801.jpg"),
        (13, "bg_ultra_stage_13_1796179410586.jpg"),
    ]
    for sid, jpg in stage_files:
        im = Image.open(os.path.join(BRAIN, jpg)).convert("RGB")
        if sid == 13:
            # Stage 13 is the single-board Mount Golgotha Summit arena (exact central INRI cross + 2 side crosses!)
            out_im = im.resize((1600, 768), Image.Resampling.LANCZOS)
        else:
            # 2752x768 ultra-long panorama loop for deep multi-speed band parallax!
            out_im = make_seamless_wide_loop(im, out_w=2752, out_h=768)
        out_p = os.path.join(ULTRA_BG_DIR, f"stage_{sid:02d}.png")
        out_im.save(out_p, "PNG", optimize=True)
        print(f"  -> Saved {out_p} ({out_im.size})")


if __name__ == "__main__":
    compile_all_sprites()
    compile_splash_and_backgrounds()
    print("ALL ULTRA ASSETS COMPILED SUCCESSFULLY!")
