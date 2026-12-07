import cairo, math, random, subprocess, sys, os

W, H, FPS = 1920, 1080, 30
TR = 0.55  # transition length

# ---------- palette ----------
def hx(h, a=1.0):
    h = h.lstrip('#')
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)

NAVY = '#0B1626'; NAVY2 = '#13263F'; YEL = '#FFC428'; ORA = '#FF7A1A'
GRN = '#2ED47A'; RED = '#FF4D5A'; WHT = '#F5F7FA'; MUT = '#8FA3BF'; BLUE = '#2E6BD8'
SKIN = '#F4C29B'; DARK = '#141414'

def clamp(t, a=0.0, b=1.0): return max(a, min(b, t))
def prog(t, a, b): return clamp((t - a) / (b - a))
def eoc(t): t = clamp(t); return 1 - (1 - t) ** 3
def eio(t): t = clamp(t); return 4 * t ** 3 if t < .5 else 1 - (-2 * t + 2) ** 3 / 2
def eob(t, s=1.9):
    t = clamp(t)
    if t <= 0: return 0.0
    t -= 1; return t * t * ((s + 1) * t + s) + 1
def lerp(a, b, t): return a + (b - a) * t

def col(ctx, h, a=1.0):
    r, g, b, aa = hx(h, a); ctx.set_source_rgba(r, g, b, aa)

def rrect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()

FONTS = {'black': ('Inter Black', cairo.FONT_WEIGHT_NORMAL), 'bold': ('Inter', cairo.FONT_WEIGHT_BOLD),
         'semi': ('Inter SemiBold', cairo.FONT_WEIGHT_NORMAL), 'med': ('Inter Medium', cairo.FONT_WEIGHT_NORMAL)}

def text(ctx, s, x, y, size, color, w='bold', align='c', alpha=1.0, spacing=0):
    fam, wt = FONTS[w]
    ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL, wt)
    ctx.set_font_size(size)
    lines = s.split('\n')
    lh = size * 1.18
    y0 = y - (len(lines) - 1) * lh / 2
    for i, ln in enumerate(lines):
        if spacing:
            widths = [ctx.text_extents(ch).x_advance + spacing for ch in ln]
            tw = sum(widths) - spacing
        else:
            tw = ctx.text_extents(ln).x_advance
        xx = x - tw / 2 if align == 'c' else (x if align == 'l' else x - tw)
        yy = y0 + i * lh + size * 0.36
        col(ctx, color, alpha)
        if spacing:
            for ch, cw in zip(ln, widths):
                ctx.move_to(xx, yy); ctx.show_text(ch); xx += cw
        else:
            ctx.move_to(xx, yy); ctx.show_text(ln)
    return

def text_w(ctx, s, size, w='bold'):
    fam, wt = FONTS[w]
    ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL, wt); ctx.set_font_size(size)
    return ctx.text_extents(s).x_advance

# ---------- background ----------
random.seed(7)
DOTS = [(random.uniform(0, W), random.uniform(0, H), random.uniform(2, 5), random.uniform(10, 30), random.uniform(0, 6.28)) for _ in range(46)]

def background(ctx, t, glow=YEL, glow2=BLUE):
    g = cairo.LinearGradient(0, 0, W, H)
    g.add_color_stop_rgba(0, *hx('#0E1D33')); g.add_color_stop_rgba(1, *hx('#08111E'))
    ctx.set_source(g); ctx.paint()
    for (cx, cy, r, c, a) in [(W * 0.18 + 60 * math.sin(t * 0.4), H * 0.25, 700, glow, 0.10),
                              (W * 0.85, H * 0.8 + 50 * math.cos(t * 0.35), 800, glow2, 0.14)]:
        rg = cairo.RadialGradient(cx, cy, 0, cx, cy, r)
        rg.add_color_stop_rgba(0, *hx(c, a)); rg.add_color_stop_rgba(1, *hx(c, 0))
        ctx.set_source(rg); ctx.paint()
    for (x, y, r, sp, ph) in DOTS:
        yy = (y - t * sp) % H
        col(ctx, WHT, 0.05 + 0.04 * math.sin(t + ph)); ctx.arc(x, yy, r, 0, 2 * math.pi); ctx.fill()

def stripes(ctx, x, y, w, h, alpha=1.0, offset=0, sw=46):
    ctx.save(); ctx.rectangle(x, y, w, h); ctx.clip()
    col(ctx, YEL, alpha); ctx.rectangle(x, y, w, h); ctx.fill()
    col(ctx, DARK, alpha)
    k = -h - 2 * sw + (offset % (2 * sw))
    while k < w + h:
        ctx.move_to(x + k, y + h); ctx.line_to(x + k + sw, y + h); ctx.line_to(x + k + sw + h, y); ctx.line_to(x + k + h, y); ctx.close_path(); ctx.fill()
        k += 2 * sw
    ctx.restore()

def wipe(ctx, c, mode):
    """mode 'in': cover grows from left (c 0->1). 'out': cover leaves to right (c 0->1)."""
    c = eio(c); sl = 380
    if mode == 'in':
        xr = lerp(-sl - 120, W + 120, c); xl = -sl - 400
    else:
        xl = lerp(-sl - 120, W + 120, c); xr = W + sl + 400
    if xr - xl <= 0: return
    ctx.save()
    ctx.move_to(xl, 0); ctx.line_to(xr + sl, 0); ctx.line_to(xr, H); ctx.line_to(xl - sl, H); ctx.close_path()
    col(ctx, NAVY2); ctx.fill_preserve(); ctx.clip()
    # hazard edges
    for ex, sign in ((xr, 1), (xl, -1)):
        ctx.save()
        ctx.translate(ex + sl / 2, H / 2); ctx.rotate(math.atan2(sl, H))
        stripes(ctx, -70 if sign > 0 else -10, -H, 80, H * 2.4, offset=c * 300)
        ctx.restore()
    ctx.restore()

# ---------- characters ----------
def worker(ctx, x, y, s=1.0, helmet=True, harness=False, sway=0.0, wave=0.0, mood='happy', t=0.0, vest=ORA, gloves=False, anchor=None):
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.rotate(sway)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    # shadow
    col(ctx, '#000000', 0.25); ctx.save(); ctx.scale(1, 0.18); ctx.arc(0, 0, 75, 0, 2 * math.pi); ctx.restore(); ctx.fill()
    # legs
    for lx in (-24, 24):
        col(ctx, '#1F3A5F'); rrect(ctx, lx - 17, -120, 34, 112, 12); ctx.fill()
        col(ctx, '#2A2A2A'); rrect(ctx, lx - 22 + (6 if lx > 0 else -6), -18, 44, 20, 9); ctx.fill()
    # lanyard
    if harness and anchor is not None:
        ax, ay = anchor
        col(ctx, '#222222'); ctx.set_line_width(7)
        ctx.move_to(0, -215); ctx.curve_to(10, -260, ax * 0.5, ay * 0.6, ax, ay); ctx.stroke()
        col(ctx, '#9AA7B8'); ctx.arc(ax, ay, 10, 0, 2 * math.pi); ctx.set_line_width(5); ctx.stroke()
    # left arm (back)
    sh = '#2E5C8A'; hand = '#5B6B7F' if gloves else SKIN
    ctx.set_line_width(28); col(ctx, sh)
    ctx.move_to(-52, -205); ctx.line_to(-74, -140); ctx.stroke()
    col(ctx, hand); ctx.arc(-76, -132, 15, 0, 2 * math.pi); ctx.fill()
    # torso
    col(ctx, '#2E5C8A'); rrect(ctx, -58, -232, 116, 128, 28); ctx.fill()
    col(ctx, vest); rrect(ctx, -58, -228, 116, 122, 26); ctx.fill()
    col(ctx, '#2E5C8A'); ctx.move_to(-16, -232); ctx.line_to(0, -196); ctx.line_to(16, -232); ctx.close_path(); ctx.fill()
    for sy in (-180, -146):
        col(ctx, '#E6EEF5'); ctx.rectangle(-58, sy, 116, 11); ctx.fill()
    if harness:
        col(ctx, '#1B1B1B'); ctx.set_line_width(10)
        ctx.move_to(-40, -228); ctx.line_to(30, -112); ctx.stroke()
        ctx.move_to(40, -228); ctx.line_to(-30, -112); ctx.stroke()
        rrect(ctx, -60, -122, 120, 16, 6); ctx.fill()
        col(ctx, '#C9D3DE'); rrect(ctx, -10, -125, 20, 22, 4); ctx.fill()
    # right arm (front), waving
    ang = -0.35 - wave
    ex, ey = 52 + 62 * math.sin(-ang + 0.0) * 0.0, 0
    ctx.set_line_width(28); col(ctx, sh)
    sx, sy0 = 52, -205
    hx_ = sx + 70 * math.sin(0.35 + wave * 1.0); hy_ = sy0 + 70 * math.cos(0.35 + wave * 1.0) * (1 if wave < 1.2 else 1)
    hx_ = sx + 70 * math.sin(0.3 + wave); hy_ = sy0 + 70 * math.cos(0.3 + wave)
    ctx.move_to(sx, sy0); ctx.line_to(hx_, hy_); ctx.stroke()
    col(ctx, hand); ctx.arc(hx_, hy_, 15, 0, 2 * math.pi); ctx.fill()
    # neck + head
    col(ctx, '#E3AE86'); ctx.rectangle(-12, -250, 24, 24); ctx.fill()
    col(ctx, SKIN); ctx.arc(0, -292, 50, 0, 2 * math.pi); ctx.fill()
    col(ctx, '#E9A985', 0.7); ctx.arc(-50, -290, 10, 0, 2 * math.pi); ctx.fill(); ctx.arc(50, -290, 10, 0, 2 * math.pi); ctx.fill()
    if not helmet:
        col(ctx, '#3B2A20'); ctx.arc(0, -300, 51, math.pi * 1.0, math.pi * 2.0); ctx.fill()
        ctx.arc(-30, -312, 22, 0, 2 * math.pi); ctx.fill(); ctx.arc(28, -316, 20, 0, 2 * math.pi); ctx.fill()
    # face
    blink = (t % 3.1) < 0.12
    col(ctx, '#1A1A1A')
    for exx in (-18, 18):
        if blink:
            ctx.set_line_width(4); ctx.move_to(exx - 7, -290); ctx.line_to(exx + 7, -290); ctx.stroke()
        else:
            ctx.save(); ctx.translate(exx, -290); ctx.scale(1, 1.25); ctx.arc(0, 0, 6.5, 0, 2 * math.pi); ctx.restore(); ctx.fill()
            col(ctx, WHT); ctx.arc(exx + 2, -293, 2, 0, 2 * math.pi); ctx.fill(); col(ctx, '#1A1A1A')
    ctx.set_line_width(5)
    if mood == 'happy':
        ctx.arc(0, -276, 15, 0.15 * math.pi, 0.85 * math.pi); ctx.stroke()
    else:
        ctx.save(); ctx.translate(0, -268); ctx.scale(1, 1.3); ctx.arc(0, 0, 7, 0, 2 * math.pi); ctx.restore(); ctx.fill()
        ctx.set_line_width(4)
        ctx.move_to(-28, -312); ctx.line_to(-10, -306); ctx.stroke(); ctx.move_to(28, -312); ctx.line_to(10, -306); ctx.stroke()
        col(ctx, '#7CC7FF'); ctx.move_to(44, -330); ctx.curve_to(36, -314, 40, -306, 46, -306); ctx.curve_to(52, -306, 54, -316, 44, -330); ctx.fill()
    if helmet:
        col(ctx, YEL); ctx.arc(0, -305, 56, math.pi, 2 * math.pi); ctx.fill()
        rrect(ctx, -70, -310, 140, 16, 8); ctx.fill()
        col(ctx, '#E0A800'); rrect(ctx, -9, -362, 18, 54, 8); ctx.fill()
        col(ctx, WHT, 0.35); ctx.arc(-22, -335, 10, 0, 2 * math.pi); ctx.fill()
    ctx.restore()

# ---------- icons (centered at 0,0, ~100px box) ----------
def icon(ctx, name, x, y, s=1.0, c=YEL):
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    col(ctx, c); ctx.set_line_width(9)
    if name == 'clock':
        ctx.arc(0, 0, 44, 0, 2 * math.pi); ctx.stroke(); ctx.move_to(0, 0); ctx.line_to(0, -26); ctx.stroke(); ctx.move_to(0, 0); ctx.line_to(20, 10); ctx.stroke()
    elif name == 'check':
        ctx.set_line_width(14); ctx.move_to(-34, 2); ctx.line_to(-10, 28); ctx.line_to(36, -26); ctx.stroke()
    elif name == 'x':
        ctx.set_line_width(14); ctx.move_to(-28, -28); ctx.line_to(28, 28); ctx.stroke(); ctx.move_to(28, -28); ctx.line_to(-28, 28); ctx.stroke()
    elif name == 'bolt':
        ctx.move_to(10, -50); ctx.line_to(-30, 8); ctx.line_to(0, 8); ctx.line_to(-10, 50); ctx.line_to(30, -8); ctx.line_to(0, -8); ctx.close_path(); ctx.fill()
    elif name == 'flame':
        ctx.move_to(0, 48); ctx.curve_to(-44, 48, -46, 4, -20, -18); ctx.curve_to(-14, 0, -6, 4, -4, 0); ctx.curve_to(-10, -24, 4, -44, 10, -52)
        ctx.curve_to(18, -24, 46, -10, 40, 18); ctx.curve_to(36, 40, 22, 48, 0, 48); ctx.fill()
        col(ctx, NAVY); ctx.move_to(0, 44); ctx.curve_to(-18, 44, -20, 22, -6, 10); ctx.curve_to(-2, 22, 8, 20, 8, 12); ctx.curve_to(20, 24, 18, 44, 0, 44); ctx.fill()
    elif name == 'hook':
        ctx.move_to(0, -50); ctx.line_to(0, -8); ctx.stroke(); rrect(ctx, -14, -16, 28, 16, 4); ctx.fill()
        ctx.set_line_width(10); ctx.arc_negative(0, 22, 22, -math.pi / 2, math.pi * 0.95); ctx.stroke()
        ctx.move_to(0, 0); ctx.arc(0, 22, 22, -math.pi / 2, math.pi * 0.95); ctx.new_path()
    elif name == 'ladder':
        ctx.move_to(-26, -50); ctx.line_to(-26, 50); ctx.stroke(); ctx.move_to(26, -50); ctx.line_to(26, 50); ctx.stroke()
        for yy in (-32, -8, 16, 40): ctx.move_to(-26, yy); ctx.line_to(26, yy); ctx.stroke()
    elif name == 'helmet':
        ctx.arc(0, 10, 42, math.pi, 2 * math.pi); ctx.fill(); rrect(ctx, -54, 6, 108, 14, 7); ctx.fill()
        col(ctx, NAVY, 0.6); rrect(ctx, -7, -32, 14, 40, 6); ctx.fill()
    elif name == 'tank':
        ctx.save(); ctx.scale(1, 0.4); ctx.arc(0, -40, 44, 0, 2 * math.pi); ctx.restore(); ctx.stroke()
        ctx.move_to(-44, -16); ctx.line_to(-44, 36); ctx.stroke(); ctx.move_to(44, -16); ctx.line_to(44, 36); ctx.stroke()
        ctx.save(); ctx.scale(1, 0.4); ctx.arc(0, 90, 44, 0, math.pi); ctx.restore(); ctx.stroke()
        col(ctx, RED); ctx.move_to(0, -2); ctx.line_to(0, 16); ctx.stroke(); ctx.arc(0, 28, 4, 0, 2 * math.pi); ctx.fill()
    elif name == 'play':
        rrect(ctx, -50, -36, 100, 72, 20); ctx.fill(); col(ctx, NAVY); ctx.move_to(-12, -18); ctx.line_to(20, 0); ctx.line_to(-12, 18); ctx.close_path(); ctx.fill()
    elif name == 'film':
        rrect(ctx, -46, -34, 92, 68, 10); ctx.stroke()
        for xx in (-30, -10, 10, 30):
            ctx.rectangle(xx - 4, -28, 8, 8); ctx.fill(); ctx.rectangle(xx - 4, 20, 8, 8); ctx.fill()
        ctx.move_to(-8, -10); ctx.line_to(12, 0); ctx.line_to(-8, 10); ctx.close_path(); ctx.fill()
    elif name == 'cert':
        rrect(ctx, -40, -48, 80, 82, 8); ctx.stroke()
        for yy in (-28, -12): ctx.move_to(-22, yy); ctx.line_to(22, yy); ctx.stroke()
        ctx.arc(0, 30, 18, 0, 2 * math.pi); ctx.fill()
        ctx.move_to(-10, 44); ctx.line_to(-16, 64); ctx.line_to(0, 56); ctx.line_to(16, 64); ctx.line_to(10, 44); ctx.fill()
    elif name == 'people':
        for dx, sc in ((-30, 0.8), (30, 0.8), (0, 1.0)):
            ctx.save(); ctx.translate(dx, 0); ctx.scale(sc, sc)
            if dx != 0: col(ctx, c, 0.6)
            else: col(ctx, c)
            ctx.arc(0, -22, 18, 0, 2 * math.pi); ctx.fill(); ctx.arc(0, 34, 32, math.pi, 2 * math.pi); ctx.fill(); ctx.restore()
    elif name == 'warn':
        rrect(ctx, -2, -2, 4, 4, 2); ctx.new_path()
        ctx.move_to(0, -52); ctx.line_to(52, 40); ctx.line_to(-52, 40); ctx.close_path(); ctx.fill()
        col(ctx, DARK); ctx.set_line_width(11); ctx.move_to(0, -18); ctx.line_to(0, 10); ctx.stroke(); ctx.arc(0, 26, 6, 0, 2 * math.pi); ctx.fill()
    elif name == 'bell':
        ctx.move_to(-34, 22); ctx.curve_to(-26, 10, -30, -34, 0, -38); ctx.curve_to(30, -34, 26, 10, 34, 22); ctx.close_path(); ctx.fill()
        ctx.arc(0, 32, 9, 0, 2 * math.pi); ctx.fill()
    elif name == 'building':
        rrect(ctx, -36, -48, 50, 96, 4); ctx.stroke(); rrect(ctx, 14, -12, 26, 60, 4); ctx.stroke()
        for yy in (-30, -10, 10): ctx.rectangle(-24, yy, 8, 8); ctx.fill(); ctx.rectangle(-6, yy, 8, 8); ctx.fill()
    ctx.restore()

def pop(t, a, d=0.45): return eob(prog(t, a, a + d))

def card(ctx, x, y, w, h, fill=NAVY2, border=None, alpha=1.0, r=28):
    col(ctx, '#000000', 0.25 * alpha); rrect(ctx, x + 6, y + 10, w, h, r); ctx.fill()
    col(ctx, fill, 0.92 * alpha); rrect(ctx, x, y, w, h, r); ctx.fill()
    if border:
        col(ctx, border, alpha); ctx.set_line_width(3); rrect(ctx, x, y, w, h, r); ctx.stroke()

def label(ctx, s, x, y, t0, t, color=YEL):
    a = eoc(prog(t, t0, t0 + 0.4))
    if a <= 0: return
    w = text_w(ctx, s, 30, 'black') + 0 + len(s) * 4 + 56
    col(ctx, color, 0.16 * a); rrect(ctx, x - w / 2, y - 26, w, 52, 26); ctx.fill()
    text(ctx, s, x, y, 30, color, 'black', alpha=a, spacing=4)

def logo(ctx, x, y, s, t, a=1.0):
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s)
    w1 = text_w(ctx, 'SƏTƏM', 150, 'black'); w2 = text_w(ctx, ' TV', 150, 'black')
    tot = 150 + w1 + w2; x0 = -tot / 2
    ctx.save(); ctx.translate(x0 + 62, -14); ctx.rotate(-0.12 + 0.05 * math.sin(t * 2)); icon(ctx, 'helmet', 0, 0, 1.25, YEL); ctx.restore()
    text(ctx, 'SƏTƏM', x0 + 150, 0, 150, YEL, 'black', 'l', a)
    text(ctx, ' TV', x0 + 150 + w1, 0, 150, WHT, 'black', 'l', a)
    ctx.restore()

# ================= SCENES =================
def s_intro(ctx, t, D):
    background(ctx, t)
    p = eoc(prog(t, 0.1, 0.8))
    stripes(ctx, lerp(-W, 0, p), 70, W, 34, offset=t * 120)
    stripes(ctx, lerp(W, 0, p), H - 104, W, 34, offset=-t * 120)
    sc = pop(t, 0.5, 0.6)
    if sc > 0: logo(ctx, W / 2, H / 2 - 40, sc, t)
    a = eoc(prog(t, 1.4, 2.0))
    text(ctx, 'Охрана труда — в мультиках', W / 2, H / 2 + 110 + 20 * (1 - a), 56, WHT, 'semi', alpha=a)
    a2 = eoc(prog(t, 2.2, 2.8))
    text(ctx, 'Sağlamlıq · Əmək Təhlükəsizliyi · Ətraf Mühit', W / 2, H / 2 + 190, 32, MUT, 'med', alpha=a2, spacing=1)

def scaffold(ctx, x, top, w, t):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    col(ctx, '#6B7C93'); ctx.set_line_width(14)
    base = H - 140
    for px in (x, x + w): ctx.move_to(px, base); ctx.line_to(px, top - 40); ctx.stroke()
    ctx.set_line_width(8)
    for ly in range(int(base), int(top), -150):
        ctx.move_to(x, ly); ctx.line_to(x + w, ly - 150); ctx.stroke()
    for ly in (top, top + 300):
        col(ctx, '#B07A43'); rrect(ctx, x - 30, ly, w + 60, 26, 6); ctx.fill()
        col(ctx, '#8A5C2E'); ctx.rectangle(x - 30, ly + 18, w + 60, 8); ctx.fill()
    col(ctx, '#1C2B40'); ctx.rectangle(0, base, W, H - base); ctx.fill()
    col(ctx, '#2A3D57'); ctx.rectangle(0, base, W, 8); ctx.fill()

def s_problem(ctx, t, D):
    background(ctx, t, glow=RED, glow2=BLUE)
    top = 470
    scaffold(ctx, 1060, top, 520, t)
    sway = 0.09 * math.sin(t * 3.2) * eoc(prog(t, 1.2, 2.0))
    worker(ctx, 1500, top, 0.95, helmet=False, sway=sway, mood='worried' if t > 2.0 else 'happy', t=t)
    # warning
    wa = pop(t, 2.2)
    if wa > 0:
        pul = 1 + 0.08 * math.sin(t * 8)
        icon(ctx, 'warn', 1660, 250, 1.3 * wa * pul, YEL)
    # text
    a1 = eoc(prog(t, 0.3, 0.9))
    text(ctx, 'Одна «мелочь»\nна работе…', 120 - 40 * (1 - a1), 380, 92, WHT, 'black', 'l', a1)
    a2 = eoc(prog(t, 2.6, 3.2))
    text(ctx, '…может стоить\nздоровья и жизни', 120 - 40 * (1 - a2), 640, 72, RED, 'black', 'l', a2)
    a3 = eoc(prog(t, 4.2, 4.8))
    for i, s in enumerate(['без каски', 'без страховки', 'у самого края']):
        ai = eoc(prog(t, 4.2 + i * 0.25, 4.7 + i * 0.25))
        if ai <= 0: continue
        w = text_w(ctx, s, 34, 'bold') + 50; xx = 120 + sum(text_w(ctx, q, 34, 'bold') + 70 for q in ['без каски', 'без страховки', 'у самого края'][:i])
        col(ctx, RED, 0.18 * ai); rrect(ctx, xx, 840 + 20 * (1 - ai), w, 60, 30); ctx.fill()
        text(ctx, s, xx + w / 2, 870 + 20 * (1 - ai), 34, '#FFB3B9', 'bold', alpha=ai)

def s_idea(ctx, t, D):
    background(ctx, t)
    label(ctx, 'НАШ ПРОЕКТ', W / 2, 150, 0.2, t)
    a = eoc(prog(t, 0.5, 1.1))
    text(ctx, 'Короткие мультфильмы\nоб охране труда', W / 2, 330 + 30 * (1 - a), 96, WHT, 'black', alpha=a)
    items = [('clock', '1–3 минуты', 'смотрится на одном\nдыхании'), ('warn', 'Реальные ситуации', 'со стройки, завода\nи месторождения'),
             ('check', 'Понятный разбор', 'что пошло не так\nи как правильно')]
    cw, ch = 500, 330; gap = 60; x0 = (W - 3 * cw - 2 * gap) / 2
    for i, (ic, h1, h2) in enumerate(items):
        p = eob(prog(t, 1.6 + i * 0.3, 2.2 + i * 0.3), 1.4)
        if p <= 0: continue
        x = x0 + i * (cw + gap); y = 560 + 120 * (1 - p)
        card(ctx, x, y, cw, ch, alpha=clamp(p), border='#24406A')
        col(ctx, YEL, 0.14); ctx.arc(x + cw / 2, y + 85, 62, 0, 2 * math.pi); ctx.fill()
        icon(ctx, ic, x + cw / 2, y + 85, 0.8, YEL)
        text(ctx, h1, x + cw / 2, y + 190, 44, WHT, 'black')
        text(ctx, h2, x + cw / 2, y + 265, 30, MUT, 'med')

def s_format(ctx, t, D):
    background(ctx, t)
    # panels
    p = eoc(prog(t, 0.1, 0.7))
    pw = 860; ph = 690; y = 150
    for i, (c, ttl) in enumerate(((RED, 'НЕПРАВИЛЬНО'), (GRN, 'ПРАВИЛЬНО'))):
        pi_ = eoc(prog(t, 0.1 + i * 0.9, 0.7 + i * 0.9))
        if pi_ <= 0: continue
        x = 80 + i * (pw + 40)
        ctx.save(); ctx.translate(0, 60 * (1 - pi_))
        g = cairo.LinearGradient(0, y, 0, y + ph)
        g.add_color_stop_rgba(0, *hx(c, 0.22 * pi_)); g.add_color_stop_rgba(1, *hx(c, 0.04 * pi_))
        rrect(ctx, x, y, pw, ph, 36); ctx.set_source(g); ctx.fill()
        col(ctx, c, 0.6 * pi_); ctx.set_line_width(4); rrect(ctx, x, y, pw, ph, 36); ctx.stroke()
        text(ctx, ttl, x + pw / 2, y + 70, 48, c, 'black', alpha=pi_, spacing=4)
        col(ctx, '#1C2B40', pi_); rrect(ctx, x + 60, y + ph - 90, pw - 120, 22, 11); ctx.fill()
        if i == 0:
            worker(ctx, x + pw / 2 - 60, y + ph - 80, 1.25, helmet=False, mood='worried', t=t, sway=0.04 * math.sin(t * 4))
        else:
            worker(ctx, x + pw / 2 - 60, y + ph - 80, 1.25, helmet=True, harness=True, gloves=True, t=t, wave=0.6 + 0.5 * math.sin(t * 5) if t > 3.0 else 0, anchor=(-130, -392))
            col(ctx, '#9AA7B8'); ctx.set_line_width(10); ctx.move_to(x + 70, y + 120); ctx.line_to(x + pw / 2 - 200, y + 120); ctx.stroke()
        ctx.restore()
        st = pop(t, 0.8 + i * 1.1, 0.5)
        if st > 0:
            cx, cy = x + pw - 140, y + 260
            ctx.save(); ctx.translate(cx, cy); ctx.scale(st, st); ctx.rotate(-0.15 if i == 0 else 0.1)
            col(ctx, c); ctx.arc(0, 0, 78, 0, 2 * math.pi); ctx.fill()
            icon(ctx, 'x' if i == 0 else 'check', 0, 0, 1.15, WHT); ctx.restore()
            # captions inside panel
            cap = ['без каски', 'без страховки'] if i == 0 else ['каска и перчатки', 'страховка закреплена']
            for k, s in enumerate(cap):
                ak = eoc(prog(t, 1.2 + i * 1.1 + k * 0.2, 1.6 + i * 1.1 + k * 0.2))
                text(ctx, ('×  ' if i == 0 else '✓  ') + s, cx - 10, cy + 140 + k * 56, 32, WHT, 'semi', alpha=ak)
    a = eoc(prog(t, 3.6, 4.2))
    if a > 0:
        steps = ['Ошибка', 'Последствия', 'Правильное решение']
        tot = sum(text_w(ctx, s, 40, 'black') for s in steps) + 2 * 110
        xx = W / 2 - tot / 2; yy = 950
        for k, s in enumerate(steps):
            ak = eoc(prog(t, 3.6 + k * 0.35, 4.1 + k * 0.35))
            w = text_w(ctx, s, 40, 'black')
            text(ctx, s, xx, yy, 40, [RED, YEL, GRN][k], 'black', 'l', ak)
            xx += w
            if k < 2:
                ctx.set_line_width(6); col(ctx, MUT, ak); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.move_to(xx + 30, yy); ctx.line_to(xx + 80, yy); ctx.stroke(); ctx.move_to(xx + 64, yy - 14); ctx.line_to(xx + 80, yy); ctx.line_to(xx + 64, yy + 14); ctx.stroke()
                xx += 110

def s_topics(ctx, t, D):
    background(ctx, t, glow=ORA)
    label(ctx, 'ТЕМЫ ВЫПУСКОВ', W / 2, 130, 0.2, t)
    a = eoc(prog(t, 0.4, 1.0))
    text(ctx, 'О чём будем рассказывать', W / 2, 235 + 20 * (1 - a), 76, WHT, 'black', alpha=a)
    tiles = [('ladder', 'Работа на высоте', YEL), ('bolt', 'Электробезопасность', '#FFE14D'), ('helmet', 'Средства защиты (СИЗ)', ORA),
             ('flame', 'Пожарная безопасность', RED), ('hook', 'Грузоподъёмные работы', '#5BB8FF'), ('tank', 'Замкнутые пространства', GRN)]
    tw, th, gx, gy = 520, 270, 50, 44
    x0 = (W - 3 * tw - 2 * gx) / 2; y0 = 360
    for i, (ic, s, c) in enumerate(tiles):
        p = pop(t, 1.0 + i * 0.22, 0.5)
        if p <= 0: continue
        r, k = divmod(i, 3)
        x = x0 + k * (tw + gx); y = y0 + r * (th + gy)
        ctx.save(); ctx.translate(x + tw / 2, y + th / 2); ctx.scale(p, p); ctx.translate(-tw / 2, -th / 2)
        card(ctx, 0, 0, tw, th, border='#24406A')
        col(ctx, c, 0.15); ctx.arc(tw / 2, 100, 66, 0, 2 * math.pi); ctx.fill()
        bob = 6 * math.sin(t * 3 + i)
        icon(ctx, ic, tw / 2, 100 + bob, 0.85, c)
        text(ctx, s, tw / 2, 212, 36, WHT, 'bold')
        ctx.restore()
    a2 = eoc(prog(t, 3.0, 3.6))
    text(ctx, '…и многое другое: от инструктажа до разбора реальных аварий', W / 2, 990, 34, MUT, 'med', alpha=a2)

def s_audience(ctx, t, D):
    background(ctx, t, glow=GRN)
    label(ctx, 'ДЛЯ КОГО', W / 2, 130, 0.2, t, GRN)
    a = eoc(prog(t, 0.4, 1.0))
    text(ctx, 'Три языка — одна цель', W / 2, 240 + 20 * (1 - a), 80, WHT, 'black', alpha=a)
    langs = [('AZ', 'Azərbaycan'), ('RU', 'Русский'), ('EN', 'English')]
    for i, (code, nm) in enumerate(langs):
        p = pop(t, 0.9 + i * 0.2, 0.5)
        if p <= 0: continue
        cx = W / 2 + (i - 1) * 330; cy = 430
        ctx.save(); ctx.translate(cx, cy); ctx.scale(p, p)
        col(ctx, [BLUE, RED, GRN][i], 0.9); rrect(ctx, -140, -70, 280, 140, 70); ctx.fill()
        text(ctx, code, 0, -14, 64, WHT, 'black'); text(ctx, nm, 0, 40, 26, WHT, 'semi', alpha=0.85)
        ctx.restore()
    aud = [('people', 'Рабочие', 'понятно, без\nсложных терминов'), ('helmet', 'Супервайзеры', 'готовый материал\nдля инструктажей'),
           ('building', 'Компании', 'обучение персонала\nи культура безопасности')]
    cw, ch, gap = 520, 300, 50; x0 = (W - 3 * cw - 2 * gap) / 2
    for i, (ic, h1, h2) in enumerate(aud):
        p = eob(prog(t, 2.0 + i * 0.3, 2.6 + i * 0.3), 1.3)
        if p <= 0: continue
        x = x0 + i * (cw + gap); y = 600 + 100 * (1 - p)
        card(ctx, x, y, cw, ch, alpha=clamp(p), border='#24406A')
        icon(ctx, ic, x + 90, y + 95, 0.75, YEL)
        text(ctx, h1, x + 160, y + 95, 36 if len(h1) < 14 else 31, WHT, 'black', 'l')
        text(ctx, h2, x + cw / 2, y + 205, 32, MUT, 'med')

def s_author(ctx, t, D):
    background(ctx, t, glow=YEL, glow2=ORA)
    label(ctx, 'АВТОР ПРОЕКТА', 520, 200, 0.2, t)
    a = eoc(prog(t, 0.4, 1.0))
    text(ctx, 'Вугар Гасанов', 520 - 30 * (1 - a), 320, 88, WHT, 'black', alpha=a)
    a2 = eoc(prog(t, 0.8, 1.4))
    text(ctx, 'Специалист по SƏTƏM / QHSE', 520, 410, 40, MUT, 'semi', alpha=a2)
    # counter
    n = int(round(lerp(0, 20, eoc(prog(t, 1.0, 2.6)))))
    a3 = eoc(prog(t, 1.0, 1.4))
    if a3 > 0:
        text(ctx, f'{n}+', 1340, 360, 260, YEL, 'black', alpha=a3)
        text(ctx, 'лет опыта', 1340, 520, 52, WHT, 'bold', alpha=a3)
    facts = ['Нефтегаз: BP — Чираг, Сангачал', 'Строительство и энергетика (EPC)', 'Lead Auditor ISO 9001 / 45001', 'Работа и обучение: Шотландия, Оман, Грузия, Украина']
    for i, s in enumerate(facts):
        ai = eoc(prog(t, 2.0 + i * 0.3, 2.5 + i * 0.3))
        if ai <= 0: continue
        y = 640 + i * 92; x = 200 + 40 * (1 - ai)
        col(ctx, YEL, ai); ctx.arc(x, y, 12, 0, 2 * math.pi); ctx.fill()
        text(ctx, s, x + 40, y, 42, WHT, 'semi', 'l', ai)

def s_money(ctx, t, D):
    background(ctx, t, glow=BLUE, glow2=GRN)
    label(ctx, 'КАК ПРОЕКТ РАСТЁТ', W / 2, 130, 0.2, t, GRN)
    a = eoc(prog(t, 0.4, 1.0))
    text(ctx, 'От канала — к реальному бизнесу', W / 2, 240 + 20 * (1 - a), 76, WHT, 'black', alpha=a)
    nodes = [('play', 'YouTube-канал', 'аудитория\nи доверие', RED), ('film', 'Ролики на заказ', 'для инструктажей\nкомпаний', YEL),
             ('cert', 'Консалтинг ISO', '9001 · 14001 · 45001\nвнедрение систем', GRN)]
    cw, ch = 470, 440; gap = 150; x0 = (W - 3 * cw - 2 * gap) / 2; y = 400
    for i, (ic, h1, h2, c) in enumerate(nodes):
        p = eob(prog(t, 1.0 + i * 1.0, 1.6 + i * 1.0), 1.3)
        if p <= 0: continue
        x = x0 + i * (cw + gap)
        ctx.save(); ctx.translate(x + cw / 2, y + ch / 2); ctx.scale(p, p); ctx.translate(-cw / 2, -ch / 2)
        card(ctx, 0, 0, cw, ch, border=c)
        col(ctx, c, 0.15); ctx.arc(cw / 2, 120, 80, 0, 2 * math.pi); ctx.fill()
        icon(ctx, ic, cw / 2, 120, 1.0, c)
        text(ctx, h1, cw / 2, 260, 42, WHT, 'black')
        text(ctx, h2, cw / 2, 350, 31, MUT, 'med')
        col(ctx, c); ctx.arc(46, 46, 26, 0, 2 * math.pi); ctx.fill(); text(ctx, str(i + 1), 46, 46, 30, NAVY, 'black')
        ctx.restore()
        if i < 2:
            ap = eoc(prog(t, 1.6 + i * 1.0, 2.1 + i * 1.0))
            if ap > 0:
                ax = x + cw + 25; ay = y + ch / 2; L = (gap - 50) * ap
                ctx.set_line_width(10); ctx.set_line_cap(cairo.LINE_CAP_ROUND); col(ctx, YEL)
                ctx.move_to(ax, ay); ctx.line_to(ax + L, ay); ctx.stroke()
                if ap > 0.6:
                    ctx.move_to(ax + L - 26, ay - 24); ctx.line_to(ax + L, ay); ctx.line_to(ax + L - 26, ay + 24); ctx.stroke()
    a2 = eoc(prog(t, 4.2, 4.8))
    text(ctx, 'Канал — это витрина экспертизы и источник клиентов', W / 2, 950, 40, YEL, 'bold', alpha=a2)

def s_outro(ctx, t, D):
    background(ctx, t)
    p = eoc(prog(t, 0.3, 0.9))
    stripes(ctx, lerp(-W, 0, p), 70, W, 34, offset=t * 120)
    stripes(ctx, lerp(W, 0, p), H - 104, W, 34, offset=-t * 120)
    worker(ctx, 330, 900, 1.25, helmet=True, harness=False, wave=(0.9 + 0.5 * math.sin(t * 6)) * eoc(prog(t, 0.8, 1.2)), t=t)
    sc = pop(t, 0.4, 0.6)
    if sc > 0: logo(ctx, 1110, 330, 0.85 * sc, t)
    a = eoc(prog(t, 1.1, 1.7))
    text(ctx, 'Безопасность — это просто,\nкогда понятно.', 1110, 520 + 20 * (1 - a), 60, WHT, 'black', alpha=a)
    b = pop(t, 2.0, 0.5)
    if b > 0:
        pul = 1 + 0.04 * math.sin(t * 6)
        ctx.save(); ctx.translate(1110, 760); ctx.scale(b * pul, b * pul)
        col(ctx, RED); rrect(ctx, -330, -55, 660, 110, 55); ctx.fill()
        icon(ctx, 'bell', -250, -4, 0.7, WHT)
        text(ctx, 'Подписывайтесь', 40, 0, 50, WHT, 'black')
        ctx.restore()
    a2 = eoc(prog(t, 2.8, 3.4))
    text(ctx, 'Скоро — первый выпуск', 1110, 880, 40, YEL, 'bold', alpha=a2)

SCENES = [(s_intro, 5.0), (s_problem, 7.0), (s_idea, 7.0), (s_format, 8.0), (s_topics, 7.0),
          (s_audience, 6.5), (s_author, 6.5), (s_money, 7.0), (s_outro, 5.5)]

def frame(idx, t):
    fn, D = SCENES[idx]
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    fo = cairo.FontOptions(); fo.set_antialias(cairo.ANTIALIAS_GRAY); fo.set_hint_style(cairo.HINT_STYLE_NONE); ctx.set_font_options(fo)
    fn(ctx, t, D)
    if idx > 0 and t < TR: wipe(ctx, t / TR, 'out')
    if idx < len(SCENES) - 1 and t > D - TR: wipe(ctx, (t - (D - TR)) / TR, 'in')
    if idx == len(SCENES) - 1 and t > D - 0.6:
        col(ctx, '#000000', prog(t, D - 0.6, D)); ctx.paint()
    if idx == 0 and t < 0.4:
        col(ctx, '#000000', 1 - prog(t, 0, 0.4)); ctx.paint()
    return surf

def render_scene(idx, out):
    fn, D = SCENES[idx]
    n = int(round(D * FPS))
    tmp = out + '.part.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-r', str(FPS), tmp], stdin=subprocess.PIPE)
    for f in range(n):
        s = frame(idx, f / FPS)
        p.stdin.write(bytes(s.get_data()))
    p.stdin.close()
    if p.wait() == 0: os.replace(tmp, out)
    else: sys.exit(1)

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'still':
        idx, t, out = int(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
        frame(idx, t).write_to_png(out)
    else:
        for idx in map(int, sys.argv[2:]):
            render_scene(idx, f'scene{idx}.mp4')
