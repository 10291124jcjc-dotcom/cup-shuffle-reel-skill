import math
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920


def _find_font(candidates, size):
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def load_fonts():
    bold = [
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\calibrib.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    semi = [
        r"C:\Windows\Fonts\segoeuisl.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    return {
        "title": _find_font(bold, 90),
        "subtitle": _find_font(bold, 38),
        "countdown": _find_font(bold, 118),
        "cup_num": _find_font(bold, 66),
        "cup_num_sm": _find_font(bold, 44),
        "prompt": _find_font(bold, 48),
        "prompt_sub": _find_font(semi, 34),
        "badge": _find_font(bold, 42),
        "watermark": _find_font(semi, 28),
    }


def ease_in_out_cubic(u):
    u = max(0.0, min(1.0, float(u)))
    return 4.0 * u * u * u if u < 0.5 else 1.0 - ((-2.0 * u + 2.0) ** 3) / 2.0


def ease_out_back(u):
    u = max(0.0, min(1.0, float(u)))
    c1, c3 = 1.70158, 2.70158
    return 1.0 + c3 * ((u - 1.0) ** 3) + c1 * ((u - 1.0) ** 2)


def make_radial_backdrop(w, h, center_rgb, edge_rgb, cy_ratio=0.52):
    """Smooth radial studio spotlight tabletop backdrop."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = (xx - w * 0.5) / (w * 0.68)
    dy = (yy - h * cy_ratio) / (h * 0.55)
    r = np.clip(np.sqrt(dx * dx + dy * dy), 0.0, 1.35)
    t = np.clip(r / 1.25, 0.0, 1.0) ** 1.15
    c0 = np.array(center_rgb, dtype=np.float32)
    c1 = np.array(edge_rgb, dtype=np.float32)
    bg = c0 * (1.0 - t[:, :, None]) + c1 * t[:, :, None]
    return np.clip(bg, 0, 255).astype(np.uint8)


def make_cup_sprite(scale=1.0, skin="chevron", base_rgb=(18, 128, 134), accent_rgb=(246, 192, 54), lid_rgb=(236, 246, 248)):
    """
    Pre-renders a crisp, 2x-supersampled 3D cylindrical frustum cup sprite (RGBA) with:
      - Exact curved cylindrical surface normals + Phong specular highlight + rim lighting
      - Seamless 3D perspective-wrapped surface patterns ('chevron', 'stripes', 'checker', 'crown', 'solid_gloss')
      - Beveled recessed top base ellipse + glossy bottom lip + soft elliptical ground shadow
    Returns (rgba_uint8, anchor_x, anchor_y) where (anchor_x, anchor_y) is the cup bottom center on the table.
    """
    ss = 2
    cw = int(round(320 * scale)) * ss
    ch = int(round(320 * scale)) * ss
    cx = cw * 0.5
    y_bot = ch * 0.78
    y_top = ch * 0.24
    cup_h = y_bot - y_top
    r_bot = 112.0 * scale * ss
    r_top = 74.0 * scale * ss
    ell_ratio = 0.34  # 3D perspective foreshortening of horizontal ellipses

    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    rgba = np.zeros((ch, cw, 4), dtype=np.float32)

    # 1. Soft elliptical contact shadow under cup rim
    sdx = (xx - cx) / (r_bot * 1.14)
    sdy = (yy - (y_bot + 10.0 * scale * ss)) / (r_bot * ell_ratio * 1.35)
    sd = np.sqrt(sdx * sdx + sdy * sdy)
    sh_alpha = np.clip((1.0 - sd) * 1.35, 0.0, 1.0) ** 1.6 * 0.52
    rgba[:, :, 3] = sh_alpha * 255.0

    # 2. 3D Tapered Frustum Body (exact analytical silhouette + cylindrical UV!)
    # For each row y, compute normalized height v in [0, 1] (0=top, 1=bottom) accounting for curved front ellipse!
    # Approximate frustum front surface: at horizontal offset dx, ellipse drops by +r(v)*ell_ratio*cos(theta)
    # Solve cleanly via 2 fixed-point iterations so top/bottom curves are mathematically exact!
    v = np.clip((yy - y_top) / cup_h, -0.3, 1.3)
    for _ in range(3):
        r_v = r_top + (r_bot - r_top) * np.clip(v, 0.0, 1.0)
        nx_try = np.clip((xx - cx) / np.maximum(r_v, 1.0), -1.0, 1.0)
        nz_try = np.sqrt(np.maximum(0.0, 1.0 - nx_try * nx_try))
        y_front_top = y_top + r_top * ell_ratio * nz_try
        y_front_bot = y_bot + r_bot * ell_ratio * nz_try
        v = (yy - y_front_top) / np.maximum(y_front_bot - y_front_top, 1.0)

    r_v = r_top + (r_bot - r_top) * np.clip(v, 0.0, 1.0)
    dx_n = (xx - cx) / np.maximum(r_v, 1.0)
    in_body = (np.abs(dx_n) <= 1.0) & (v >= 0.0) & (v <= 1.0)

    # Anti-aliased silhouette alpha on left/right/bottom edges
    edge_x = np.clip((1.0 - np.abs(dx_n)) * r_v * 0.65, 0.0, 1.0)
    edge_y = np.clip(np.minimum(v, 1.0 - v) * cup_h * 0.45, 0.0, 1.0)
    body_a = np.where(in_body, np.minimum(edge_x, edge_y), 0.0)

    # Cylindrical angle theta in [-pi/2, +pi/2] and 3D outward surface normal (nx, ny, nz)
    nx = np.clip(dx_n, -1.0, 1.0)
    nz = np.sqrt(np.maximum(0.0, 1.0 - nx * nx))
    theta = np.arcsin(nx)  # -pi/2 .. +pi/2
    u_ang = (theta / math.pi) + 0.5  # 0..1 across front half

    # Procedural 3D-wrapped skin texture
    base_c = np.array(base_rgb, dtype=np.float32)
    acc_c = np.array(accent_rgb, dtype=np.float32)
    tex = np.broadcast_to(base_c, (ch, cw, 3)).copy()

    if skin == "chevron":
        # Crisp zigzag golden wave band wrapping cleanly around the 3D cylinder!
        zig = 0.54 + 0.085 * np.abs(((u_ang * 8.0) % 2.0) - 1.0) - 0.042
        band = np.clip(1.0 - np.abs(v - zig) / 0.042, 0.0, 1.0)
        tex = tex * (1.0 - band[:, :, None]) + acc_c * band[:, :, None]
    elif skin == "stripes":
        # Bold vertical alternating stripes wrapping smoothly with perspective foreshortening!
        st = np.sin(u_ang * math.pi * 10.0)
        m = np.clip(st * 14.0 + 0.5, 0.0, 1.0)
        tex = tex * (1.0 - m[:, :, None]) + acc_c * m[:, :, None]
    elif skin == "checker":
        # Elegant diamond lattice grid!
        d1 = np.abs(np.sin((u_ang * 6.0 + v * 3.0) * math.pi))
        d2 = np.abs(np.sin((u_ang * 6.0 - v * 3.0) * math.pi))
        line_m = np.clip(1.0 - np.minimum(d1, d2) * 8.0, 0.0, 1.0) * 0.72
        tex = tex * (1.0 - line_m[:, :, None]) + acc_c * line_m[:, :, None]
    elif skin == "crown":
        # Royal gold sawtooth crown along lower skirt!
        tooth = 0.70 + 0.16 * np.abs(((u_ang * 7.0) % 2.0) - 1.0)
        m = np.clip((v - tooth) * 28.0 + 0.5, 0.0, 1.0)
        tex = tex * (1.0 - m[:, :, None]) + acc_c * m[:, :, None]
    elif skin == "solid_gloss":
        # Classic solo-cup subtle horizontal grip ribs!
        rib = (np.abs(v - 0.25) < 0.018) | (np.abs(v - 0.78) < 0.018)
        tex[rib] = np.clip(tex[rib] * 1.15, 0, 255)

    # 3D Studio Lighting: upper-left key light + warm bounce + glossy vertical specular streak!
    lx, ly, lz = -0.52, -0.35, 0.78
    ndotl = np.clip(nx * lx + (-0.22) * ly + nz * lz, 0.0, 1.0)
    # Soft studio wrap shading (keeps colors rich & vibrant, never muddy black)
    diff = 0.42 + 0.64 * (ndotl ** 0.85)
    # Rim backlight along outer right edge
    rim = np.clip((1.0 - nz) ** 2.4, 0.0, 1.0) * 0.28
    # Sharp glossy vertical specular highlight streak on front-left!
    hx, hz = -0.28, 0.96
    spec = np.clip(nx * hx + nz * hz, 0.0, 1.0) ** 26.0 * 0.52

    lit = tex * (diff + rim)[:, :, None] + np.array([255.0, 255.0, 255.0], dtype=np.float32) * spec[:, :, None]

    # Crisp metallic/white bottom rolled lip rim along v in [0.955, 1.0]
    lip_m = np.clip((v - 0.945) / 0.025, 0.0, 1.0)
    lip_col = np.array(lid_rgb, dtype=np.float32) * (0.68 + 0.35 * nz)[:, :, None]
    lit = lit * (1.0 - lip_m[:, :, None]) + lip_col * lip_m[:, :, None]

    lit = np.clip(lit, 0, 255)

    # Composite frustum body over ground shadow
    ba = body_a[:, :, None]
    out_a = ba[:, :, 0] + (rgba[:, :, 3] / 255.0) * (1.0 - ba[:, :, 0])
    out_rgb = lit * ba + rgba[:, :, :3] * (rgba[:, :, 3:4] / 255.0) * (1.0 - ba)
    rgba[:, :, :3] = np.where(out_a[:, :, None] > 1e-4, out_rgb / np.maximum(out_a[:, :, None], 1e-4), 0.0)
    rgba[:, :, 3] = out_a * 255.0

    # 3. Top Recessed Beveled Base Ellipse (facing upward toward viewer!)
    tdx = (xx - cx) / r_top
    tdy = (yy - y_top) / (r_top * ell_ratio)
    tr = np.sqrt(tdx * tdx + tdy * tdy)
    top_a = np.clip((1.0 - tr) * r_top * 0.55, 0.0, 1.0)

    lid_c = np.array(lid_rgb, dtype=np.float32)
    # Subtle concave inner dish shading on top of overturned cup
    inner_ring = np.clip((tr - 0.80) / 0.08, 0.0, 1.0)
    dish_grad = 0.92 - 0.14 * tdx - 0.10 * tdy
    top_rgb = lid_c * (dish_grad * (1.0 - 0.14 * inner_ring))[:, :, None]
    # Thin crisp outer bevel border
    bevel = np.clip((tr - 0.92) / 0.06, 0.0, 1.0)
    top_rgb = top_rgb * (1.0 - bevel[:, :, None] * 0.25)

    ta = top_a[:, :, None]
    cur_a = rgba[:, :, 3:4] / 255.0
    fin_a = ta + cur_a * (1.0 - ta)
    fin_rgb = top_rgb * ta + rgba[:, :, :3] * cur_a * (1.0 - ta)
    rgba[:, :, :3] = np.where(fin_a > 1e-4, fin_rgb / np.maximum(fin_a, 1e-4), 0.0)
    rgba[:, :, 3] = fin_a[:, :, 0] * 255.0

    # Downsample 2x with Lanczos for ultra-silky anti-aliased edges!
    im = Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), "RGBA")
    im = im.resize((cw // ss, ch // ss), Image.Resampling.LANCZOS)
    return np.array(im), int(round(cx / ss)), int(round(y_bot / ss))


def make_ball_sprite(scale=1.0, rgb=(250, 198, 58)):
    """Pre-renders a glossy 3D glowing sphere with radial tabletop floor spotlight halo (RGBA)."""
    size = int(round(280 * scale))
    cx = size * 0.5
    cy = size * 0.52
    r_ball = 36.0 * scale

    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    rgba = np.zeros((size, size, 4), dtype=np.float32)
    col = np.array(rgb, dtype=np.float32)

    # Wide soft glowing reflection halo on the table around the ball
    hdx = (xx - cx) / (r_ball * 3.1)
    hdy = (yy - (cy + r_ball * 0.45)) / (r_ball * 2.5)
    hd = np.sqrt(hdx * hdx + hdy * hdy)
    halo = np.exp(-hd * hd * 2.4) * 0.55
    rgba[:, :, :3] = col
    rgba[:, :, 3] = halo * 255.0

    # 3D glossy sphere
    bx = (xx - cx) / r_ball
    by = (yy - cy) / r_ball
    br2 = bx * bx + by * by
    in_b = br2 <= 1.0
    bz = np.sqrt(np.maximum(0.0, 1.0 - br2))
    ba = np.clip((1.0 - np.sqrt(br2)) * r_ball * 0.85, 0.0, 1.0)

    ndotl = np.clip(-0.45 * bx - 0.55 * by + 0.70 * bz, 0.0, 1.0)
    spec = np.clip(-0.35 * bx - 0.48 * by + 0.80 * bz, 0.0, 1.0) ** 22.0 * 0.85
    b_rgb = np.clip(col * (0.42 + 0.72 * ndotl)[:, :, None] + 255.0 * spec[:, :, None], 0, 255)

    ba3 = ba[:, :, None]
    cur_a = rgba[:, :, 3:4] / 255.0
    fin_a = ba3 + cur_a * (1.0 - ba3)
    fin_rgb = b_rgb * ba3 + rgba[:, :, :3] * cur_a * (1.0 - ba3)
    rgba[:, :, :3] = np.where(fin_a > 1e-4, fin_rgb / np.maximum(fin_a, 1e-4), 0.0)
    rgba[:, :, 3] = fin_a[:, :, 0] * 255.0

    return np.clip(rgba, 0, 255).astype(np.uint8), int(round(cx)), int(round(cy + r_ball * 0.75))


def alpha_blit(dst_rgb, src_rgba, center_x, center_y, anchor_x, anchor_y):
    """Ultra-fast NumPy localized alpha compositing onto dst_rgb (in-place)."""
    sh, sw = src_rgba.shape[:2]
    dh, dw = dst_rgb.shape[:2]
    x0 = int(round(center_x - anchor_x))
    y0 = int(round(center_y - anchor_y))
    x1, y1 = x0 + sw, y0 + sh

    sx0, sy0 = max(0, -x0), max(0, -y0)
    dx0, dy0 = max(0, x0), max(0, y0)
    dx1, dy1 = min(dw, x1), min(dh, y1)
    if dx0 >= dx1 or dy0 >= dy1:
        return
    sx1, sy1 = sx0 + (dx1 - dx0), sy0 + (dy1 - dy0)

    patch = src_rgba[sy0:sy1, sx0:sx1]
    a = patch[:, :, 3:4].astype(np.float32) * (1.0 / 255.0)
    roi = dst_rgb[dy0:dy1, dx0:dx1].astype(np.float32)
    dst_rgb[dy0:dy1, dx0:dx1] = np.clip(roi * (1.0 - a) + patch[:, :, :3].astype(np.float32) * a, 0, 255).astype(np.uint8)


def compute_slot_positions(layout_type, n_cups, stage_y0, stage_y1):
    """Computes clean (x, y) resting slot coordinates for 1x3, 2x4, 3x3, 4x3, ring, or pyramid layouts."""
    cy = 0.5 * (stage_y0 + stage_y1)
    if layout_type == "row3" or n_cups == 3:
        # Leave generous top clearance for title on top half and prompt on bottom half
        ry = stage_y0 + (stage_y1 - stage_y0) * (0.67 if stage_y0 == 0 else 0.44)
        return [(225.0, ry), (540.0, ry), (855.0, ry)]
    if layout_type == "pyramid5" or n_cups == 5:
        return [
            (540.0, cy - 170.0),
            (310.0, cy + 40.0), (770.0, cy + 40.0),
            (195.0, cy + 250.0), (885.0, cy + 250.0),
        ]
    if layout_type == "ring6" or n_cups == 6:
        pts = []
        for i in range(6):
            a = -math.pi * 0.5 + i * (2.0 * math.pi / 6.0)
            pts.append((540.0 + 305.0 * math.cos(a), cy + 265.0 * math.sin(a)))
        return pts
    if layout_type == "grid4x3" or n_cups == 12:
        pts = []
        for r in range(4):
            for c in range(3):
                pts.append((255.0 + c * 285.0, cy - 315.0 + r * 215.0))
        return pts
    # Generic 2-row grid fallback
    cols = math.ceil(n_cups / 2)
    pts = []
    for i in range(n_cups):
        r, c = divmod(i, cols)
        xs = np.linspace(210.0, 870.0, cols)
        pts.append((float(xs[c]), cy - 135.0 + r * 270.0))
    return pts


def generate_stage_schedule(stage_cfg, shuffle_start, shuffle_end, seed=42):
    """
    Generates a deterministic, exhilarating, progressive-speed swap sequence and mathematically
    tracks the EXACT slot of every cup & ball (zero chance of showing the wrong answer!).
    Supports special twists: 'the_switch' (ball arcs to new cup) and 'backtrack' (rewinds last 3 moves).
    """
    rng = np.random.default_rng(seed)
    n_cups = int(stage_cfg["n_cups"])
    start_slot = int(stage_cfg.get("ball_start_slot", 0))
    start_dur = float(stage_cfg.get("start_swap_dur", 0.78))
    end_dur = float(stage_cfg.get("end_swap_dur", 0.30))
    twist = stage_cfg.get("twist", None)

    # Track which cup_id is in each slot: slots[slot_idx] = cup_id
    slots = list(range(n_cups))
    ball_cup_id = slots[start_slot]

    moves = []
    t = shuffle_start
    last_pair = None
    twist_done = False
    twist_mid_t = shuffle_start + (shuffle_end - shuffle_start) * 0.52

    while t < shuffle_end - 0.25:
        prog = min(1.0, (t - shuffle_start) / max(shuffle_end - shuffle_start, 1.0))

        # Trigger optional mid-game twist!
        if twist == "the_switch" and not twist_done and t >= twist_mid_t:
            twist_done = True
            cur_ball_slot = slots.index(ball_cup_id)
            other_slots = [s for s in range(n_cups) if s != cur_ball_slot]
            new_slot = int(rng.choice(other_slots))
            old_cup = ball_cup_id
            new_cup = slots[new_slot]
            ball_cup_id = new_cup
            moves.append({
                "kind": "switch",
                "t0": t,
                "t1": t + 1.35,
                "from_slot": cur_ball_slot,
                "to_slot": new_slot,
                "from_cup": old_cup,
                "to_cup": new_cup,
            })
            t += 1.45
            continue

        if twist == "backtrack" and not twist_done and t >= twist_mid_t and len(moves) >= 3:
            twist_done = True
            # Rewind the last 3 swaps cleanly in reverse!
            recent = [m for m in moves if m["kind"] == "swap"][-3:]
            for rm in reversed(recent):
                sa, sb = rm["slot_a"], rm["slot_b"]
                ca, cb = slots[sa], slots[sb]
                slots[sa], slots[sb] = cb, ca
                dur_r = 0.42
                moves.append({
                    "kind": "rewind",
                    "t0": t,
                    "t1": t + dur_r,
                    "slot_a": sa,
                    "slot_b": sb,
                    "cup_a": ca,
                    "cup_b": cb,
                    "arc_dir": -rm["arc_dir"],
                })
                t += dur_r + 0.04
            continue

        # Smooth acceleration curve
        dur = start_dur + (end_dur - start_dur) * (prog ** 0.85)
        gap = 0.06 * (1.0 - 0.6 * prog)
        if t + dur > shuffle_end:
            break

        # Pick 2 distinct slots (strongly bias involving the ball cup ~65% so tracking stays tense!)
        ball_slot = slots.index(ball_cup_id)
        for _ in range(12):
            if rng.random() < 0.68:
                sa = ball_slot
                sb = int(rng.choice([s for s in range(n_cups) if s != sa]))
            else:
                sa, sb = [int(x) for x in rng.choice(n_cups, size=2, replace=False)]
            pair = (min(sa, sb), max(sa, sb))
            if pair != last_pair or n_cups <= 2:
                last_pair = pair
                break

        ca, cb = slots[sa], slots[sb]
        slots[sa], slots[sb] = cb, ca
        arc_dir = 1.0 if rng.random() < 0.5 else -1.0
        moves.append({
            "kind": "swap",
            "t0": t,
            "t1": t + dur,
            "slot_a": sa,
            "slot_b": sb,
            "cup_a": ca,
            "cup_b": cb,
            "arc_dir": arc_dir,
        })
        t += dur + gap

    final_ball_slot = slots.index(ball_cup_id)
    return {
        "n_cups": n_cups,
        "start_slot": start_slot,
        "initial_ball_cup_id": start_slot,
        "final_ball_cup_id": ball_cup_id,
        "final_ball_slot": final_ball_slot,
        "final_slots": slots,
        "moves": moves,
    }


def eval_stage_at_time(schedule, slot_coords, t, reveal_end, guess_start, answer_start):
    """
    Returns exact per-cup (x, y, lift_px, show_number, is_winner_cup) and ball visibility/position at time t.
    """
    n_cups = schedule["n_cups"]
    # Replay cup -> slot mapping up to time t
    cup_slot = list(range(n_cups))  # cup_id -> current slot_idx
    ball_cup = schedule["initial_ball_cup_id"]
    active_move = None

    for m in schedule["moves"]:
        if t >= m["t1"]:
            if m["kind"] in ("swap", "rewind"):
                ca, cb = m["cup_a"], m["cup_b"]
                cup_slot[ca], cup_slot[cb] = m["slot_b"], m["slot_a"]
            elif m["kind"] == "switch":
                ball_cup = m["to_cup"]
        elif m["t0"] <= t < m["t1"]:
            active_move = m
            break
        else:
            break

    # Base resting positions for all cups
    cups_out = []
    for cid in range(n_cups):
        sx, sy = slot_coords[cup_slot[cid]]
        cups_out.append([cid, sx, sy, 0.0, False])

    # Apply active elliptical arc swap!
    special_banner = None
    ball_override = None  # (bx, by, alpha) when mid-switch jump!
    if active_move is not None:
        u = (t - active_move["t0"]) / max(active_move["t1"] - active_move["t0"], 1e-6)
        ue = ease_in_out_cubic(u)
        if active_move["kind"] in ("swap", "rewind"):
            if active_move["kind"] == "rewind":
                special_banner = "REWIND"
            ca, cb = active_move["cup_a"], active_move["cup_b"]
            p0 = slot_coords[active_move["slot_a"]]
            p1 = slot_coords[active_move["slot_b"]]
            mx, my = 0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            dist = max(1.0, math.hypot(dx, dy))
            # Perpendicular normal for clean non-colliding elliptical cross!
            nx, ny = -dy / dist, dx / dist
            arc = min(135.0, dist * 0.34) * active_move["arc_dir"]
            lift_arc = math.sin(math.pi * ue)
            cups_out[ca][1] = p0[0] + dx * ue + nx * arc * lift_arc
            cups_out[ca][2] = p0[1] + dy * ue + ny * arc * lift_arc
            cups_out[cb][1] = p1[0] - dx * ue - nx * arc * lift_arc
            cups_out[cb][2] = p1[1] - dy * ue - ny * arc * lift_arc
        elif active_move["kind"] == "switch":
            special_banner = "SWITCH!"
            # Lift both source & destination cups slightly while glowing ball arcs cleanly between them!
            p0 = slot_coords[active_move["from_slot"]]
            p1 = slot_coords[active_move["to_slot"]]
            fc, tc = active_move["from_cup"], active_move["to_cup"]
            lift_env = math.sin(math.pi * u)
            cups_out[fc][3] = 95.0 * lift_env
            cups_out[tc][3] = 95.0 * lift_env
            # Ball leaps smoothly in a glowing parabolic arc from p0 -> p1!
            bx = p0[0] + (p1[0] - p0[0]) * ue
            by = p0[1] + (p1[1] - p0[1]) * ue - 140.0 * math.sin(math.pi * ue)
            ball_override = (bx, by)

    # Opening Reveal (0.0 -> reveal_end): winning cup lifts cleanly then snaps shut
    show_ball = False
    ball_pos = None
    if t < reveal_end:
        if t < 0.35:
            lift = 140.0 * ease_out_back(t / 0.35)
        elif t < reveal_end - 0.50:
            lift = 140.0
        else:
            u_dn = (t - (reveal_end - 0.50)) / 0.50
            lift = 140.0 * (1.0 - ease_in_out_cubic(u_dn))
        cups_out[ball_cup][3] = max(0.0, lift)
        if lift > 8.0:
            show_ball = True
            ball_pos = (cups_out[ball_cup][1], cups_out[ball_cup][2])
    elif ball_override is not None:
        show_ball = True
        ball_pos = ball_override
    elif t >= answer_start:
        # Final Answer Reveal!
        u_rev = min(1.0, (t - answer_start) / 0.42)
        lift = 145.0 * ease_out_back(u_rev)
        cups_out[ball_cup][3] = lift
        show_ball = True
        ball_pos = (cups_out[ball_cup][1], cups_out[ball_cup][2])

    # Cup slot numbering during guess & reveal
    show_nums = (t >= guess_start)
    # Build mapping cup_id -> 1-based slot number
    slot_num_map = {cid: cup_slot[cid] + 1 for cid in range(n_cups)}
    return cups_out, show_ball, ball_pos, show_nums, slot_num_map, special_banner


def build_cup_scene_assets(config):
    """Pre-renders all backgrounds, cup sprites, ball sprites, fonts, and deterministic move schedules ONCE."""
    fonts = load_fonts()
    mode = config.get("mode", "split_brain")
    duration = float(config.get("duration", 28.0))
    reveal_end = 1.85
    countdown_start = 2.00
    shuffle_start = 3.30
    guess_start = duration - 7.0
    answer_start = duration - 3.2

    stages = []
    if mode == "split_brain":
        split_y = 1040
        bounds = [(0, split_y), (split_y, H)]
        bg = np.zeros((H, W, 3), dtype=np.uint8)
        for i, scfg in enumerate(config["stages"][:2]):
            y0, y1 = bounds[i]
            sub_bg = make_radial_backdrop(W, y1 - y0, scfg["bg_center"], scfg["bg_edge"], cy_ratio=0.62 if i == 0 else 0.44)
            bg[y0:y1, :] = sub_bg
            cup_spr, cax, cay = make_cup_sprite(scfg.get("cup_scale", 0.92), scfg["skin"], scfg["cup_base"], scfg["cup_accent"], scfg.get("cup_lid", (236, 246, 248)))
            ball_spr, bax, bay = make_ball_sprite(scfg.get("cup_scale", 0.92), scfg["ball_rgb"])
            slots = compute_slot_positions(scfg.get("layout", "row3"), scfg["n_cups"], y0, y1)
            sched = generate_stage_schedule(scfg, shuffle_start, guess_start - 0.15, seed=int(scfg.get("seed", 100 + i * 77)))
            stages.append({
                "cfg": scfg, "y0": y0, "y1": y1,
                "cup": (cup_spr, cax, cay), "ball": (ball_spr, bax, bay),
                "slots": slots, "schedule": sched,
            })
        # Crisp bright horizontal divider bar between top & bottom worlds
        bg[split_y - 2:split_y + 2, :] = (230, 238, 245)
    else:
        scfg = config["stages"][0]
        bg = make_radial_backdrop(W, H, scfg["bg_center"], scfg["bg_edge"], cy_ratio=0.55)
        cup_spr, cax, cay = make_cup_sprite(scfg.get("cup_scale", 0.92), scfg["skin"], scfg["cup_base"], scfg["cup_accent"], scfg.get("cup_lid", (236, 246, 248)))
        ball_spr, bax, bay = make_ball_sprite(scfg.get("cup_scale", 0.92), scfg["ball_rgb"])
        slots = compute_slot_positions(scfg.get("layout", "pyramid5"), scfg["n_cups"], 360, 1620)
        sched = generate_stage_schedule(scfg, shuffle_start, guess_start - 0.15, seed=int(scfg.get("seed", 42)))
        stages.append({
            "cfg": scfg, "y0": 0, "y1": H,
            "cup": (cup_spr, cax, cay), "ball": (ball_spr, bax, bay),
            "slots": slots, "schedule": sched,
        })

    # Pre-bake static top title & subtitle onto backdrop so zero PIL text work per frame for titles!
    pil_bg = Image.fromarray(bg)
    draw = ImageDraw.Draw(pil_bg)
    title = config["title"].upper()
    sub = config["subtitle"].upper()
    tb = draw.textbbox((0, 0), title, font=fonts["title"])
    draw.text(((W - (tb[2] - tb[0])) / 2, 118), title, font=fonts["title"], fill=(252, 254, 255))
    sb = draw.textbbox((0, 0), sub, font=fonts["subtitle"])
    draw.text(((W - (sb[2] - sb[0])) / 2, 224), sub, font=fonts["subtitle"], fill=(212, 224, 232))
    wm = config.get("watermark", "")
    if wm:
        wb = draw.textbbox((0, 0), wm, font=fonts["watermark"])
        draw.text((W - (wb[2] - wb[0]) - 46, H - 72), wm, font=fonts["watermark"], fill=(195, 200, 215))
    bg = np.array(pil_bg)

    return {
        "config": config,
        "mode": mode,
        "duration": duration,
        "reveal_end": reveal_end,
        "countdown_start": countdown_start,
        "shuffle_start": shuffle_start,
        "guess_start": guess_start,
        "answer_start": answer_start,
        "bg": bg,
        "stages": stages,
        "fonts": fonts,
    }


def render_cup_frame(t, assets):
    """Renders 1 silky 1080x1920 60fps frame via ultra-fast Y-sorted sprite blitting."""
    frame = assets["bg"].copy()
    fonts = assets["fonts"]
    mode = assets["mode"]
    reveal_end = assets["reveal_end"]
    guess_start = assets["guess_start"]
    answer_start = assets["answer_start"]

    # Draw each stage (1 stage or 2 split-screen stages)
    active_banner = None
    num_overlays = []  # (x, y, num_str, text_rgb, is_small)
    for stg in assets["stages"]:
        cup_spr, cax, cay = stg["cup"]
        ball_spr, bax, bay = stg["ball"]
        cups, show_ball, ball_pos, show_nums, slot_num_map, banner = eval_stage_at_time(
            stg["schedule"], stg["slots"], t, reveal_end, guess_start, answer_start
        )
        if banner:
            active_banner = banner

        # Draw glowing ball on table underneath lifted cup!
        if show_ball and ball_pos is not None:
            alpha_blit(frame, ball_spr, ball_pos[0], ball_pos[1], bax, bay)

        # Y-sort cups back-to-front so front passing cup cleanly occludes rear cup!
        cups_sorted = sorted(cups, key=lambda c: c[2])
        is_sm = stg["schedule"]["n_cups"] >= 8
        num_col = tuple(stg["cfg"].get("num_rgb", (255, 255, 255)))
        for (cid, cx, cy, lift, _) in cups_sorted:
            alpha_blit(frame, cup_spr, cx, cy - lift, cax, cay)
            if show_nums:
                n_str = str(slot_num_map[cid])
                num_overlays.append((cx, cy - lift - (64 if not is_sm else 44), n_str, num_col, is_sm))

    # Dynamic overlays (only invoke PIL when countdown, cup numbers, banners, or prompts are active!)
    need_pil = (
        bool(num_overlays)
        or (assets["countdown_start"] <= t < assets["shuffle_start"])
        or (t >= guess_start)
        or (active_banner is not None)
    )
    if need_pil:
        pil = Image.fromarray(frame)
        draw = ImageDraw.Draw(pil)

        # 1. Cup Numbers during guess & reveal (exact bbox centering)
        for (nx, ny, nstr, ncol, is_sm) in num_overlays:
            fnt = fonts["cup_num_sm"] if is_sm else fonts["cup_num"]
            nb = draw.textbbox((0, 0), nstr, font=fnt)
            tx = nx - (nb[0] + nb[2]) * 0.5
            ty = ny - (nb[1] + nb[3]) * 0.5
            for ox, oy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
                draw.text((tx + ox, ty + oy), nstr, font=fnt, fill=(10, 14, 22))
            draw.text((tx, ty), nstr, font=fnt, fill=ncol)

        # 2. 3 · 2 · 1 Center Countdown Pill (2.0 -> 3.3s, exact bbox centering)
        if assets["countdown_start"] <= t < assets["shuffle_start"]:
            dt_c = t - assets["countdown_start"]
            digit = "3" if dt_c < 0.43 else ("2" if dt_c < 0.86 else "1")
            cy_c = 1040 if mode == "split_brain" else 420
            r_c = 72
            draw.ellipse([W // 2 - r_c, cy_c - r_c, W // 2 + r_c, cy_c + r_c], fill=(14, 18, 28), outline=(245, 248, 255), width=5)
            db = draw.textbbox((0, 0), digit, font=fonts["countdown"])
            draw.text((W // 2 - (db[0] + db[2]) * 0.5, cy_c - (db[1] + db[3]) * 0.5), digit, font=fonts["countdown"], fill=(255, 255, 255))

        # 3. Special Twist Banner (SWITCH! / REWIND)
        if active_banner is not None:
            col_b = (255, 210, 62) if active_banner == "SWITCH!" else (95, 232, 255)
            txt_b = "⚡ THE SWITCH!" if active_banner == "SWITCH!" else "<< REWIND"
            bb = draw.textbbox((0, 0), txt_b, font=fonts["badge"])
            bw = bb[2] - bb[0]
            draw.rounded_rectangle([W // 2 - bw / 2 - 34, 300, W // 2 + bw / 2 + 34, 376], radius=20, fill=(14, 18, 28), outline=col_b, width=4)
            draw.text((W // 2 - bw / 2, 312), txt_b, font=fonts["badge"], fill=col_b)

        # 4. Guess Prompt & Final Answer Reveal!
        if guess_start <= t < answer_start:
            g_title = assets["config"].get("guess_prompt", "TOP?  BOTTOM?" if mode == "split_brain" else "WHICH CUP?")
            g_sub = assets["config"].get("guess_sub", "Comment both numbers" if mode == "split_brain" else "Comment your number")
            gb = draw.textbbox((0, 0), g_title, font=fonts["prompt"])
            gsb = draw.textbbox((0, 0), g_sub, font=fonts["prompt_sub"])
            draw.text(((W - (gb[2] - gb[0])) / 2, 1650), g_title, font=fonts["prompt"], fill=(255, 255, 255))
            draw.text(((W - (gsb[2] - gsb[0])) / 2, 1720), g_sub, font=fonts["prompt_sub"], fill=(208, 218, 230))
            # Smooth progress countdown bar right below prompt
            u_g = min(1.0, (t - guess_start) / max(answer_start - guess_start, 0.1))
            bar_w = 420
            bx0 = W // 2 - bar_w // 2
            draw.rounded_rectangle([bx0, 1785, bx0 + bar_w, 1799], radius=7, fill=(45, 52, 68))
            rem_w = max(8, int(bar_w * (1.0 - u_g)))
            draw.rounded_rectangle([bx0, 1785, bx0 + rem_w, 1799], radius=7, fill=(250, 198, 58))

        elif t >= answer_start:
            if mode == "split_brain":
                a1 = assets["stages"][0]["schedule"]["final_ball_slot"] + 1
                a2 = assets["stages"][1]["schedule"]["final_ball_slot"] + 1
                s1, mid, s2 = f"TOP {a1}", "  ·  ", f"BOTTOM {a2}"
                w1 = draw.textbbox((0, 0), s1, font=fonts["prompt"])[2]
                wm = draw.textbbox((0, 0), mid, font=fonts["prompt"])[2]
                w2 = draw.textbbox((0, 0), s2, font=fonts["prompt"])[2]
                x_s = (W - (w1 + wm + w2)) / 2
                c1 = tuple(assets["stages"][0]["cfg"]["ball_rgb"])
                c2 = tuple(assets["stages"][1]["cfg"]["ball_rgb"])
                draw.text((x_s, 1650), s1, font=fonts["prompt"], fill=c1)
                draw.text((x_s + w1, 1650), mid, font=fonts["prompt"], fill=(230, 235, 245))
                draw.text((x_s + w1 + wm, 1650), s2, font=fonts["prompt"], fill=c2)
            else:
                ans = assets["stages"][0]["schedule"]["final_ball_slot"] + 1
                s_ans = f"CUP #{ans}"
                ab = draw.textbbox((0, 0), s_ans, font=fonts["prompt"])
                draw.text(((W - (ab[2] - ab[0])) / 2, 1650), s_ans, font=fonts["prompt"], fill=tuple(assets["stages"][0]["cfg"]["ball_rgb"]))
            sub_end = "Did you get it?"
            eb = draw.textbbox((0, 0), sub_end, font=fonts["prompt_sub"])
            draw.text(((W - (eb[2] - eb[0])) / 2, 1724), sub_end, font=fonts["prompt_sub"], fill=(215, 224, 235))

        frame = np.array(pil)

    return frame
