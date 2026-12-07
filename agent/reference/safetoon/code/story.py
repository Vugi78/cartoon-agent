import cairo, math, sys, os, subprocess, random
from anim import (W, H, FPS, TR, hx, col, rrect, text, text_w, clamp, prog, eoc, eio, eob, lerp,
                  background, stripes, wipe, icon, pop, NAVY, NAVY2, YEL, ORA, GRN, RED, WHT, MUT, BLUE, DARK)

PI = math.pi
GY = 900          # ground line
S = 0.8           # character scale
FOOT = 124        # hip-to-sole in local units
def hip_y(gy=GY, s=S): return gy - s * FOOT

APP = {
    'ali':   dict(vest=ORA, shirt='#2E5C8A', pants='#1F3A5F', skin='#F4C29B', hair='#3B2A20', style='short', hc=YEL),
    'boss':  dict(vest='#3B82F6', shirt='#E9EEF3', pants='#2E3B4E', skin='#E2A87F', hair='#4A4A4A', style='mustache', hc=WHT),
    'leyla': dict(vest='#C6E82A', shirt='#7C4DCC', pants='#2B3550', skin='#F7CDA9', hair='#6B3A1E', style='ponytail', hc=YEL),
    'rauf':  dict(vest='#FF5A1F', shirt='#3C6E47', pants='#3B3328', skin='#C98E64', hair='#2A2A2A', style='beard', hc=YEL),
}

def P0(**kw):
    p = dict(x=0, y=hip_y(), s=S, f=1, rot=0, tilt=0, head=0, ll1=-0.05, ll2=0, rl1=0.05, rl2=0,
             la1=-0.12, la2=0.15, ra1=0.12, ra2=0.15, mood='happy', lh='open', rh='open', helmet=True,
             harness=False, hdy=0, gy=GY, look=0)
    p.update(kw); return p

def walk(p, ph, amp=0.42):
    sn, cs = math.sin(ph), math.cos(ph)
    p.update(ll1=amp * sn, ll2=0.1 + 0.45 * max(0, cs), rl1=-amp * sn, rl2=0.1 + 0.45 * max(0, -cs),
             la1=-0.1 - 0.4 * sn, la2=0.35, ra1=0.1 + 0.4 * sn, ra2=0.35)
    p['y'] -= 6 * abs(sn)
    return p

def move(p, t, t0, t1, x0, x1, stride=48):
    """walk from x0 to x1 between t0..t1; stands outside."""
    if t <= t0: p['x'] = x0; return p
    if t >= t1: p['x'] = x1; return p
    u = (t - t0) / (t1 - t0); x = lerp(x0, x1, u); p['x'] = x
    p['f'] = 1 if x1 >= x0 else -1
    return walk(p, abs(x - x0) / stride)

# ---------- transforms ----------
def to_world(p, lx, ly, torso=True):
    if torso:
        c, s_ = math.cos(p['tilt']), math.sin(p['tilt'])
        lx, ly = lx * c - ly * s_, lx * s_ + ly * c
    lx *= p['s'] * p['f']; ly *= p['s']
    c, s_ = math.cos(p['rot']), math.sin(p['rot'])
    return p['x'] + lx * c - ly * s_, p['y'] + lx * s_ + ly * c

def seg(x, y, a, L): return x + L * math.sin(a), y + L * math.cos(a)

def hand_local(p, side):
    a1, e = (p['ra1'], p['ra2']) if side > 0 else (p['la1'], p['la2'])
    ex, ey = seg(side * 48, -112, a1, 50)
    return seg(ex, ey, a1 + e, 48)

def hand_world(p, side=1): return to_world(p, *hand_local(p, side))
def harness_world(p): return to_world(p, 0, -92)

def thick(ctx, x0, y0, x1, y1, w, c, a=1.0):
    col(ctx, c, a); ctx.set_line_width(w); ctx.move_to(x0, y0); ctx.line_to(x1, y1); ctx.stroke()

# ---------- character ----------
def draw_char(ctx, name, p, t):
    ap = APP[name]
    if p.get('gy') is not None and p['y'] > p['gy'] - 140:
        col(ctx, '#000000', 0.18); ctx.save(); ctx.translate(p['x'], p['gy'] + 4); ctx.scale(1, 0.16); ctx.arc(0, 0, 62 * p['s'] / 0.8, 0, 2 * PI); ctx.restore(); ctx.fill()
    ctx.save(); ctx.translate(p['x'], p['y']); ctx.rotate(p['rot']); ctx.scale(p['s'] * p['f'], p['s'])
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    # legs
    for side, a1, k in ((-1, p['ll1'], p['ll2']), (1, p['rl1'], p['rl2'])):
        x0 = side * 20; kx, ky = seg(x0, 0, a1, 58); fx, fy = seg(kx, ky, a1 - k, 56)
        thick(ctx, x0, 0, kx, ky, 32, ap['pants']); thick(ctx, kx, ky, fx, fy, 30, ap['pants'])
        ctx.save(); ctx.translate(fx, fy); ctx.rotate(-(a1 - k)); col(ctx, '#2A2A2A'); rrect(ctx, -16, -6, 44, 20, 9); ctx.fill(); ctx.restore()
    ctx.save(); ctx.rotate(p['tilt'])
    draw_arm(ctx, p, ap, -1)
    # torso
    col(ctx, ap['shirt']); rrect(ctx, -54, -130, 108, 128, 30); ctx.fill()
    col(ctx, ap['vest']); rrect(ctx, -54, -126, 108, 122, 28); ctx.fill()
    col(ctx, ap['shirt']); ctx.move_to(-16, -130); ctx.line_to(0, -96); ctx.line_to(16, -130); ctx.close_path(); ctx.fill()
    for sy in (-78, -46):
        col(ctx, '#E6EEF5'); ctx.rectangle(-54, sy, 108, 10); ctx.fill()
    if p['harness']:
        col(ctx, '#1B1B1B'); ctx.set_line_width(10)
        ctx.move_to(-38, -126); ctx.line_to(30, -14); ctx.stroke(); ctx.move_to(38, -126); ctx.line_to(-30, -14); ctx.stroke()
        rrect(ctx, -56, -22, 112, 16, 6); ctx.fill()
        col(ctx, '#C9D3DE'); rrect(ctx, -9, -26, 18, 22, 4); ctx.fill()
    draw_head(ctx, p, ap, t)
    draw_arm(ctx, p, ap, 1)
    ctx.restore(); ctx.restore()

def draw_arm(ctx, p, ap, side):
    a1, e = (p['ra1'], p['ra2']) if side > 0 else (p['la1'], p['la2'])
    kind = p['rh'] if side > 0 else p['lh']
    sx, sy = side * 48, -112
    ex, ey = seg(sx, sy, a1, 50); hx_, hy_ = seg(ex, ey, a1 + e, 48)
    thick(ctx, sx, sy, ex, ey, 27, ap['shirt']); thick(ctx, ex, ey, hx_, hy_, 25, ap['shirt'])
    hc = '#56677C' if p.get('gloves') else ap['skin']
    col(ctx, hc); ctx.arc(hx_, hy_, 14, 0, 2 * PI); ctx.fill()
    if kind == 'point':
        fx, fy = seg(hx_, hy_, a1 + e, 24); thick(ctx, hx_, hy_, fx, fy, 10, hc)
    elif kind == 'thumb':
        thick(ctx, hx_ + 2, hy_ - 4, hx_ + 2, hy_ - 26, 10, hc)

def draw_head(ctx, p, ap, t):
    ctx.save(); ctx.translate(0, -126); ctx.rotate(p['head'])
    col(ctx, ap['skin']); ctx.rectangle(-11, -18, 22, 22); ctx.fill()
    hy = -58; lk = 6 + p.get('look', 0)
    st = ap['style']; helmet = p['helmet']
    if st == 'ponytail':
        col(ctx, ap['hair']); ctx.save(); ctx.translate(-52, hy + 4 + 4 * math.sin(t * 6)); ctx.rotate(0.5); ctx.scale(0.6, 1); ctx.arc(0, 0, 28, 0, 2 * PI); ctx.restore(); ctx.fill()
    col(ctx, ap['skin']); ctx.arc(0, hy, 48, 0, 2 * PI); ctx.fill()
    if not helmet or st == 'ponytail':
        if not helmet:
            col(ctx, ap['hair']); ctx.arc(0, hy - 6, 49, PI, 2 * PI); ctx.fill()
            ctx.arc(-26, hy - 20, 22, 0, 2 * PI); ctx.fill(); ctx.arc(24, hy - 24, 20, 0, 2 * PI); ctx.fill()
    if st == 'beard':
        col(ctx, ap['hair']); ctx.arc(lk * 0.5, hy + 8, 46, 0.05 * PI, 0.95 * PI); ctx.fill()
        col(ctx, ap['skin']); ctx.save(); ctx.translate(lk, hy + 16); ctx.scale(1.2, 0.7); ctx.arc(0, 0, 16, 0, 2 * PI); ctx.restore(); ctx.fill()
    mood = p['mood']; blink = (t % 3.3) < 0.12 and mood in ('happy', 'calm')
    ex = (-14 + lk, 18 + lk)
    col(ctx, '#1A1A1A')
    if mood == 'dizzy':
        ctx.set_line_width(4)
        for e in ex:
            ctx.move_to(e - 7, hy - 9); ctx.line_to(e + 7, hy + 5); ctx.stroke(); ctx.move_to(e + 7, hy - 9); ctx.line_to(e - 7, hy + 5); ctx.stroke()
    elif mood == 'shock':
        for e in ex:
            col(ctx, WHT); ctx.arc(e, hy - 2, 11, 0, 2 * PI); ctx.fill(); col(ctx, '#1A1A1A'); ctx.arc(e + 1, hy - 2, 5, 0, 2 * PI); ctx.fill()
    else:
        for e in ex:
            if blink:
                ctx.set_line_width(4); ctx.move_to(e - 6, hy - 2); ctx.line_to(e + 6, hy - 2); ctx.stroke()
            else:
                ctx.save(); ctx.translate(e, hy - 2); ctx.scale(1, 1.25); ctx.arc(0, 0, 6, 0, 2 * PI); ctx.restore(); ctx.fill()
                col(ctx, WHT); ctx.arc(e + 2, hy - 5, 2, 0, 2 * PI); ctx.fill(); col(ctx, '#1A1A1A')
    mx = 2 + lk
    ctx.set_line_width(5)
    if mood == 'happy':
        ctx.arc(mx, hy + 14, 14, 0.15 * PI, 0.85 * PI); ctx.stroke()
    elif mood == 'calm':
        ctx.move_to(mx - 8, hy + 22); ctx.line_to(mx + 8, hy + 22); ctx.stroke()
    elif mood in ('worried', 'dizzy'):
        ctx.save(); ctx.translate(mx, hy + 22); ctx.scale(1, 1.3); ctx.arc(0, 0, 6, 0, 2 * PI); ctx.restore(); ctx.fill()
    elif mood == 'shock':
        col(ctx, '#5A1A1A'); ctx.save(); ctx.translate(mx, hy + 24); ctx.scale(1, 1.3); ctx.arc(0, 0, 11, 0, 2 * PI); ctx.restore(); ctx.fill()
    if mood in ('worried', 'shock'):
        col(ctx, '#1A1A1A'); ctx.set_line_width(4)
        ctx.move_to(ex[0] - 9, hy - 20); ctx.line_to(ex[0] + 5, hy - 15); ctx.stroke(); ctx.move_to(ex[1] + 9, hy - 20); ctx.line_to(ex[1] - 5, hy - 15); ctx.stroke()
        col(ctx, '#7CC7FF'); ctx.move_to(44, hy - 34); ctx.curve_to(36, hy - 18, 40, hy - 10, 46, hy - 10); ctx.curve_to(52, hy - 10, 54, hy - 20, 44, hy - 34); ctx.fill()
    if st == 'mustache':
        col(ctx, ap['hair']); ctx.save(); ctx.translate(mx, hy + 8); ctx.scale(1.6, 0.6); ctx.arc(0, 0, 12, PI, 2 * PI); ctx.restore(); ctx.fill()
    if helmet:
        ctx.save(); ctx.translate(0, p['hdy'])
        col(ctx, ap['hc']); ctx.arc(0, hy - 12, 54, PI, 2 * PI); ctx.fill(); rrect(ctx, -66, hy - 18, 132, 15, 7); ctx.fill()
        col(ctx, '#000000', 0.12); rrect(ctx, -8, hy - 66, 16, 52, 7); ctx.fill()
        col(ctx, WHT, 0.4); ctx.arc(-22, hy - 42, 9, 0, 2 * PI); ctx.fill()
        ctx.restore()
    ctx.restore()

# ---------- poses ----------
def climb(p, ph):
    sn = math.sin(ph)
    p.update(la1=-(PI - 0.4) + 0.25 * sn, la2=-0.3, ra1=(PI - 0.4) + 0.25 * sn, ra2=0.3,
             ll1=-0.8 * max(0, sn), rl1=0.8 * max(0, -sn))
    p['ll2'] = p['ll1']; p['rl2'] = p['rl1']
    return p

def flail(p, t, k=1.0):
    p.update(la1=-2.2 + 0.9 * math.sin(t * 22), la2=0.6 * math.sin(t * 18), ra1=2.2 + 0.9 * math.sin(t * 20 + 1), ra2=0.6 * math.sin(t * 17),
             ll1=-0.5 + 0.5 * math.sin(t * 19), ll2=0.6, rl1=0.5 + 0.5 * math.sin(t * 21 + 2), rl2=0.6, mood='shock')
    return p

def thumbs(p, side=1):
    if side > 0: p.update(ra1=1.35, ra2=1.45, rh='thumb')
    else: p.update(la1=-1.35, la2=-1.45, lh='thumb')
    return p

def wave(p, t):
    p.update(ra1=2.5, ra2=0.4 + 0.5 * math.sin(t * 11)); return p

# ---------- environment ----------
random.seed(3)
CLOUDS = [(random.uniform(0, W), random.uniform(80, 330), random.uniform(0.7, 1.3), random.uniform(8, 18)) for _ in range(5)]
BLDG = [(x, random.uniform(160, 360), random.uniform(90, 160)) for x in range(-40, W + 100, 150)]

def site(ctx, t, tint=None):
    g = cairo.LinearGradient(0, 0, 0, 780)
    g.add_color_stop_rgba(0, *hx('#6CC0F0')); g.add_color_stop_rgba(1, *hx('#D4F1FF'))
    ctx.set_source(g); ctx.rectangle(0, 0, W, 780); ctx.fill()
    rg = cairo.RadialGradient(1700, 170, 0, 1700, 170, 260); rg.add_color_stop_rgba(0, *hx('#FFF6C8', 0.9)); rg.add_color_stop_rgba(1, *hx('#FFF6C8', 0))
    ctx.set_source(rg); ctx.paint(); col(ctx, '#FFE27A'); ctx.arc(1700, 170, 70, 0, 2 * PI); ctx.fill()
    for (x, y, sc, sp) in CLOUDS:
        xx = (x + t * sp) % (W + 400) - 200
        col(ctx, WHT, 0.9)
        for dx, dy, r in ((0, 0, 40), (45, -18, 52), (95, 0, 40), (45, 12, 40)):
            ctx.arc(xx + dx * sc, y + dy * sc, r * sc, 0, 2 * PI); ctx.fill()
    for (x, h, w) in BLDG:
        col(ctx, '#A9C6DB'); ctx.rectangle(x, 780 - h, w, h); ctx.fill()
        col(ctx, '#C3DAEA')
        for wy in range(int(780 - h + 20), 760, 40):
            for wx in range(int(x + 15), int(x + w - 15), 30): ctx.rectangle(wx, wy, 14, 18); ctx.fill()
    # distant crane
    col(ctx, '#8FB0C8'); ctx.set_line_width(10); ctx.move_to(260, 780); ctx.line_to(260, 230); ctx.stroke()
    ctx.set_line_width(8); ctx.move_to(120, 240); ctx.line_to(620, 240); ctx.stroke(); ctx.set_line_width(3); ctx.move_to(560, 240); ctx.line_to(560, 380); ctx.stroke()
    g = cairo.LinearGradient(0, 780, 0, H)
    g.add_color_stop_rgba(0, *hx('#D9C6A3')); g.add_color_stop_rgba(1, *hx('#BFA67E'))
    ctx.set_source(g); ctx.rectangle(0, 780, W, H - 780); ctx.fill()
    col(ctx, '#B39A72'); ctx.rectangle(0, 780, W, 6); ctx.fill()
    col(ctx, '#A88F68', 0.5)
    for i in range(14):
        x = (i * 173) % W; ctx.save(); ctx.translate(x, 960 + (i % 3) * 35); ctx.scale(1, 0.25); ctx.arc(0, 0, 30, 0, 2 * PI); ctx.restore(); ctx.fill()

def ladder(ctx, x, ytop, ybot):
    for rx in (x - 30, x + 30): thick(ctx, rx, ybot, rx, ytop, 10, '#8A6A45')
    for y in range(int(ybot - 30), int(ytop), -42): thick(ctx, x - 30, y, x + 30, y, 7, '#A07C50')

def platform(ctx, x0, x1, y):
    for px in (x0 + 20, x1 - 20): thick(ctx, px, GY, px, y, 14, '#6B7C93')
    ctx.set_line_width(7); col(ctx, '#7D8DA3')
    ctx.move_to(x0 + 20, GY - 20); ctx.line_to(x1 - 20, y + 40); ctx.stroke(); ctx.move_to(x1 - 20, GY - 20); ctx.line_to(x0 + 20, y + 40); ctx.stroke()
    col(ctx, '#B07A43'); rrect(ctx, x0 - 10, y, x1 - x0 + 20, 26, 6); ctx.fill()
    col(ctx, '#8A5C2E'); ctx.rectangle(x0 - 10, y + 18, x1 - x0 + 20, 8); ctx.fill()

def anchor_rig(ctx, px, y_plat, bx1, by, ax, ay):
    thick(ctx, px, y_plat, px, by - 10, 14, '#6B7C93'); thick(ctx, px - 10, by, bx1, by, 14, '#6B7C93')
    thick(ctx, ax, by, ax, ay - 10, 6, '#E0A800')
    col(ctx, '#C9D3DE'); ctx.set_line_width(6); ctx.arc(ax, ay, 11, 0, 2 * PI); ctx.stroke()

def toolbox(ctx, x, y):
    col(ctx, RED); rrect(ctx, x - 34, y - 36, 68, 36, 6); ctx.fill()
    col(ctx, '#B3202C'); ctx.rectangle(x - 34, y - 26, 68, 5); ctx.fill()
    ctx.set_line_width(6); col(ctx, '#333333'); ctx.move_to(x - 16, y - 36); ctx.line_to(x - 16, y - 48); ctx.line_to(x + 16, y - 48); ctx.line_to(x + 16, y - 36); ctx.stroke()

def bubble(ctx, x, y, s, items, t):
    if s <= 0: return
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s)
    w = 120 * len(items) + 40
    col(ctx, '#000000', 0.15); rrect(ctx, -w / 2 + 5, -70 + 7, w, 130, 40); ctx.fill()
    col(ctx, WHT); rrect(ctx, -w / 2, -70, w, 130, 40); ctx.fill()
    ctx.move_to(-30, 55); ctx.line_to(-60, 100); ctx.line_to(0, 58); ctx.fill()
    for i, it in enumerate(items):
        cx = -w / 2 + 80 + i * 120
        if it == 'harness':
            col(ctx, ORA); rrect(ctx, cx - 34, -40, 68, 70, 16); ctx.fill()
            col(ctx, '#1B1B1B'); ctx.set_line_width(8); ctx.move_to(cx - 26, -40); ctx.line_to(cx + 20, 24); ctx.stroke(); ctx.move_to(cx + 26, -40); ctx.line_to(cx - 20, 24); ctx.stroke()
        elif it == 'clock': icon(ctx, 'clock', cx, -5, 0.9, RED)
        elif it == 'helmet': icon(ctx, 'helmet', cx, 0, 0.95, YEL)
        else: icon(ctx, it, cx, -5, 0.9, GRN if it == 'check' else RED)
    ctx.restore()

def burst(ctx, x, y, t, t0, c=YEL, n=10, R=90):
    u = prog(t, t0, t0 + 0.5)
    if u <= 0 or u >= 1: return
    a = 1 - u
    for i in range(n):
        ang = i * 2 * PI / n
        r0, r1 = R * (0.3 + 0.7 * eoc(u)), R * (0.55 + 0.75 * eoc(u))
        thick(ctx, x + r0 * math.cos(ang), y + r0 * math.sin(ang), x + r1 * math.cos(ang), y + r1 * math.sin(ang), 8, c, a)

def stars(ctx, x, y, t):
    for i in range(3):
        ang = t * 5 + i * 2 * PI / 3
        sx, sy = x + 60 * math.cos(ang), y + 18 * math.sin(ang)
        col(ctx, YEL); ctx.save(); ctx.translate(sx, sy); ctx.rotate(t * 4)
        for k in range(5):
            a1 = k * 2 * PI / 5 - PI / 2; a2 = a1 + PI / 5
            (ctx.move_to if k == 0 else ctx.line_to)(16 * math.cos(a1), 16 * math.sin(a1)); ctx.line_to(7 * math.cos(a2), 7 * math.sin(a2))
        ctx.close_path(); ctx.fill(); ctx.restore()

def chip(ctx, s, t, t0=0.15, c=YEL, y=110):
    a = eoc(prog(t, t0, t0 + 0.4))
    if a <= 0: return
    w = text_w(ctx, s, 40, 'black') + len(s) * 4 + 80
    ctx.save(); ctx.translate(W / 2, y - 20 * (1 - a))
    col(ctx, NAVY, 0.88 * a); rrect(ctx, -w / 2, -38, w, 76, 38); ctx.fill()
    text(ctx, s, 0, 0, 40, c, 'black', alpha=a, spacing=4)
    ctx.restore()

def big_mark(ctx, t, t0, ok, x=W / 2, y=360):
    s = pop(t, t0, 0.5)
    if s <= 0: return
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.rotate(-0.12 if not ok else 0.08)
    col(ctx, '#000000', 0.2); ctx.arc(6, 10, 110, 0, 2 * PI); ctx.fill()
    col(ctx, GRN if ok else RED); ctx.arc(0, 0, 110, 0, 2 * PI); ctx.fill()
    col(ctx, WHT); ctx.set_line_width(8); ctx.arc(0, 0, 96, 0, 2 * PI); ctx.stroke()
    icon(ctx, 'check' if ok else 'x', 0, 0, 1.7, WHT); ctx.restore()

def caption(ctx, s, t, t0, c=WHT, y=960, bg=NAVY):
    a = eoc(prog(t, t0, t0 + 0.4))
    if a <= 0: return
    w = text_w(ctx, s, 52, 'black') + 100
    col(ctx, bg, 0.9 * a); rrect(ctx, W / 2 - w / 2, y - 50 + 20 * (1 - a), w, 100, 50); ctx.fill()
    text(ctx, s, W / 2, y + 20 * (1 - a), 52, c, 'black', alpha=a)

def camera(ctx, cx, cy, z):
    hw, hh = W / (2 * z), H / (2 * z)
    cx = clamp(cx, hw, W - hw); cy = clamp(cy, hh, H - hh)
    ctx.translate(W / 2, H / 2); ctx.scale(z, z); ctx.translate(-cx, -cy)

def ramp(t, pts):
    # pts: list of (time, value); eased piecewise
    if t <= pts[0][0]: return pts[0][1]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t <= t1: return lerp(v0, v1, eio((t - t0) / (t1 - t0)))
    return pts[-1][1]

# ================= SCENES =================
LAD_X, PLAT_Y, PX0, PX1 = 1070, 520, 1100, 1480
TOP_HIP = PLAT_Y - S * FOOT

def ali_wrong(t):
    p = P0(helmet=False, x=-100)
    tb = None
    if t < 2.6:
        move(p, t, 0, 2.6, -100, 600); p['ra1'] = 0.05; p['ra2'] = 0.05
        tb = hand_world(p, 1)
    elif t < 4.6:
        p['x'] = 600; p['mood'] = 'worried'
        if t < 4.2: p.update(ra1=0.9, ra2=1.9, head=0.18, look=4)
    elif t < 6.0:
        move(p, t, 4.6, 6.0, 600, LAD_X)
    elif t < 9.0:
        u = prog(t, 6.0, 9.0); p['x'] = LAD_X; p['y'] = lerp(hip_y(), TOP_HIP, u); climb(p, u * 7 * PI); p['gy'] = None
    elif t < 10.8:
        move(p, t, 9.0, 10.8, LAD_X, 1440); p['y'] = TOP_HIP + (p['y'] - hip_y()); p['gy'] = None
    elif t < 11.3:
        p.update(x=1440, y=TOP_HIP, gy=None, mood='shock'); u = t - 10.8
        p['rot'] = 0.12 * math.sin(u * 30) + 0.25 * prog(t, 10.8, 11.3)
        p.update(la1=-PI / 2 + 1.5 * math.sin(u * 25), ra1=PI / 2 + 1.5 * math.sin(u * 25 + 1))
    else:
        u = t - 11.3; p.update(x=1440 + 260 * u, y=TOP_HIP + 700 * u * u, rot=0.3 + 2.6 * u, gy=None); flail(p, t)
    if t >= 4.6: tb = (640, GY)
    return p, tb

TF = 11.85
def s_wrong(ctx, t, D):
    tt = t; mode = 'play'
    if t >= TF and t < 14.6: tt = TF; mode = 'freeze'
    elif t >= 14.6:
        u = eio(prog(t, 14.6, 17.3)); tt = lerp(TF, 6.0, u); mode = 'rewind'
    p, tb = ali_wrong(tt)
    ctx.save()
    cx = ramp(tt, [(0, 500), (2.6, 640), (4.6, 640), (6.0, LAD_X), (9.0, LAD_X), (10.8, 1400), (11.85, 1450)])
    cy = ramp(tt, [(6.0, 700), (9.0, 480), (11.3, 480), (11.85, 560)])
    camera(ctx, cx, cy, ramp(tt, [(0, 1.45), (6.0, 1.45), (9.0, 1.35), (11.85, 1.25)]))
    site(ctx, tt)
    platform(ctx, PX0, PX1, PLAT_Y); ladder(ctx, LAD_X, PLAT_Y - 60, GY)
    if tb:
        if tt < 4.6: toolbox(ctx, tb[0], tb[1] + 48)
        else: toolbox(ctx, *tb)
    draw_char(ctx, 'ali', p, tt)
    if 2.8 < tt < 4.4:
        bubble(ctx, 600 + 130, 470, 0.8 * pop(tt, 2.8, 0.4) * (1 - prog(tt, 4.1, 4.4)), ['clock'], tt)
    ctx.restore()
    if mode == 'freeze':
        u = prog(t, TF, TF + 0.25)
        col(ctx, '#FFFFFF', 0.6 * (1 - u)); ctx.paint()
        col(ctx, '#B00020', 0.28 * u); ctx.paint()
        big_mark(ctx, t, TF + 0.2, False, 760, 380)
        caption(ctx, 'No helmet. No harness.', t, TF + 0.6, WHT)
    if mode == 'rewind':
        col(ctx, '#2040A0', 0.22); ctx.paint()
        for y in range(0, H, 6):
            col(ctx, '#000000', 0.10); ctx.rectangle(0, y, W, 2); ctx.fill()
        ctx.save(); ctx.translate(140, 140); col(ctx, WHT, 0.9)
        for dx in (0, 46):
            ctx.move_to(dx + 46, -30); ctx.line_to(dx, 0); ctx.line_to(dx + 46, 30); ctx.close_path(); ctx.fill()
        ctx.restore()
        jy = 8 * math.sin(t * 50) if (int(t * 10) % 7 == 0) else 0
        col(ctx, WHT, 0.25); ctx.rectangle(0, 300 + (t * 900) % 700 + jy, W, 14); ctx.fill()

ANC = (1570, 300); BEAM_Y = 220; LR = 170
def s_right(ctx, t, D):
    ctx.save()
    z = ramp(t, [(0, 1.35), (5.2, 1.35), (8.6, 1.35), (13.0, 1.35), (14.0, 1.0)])
    cx = ramp(t, [(0, 520), (2.2, 800), (5.2, 800), (5.8, LAD_X), (8.6, LAD_X), (10.0, 1440), (13.0, 1480), (14.0, W / 2)])
    cy = ramp(t, [(5.8, 700), (8.6, 470), (11.4, 470), (12.2, 520), (13.0, 520), (14.0, H / 2)])
    camera(ctx, cx, cy, z)
    site(ctx, t)
    platform(ctx, PX0, PX1, PLAT_Y); ladder(ctx, LAD_X, PLAT_Y - 60, GY)
    anchor_rig(ctx, 1380, PLAT_Y, 1620, BEAM_Y, ANC[0], ANC[1])
    toolbox(ctx, 870, GY)
    # boss
    b = P0(x=-100); move(b, t, 0, 2.2, -100, 640)
    if 2.2 <= t < 4.2: b.update(ra1=1.5, ra2=0.0, rh='point', mood='calm')
    if t >= 13.4: thumbs(b); b['mood'] = 'happy'
    draw_char(ctx, 'boss', b, t)
    # ali
    a = P0(helmet=t >= 4.0, x=960, f=-1)
    if t >= 4.0: a['hdy'] = -420 * (1 - eob(prog(t, 4.0, 4.6), 1.2)) / S
    a['harness'] = t >= 4.9
    if 3.0 < t < 3.9: a['head'] = 0.15 * math.sin((t - 3.0) * 16)
    lan = None
    if t < 5.2: a['mood'] = 'calm' if t < 4.0 else 'happy'
    elif t < 5.8: a['f'] = 1; move(a, t, 5.2, 5.8, 960, LAD_X)
    elif t < 8.6:
        u = prog(t, 5.8, 8.6); a.update(x=LAD_X, y=lerp(hip_y(), TOP_HIP, u), gy=None); climb(a, u * 7 * PI)
    elif t < 10.0:
        move(a, t, 8.6, 10.0, LAD_X, 1462); a['y'] = TOP_HIP + (a['y'] - hip_y()); a['gy'] = None
    elif t < 10.9:
        a.update(x=1462, y=TOP_HIP, gy=None)
        sx, sy = to_world(a, 48, -112)
        ang = math.atan2(ANC[0] - sx, ANC[1] - sy)
        r = eoc(prog(t, 10.0, 10.4))
        a.update(ra1=lerp(0.12, ang, r), ra2=lerp(0.15, 0.1, r), look=6)
        if t > 10.5: lan = True
    elif t < 11.4:
        lan = True; a.update(x=1468, y=TOP_HIP, gy=None, mood='shock'); u = t - 10.9
        a['rot'] = 0.12 * math.sin(u * 30) + 0.2 * prog(t, 10.9, 11.4)
        a.update(la1=-PI / 2 + 1.5 * math.sin(u * 25), ra1=PI / 2 + 1.5 * math.sin(u * 25 + 1))
    else:
        lan = True; u = t - 11.4
        th0 = -0.18; th = th0 * math.cos(3.4 * max(0, u - 0.35)) * math.exp(-0.45 * max(0, u - 0.35))
        Lh = LR + S * 92
        px_, py_ = ANC[0] + Lh * math.sin(th), ANC[1] + Lh * math.cos(th)
        k = eio(prog(u, 0, 0.35))
        fx, fy = 1468 + 120 * u, TOP_HIP + 900 * u * u
        a.update(x=lerp(fx, px_, k), y=lerp(fy, py_, k), rot=lerp(0.4, -th, k), gy=None)
        if u < 0.9: flail(a, t)
        else:
            a.update(la1=-(PI - 0.35), la2=-0.2, ra1=PI - 0.35, ra2=0.2, ll1=-0.1 + 0.08 * math.sin(t * 4), rl1=0.12 + 0.08 * math.sin(t * 4 + 1), mood='worried')
        if t >= 13.0: thumbs(a); a['mood'] = 'happy'; a['ra1'] = 1.1
    if lan:
        hx_, hy_ = harness_world(a)
        col(ctx, '#222222'); ctx.set_line_width(7)
        mx = (hx_ + ANC[0]) / 2; my = max(hy_, ANC[1]) + (25 if t < 11.4 else 0)
        ctx.move_to(hx_, hy_); ctx.curve_to(mx, my, mx, my, ANC[0], ANC[1] + 8); ctx.stroke()
    draw_char(ctx, 'ali', a, t)
    if 2.3 < t < 4.4:
        bubble(ctx, 740, 470, 0.85 * pop(t, 2.3, 0.4) * (1 - prog(t, 4.1, 4.4)), ['helmet', 'harness'], t)
    burst(ctx, *to_world(a, 0, -70), t, 4.8, YEL, 12, 120)
    burst(ctx, ANC[0], ANC[1], t, 10.5, GRN, 10, 60)
    ctx.restore()
    big_mark(ctx, t, 13.3, True, 760, 380)
    caption(ctx, 'Clip on. Every time.', t, 13.7, YEL)

# ---- montage ----
def s_electric(ctx, t, D):
    ctx.save(); camera(ctx, 1020, 700, 1.3); site(ctx, t)
    # panel on stand
    pxl = 1180
    thick(ctx, pxl, GY, pxl, 700, 16, '#6B7C93')
    col(ctx, '#9FB0C2'); rrect(ctx, pxl - 100, 520, 200, 260, 14); ctx.fill()
    col(ctx, '#7F91A6'); rrect(ctx, pxl - 86, 534, 172, 232, 10); ctx.fill()
    ctx.save(); ctx.translate(pxl, 610); ctx.scale(0.8, 0.8); col(ctx, YEL); ctx.move_to(0, -52); ctx.line_to(52, 40); ctx.line_to(-52, 40); ctx.close_path(); ctx.fill(); icon(ctx, 'bolt', 0, 8, 0.5, DARK); ctx.restore()
    locked = t > 4.6
    if locked:
        s = pop(t, 4.6, 0.4); ctx.save(); ctx.translate(pxl + 40, 720); ctx.scale(s, s)
        col(ctx, '#C9D3DE'); ctx.set_line_width(8); ctx.arc(0, -14, 16, PI, 2 * PI); ctx.stroke()
        col(ctx, RED); rrect(ctx, -22, -16, 44, 38, 6); ctx.fill(); col(ctx, WHT); ctx.arc(0, 2, 5, 0, 2 * PI); ctx.fill()
        thick(ctx, 0, 22, 0, 46, 4, '#333333'); col(ctx, RED); rrect(ctx, -26, 46, 52, 64, 6); ctx.fill(); col(ctx, WHT); rrect(ctx, -18, 56, 36, 10, 3); ctx.fill(); ctx.restore()
    # leyla
    l = P0(x=-100); move(l, t, 0, 1.9, -100, 1010)
    zap = 2.3 <= t < 3.3
    if 1.9 <= t < 2.3: l.update(ra1=lerp(0.12, 1.55, eoc(prog(t, 1.9, 2.25))), ra2=0, look=6)
    if zap:
        u = t - 2.3; l.update(x=1010 - 110 * eoc(prog(t, 2.3, 2.7)) + 8 * math.sin(t * 90), rot=-0.15 * math.sin(t * 60) - 0.1, mood='shock',
                              la1=-2.4 + 0.4 * math.sin(t * 70), ra1=2.4 + 0.4 * math.sin(t * 66), la2=0.3, ra2=-0.3)
    if t >= 3.3:
        l.update(x=900, mood='worried' if t < 5.0 else 'happy')
        if t >= 5.0: thumbs(l)
    draw_char(ctx, 'leyla', l, t)
    if zap:
        col(ctx, WHT, 0.5 * (1 - prog(t, 2.3, 2.5))); ctx.paint()
        random.seed(int(t * 30))
        for k in range(7):
            x0, y0 = pxl - 90, 600 + random.uniform(-60, 80); pts = [(x0, y0)]
            for j in range(5): pts.append((pts[-1][0] - 40, pts[-1][1] + random.uniform(-35, 35)))
            col(ctx, '#FFF27A'); ctx.set_line_width(6); ctx.move_to(*pts[0])
            for q in pts[1:]: ctx.line_to(*q)
            ctx.stroke()
    # rauf walks in & locks
    r = P0(x=-120); move(r, t, 3.0, 4.4, -120, 1060)
    if t >= 4.4 and t < 4.9: r.update(ra1=1.6, ra2=-0.2)
    if t >= 4.9: r['mood'] = 'happy'
    draw_char(ctx, 'rauf', r, t)
    ctx.restore(); chip(ctx, 'ELECTRICAL SAFETY', t)
    big_mark(ctx, t, 5.2, True, 1560, 420)

def crate_pos(t):
    u = eio(prog(t, 0.6, 3.6)); x = lerp(1950, 1060, u); sw = 0.12 * math.sin(t * 2.5) * (1 - prog(t, 3.6, 5.0))
    return x, sw

def s_lifting(ctx, t, D):
    ctx.save(); camera(ctx, 860, 640, 1.2); site(ctx, t)
    x, sw = crate_pos(t)
    # danger zone on ground
    col(ctx, RED, 0.25); ctx.save(); ctx.translate(x, GY + 5); ctx.scale(1, 0.2); ctx.arc(0, 0, 200, 0, 2 * PI); ctx.restore(); ctx.fill()
    # crane rope from top
    rx0, ry0 = x, -10; L = 470 + 200 * eio(prog(t, 3.8, 5.2))
    cx, cy = rx0 + L * math.sin(sw), ry0 + L * math.cos(sw)
    thick(ctx, rx0, ry0, cx, cy, 5, '#333333')
    ctx.save(); ctx.translate(cx, cy); ctx.rotate(-sw)
    col(ctx, '#333333'); ctx.set_line_width(4); ctx.move_to(0, 0); ctx.line_to(-70, 60); ctx.move_to(0, 0); ctx.line_to(70, 60); ctx.stroke()
    col(ctx, '#C98A3E'); rrect(ctx, -110, 60, 220, 150, 8); ctx.fill(); col(ctx, '#A86E2C'); ctx.set_line_width(8)
    ctx.rectangle(-104, 66, 208, 138); ctx.stroke(); ctx.move_to(-104, 66); ctx.line_to(104, 204); ctx.stroke()
    ctx.restore()
    # boss with stop hand
    b = P0(x=330, f=1)
    if 1.6 <= t < 3.6:
        b.update(ra1=1.6, ra2=1.35, mood='worried')
        for k in range(3):
            u = ((t - 1.6) * 2 + k / 3) % 1
            col(ctx, YEL, 1 - u); ctx.set_line_width(6); ctx.arc(330 + 60, hip_y() - 175, 30 + 70 * u, -0.7, 0.7); ctx.stroke()
    if t >= 5.3: thumbs(b)
    draw_char(ctx, 'boss', b, t)
    # ali walks toward zone, stops, steps back
    a = P0(x=560)
    if t < 2.0: move(a, t, 0.2, 2.0, 560, 830)
    elif t < 2.8: a['x'] = 830; a['mood'] = 'shock'; a['f'] = 1
    elif t < 3.6:
        a['x'] = lerp(830, 660, eio(prog(t, 2.8, 3.6))); walk(a, (t - 2.8) * 6); a['f'] = 1; a['mood'] = 'worried'
    else:
        a['x'] = 660; a['mood'] = 'worried' if t < 5.0 else 'happy'
        if t >= 5.0: thumbs(a)
    draw_char(ctx, 'ali', a, t)
    if 2.0 <= t < 2.8:
        s = max(1e-3, pop(t, 2.0, 0.3)); ctx.save(); ctx.translate(830 + 60, 500); ctx.scale(s, s); text(ctx, '!', 0, 0, 120, RED, 'black'); ctx.restore()
    ctx.restore(); chip(ctx, 'LIFTING OPERATIONS', t)
    big_mark(ctx, t, 5.4, True, 1560, 330)

def s_fire(ctx, t, D):
    ctx.save(); camera(ctx, 900, 700, 1.3); site(ctx, t)
    bx = 1220
    # extinguisher on post
    thick(ctx, 760, GY, 760, 640, 12, '#6B7C93'); col(ctx, RED); rrect(ctx, 740, 620, 60, 20, 4); ctx.fill()
    has = t >= 2.3
    if not has:
        col(ctx, RED); rrect(ctx, 742, 650, 36, 90, 12); ctx.fill(); col(ctx, '#333333'); rrect(ctx, 752, 636, 16, 18, 3); ctx.fill()
    # bin
    col(ctx, '#5E6E80'); ctx.move_to(bx - 70, GY - 150); ctx.line_to(bx + 70, GY - 150); ctx.line_to(bx + 55, GY); ctx.line_to(bx - 55, GY); ctx.close_path(); ctx.fill()
    col(ctx, '#4A5868'); rrect(ctx, bx - 78, GY - 160, 156, 20, 6); ctx.fill()
    lvl = eoc(prog(t, 0, 1.4)) * (1 - eio(prog(t, 3.4, 4.8)))
    if lvl > 0.02:
        for k, (dx, c, sc) in enumerate(((0, RED, 1.0), (-30, ORA, 0.8), (28, ORA, 0.75), (0, YEL, 0.55))):
            h = 150 * lvl * sc * (1 + 0.15 * math.sin(t * 14 + k * 2))
            ctx.save(); ctx.translate(bx + dx, GY - 158); col(ctx, c)
            ctx.move_to(-40 * sc, 0); ctx.curve_to(-50 * sc, -h * 0.5, -10, -h * 0.7, 0, -h); ctx.curve_to(10, -h * 0.7, 50 * sc, -h * 0.5, 40 * sc, 0); ctx.close_path(); ctx.fill()
            ctx.restore()
    if t > 4.3:
        for k in range(5):
            u = ((t - 4.3) * 0.6 + k * 0.2) % 1
            col(ctx, '#9AA4AF', 0.5 * (1 - u)); ctx.arc(bx + 20 * math.sin(k * 3 + t), GY - 190 - 260 * u, 30 + 40 * u, 0, 2 * PI); ctx.fill()
    r = P0(x=520, f=1)
    if t < 1.2: r['mood'] = 'calm'
    elif t < 2.3: move(r, t, 1.2, 2.3, 520, 700, 38); r['mood'] = 'shock'
    elif t < 3.0: move(r, t, 2.3, 3.0, 700, 930, 38); r['mood'] = 'worried'
    else: r.update(x=930, mood='worried' if t < 4.6 else 'happy')
    if has: r.update(ra1=1.3, ra2=0.2)
    if t >= 5.0: r.update(la1=-1.35, la2=-1.45, lh='thumb')
    draw_char(ctx, 'rauf', r, t)
    if has:
        hx_, hy_ = hand_world(r, 1)
        col(ctx, RED); rrect(ctx, hx_ - 18, hy_ - 10, 36, 80, 12); ctx.fill(); col(ctx, '#333333'); rrect(ctx, hx_ - 8, hy_ - 24, 16, 16, 3); ctx.fill()
        thick(ctx, hx_ + 8, hy_ - 18, hx_ + 40, hy_ - 22, 7, '#333333')
        if 3.0 <= t < 4.8:
            random.seed(int(t * 60))
            for k in range(26):
                u = random.random(); x0, y0 = hx_ + 40, hy_ - 22
                xx = x0 + (bx - x0) * u + random.uniform(-10, 10) * u * 4; yy = y0 + (GY - 200 - y0) * u + random.uniform(-14, 14) * u * 4
                col(ctx, WHT, 0.85); ctx.arc(xx, yy, 6 + 16 * u, 0, 2 * PI); ctx.fill()
    if 1.0 <= t < 2.3:
        s = max(1e-3, pop(t, 1.0, 0.3)); ctx.save(); ctx.translate(520 + 60, 460); ctx.scale(s, s); text(ctx, '!', 0, 0, 120, RED, 'black'); ctx.restore()
    ctx.restore(); chip(ctx, 'FIRE SAFETY', t)
    big_mark(ctx, t, 5.1, True, 1560, 330)

def s_trip(ctx, t, D):
    fixed = t >= 3.7
    ctx.save(); camera(ctx, 900, 720, 1.3); site(ctx, t)
    if not fixed:
        col(ctx, '#222222'); ctx.set_line_width(9); ctx.move_to(600, GY + 30)
        for i in range(9): ctx.curve_to(640 + i * 80, GY - 20, 660 + i * 80, GY + 50, 700 + i * 80, GY + 20)
        ctx.stroke()
    else:
        ctx.save(); ctx.translate(1560, GY - 60); col(ctx, '#E0A800'); ctx.arc(0, 0, 60, 0, 2 * PI); ctx.fill(); col(ctx, '#222222'); ctx.set_line_width(14)
        ctx.arc(0, 0, 40, 0, 2 * PI); ctx.stroke(); col(ctx, '#7A5A00'); ctx.arc(0, 0, 14, 0, 2 * PI); ctx.fill(); ctx.restore()
        a = P0(x=1440, f=-1); thumbs(a); draw_char(ctx, 'ali', a, t)
    l = P0(x=-100)
    box_hold = True; box_pos = None
    if not fixed:
        if t < 2.0:
            move(l, t, 0, 2.0, -100, 760, 44)
        else:
            u = t - 2.0; k = eoc(prog(t, 2.0, 2.45))
            l.update(x=760 + 120 * k, y=lerp(hip_y(), GY - 40, k), rot=1.5 * k, gy=GY, mood='shock' if t < 2.6 else 'dizzy',
                     ll1=0.6 * k, rl1=0.4 * k, ll2=0, rl2=0, la1=lerp(0.5, 2.6, k), ra1=lerp(-0.5, 2.9, k), la2=0.1, ra2=0.1)
            box_hold = False
            bk = eoc(prog(t, 2.0, 2.6)); box_pos = (900 + 300 * bk, lerp(620, GY - 40, bk) - 120 * math.sin(PI * bk), 2.5 * bk)
        if box_hold: l.update(la1=0.55, la2=1.0, ra1=-0.55, ra2=-1.0)
    else:
        move(l, t, 3.7, 6.5, -100, 1250, 44); l.update(la1=0.55, la2=1.0, ra1=-0.55, ra2=-1.0)
    draw_char(ctx, 'leyla', l, t)
    if box_hold:
        bx, by = to_world(l, 0, -70)
        ctx.save(); ctx.translate(bx + 10 * l['f'], by); col(ctx, '#C98A3E'); rrect(ctx, -70, -50, 140, 100, 6); ctx.fill()
        col(ctx, '#A86E2C'); ctx.rectangle(-70, -8, 140, 14); ctx.fill(); ctx.restore()
    elif box_pos:
        ctx.save(); ctx.translate(box_pos[0], box_pos[1]); ctx.rotate(box_pos[2]); col(ctx, '#C98A3E'); rrect(ctx, -70, -50, 140, 100, 6); ctx.fill()
        col(ctx, '#A86E2C'); ctx.rectangle(-70, -8, 140, 14); ctx.fill(); ctx.restore()
    if not fixed and t > 2.6:
        hx_, hy_ = to_world(l, 0, -184); stars(ctx, hx_, hy_ - 20, t)
    ctx.restore(); chip(ctx, 'SLIPS & TRIPS', t)
    if 3.55 <= t < 3.85: col(ctx, WHT, 1 - abs(t - 3.7) / 0.15); ctx.paint()
    if fixed: big_mark(ctx, t, 4.6, True, 1560, 330)

def s_intro(ctx, t, D):
    background(ctx, t)
    p = eoc(prog(t, 0.1, 0.8))
    stripes(ctx, lerp(-W, 0, p), 60, W, 30, offset=t * 120)
    stripes(ctx, lerp(W, 0, p), H - 90, W, 30, offset=-t * 120)
    from anim_en_logo import logo2
    sc = pop(t, 0.3, 0.6)
    if sc > 0: logo2(ctx, W / 2, 250, sc, t)
    a = eoc(prog(t, 0.9, 1.4))
    text(ctx, 'Workplace safety — in cartoons', W / 2, 380, 52, WHT, 'semi', alpha=a)
    g = 930
    for i, (nm, x1, t0) in enumerate((('boss', 560, 1.0), ('leyla', 840, 1.3), ('ali', 1100, 1.6), ('rauf', 1370, 1.9))):
        q = P0(x=-150, gy=g, y=hip_y(g))
        move(q, t, t0, t0 + 1.8, -150 - i * 60, x1, 46)
        if t > t0 + 2.1: wave(q, t + i); q['f'] = 1
        draw_char(ctx, nm, q, t)

def s_team(ctx, t, D):
    background(ctx, t, glow=GRN)
    g = 860
    col(ctx, '#1C2B40'); ctx.rectangle(0, g, W, H - g); ctx.fill(); col(ctx, '#2A3D57'); ctx.rectangle(0, g, W, 8); ctx.fill()
    for i, nm in enumerate(('leyla', 'boss', 'ali', 'rauf')):
        jt = 0.3 + i * 0.25; k = eob(prog(t, jt, jt + 0.5), 1.6)
        if k <= 0: continue
        x = 480 + i * 320
        q = P0(x=x, gy=g, y=hip_y(g) - 260 * (1 - k))
        if t > 2.5: q['y'] -= 22 * abs(math.sin((t - 2.5) * 5 + i))
        if t > 2.5 and i % 2 == 0: wave(q, t + i)
        elif t > 2.5: thumbs(q)
        draw_char(ctx, nm, q, t)
    for i, (code, c) in enumerate((('EN', GRN), ('AZ', BLUE), ('RU', RED))):
        s = pop(t, 1.6 + i * 0.2, 0.45)
        if s <= 0: continue
        ctx.save(); ctx.translate(W / 2 + (i - 1) * 260, 200); ctx.scale(s, s)
        col(ctx, c); rrect(ctx, -110, -55, 220, 110, 55); ctx.fill(); text(ctx, code, 0, 0, 64, WHT, 'black'); ctx.restore()

def s_outro(ctx, t, D):
    background(ctx, t)
    p = eoc(prog(t, 0.2, 0.8))
    stripes(ctx, lerp(-W, 0, p), 60, W, 30, offset=t * 120)
    stripes(ctx, lerp(W, 0, p), H - 90, W, 30, offset=-t * 120)
    from anim_en_logo import logo2
    sc = pop(t, 0.3, 0.6)
    if sc > 0: logo2(ctx, W / 2, 230, sc, t)
    a = eoc(prog(t, 0.8, 1.3))
    text(ctx, 'Safety is simple — when it\'s clear.', W / 2, 360, 54, WHT, 'black', alpha=a)
    b = pop(t, 1.4, 0.5)
    if b > 0:
        pul = 1 + 0.04 * math.sin(t * 6); ctx.save(); ctx.translate(W / 2, 500); ctx.scale(b * pul, b * pul)
        col(ctx, RED); rrect(ctx, -280, -55, 560, 110, 55); ctx.fill(); icon(ctx, 'bell', -190, -4, 0.7, WHT); text(ctx, 'Subscribe', 40, 0, 54, WHT, 'black'); ctx.restore()
    g = 980
    for i, nm in enumerate(('boss', 'leyla', 'ali', 'rauf')):
        q = P0(x=[330, 650, 1270, 1590][i], gy=g, y=hip_y(g), f=1 if i < 2 else -1)
        wave(q, t + i * 0.7) if (i % 2 == 0) else thumbs(q)
        draw_char(ctx, nm, q, t)

SC = [(s_intro, 5.0), (s_wrong, 18.0), (s_right, 17.0), (s_electric, 6.5), (s_lifting, 6.5), (s_fire, 6.5),
      (s_trip, 6.5), (s_team, 5.0), (s_outro, 5.5)]

def frame(idx, t):
    fn, D = SC[idx]
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); ctx = cairo.Context(surf)
    fo = cairo.FontOptions(); fo.set_antialias(cairo.ANTIALIAS_GRAY); fo.set_hint_style(cairo.HINT_STYLE_NONE); ctx.set_font_options(fo)
    fn(ctx, t, D)
    if idx > 0 and t < TR: wipe(ctx, t / TR, 'out')
    if idx < len(SC) - 1 and t > D - TR: wipe(ctx, (t - (D - TR)) / TR, 'in')
    if idx == len(SC) - 1 and t > D - 0.6: col(ctx, '#000000', prog(t, D - 0.6, D)); ctx.paint()
    if idx == 0 and t < 0.3: col(ctx, '#000000', 1 - prog(t, 0, 0.3)); ctx.paint()
    return surf

def render(idx):
    fn, D = SC[idx]; n = int(round(D * FPS)); out = f'st{idx}.mp4'; tmp = out + '.part.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for f in range(n): p.stdin.write(bytes(frame(idx, f / FPS).get_data()))
    p.stdin.close()
    if p.wait() == 0: os.replace(tmp, out)

if __name__ == '__main__':
    if sys.argv[1] == 'still':
        frame(int(sys.argv[2]), float(sys.argv[3])).write_to_png(sys.argv[4])
    else:
        for i in map(int, sys.argv[2:]): render(i)
