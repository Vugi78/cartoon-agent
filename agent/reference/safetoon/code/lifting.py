import cairo, math, sys, os, subprocess, random
from anim import (W, H, FPS, TR, hx, col, rrect, text, text_w, clamp, prog, eoc, eio, eob, lerp, icon, wipe,
                  YEL, ORA, GRN, RED, WHT, BLUE, DARK, FONTS, stripes)
import story as SY
from story import P0, walk, move, to_world, seg, hand_world, thick, thumbs, wave, stars, burst, PI, FOOT, ramp
import explainer as E
from explainer import OUT, otext, title, sbubble, sunburst, ostroke, char, draw_char, outlined, cloud, zzz

S = 0.8; GY = 900
def hip_y(gy=GY, s=S): return gy - s * FOOT

SY.APP['nika'] = dict(vest='#2EC4B6', shirt='#F4F4F4', pants='#4A4E69', skin='#E9B48A', hair='#1E1E1E', style='long', hc=WHT, glasses=True)
SY.APP['sam'] = dict(vest='#F7E733', shirt='#B5179E', pants='#264653', skin='#D9A066', hair='#111111', style='short', hc='#FF8C1A')

def cam(ctx, cx, cy, z):
    ctx.translate(W / 2, H / 2); ctx.scale(max(z, 1e-3), max(z, 1e-3)); ctx.translate(-cx, -cy)

def ch(ctx, name, p, t): char(ctx, name, p, t)

# ================= ENVIRONMENT =================
random.seed(21)
CLOUDS = [(random.uniform(-600, 2600), random.uniform(-500, 150), random.uniform(0.8, 1.5), random.uniform(8, 20)) for _ in range(9)]
BLD = [(x, random.uniform(250, 520), random.uniform(120, 200), random.choice(['#9AD1F5', '#A5C8FF', '#B8E1FF', '#9FD8E8'])) for x in range(-700, 2800, 210)]

def site_bg(ctx, t, wind=0.0, mud=None, dark=False):
    g = cairo.LinearGradient(0, -800, 0, 800)
    g.add_color_stop_rgba(0, *hx('#3FA9F5' if not dark else '#5C7A99')); g.add_color_stop_rgba(1, *hx('#CDEFFF' if not dark else '#AFC3D3'))
    ctx.set_source(g); ctx.rectangle(-1200, -1200, 4800, 2100); ctx.fill()
    if not dark:
        ctx.new_path(); ctx.arc(2050, -280, 90, 0, 2 * PI); ostroke(ctx, '#FFD43B', 10)
    for (x, y, sc, sp) in CLOUDS:
        E.cloud(ctx, (x + t * sp * (1 + 6 * wind)) % 3600 - 900, y, sc, WHT if not dark else '#DDE6EE')
    for (x, h, w, c) in BLD:
        ctx.new_path(); ctx.rectangle(x, 800 - h, w, h); ostroke(ctx, c, 7)
        col(ctx, WHT, 0.55)
        for wy in range(int(800 - h + 25), 780, 46):
            for wx in range(int(x + 18), int(x + w - 20), 34): ctx.rectangle(wx, wy, 16, 22); ctx.fill()
    ctx.new_path(); ctx.rectangle(-1200, 800, 4800, 600); ostroke(ctx, '#F2D49B', 9)
    col(ctx, '#E5BF7A')
    for i in range(40):
        x = -1100 + (i * 157) % 4600; ctx.save(); ctx.translate(x, 940 + (i % 4) * 45); ctx.scale(1, 0.28); ctx.arc(0, 0, 28, 0, 2 * PI); ctx.restore(); ctx.fill()
    if mud:
        x0, x1 = mud
        ctx.save(); ctx.translate((x0 + x1) / 2, GY + 6); ctx.scale(1, 0.22); ctx.new_path(); ctx.arc(0, 0, (x1 - x0) / 2, 0, 2 * PI); ctx.restore()
        ostroke(ctx, '#8B5A2B', 7)
        col(ctx, '#6E4520')
        for k in range(5): ctx.arc(x0 + 30 + k * (x1 - x0 - 60) / 4, GY + 4 + 6 * math.sin(k), 8, 0, 2 * PI); ctx.fill()

def tree(ctx, x, gy, bend=0.0, t=0):
    b = bend * (1 + 0.25 * math.sin(t * 7 + x))
    ctx.new_path(); ctx.move_to(x - 14, gy); ctx.curve_to(x - 10, gy - 120, x + b * 40, gy - 180, x + b * 80, gy - 230)
    ctx.line_to(x + b * 80 + 14, gy - 226); ctx.curve_to(x + b * 40 + 14, gy - 170, x + 14, gy - 110, x + 14, gy); ctx.close_path(); ostroke(ctx, '#8A5A3C', 7)
    for dx, dy, r in ((0, -250, 80), (-55, -210, 60), (55, -215, 62), (0, -300, 60)):
        ctx.new_path(); ctx.arc(x + dx + b * (110 + (-dy - 200) * 0.6), gy + dy, r, 0, 2 * PI); ostroke(ctx, '#5CC14A', 7)

def cone(ctx, x, y=GY, s=1.0):
    ctx.save(); ctx.translate(x, y); ctx.scale(max(s, 1e-3), max(s, 1e-3)); E.cone(ctx, 0, 0); ctx.restore()

def barrier(ctx, x0, x1, gy=GY, k=1.0):
    if k <= 0.01: return
    n = max(1, int((x1 - x0) / 220))
    for i in range(n):
        xa = x0 + (x1 - x0) * i / n; xb = x0 + (x1 - x0) * (i + 1) / n
        s = eob(clamp(k * n - i), 1.6)
        if s <= 0.01: continue
        ctx.save(); ctx.translate((xa + xb) / 2, gy); ctx.scale(max(s, 1e-3), max(s, 1e-3)); w = xb - xa - 16
        for px in (-w / 2, w / 2):
            ctx.new_path(); rrect(ctx, px - 7, -110, 14, 110, 4); ostroke(ctx, '#EDEDED', 5)
            ctx.new_path(); rrect(ctx, px - 22, -6, 44, 12, 4); ostroke(ctx, '#333333', 5)
        ctx.new_path(); rrect(ctx, -w / 2, -100, w, 30, 6); ostroke(ctx, WHT, 6)
        ctx.save(); rrect(ctx, -w / 2, -100, w, 30, 6); ctx.clip(); col(ctx, RED)
        for sx in range(int(-w / 2) - 40, int(w / 2) + 40, 44):
            ctx.move_to(sx, -70); ctx.line_to(sx + 22, -70); ctx.line_to(sx + 52, -100); ctx.line_to(sx + 30, -100); ctx.close_path(); ctx.fill()
        ctx.restore(); ctx.restore()

def sign(ctx, x, gy=GY, k=1.0, kind='load'):
    if k <= 0.01: return
    ctx.save(); ctx.translate(x, gy); ctx.scale(max(k, 1e-3), max(k, 1e-3))
    ctx.new_path(); rrect(ctx, -6, -190, 12, 190, 4); ostroke(ctx, '#9AA7B8', 5)
    ctx.new_path(); ctx.move_to(0, -300); ctx.line_to(66, -184); ctx.line_to(-66, -184); ctx.close_path(); ostroke(ctx, YEL, 8)
    col(ctx, OUT)
    if kind == 'load':
        ctx.rectangle(-22, -262, 44, 22); ctx.fill(); ctx.set_line_width(4); ctx.move_to(0, -282); ctx.line_to(0, -262); ctx.stroke()
        ctx.arc(0, -212, 9, 0, 2 * PI); ctx.fill(); ctx.rectangle(-5, -204, 10, 16); ctx.fill()
    else:
        icon(ctx, 'bolt', 0, -226, 0.5, OUT)
    ctx.restore()

def scaffold(ctx, x, gy, w=240, h=420, rot=0.0, drop=0.0):
    ctx.save(); ctx.translate(x, gy); ctx.rotate(rot)
    for px in (0, w): thick(ctx, px, 0, px, -h, 18, OUT); thick(ctx, px, 0, px, -h, 10, '#9AA7B8')
    for k in range(3):
        y = -h * (k + 1) / 3
        thick(ctx, 0, y + h / 3, w, y, 12, OUT); thick(ctx, 0, y + h / 3, w, y, 6, '#B8C2CF')
    for k in range(3):
        y = -h * (k + 1) / 3; yy = y + (drop * (k + 1) * 90 if drop else 0); rr = drop * (0.6 + k * 0.4)
        ctx.save(); ctx.translate(w / 2, yy); ctx.rotate(rr); ctx.new_path(); rrect(ctx, -w / 2 - 20, -12, w + 40, 24, 5); ostroke(ctx, '#C98A3E', 6); ctx.restore()
    ctx.restore()

def power_lines(ctx, t, x0=1500, x1=2500, spark=0.0):
    for px in (x0, x1):
        ctx.new_path(); rrect(ctx, px - 16, -260, 32, GY + 260, 8); ostroke(ctx, '#8A5A3C', 7)
        ctx.new_path(); rrect(ctx, px - 110, -250, 220, 22, 6); ostroke(ctx, '#7D8DA3', 6)
        for ix in (-90, 0, 90): ctx.new_path(); ctx.arc(px + ix, -258, 9, 0, 2 * PI); ostroke(ctx, '#D9E4EE', 4)
    for k, ix in enumerate((-90, 0, 90)):
        ctx.new_path(); ctx.move_to(x0 + ix, -258)
        ctx.curve_to(x0 + ix + 250, -150, x1 + ix - 250, -150, x1 + ix, -258)
        col(ctx, OUT); ctx.set_line_width(7); ctx.stroke()
        ctx.move_to(x0 + ix, -258); ctx.line_to(x0 + ix - 600, -170 + k * 6); ctx.stroke()

def anemometer(ctx, x, y, t, spd):
    thick(ctx, x, y, x, y - 40, 6, OUT)
    ang = t * spd * 3
    for k in range(3):
        a = ang + k * 2 * PI / 3
        thick(ctx, x, y - 40, x + 26 * math.cos(a), y - 40 + 8 * math.sin(a), 4, OUT)
        ctx.new_path(); ctx.arc(x + 30 * math.cos(a), y - 40 + 9 * math.sin(a), 7, 0, 2 * PI); ostroke(ctx, RED, 3)

def wind_lines(ctx, t, k):
    if k <= 0: return
    random.seed(5)
    for i in range(14):
        y = random.uniform(-400, 800); x = (random.uniform(0, 3000) + t * 1400) % 3400 - 900
        col(ctx, WHT, 0.65 * k); ctx.set_line_width(6); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(x, y); ctx.curve_to(x + 80, y - 20, x + 160, y + 20, x + 240, y); ctx.stroke()

def timber(ctx, x, y, w=120, h=26):
    ctx.new_path(); rrect(ctx, x - w / 2, y - h, w, h, 5); ostroke(ctx, '#C98A3E', 6)
    thick(ctx, x - w / 2 + 12, y - h / 2, x + w / 2 - 12, y - h / 2, 3, '#A86E2C')

# ================= CRANE =================
CS = 1.2
def crane_xf(cr):
    """returns function local->world"""
    x, ext = cr['x'], cr.get('ext', 1.0)
    pv = cr.get('piv', 'front'); tilt = cr.get('tilt', 0.0); sink = cr.get('sink', 0.0)
    pad_front = (300 + 160 * ext, 0); pad_rear = (-300 - 160 * ext, 0)
    px, py = pad_front if pv == 'front' else pad_rear
    def f(lx, ly):
        dx, dy = lx - px, ly - py
        c, s = math.cos(tilt), math.sin(tilt)
        rx, ry = px + dx * c - dy * s, py + dx * s + dy * c
        return x + rx * CS, GY + (ry + sink) * CS
    return f

def crane_tip(cr):
    a = cr['a']; L = cr['L']
    return crane_xf(cr)(80 + L * math.cos(a), -300 - L * math.sin(a))

def hook_pos(cr, ld=None):
    tx, ty = crane_tip(cr); r = cr['rope']; sw = cr.get('sw', 0.0)
    return tx + r * math.sin(sw), ty + r * math.cos(sw)

def draw_crane(ctx, cr, t):
    x, ext = cr['x'], cr.get('ext', 1.0); pads = cr.get('pads', True)
    tilt = cr.get('tilt', 0.0); sink = cr.get('sink', 0.0)
    pv = cr.get('piv', 'front')
    pad_front = (300 + 160 * ext, 0); pad_rear = (-300 - 160 * ext, 0)
    px, py = pad_front if pv == 'front' else pad_rear
    ctx.save(); ctx.translate(x, GY + sink * CS); ctx.scale(max(CS, 1e-3), max(CS, 1e-3))
    ctx.translate(px, py); ctx.rotate(tilt); ctx.translate(-px, -py)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    # outriggers (behind)
    for side in (-1, 1):
        bx = side * 270; ex_ = side * (300 + 160 * ext)
        ctx.new_path(); rrect(ctx, min(bx, ex_) - 10, -150, abs(ex_ - bx) + 20, 34, 6); ostroke(ctx, '#2F3A48', 6)
        jl = cr.get('jack_extra', {}).get(side, 0)
        ctx.new_path(); rrect(ctx, ex_ - 14, -128, 28, 120 + jl, 6); ostroke(ctx, '#6B7C93', 6)
        if pads: ctx.new_path(); rrect(ctx, ex_ - 55, -12 + jl, 110, 16, 4); ostroke(ctx, '#C98A3E', 5)
        else: ctx.new_path(); rrect(ctx, ex_ - 22, -12 + jl, 44, 14, 4); ostroke(ctx, '#333333', 5)
    # chassis
    ctx.new_path(); rrect(ctx, -320, -170, 640, 80, 14); ostroke(ctx, '#3D4756', 8)
    for wx in (-230, -120, 120, 230):
        ctx.new_path(); ctx.arc(wx, -50, 50, 0, 2 * PI); ostroke(ctx, '#222831', 7)
        ctx.new_path(); ctx.arc(wx, -50, 24, 0, 2 * PI); ostroke(ctx, '#AEB8C4', 5)
        col(ctx, OUT)
        for k in range(5):
            a = k * 2 * PI / 5 + t * 0.0; ctx.arc(wx + 13 * math.cos(a), -50 + 13 * math.sin(a), 3, 0, 2 * PI); ctx.fill()
    ctx.new_path(); rrect(ctx, -320, -200, 640, 40, 10); ostroke(ctx, '#FFC21A', 8)
    stripes_l(ctx, -310, -196, 120, 16); stripes_l(ctx, 190, -196, 120, 16)
    # truck cab
    ctx.new_path(); ctx.move_to(-320, -170); ctx.line_to(-320, -330); ctx.line_to(-230, -330); ctx.line_to(-190, -260); ctx.line_to(-190, -170); ctx.close_path(); ostroke(ctx, '#FFC21A', 8)
    ctx.new_path(); ctx.move_to(-305, -315); ctx.line_to(-240, -315); ctx.line_to(-210, -265); ctx.line_to(-305, -265); ctx.close_path(); ostroke(ctx, '#9BE3FF', 5)
    col(ctx, WHT, 0.6); ctx.move_to(-295, -310); ctx.line_to(-280, -310); ctx.line_to(-295, -285); ctx.close_path(); ctx.fill()
    # superstructure
    ctx.new_path(); rrect(ctx, -40, -235, 220, 40, 8); ostroke(ctx, '#3D4756', 7)
    ctx.new_path(); rrect(ctx, -170, -330, 340, 100, 16); ostroke(ctx, '#FFC21A', 8)
    ctx.new_path(); rrect(ctx, -200, -320, 90, 86, 10); ostroke(ctx, '#4A5568', 7)
    for k in range(3): thick(ctx, -192, -300 + k * 24, -118, -300 + k * 24, 5, '#2D3748')
    # operator cab
    ctx.new_path(); rrect(ctx, 90, -410, 130, 150, 16); ostroke(ctx, '#FFC21A', 8)
    ctx.save(); rrect(ctx, 104, -396, 102, 80, 10); ctx.clip(); col(ctx, '#B9ECFF'); ctx.paint()
    op = P0(x=150, y=-300 + 4 * math.sin(t * 2), s=0.42, gy=None, mood=cr.get('op_mood', 'happy'), f=1)
    op.update(cr.get('op_pose', {}))
    draw_char(ctx, 'rauf', op, t)
    col(ctx, WHT, 0.35); ctx.move_to(110, -392); ctx.line_to(140, -392); ctx.line_to(110, -340); ctx.close_path(); ctx.fill()
    ctx.restore()
    ctx.new_path(); rrect(ctx, 104, -396, 102, 80, 10); col(ctx, OUT); ctx.set_line_width(6); ctx.stroke()
    # warning beacon
    on = cr.get('warn') and (int(t * 6) % 2 == 0)
    ctx.new_path(); rrect(ctx, 140, -436, 30, 26, 6); ostroke(ctx, '#FF3B3B' if on else '#FF9F9F', 5)
    if on:
        rg = cairo.RadialGradient(155, -424, 0, 155, -424, 120); rg.add_color_stop_rgba(0, 1, 0.2, 0.2, 0.6); rg.add_color_stop_rgba(1, 1, 0.2, 0.2, 0)
        ctx.set_source(rg); ctx.arc(155, -424, 120, 0, 2 * PI); ctx.fill()
    # boom
    a = cr['a']; L = cr['L']; bx, by = 80, -300
    ca, sa = math.cos(a), -math.sin(a)
    # luffing cylinder
    lx, ly = bx + 0.32 * L * ca, by + 0.32 * L * sa
    thick(ctx, 30, -250, lx, ly, 34, OUT); thick(ctx, 30, -250, lx, ly, 24, '#AEB8C4')
    thick(ctx, 30, -250, (30 + lx) / 2, (-250 + ly) / 2, 30, OUT); thick(ctx, 30, -250, (30 + lx) / 2, (-250 + ly) / 2, 20, '#5A6676')
    secs = [(0.0, 0.46, 52, '#FFC21A'), (0.42, 0.76, 42, '#FFD24D'), (0.72, 1.0, 32, '#FFDF7A')]
    for (s0, s1, w, c) in secs:
        x0, y0 = bx + s0 * L * ca, by + s0 * L * sa; x1, y1 = bx + s1 * L * ca, by + s1 * L * sa
        ctx.save(); ctx.translate(x0, y0); ctx.rotate(-a)
        ctx.new_path(); rrect(ctx, -10, -w / 2, (s1 - s0) * L + 20, w, 8); ostroke(ctx, c, 7)
        col(ctx, OUT, 0.25)
        for k in range(int((s1 - s0) * L / 60)): ctx.rectangle(20 + k * 60, -w / 2 + 6, 26, 5); ctx.fill()
        ctx.restore()
    ctx.new_path(); ctx.arc(bx, by, 26, 0, 2 * PI); ostroke(ctx, '#3D4756', 6)
    tx, ty = bx + L * ca, by + L * sa
    ctx.new_path(); ctx.arc(tx, ty, 26, 0, 2 * PI); ostroke(ctx, '#3D4756', 6)
    ctx.new_path(); ctx.arc(tx, ty, 9, 0, 2 * PI); ostroke(ctx, '#AEB8C4', 3)
    if cr.get('anemo') is not None: anemometer(ctx, tx - 10, ty - 22, t, cr['anemo'])
    ctx.restore()

def stripes_l(ctx, x, y, w, h):
    ctx.save(); rrect(ctx, x, y, w, h, 4); ctx.clip(); col(ctx, YEL); ctx.paint(); col(ctx, OUT)
    for k in range(-2, int(w / 20) + 2):
        xx = x + k * 20; ctx.move_to(xx, y + h); ctx.line_to(xx + 10, y + h); ctx.line_to(xx + 10 + h, y); ctx.line_to(xx + h, y); ctx.close_path(); ctx.fill()
    ctx.restore()

def draw_rope_hook(ctx, cr, t, latch=True):
    tx, ty = crane_tip(cr); hx_, hy_ = hook_pos(cr)
    for o in (-6, 6): thick(ctx, tx + o, ty, hx_ + o, hy_, 4, '#2D3748')
    sw = cr.get('sw', 0.0)
    ctx.save(); ctx.translate(hx_, hy_); ctx.rotate(-sw)
    ctx.new_path(); rrect(ctx, -38, 0, 76, 84, 12); ostroke(ctx, '#FFC21A', 7)
    stripes_l(ctx, -30, 46, 60, 18)
    ctx.new_path(); ctx.arc(0, 26, 14, 0, 2 * PI); ostroke(ctx, '#AEB8C4', 4)
    thick(ctx, 0, 84, 0, 104, 14, OUT); thick(ctx, 0, 84, 0, 104, 7, '#AEB8C4')
    ctx.new_path(); ctx.arc(0, 128, 24, -0.5 * PI, 0.85 * PI); col(ctx, OUT); ctx.set_line_width(18); ctx.stroke()
    ctx.new_path(); ctx.arc(0, 128, 24, -0.5 * PI, 0.85 * PI); col(ctx, '#5A6676'); ctx.set_line_width(9); ctx.stroke()
    if latch: thick(ctx, -2, 106, -22, 140, 5, RED)
    ctx.restore()
    return seg(hx_, hy_, sw, 128)  # sling point approx

def sling_point(cr):
    hx_, hy_ = hook_pos(cr); sw = cr.get('sw', 0.0)
    return hx_ + 132 * math.sin(sw), hy_ + 132 * math.cos(sw)

LOADS = {'beam': (460, 56), 'block': (190, 170), 'crate': (240, 170), 'pipes': (420, 120)}
def load_center(cr, ld):
    sx, sy = sling_point(cr); sw = cr.get('sw', 0.0); d = ld.get('drop', 230)
    return sx + d * math.sin(sw), sy + d * math.cos(sw)

def draw_load(ctx, ld, cx, cy, rot, t):
    kind = ld['kind']; w, h = LOADS[kind]
    ctx.save(); ctx.translate(cx, cy); ctx.rotate(rot)
    if kind == 'beam':
        ctx.new_path(); rrect(ctx, -w / 2, -h / 2, w, 14, 3); ostroke(ctx, '#5C7EA8', 6)
        ctx.new_path(); rrect(ctx, -w / 2, h / 2 - 14, w, 14, 3); ostroke(ctx, '#5C7EA8', 6)
        ctx.new_path(); ctx.rectangle(-w / 2 + 4, -h / 2 + 12, w - 8, h - 24); ostroke(ctx, '#46658C', 5)
    elif kind == 'block':
        ctx.new_path(); rrect(ctx, -w / 2, -h / 2, w, h, 10); ostroke(ctx, '#B8BEC6', 7)
        col(ctx, '#9AA3AE')
        for (a_, b_, r_) in ((-40, -30, 10), (30, 20, 8), (-10, 45, 6), (50, -50, 7)): ctx.arc(a_, b_, r_, 0, 2 * PI); ctx.fill()
        ctx.new_path(); ctx.arc(0, -h / 2 - 6, 14, PI, 2 * PI); col(ctx, OUT); ctx.set_line_width(7); ctx.stroke()
    elif kind == 'crate':
        ctx.new_path(); rrect(ctx, -w / 2, -h / 2, w, h, 8); ostroke(ctx, '#D99A4E', 7)
        thick(ctx, -w / 2 + 10, -h / 2 + 10, w / 2 - 10, h / 2 - 10, 9, '#B57A33'); thick(ctx, -w / 2 + 10, 0, w / 2 - 10, 0, 6, '#B57A33')
    elif kind == 'pipes':
        for i in range(3):
            for j in range(2):
                ctx.new_path(); rrect(ctx, -w / 2, -h / 2 + j * 58 + 4, w, 54, 27); ostroke(ctx, '#7FB3D5' if (i + j) % 2 else '#6CA0C4', 5)
    if ld.get('label'):
        lab = ld['label']; lw = text_w(ctx, lab, 30, 'black') + 34
        ctx.new_path(); rrect(ctx, -lw / 2, -18, lw, 36, 10); ostroke(ctx, WHT if not ld.get('labc') else ld['labc'], 4)
        text(ctx, lab, 0, 0, 30, OUT, 'black')
    if ld.get('cog'):
        ctx.new_path(); ctx.arc(ld['cog'], 0, 18, 0, 2 * PI); ostroke(ctx, WHT, 4)
        col(ctx, OUT); ctx.move_to(ld['cog'], 0); ctx.arc(ld['cog'], 0, 18, -PI / 2, 0); ctx.close_path(); ctx.fill(); ctx.move_to(ld['cog'], 0); ctx.arc(ld['cog'], 0, 18, PI / 2, PI); ctx.close_path(); ctx.fill()
    ctx.restore()

def attach_pts(ld, cx, cy, rot):
    kind = ld['kind']; w, h = LOADS[kind]
    off = ld.get('att', (-w / 2 + 40, w / 2 - 40))
    if kind == 'block': off = (0, 0)
    pts = []
    for ox in off:
        lx, ly = ox, -h / 2
        pts.append((cx + lx * math.cos(rot) - ly * math.sin(rot), cy + lx * math.sin(rot) + ly * math.cos(rot)))
    return pts

def draw_lift(ctx, cr, ld, t, latch=True, frayed=False, snap=0.0):
    """rope, hook, slings, load. ld may contain 'free': (x,y,rot) for detached."""
    draw_rope_hook(ctx, cr, t, latch)
    if ld is None: return None
    sx, sy = sling_point(cr)
    if ld.get('free'):
        cx, cy, rot = ld['free']
    else:
        cx, cy = load_center(cr, ld); rot = ld.get('rot', 0.0)
        cx += ld.get('dx', 0)
    pts = attach_pts(ld, cx, cy, rot)
    if not ld.get('free') or ld.get('slings_on'):
        for i, (ax, ay) in enumerate(pts):
            c = ld.get('sling_c', '#8E44AD')
            if frayed and i == 1:
                if snap > 0:
                    mx, my = lerp(sx, ax, 0.5), lerp(sy, ay, 0.5)
                    thick(ctx, sx, sy, lerp(sx, ax, 0.45) + 20 * snap, lerp(sy, ay, 0.45) - 30 * snap, 16, OUT); thick(ctx, sx, sy, lerp(sx, ax, 0.45) + 20 * snap, lerp(sy, ay, 0.45) - 30 * snap, 9, c)
                    continue
            thick(ctx, sx, sy, ax, ay, 16, OUT); thick(ctx, sx, sy, ax, ay, 9, c)
            if frayed and i == 1:
                mx, my = lerp(sx, ax, 0.5), lerp(sy, ay, 0.5)
                ctx.new_path(); ctx.arc(mx, my, 16, 0, 2 * PI); col(ctx, RED, 0.5 + 0.3 * math.sin(t * 10)); ctx.set_line_width(5); ctx.stroke()
                for k in range(5): thick(ctx, mx, my, mx + 22 * math.cos(k * 1.3), my + 22 * math.sin(k * 1.3), 3, '#D7B6E8')
            ctx.new_path(); ctx.arc(ax, ay, 10, 0, 2 * PI); ostroke(ctx, '#AEB8C4', 4)
        if ld.get('tag'):
            ax, ay = pts[0]; tg = ld['tag']
            ctx.save(); ctx.translate(lerp(sx, ax, 0.55), lerp(sy, ay, 0.55)); ctx.rotate(0.3 + 0.1 * math.sin(t * 3))
            ctx.new_path(); rrect(ctx, -4, 0, 30, 40, 5); ostroke(ctx, GRN if tg == 'ok' else RED, 3); ctx.restore()
    draw_load(ctx, ld, cx, cy, rot, t)
    return (cx, cy, rot, pts)

def tagline(ctx, p_from, p_to, slack=40):
    (x0, y0), (x1, y1) = p_from, p_to
    mx, my = (x0 + x1) / 2, max(y0, y1) + slack
    ctx.new_path(); ctx.move_to(x0, y0); ctx.curve_to(mx, my, mx, my, x1, y1)
    col(ctx, OUT); ctx.set_line_width(9); ctx.stroke_preserve(); col(ctx, '#2EC4B6'); ctx.set_line_width(4); ctx.stroke()

def load_end(ld, info, side):
    cx, cy, rot, pts = info; w, h = LOADS[ld['kind']]
    lx = side * w / 2
    return cx + lx * math.cos(rot), cy + lx * math.sin(rot)

# ================= OVERLAYS / UI =================
def tagchip(ctx, ok, t, t0):
    a = eoc(prog(t, t0, t0 + 0.3))
    if a <= 0: return
    s = 'RIGHT WAY' if ok else 'WRONG WAY'; c = GRN if ok else RED
    w = text_w(ctx, s, 40, 'black') + 120
    ctx.save(); ctx.translate(60 - 300 * (1 - a), 60)
    ctx.new_path(); rrect(ctx, 0, 0, w, 80, 40); ostroke(ctx, c, 8)
    ctx.translate(46, 40); icon(ctx, 'check' if ok else 'x', 0, 0, 0.5, WHT)
    text(ctx, s, 34, 0, 40, WHT, 'black', 'l'); ctx.restore()

def mark(ctx, t, t0, ok, x=W / 2, y=400, s0=1.0):
    s = eob(prog(t, t0, t0 + 0.5), 1.8) * s0
    if s <= 0.01: return
    ctx.save(); ctx.translate(x, y); ctx.scale(max(s, 1e-3), max(s, 1e-3)); ctx.rotate(-0.1 if not ok else 0.08)
    ctx.new_path(); ctx.arc(0, 0, 105, 0, 2 * PI); ostroke(ctx, GRN if ok else RED, 14)
    icon(ctx, 'check' if ok else 'x', 0, 0, 1.6, WHT); ctx.restore()

def cap(ctx, s, t, t0, c=WHT, y=950, size=60, bg=None):
    k = eob(prog(t, t0, t0 + 0.45), 1.5)
    if k <= 0.01: return
    ctx.save(); ctx.translate(W / 2, y); ctx.scale(max(k, 1e-3), max(k, 1e-3))
    w = text_w(ctx, s, size, 'black') + 110
    ctx.new_path(); rrect(ctx, -w / 2, -size * 0.95, w, size * 1.9, size * 0.95); ostroke(ctx, bg or ('#1B2233'), 8)
    text(ctx, s, 0, 0, size, c, 'black'); ctx.restore()

def chips(ctx, items, t, t0, y0=620):
    for i, s in enumerate(items):
        k = eob(prog(t, t0 + i * 0.45, t0 + 0.45 + i * 0.45), 1.5)
        if k <= 0.01: continue
        w = text_w(ctx, s, 46, 'black') + 150
        ctx.save(); ctx.translate(W / 2, y0 + i * 112); ctx.scale(max(k, 1e-3), max(k, 1e-3))
        ctx.new_path(); rrect(ctx, -w / 2, -46, w, 92, 46); ostroke(ctx, WHT, 8)
        ctx.new_path(); ctx.arc(-w / 2 + 50, 0, 30, 0, 2 * PI); ostroke(ctx, GRN, 5); icon(ctx, 'check', -w / 2 + 50, 0, 0.42, WHT)
        text(ctx, s, 30, 0, 46, OUT, 'black'); ctx.restore()

def freeze_fx(ctx, t, tf):
    u = prog(t, tf, tf + 0.25)
    col(ctx, WHT, 0.7 * (1 - u)); ctx.paint(); col(ctx, '#C1121F', 0.25 * u); ctx.paint()
    rg = cairo.RadialGradient(W / 2, H / 2, 400, W / 2, H / 2, 1200); rg.add_color_stop_rgba(0, 0, 0, 0, 0); rg.add_color_stop_rgba(1, 0, 0, 0, 0.4 * u); ctx.set_source(rg); ctx.paint()

def dim(ctx, k):
    if k > 0: col(ctx, '#0B1626', 0.55 * k); ctx.paint()

def rule_card(ctx, t, n, ttl, ic, D=3.2):
    sunburst(ctx, t, '#FF8C42', '#FF9E5E')
    k = eob(prog(t, 0.1, 0.6), 1.8)
    if k > 0.01:
        ctx.save(); ctx.translate(W / 2, 330); ctx.scale(max(k, 1e-3), max(k, 1e-3)); ctx.rotate(0.04 * math.sin(t * 3))
        ctx.new_path(); ctx.arc(0, 0, 150, 0, 2 * PI); ostroke(ctx, WHT, 14)
        icon(ctx, ic, 0, 0, 1.9, OUT) if ic not in ('wind',) else None
        if ic == 'wind':
            for k2 in range(3): thick(ctx, -70, -40 + k2 * 40, 70 - k2 * 30, -40 + k2 * 40, 12, OUT)
        ctx.restore()
    title(ctx, f'RULE {n}', t, 0.35, 580, 64, fill=YEL)
    title(ctx, ttl, t, 0.6, 700, 92)

def bubble_icons(ctx, x, y, s, items, t):
    SY.bubble(ctx, x, y, s, items, t)

def panel(ctx, x, y, w, h, k, fn, ttl=None, c=WHT):
    if k <= 0.01: return
    ctx.save(); ctx.translate(x + w / 2, y + h / 2); ctx.scale(max(k, 1e-3), max(k, 1e-3)); ctx.translate(-w / 2, -h / 2)
    col(ctx, '#000000', 0.25); rrect(ctx, 10, 16, w, h, 34); ctx.fill()
    ctx.new_path(); rrect(ctx, 0, 0, w, h, 34); ostroke(ctx, c, 12)
    ctx.save(); rrect(ctx, 8, 8, w - 16, h - 16, 28); ctx.clip(); fn(ctx, w, h); ctx.restore()
    if ttl:
        tw = text_w(ctx, ttl, 40, 'black') + 70
        ctx.new_path(); rrect(ctx, w / 2 - tw / 2, -40, tw, 80, 40); ostroke(ctx, '#1B2233', 8); text(ctx, ttl, w / 2, 0, 40, YEL, 'black')
    ctx.restore()

def gauge(ctx, x, y, val, t, lab='LOAD', unit='%', vmax=150, red=100, sz=1.0):
    if sz <= 0.01: return
    ctx.save(); ctx.translate(x, y); ctx.scale(max(sz, 1e-3), max(sz, 1e-3))
    ctx.new_path(); rrect(ctx, -190, -150, 380, 330, 36); ostroke(ctx, '#1B2233', 10)
    for k in range(30):
        a0 = PI + k * PI / 30; a1 = a0 + PI / 30
        v = k / 30 * vmax; c = GRN if v < red * 0.85 else (YEL if v < red else RED)
        ctx.new_path(); ctx.arc(0, 40, 140, a0, a1); col(ctx, c); ctx.set_line_width(26); ctx.stroke()
    a = PI + clamp(val / vmax) * PI
    thick(ctx, 0, 40, 120 * math.cos(a), 40 + 120 * math.sin(a), 12, WHT)
    ctx.new_path(); ctx.arc(0, 40, 16, 0, 2 * PI); ostroke(ctx, WHT, 4)
    c = RED if val >= red else WHT
    text(ctx, f'{int(round(val))}{unit}', 0, 100, 50, c, 'black')
    text(ctx, lab, 0, 148, 26, '#AEB8C4', 'black')
    ctx.restore()

# ================= SCENES =================
def base_crane(**kw):
    cr = dict(x=430, a=math.radians(52), L=620, rope=380, ext=1.0, pads=True, tilt=0.0, sw=0.0, op_mood='happy')
    cr.update(kw); return cr

def s_title(ctx, t, D):
    sunburst(ctx, t, '#FFC93C', '#FFD866')
    ctx.save(); cam(ctx, 1250, 330, 0.62)
    cr = base_crane(a=math.radians(58), rope=300 + 60 * math.sin(t * 1.2), sw=0.06 * math.sin(t * 1.5))
    draw_crane(ctx, cr, t); draw_lift(ctx, cr, dict(kind='crate', drop=200, rot=0.05 * math.sin(t * 1.5)), t)
    ctx.restore()
    k = eob(prog(t, 0.3, 0.9), 1.6)
    if k > 0.01:
        ctx.save(); ctx.translate(1380, 180); ctx.scale(0.55 * k, 0.55 * k)
        fam, wt = FONTS['black']; ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL, wt); ctx.set_font_size(150)
        w1 = ctx.text_extents('Safe').x_advance; w2 = ctx.text_extents('Toon').x_advance; x0 = -(w1 + w2) / 2
        otext(ctx, 'Safe', x0, 0, 150, '#FF5A36', align='l', ol=14); otext(ctx, 'Toon', x0 + w1, 0, 150, WHT, align='l', ol=14); ctx.restore()
    k2 = eob(prog(t, 0.9, 1.5), 1.6)
    if k2 > 0.01:
        ctx.save(); ctx.translate(1380, 320); ctx.scale(max(k2, 1e-3), max(k2, 1e-3))
        ctx.new_path(); rrect(ctx, -170, -40, 340, 80, 40); ostroke(ctx, RED, 8); text(ctx, 'EPISODE 1', 0, 0, 40, WHT, 'black'); ctx.restore()
    k3 = eob(prog(t, 1.4, 1.9), 1.6)
    if k3 > 0.01: ctx.save(); ctx.translate(1380, 560); ctx.scale(max(k3, 1e-3), max(k3, 1e-3)); otext(ctx, 'LIFTING\nOPERATIONS', 0, 0, 120); ctx.restore()
    k4 = eob(prog(t, 2.4, 2.9), 1.6)
    if k4 > 0.01: ctx.save(); ctx.translate(1380, 790); ctx.scale(max(k4, 1e-3), max(k4, 1e-3)); otext(ctx, 'Rules, mistakes\n& best practice', 0, 0, 54, YEL); ctx.restore()

ROLES = [('boss', 'Lift Supervisor', 'in charge of the whole lift'), ('nika', 'Lift Planner', 'plans the lift on paper first'),
         ('rauf', 'Crane Operator', 'drives the crane'), ('leyla', 'Rigger', 'attaches the load safely'),
         ('ali', 'Signaller', 'the only one who gives signals'), ('sam', 'Sam', 'new on site… let\'s see')]
def s_team(ctx, t, D):
    ctx.save()
    pos = [1200, 1450, None, 1700, 1950, 2200]
    cx = ramp(t, [(0, 900), (2.0, 900), (4.5, 1325), (7.0, 760), (9.5, 1700), (12.0, 1950), (14.5, 2200), (16.5, 1500)])
    z = ramp(t, [(0, 0.9), (2.0, 1.3), (14.5, 1.3), (16.5, 0.75)])
    cy = ramp(t, [(0, 520), (2.0, 600), (4.5, 600), (7.0, 430), (9.5, 600), (14.5, 600), (16.5, 470)])
    cam(ctx, cx, cy, z)
    site_bg(ctx, t)
    cr = base_crane(rope=300, op_mood='happy', op_pose=dict(ra1=2.4, ra2=0.5 + 0.4 * math.sin(t * 9)) if 5.5 < t < 8 else {})
    draw_crane(ctx, cr, t); draw_lift(ctx, cr, None, t)
    cone(ctx, 1080); cone(ctx, 2380)
    for i, (nm, role, desc) in enumerate(ROLES):
        if nm == 'rauf': continue
        x = pos[i]; ti = 2.0 + i * 2.5
        q = P0(x=x, gy=GY, f=1 if x < 1500 else -1)
        if ti - 0.3 < t < ti + 2.2: (wave(q, t) if i % 2 == 0 else thumbs(q)); q['mood'] = 'laugh'
        if nm == 'sam' and t > ti: q.update(mood='happy', look=8)
        ch(ctx, nm, q, t)
    ctx.restore()
    for i, (nm, role, desc) in enumerate(ROLES):
        ti = 2.0 + i * 2.5
        k = eob(prog(t, ti + 0.2, ti + 0.6), 1.6) * (1 - eio(prog(t, ti + 2.2, ti + 2.5)))
        if k > 0.01:
            ctx.save(); ctx.translate(W / 2, 170); ctx.scale(max(k, 1e-3), max(k, 1e-3))
            otext(ctx, role, 0, 0, 84, YEL); otext(ctx, desc, 0, 95, 44, WHT); ctx.restore()
    title(ctx, 'Meet the lifting team', t, 0.2, 140, 76, t1=1.8)
    title(ctx, 'One team. One plan.', t, 16.6, 140, 76)

def s_why(ctx, t, D):
    ctx.save(); cam(ctx, 1000, 420, 0.82)
    site_bg(ctx, t)
    a = ramp(t, [(0, 52), (6, 60)]); rope = ramp(t, [(0, 640), (5, 300)])
    cr = base_crane(a=math.radians(a), rope=rope, sw=0.03 * math.sin(t * 1.4))
    draw_crane(ctx, cr, t)
    ld = dict(kind='beam', drop=200, rot=0.03 * math.sin(t * 1.4))
    info = draw_lift(ctx, cr, ld, t)
    # shadow + danger zone under load
    lx = info[0]
    k = eoc(prog(t, 4.5, 5.2))
    if k > 0:
        ctx.save(); ctx.translate(lx, GY + 10); ctx.scale(1, 0.2); ctx.new_path(); ctx.arc(0, 0, 300 * k, 0, 2 * PI); ctx.restore()
        col(ctx, RED, 0.25 + 0.12 * math.sin(t * 8)); ctx.fill()
    for i, (nm, x) in enumerate((('boss', 1650), ('ali', 1900))):
        q = P0(x=x, gy=GY, f=-1, look=4); q['head'] = -0.25; q['mood'] = 'happy' if t < 5 else 'worried'
        ch(ctx, nm, q, t)
    ctx.restore()
    cap(ctx, 'A suspended load can weigh many tonnes.', t, 1.0, WHT, 205, 54)
    cap(ctx, 'If it falls — there is no second chance.', t, 5.0, YEL, 950, 58)
    tl = eob(prog(t, 8.5, 9.0), 1.6)
    if tl > 0.01:
        ctx.save(); ctx.translate(W / 2, 520); ctx.scale(max(tl, 1e-3), max(tl, 1e-3)); otext(ctx, '8 golden rules of safe lifting', 0, 0, 84, WHT); ctx.restore()
    dim(ctx, 0.6 * eio(prog(t, 8.2, 8.8)))
    if tl > 0.01:
        ctx.save(); ctx.translate(W / 2, 520); ctx.scale(max(tl, 1e-3), max(tl, 1e-3)); otext(ctx, '8 golden rules of safe lifting', 0, 0, 84, YEL); ctx.restore()

# ---------- RULE 1: plan the lift ----------
def r1(ctx, t, D):
    if t < 3.2: return rule_card(ctx, t, 1, 'Plan the lift', 'cert')
    t -= 3.2; TF = 11.4
    if t < 13.2:
        tt = min(t, TF)
        ctx.save(); cam(ctx, ramp(tt, [(0, 1000), (6, 900)]), 430, ramp(tt, [(0, 0.85), (9, 0.8)]))
        site_bg(ctx, tt)
        lift = eio(prog(tt, 4.5, 8.0))
        pct = lerp(40, 132, eio(prog(tt, 4.8, 9.5)))
        tilt = 0.075 * eio(prog(tt, 8.6, 11.0)) if tt > 8.6 else 0
        cr = base_crane(rope=lerp(620, 520, lift), tilt=tilt, warn=pct > 100, op_mood='shock' if pct > 100 else 'happy',
                        sw=0.05 * math.sin(tt * 3) * prog(tt, 8.6, 9.0), jack_extra={-1: -60 * eio(prog(tt, 8.6, 11.0))})
        draw_crane(ctx, cr, tt)
        draw_lift(ctx, cr, dict(kind='block', drop=150, label='?', labc=YEL), tt)
        b = P0(x=1500, gy=GY, f=-1)
        if 0.3 < tt < 3.8: b.update(mood='talk', ra1=1.3, ra2=1.2, rh='open', la1=-0.6, la2=-1.4)
        if tt > 9: b['mood'] = 'shock'; b.update(la1=-2.5, ra1=2.5)
        ch(ctx, 'boss', b, tt)
        a = P0(x=1250, gy=GY, f=-1, mood='calm' if tt < 9 else 'shock'); a.update(ra1=PI - 0.2, ra2=0.1, rh='point') if 4.5 < tt < 9 else None
        ch(ctx, 'ali', a, tt)
        ctx.restore()
        sbubble(ctx, 1260, 260, eob(prog(tt, 0.6, 1.1)) * (1 - eio(prog(tt, 3.6, 3.9))), 'It\'s about\n3 tonnes… just lift it!', 48, 'right')
        gauge(ctx, 1640, 300, pct, tt, 'LOAD', sz=eob(prog(tt, 4.6, 5.1)))
        if tt > 7.6: cap(ctx, 'Real weight: 6 tonnes!', tt, 7.8, YEL, 205, 52)
        tagchip(ctx, False, t, 0.2)
        if t >= TF: freeze_fx(ctx, t, TF); mark(ctx, t, TF + 0.1, False, 330, 420); cap(ctx, 'Never guess the weight.', t, TF + 0.4)
        return
    t -= 13.2
    ctx.save(); cam(ctx, 1000, 430, 0.85)
    site_bg(ctx, t)
    lift = eio(prog(t, 7.0, 10.5))
    cr = base_crane(rope=lerp(620, 420, lift), op_mood='happy')
    draw_crane(ctx, cr, t)
    draw_lift(ctx, cr, dict(kind='block', drop=150, label='6.0 t', labc=WHT), t)
    n = P0(x=1450, gy=GY, f=-1)
    if t < 6.2: n.update(ra1=1.2, ra2=1.6, la1=-1.2, la2=-1.6, mood='talk')
    else: thumbs(n)
    ch(ctx, 'nika', n, t)
    b = P0(x=1700, gy=GY, f=-1, head=0.12 * math.sin(t * 6) if 3 < t < 5 else 0); thumbs(b) if t > 6.2 else None
    ch(ctx, 'boss', b, t)
    if t < 6.2:
        hx_, hy_ = hand_world(n, 1); ctx.new_path(); rrect(ctx, hx_ - 60, hy_ - 90, 110, 80, 10); ostroke(ctx, '#2D3748', 6)
    ctx.restore()
    def plan(c, w, h):
        col(c, '#F7FAFC'); c.paint()
        text(c, 'LIFT PLAN', w / 2, 60, 52, OUT, 'black')
        rows = [('Load weight', '6.0 t'), ('Rigging weight', '0.2 t'), ('Radius', '12 m'), ('Crane capacity', '9.5 t')]
        for i, (a_, b_) in enumerate(rows):
            k = eoc(prog(t, 1.0 + i * 0.5, 1.4 + i * 0.5)); y = 140 + i * 70
            text(c, a_, 60, y, 36, '#4A5568', 'semi', 'l', k); text(c, b_, w - 60, y, 38, OUT, 'black', 'r', k)
            thick(c, 50, y + 32, w - 50, y + 32, 2, '#CBD5E0', k)
        k = eob(prog(t, 3.4, 3.9))
        if k > 0.01:
            c.save(); c.translate(w / 2, 470); c.scale(k, k); c.new_path(); rrect(c, -210, -40, 420, 80, 40); ostroke(c, GRN, 6)
            text(c, 'Utilisation 65%  ✓', 0, 0, 40, WHT, 'black'); c.restore()
    pk = eob(prog(t, 0.4, 0.9), 1.5) * (1 - eio(prog(t, 5.8, 6.2)))
    panel(ctx, 1260, 200, 560, 540, pk, plan)
    tagchip(ctx, True, t, 0.2)
    if t > 6.2: gauge(ctx, 1640, 300, lerp(0, 65, eio(prog(t, 7.0, 9.0))), t, 'LOAD', sz=eob(prog(t, 6.4, 6.9)) * (1 - eio(prog(t, 11.0, 11.3))))
    if t > 11.0:
        dim(ctx, eio(prog(t, 11.0, 11.4)))
        chips(ctx, ['Know the exact load weight', 'Check the crane load chart', 'Follow a written lift plan'], t, 11.3, 380)

# ---------- RULE 2: set up on firm ground ----------
def r2(ctx, t, D):
    if t < 3.2: return rule_card(ctx, t, 2, 'Firm, level set-up', 'building')
    t -= 3.2; TF = 10.4
    if t < 12.4:
        tt = min(t, TF)
        ctx.save(); cam(ctx, ramp(tt, [(0, 820), (5, 900)]), ramp(tt, [(0, 640), (5, 460)]), ramp(tt, [(0, 1.15), (5, 0.82)]))
        site_bg(ctx, tt, mud=(780, 1080))
        lift = eio(prog(tt, 3.0, 6.0)); sink = eio(prog(tt, 6.0, 9.6))
        cr = base_crane(ext=0.45, pads=False, rope=lerp(620, 420, lift), tilt=0.09 * sink, piv='rear', sink=0,
                        jack_extra={1: 90 * sink}, warn=sink > 0.2, op_mood='shock' if sink > 0.2 else 'happy', sw=0.12 * sink * math.sin(tt * 4))
        draw_crane(ctx, cr, tt)
        draw_lift(ctx, cr, dict(kind='crate', drop=180), tt)
        if sink > 0.1:
            for k in range(6):
                ang = k * PI / 5; col(ctx, '#6E4520')
                ctx.arc(430 + CS * (300 + 160 * 0.45) + 40 * math.cos(ang), GY - 10 - 20 * math.sin(ang) * sink, 7, 0, 2 * PI); ctx.fill()
        s = P0(x=1500, gy=GY, f=-1, mood='happy' if tt < 7 else 'shock'); s.update(la1=-2.4, ra1=2.4) if tt > 7.5 else None
        ch(ctx, 'sam', s, tt)
        ctx.restore()
        if tt < 3.0: cap(ctx, 'Outriggers half out… no pads… soft ground', tt, 0.4, WHT, 205, 48)
        tagchip(ctx, False, t, 0.2)
        if t >= TF: freeze_fx(ctx, t, TF); mark(ctx, t, TF + 0.1, False, 330, 420); cap(ctx, 'Soft ground + no pads = tip-over', t, TF + 0.4)
        return
    t -= 12.4
    ctx.save(); cam(ctx, ramp(t, [(0, 820), (6, 820), (8, 1000)]), ramp(t, [(0, 640), (6, 640), (8, 460)]), ramp(t, [(0, 1.1), (6, 1.1), (8, 0.85)]))
    site_bg(ctx, t)
    ext = eio(prog(t, 0.5, 2.5)); padk = eob(prog(t, 3.2, 3.9))
    cr = base_crane(ext=ext, pads=False, rope=lerp(620, 430, eio(prog(t, 8.0, 11.0))))
    # timber mats placed
    for side in (-1, 1):
        mx = 430 + CS * side * (300 + 160 * 1.0)
        if padk > 0.01:
            ctx.save(); ctx.translate(mx, GY); ctx.scale(max(padk, 1e-3), max(padk, 1e-3))
            for k in range(3): timber(ctx, 0, -k * 22 + 4, 200 - k * 30, 24)
            ctx.restore()
    if padk > 0.5: cr['pads'] = True; cr['sink'] = -0.0
    draw_crane(ctx, cr, t)
    draw_lift(ctx, cr, dict(kind='crate', drop=180), t)
    l = P0(x=1150, gy=GY, f=-1);
    if t < 3.2: move(l, t, 2.0, 3.2, 1400, 1150)
    elif t < 5: l.update(mood='happy', la1=-0.6, la2=-1.2)
    else: thumbs(l)
    ch(ctx, 'leyla', l, t)
    ctx.restore()
    def level(c, w, h):
        col(c, '#E6FFFA'); c.paint(); text(c, 'CRANE LEVEL', w / 2, 50, 40, OUT, 'black')
        c.new_path(); rrect(c, 60, 120, w - 120, 70, 35); ostroke(c, '#C6F6D5', 6)
        c.new_path(); c.arc(w / 2 + 160 * (1 - eio(prog(t, 4.4, 5.6))), 155, 26, 0, 2 * PI); ostroke(c, '#68D391', 4)
        thick(c, w / 2 - 34, 120, w / 2 - 34, 190, 4, OUT); thick(c, w / 2 + 34, 120, w / 2 + 34, 190, 4, OUT)
        if t > 5.6: text(c, 'OK  ✓', w / 2, 250, 44, GRN, 'black')
    panel(ctx, 1300, 160, 460, 300, eob(prog(t, 4.0, 4.5)) * (1 - eio(prog(t, 7.0, 7.4))), level)
    tagchip(ctx, True, t, 0.2)
    if t > 11.2:
        dim(ctx, eio(prog(t, 11.2, 11.6)))
        chips(ctx, ['Outriggers fully extended', 'Timber mats / pads on firm ground', 'Crane set up level'], t, 11.5, 380)

# ---------- RULE 3: inspect lifting gear ----------
def sling_closeup(c, w, h, t, bad):
    col(c, '#F0F4F8'); c.paint()
    c.save(); c.translate(w / 2, h / 2 + 10); c.rotate(-0.15)
    c.new_path(); rrect(c, -w / 2 + 40, -40, w - 80, 80, 20); ostroke(c, '#8E44AD', 8)
    for k in range(10): thick(c, -w / 2 + 70 + k * 46, -30, -w / 2 + 70 + k * 46, 30, 3, '#7D3C98')
    if bad:
        c.new_path(); c.move_to(-20, -44); c.line_to(10, -10); c.line_to(-10, 10); c.line_to(25, 44); c.line_to(60, 44); c.line_to(30, 8); c.line_to(48, -12); c.line_to(20, -44); c.close_path()
        col(c, '#F0F4F8'); c.fill()
        for k in range(9): thick(c, 10 + k * 5, -40 + k * 9, 34 + k * 7 + 10 * math.sin(k), -40 + k * 9 + 4, 3, '#D7B6E8')
        c.new_path(); c.arc(20, 0, 80, 0, 2 * PI); col(c, RED); c.set_line_width(7); c.stroke()
    else:
        c.new_path(); rrect(c, 120, -20, 70, 92, 10); ostroke(c, GRN, 5); text(c, 'OK', 155, 26, 28, WHT, 'black')
    c.restore()

def r3(ctx, t, D):
    if t < 3.2: return rule_card(ctx, t, 3, 'Inspect lifting gear', 'warn')
    t -= 3.2; TF = 11.2
    if t < 13.2:
        tt = min(t, TF)
        ctx.save(); cam(ctx, 1000, ramp(tt, [(0, 600), (4, 460)]), ramp(tt, [(0, 1.0), (4, 0.82)]))
        site_bg(ctx, tt)
        snap = prog(tt, 8.4, 8.6)
        cr = base_crane(rope=lerp(620, 360, eio(prog(tt, 5.0, 8.4))), latch=False)
        draw_crane(ctx, cr, tt)
        if snap <= 0:
            draw_lift(ctx, cr, dict(kind='pipes', drop=200, tag='bad'), tt, latch=False, frayed=True)
        else:
            sx, sy = sling_point(cr)
            draw_rope_hook(ctx, cr, tt, latch=False)
            u = tt - 8.5; y0 = lerp(GY - 60, sy + 200, 1)
            fy = min(GY - 60, sy + 200 + 1600 * max(0, u) ** 2); rot = min(0.5, 2.5 * max(0, u))
            thick(ctx, sx, sy, sx - 140, sy + 120 + 40 * math.sin(tt * 9), 9, '#8E44AD')
            draw_load(ctx, dict(kind='pipes'), 1000 + 30 * min(1, u * 2), fy, rot if fy < GY - 60 else 0.12, tt)
            if fy >= GY - 61:
                for k in range(8):
                    uu = prog(tt, 8.9, 10.5); col(ctx, '#D9C3A0', 0.7 * (1 - uu)); ctx.arc(1000 + (k - 4) * 70 * (0.6 + uu), GY - 20 - 60 * uu * (1 + k % 3), 40 + 60 * uu, 0, 2 * PI); ctx.fill()
                burst(ctx, 1000, GY - 60, tt, 8.85, WHT, 12, 220)
        s = P0(x=1600, gy=GY, f=-1)
        if tt < 3.5: move(s, tt, 0.3, 3.0, 1850, 1600); s['mood'] = 'happy'
        elif tt > 8.6: s.update(mood='shock', la1=-2.5, ra1=2.5, y=hip_y() - 40 * abs(math.sin((tt - 8.6) * 8)))
        ch(ctx, 'sam', s, tt)
        ctx.restore()
        pk = eob(prog(tt, 1.0, 1.5)) * (1 - eio(prog(tt, 4.3, 4.7)))
        panel(ctx, 1220, 150, 620, 360, pk, lambda c, w, h: sling_closeup(c, w, h, tt, True), 'Cut sling!')
        if 1.6 < tt < 4.4: cap(ctx, 'Sam: "Looks fine to me!"', tt, 1.8, WHT, 950, 48)
        tagchip(ctx, False, t, 0.2)
        if t >= TF: freeze_fx(ctx, t, TF); mark(ctx, t, TF + 0.1, False, 330, 420); cap(ctx, 'Damaged gear = dropped load', t, TF + 0.4)
        return
    t -= 13.2
    ctx.save(); cam(ctx, 1000, 460, 0.85)
    site_bg(ctx, t)
    cr = base_crane(rope=lerp(620, 380, eio(prog(t, 7.5, 10.5))))
    draw_crane(ctx, cr, t)
    draw_lift(ctx, cr, dict(kind='pipes', drop=200, tag='ok', sling_c='#F2B705'), t, latch=True)
    # red quarantine bin
    ctx.new_path(); ctx.move_to(1500, GY - 140); ctx.line_to(1700, GY - 140); ctx.line_to(1680, GY); ctx.line_to(1520, GY); ctx.close_path(); ostroke(ctx, RED, 7)
    text(ctx, 'DO NOT USE', 1600, GY - 70, 26, WHT, 'black')
    if t > 4.0:
        k = eio(prog(t, 4.0, 4.8)); thick(ctx, lerp(1400, 1600, k), lerp(GY - 260, GY - 160, k), lerp(1460, 1640, k), lerp(GY - 300, GY - 170, k), 14, '#8E44AD')
    l = P0(x=1330, gy=GY, f=-1)
    if t < 4.0: l.update(ra1=1.3, ra2=1.0, la1=-1.0, la2=-1.3, mood='calm', head=0.15)
    elif t < 4.8: l.update(ra1=2.0, ra2=0.4)
    else: thumbs(l)
    ch(ctx, 'leyla', l, t)
    ctx.restore()
    def checks(c, w, h):
        col(c, '#F0F4F8'); c.paint()
        items = [('Sling: no cuts, no burns', 0.8), ('Colour tag & certificate', 1.6), ('Shackle pin fully in', 2.4), ('Hook safety latch works', 3.2)]
        for i, (s_, tk) in enumerate(items):
            k = eoc(prog(t, tk, tk + 0.4)); y = 70 + i * 80
            c.new_path(); c.arc(60, y, 24, 0, 2 * PI); ostroke(c, GRN if k > 0.5 else '#CBD5E0', 4)
            if k > 0.5: icon(c, 'check', 60, y, 0.35, WHT)
            text(c, s_, 100, y, 36, OUT, 'black', 'l', 0.4 + 0.6 * k)
    panel(ctx, 1180, 170, 680, 360, eob(prog(t, 0.4, 0.9)) * (1 - eio(prog(t, 6.6, 7.0))), checks, 'Pre-use check')
    tagchip(ctx, True, t, 0.2)
    if t > 11.2:
        dim(ctx, eio(prog(t, 11.2, 11.6)))
        chips(ctx, ['Inspect gear before every lift', 'Valid tags & certificates only', 'Damaged gear: remove, tag, report'], t, 11.5, 380)

# ---------- RULE 4: rig & balance ----------
def r4(ctx, t, D):
    if t < 3.2: return rule_card(ctx, t, 4, 'Rig it balanced', 'hook')
    t -= 3.2; TF = 10.6
    if t < 12.6:
        tt = min(t, TF)
        ctx.save(); cam(ctx, 1150, 420, 0.8)
        site_bg(ctx, tt)
        lift = eio(prog(tt, 1.5, 5.0))
        sw = 0.22 * math.sin(tt * 2.3) * prog(tt, 4.0, 5.0)
        hit = tt > 8.6
        cr = base_crane(a=math.radians(lerp(52, 44, eio(prog(tt, 5.5, 8.6)))), L=800, rope=lerp(809, 589, lift), sw=sw if not hit else 0.12)
        draw_crane(ctx, cr, tt)
        rot = lerp(0, 0.42, lift) + 0.1 * math.sin(tt * 3) + (tt * 2 % (2 * PI) if False else 0)
        info = draw_lift(ctx, cr, dict(kind='beam', drop=170, rot=rot, att=(-200, 40), cog=0), tt)
        sx_ = 1560; sh = eio(prog(tt, 8.6, 9.6))
        scaffold(ctx, sx_, GY, rot=-0.12 * sh, drop=sh)
        if hit: burst(ctx, sx_, GY - 380, tt, 8.6, WHT, 12, 140)
        s = P0(x=1950, gy=GY, f=-1, mood='shock' if hit else 'happy'); s.update(la1=-2.5, ra1=2.5) if hit else None
        ch(ctx, 'sam', s, tt)
        ctx.restore()
        if 1.0 < tt < 5: cap(ctx, 'Hook not over the centre of gravity…', tt, 1.2, WHT, 205, 48)
        tagchip(ctx, False, t, 0.2)
        if t >= TF: freeze_fx(ctx, t, TF); mark(ctx, t, TF + 0.1, False, 330, 420); cap(ctx, 'Unbalanced load = uncontrolled swing', t, TF + 0.4)
        return
    t -= 12.6
    ctx.save(); cam(ctx, 1150, 420, 0.8)
    site_bg(ctx, t)
    test = prog(t, 2.0, 3.0); up = eio(prog(t, 5.0, 8.0))
    rope = lerp(809, 779, eio(test)) - 200 * up
    cr = base_crane(a=math.radians(lerp(52, 46, eio(prog(t, 8.0, 10.5)))), L=800, rope=rope)
    draw_crane(ctx, cr, t)
    ld = dict(kind='beam', drop=170, rot=0.02 * math.sin(t * 2), cog=0)
    info = draw_lift(ctx, cr, ld, t)
    scaffold(ctx, 1640, GY)
    l = P0(x=800, gy=GY, f=1); s = P0(x=1440, gy=GY, f=-1)
    l.update(ra1=1.9, ra2=0.2, la1=-0.3); s.update(ra1=1.9, ra2=0.2, la1=-0.3)
    ch(ctx, 'leyla', l, t); ch(ctx, 'sam', s, t)
    tagline(ctx, load_end(ld, info, -1), hand_world(l, 1)); tagline(ctx, load_end(ld, info, 1), hand_world(s, 1))
    ctx.restore()
    if 2.0 < t < 4.6: cap(ctx, 'Test lift: 20 cm up, stop, check balance', t, 2.1, WHT, 205, 48)
    if 0.3 < t < 2.0: cap(ctx, 'Hook right over the centre of gravity', t, 0.4, WHT, 205, 48)
    tagchip(ctx, True, t, 0.2)
    if t > 11.2:
        dim(ctx, eio(prog(t, 11.2, 11.6)))
        chips(ctx, ['Hook over the centre of gravity', 'Test lift first', 'Control the load with tag lines'], t, 11.5, 380)

# ---------- RULE 5: exclusion zone ----------
def r5(ctx, t, D):
    if t < 3.2: return rule_card(ctx, t, 5, 'Never under the load', 'warn')
    t -= 3.2; TF = 9.0
    if t < 11.0:
        tt = min(t, TF)
        ctx.save(); cam(ctx, ramp(tt, [(0, 1050), (7, 1100)]), ramp(tt, [(0, 450), (7, 560)]), ramp(tt, [(0, 0.82), (7, 1.05)]))
        site_bg(ctx, tt)
        slip = eio(prog(tt, 6.4, 6.8))
        cr = base_crane(L=800, rope=470 + 120 * slip, sw=0.02 * math.sin(tt * 2))
        draw_crane(ctx, cr, tt)
        info = draw_lift(ctx, cr, dict(kind='block', drop=150), tt)
        s = P0(x=1700, gy=GY, f=-1)
        if tt < 6.4: move(s, tt, 2.0, 6.4, 1950, 1110, 46); s.update(ra1=1.7, ra2=1.6, head=0.25, mood='happy', look=6); walk(s, (1950 - s['x']) / 46) if tt > 2 else None; s.update(ra1=1.7, ra2=1.6)
        else:
            k = eob(prog(tt, 6.5, 7.2)); s.update(x=lerp(1110, 1400, k), y=hip_y() - 120 * math.sin(PI * prog(tt, 6.5, 7.2)), mood='shock', la1=-2.6, ra1=2.6)
        ch(ctx, 'sam', s, tt)
        if tt < 6.4:
            hx_, hy_ = hand_world(s, 1); ctx.new_path(); rrect(ctx, hx_ - 18, hy_ - 34, 36, 60, 8); ostroke(ctx, '#2D3748', 5)
        ctx.restore()
        if 2.2 < tt < 6.0: cap(ctx, 'Shortcut under the load…', tt, 2.4, WHT, 205, 50)
        tagchip(ctx, False, t, 0.2)
        if t >= TF: freeze_fx(ctx, t, TF); mark(ctx, t, TF + 0.1, False, 330, 420); cap(ctx, 'Never walk under a suspended load', t, TF + 0.4)
        return
    t -= 11.0
    ctx.save(); cam(ctx, 1250, 440, 0.78)
    site_bg(ctx, t)
    cr = base_crane(L=800, rope=470, sw=0.02 * math.sin(t * 2))
    draw_crane(ctx, cr, t)
    info = draw_lift(ctx, cr, dict(kind='block', drop=150), t)
    zx = info[0]
    ctx.save(); ctx.translate(zx, GY + 8); ctx.scale(1, 0.2); ctx.new_path(); ctx.arc(0, 0, 330, 0, 2 * PI); ctx.restore(); col(ctx, RED, 0.18); ctx.fill()
    barrier(ctx, zx - 300, zx - 110, k=prog(t, 0.5, 1.6)); barrier(ctx, zx + 150, zx + 420, k=prog(t, 0.9, 2.0))
    sign(ctx, zx + 470, k=eob(prog(t, 1.8, 2.3)))
    a = P0(x=1660, gy=GY, f=1)
    s = P0(x=2000, gy=GY, f=-1)
    if t < 4.2: move(s, t, 2.4, 4.2, 2250, 1900, 46)
    elif t < 6.0: s.update(x=1900, mood='shock' if t < 4.8 else 'calm')
    elif t < 9.0: s['x'] = 1900; s['f'] = -1; s.update(head=0.1 * math.sin(t * 6)); thumbs(s) if t > 7 else None
    else: s['x'] = 1900
    if 4.0 < t < 7.0: a.update(ra1=1.6, ra2=1.35, mood='calm'); a['f'] = 1
    elif t >= 7.0: thumbs(a)
    ch(ctx, 'ali', a, t); ch(ctx, 'sam', s, t)
    ctx.restore()
    tagchip(ctx, True, t, 0.2)
    if 4.2 < t < 7: SY.bubble(ctx, 1340, 300, eob(prog(t, 4.2, 4.6)) * (1 - eio(prog(t, 6.6, 7.0))), ['x'], t)
    if t > 11.0:
        dim(ctx, eio(prog(t, 11.0, 11.4)))
        chips(ctx, ['Barriers & warning signs', 'Nobody under the load — ever', 'Signaller controls the zone'], t, 11.3, 380)

# ---------- RULE 6: one signaller ----------
SIG = {'hoist': dict(ra1=PI - 0.05, ra2=0.0, rh='point'), 'lower': dict(ra1=0.35, ra2=0.0, rh='point'),
       'stop': dict(ra1=PI / 2, ra2=0.0, rh='open'), 'estop': dict(ra1=PI / 2, ra2=0.0, la1=-PI / 2, la2=0.0)}
def r6(ctx, t, D):
    if t < 3.2: return rule_card(ctx, t, 6, 'One signaller, clear signals', 'people')
    t -= 3.2; TF = 9.6
    if t < 11.6:
        tt = min(t, TF)
        ctx.save(); cam(ctx, 1150, 450, 0.8)
        site_bg(ctx, tt)
        jerk = prog(tt, 2.0, 9.0)
        cr = base_crane(rope=420 + 90 * math.sin(tt * 5) * jerk, sw=0.16 * math.sin(tt * 3.1) * jerk,
                        op_mood='shock' if tt > 3 else 'happy', op_pose=dict(la1=-2.4 + 0.5 * math.sin(tt * 9), ra1=2.4 + 0.5 * math.sin(tt * 8)) if tt > 3 else {})
        draw_crane(ctx, cr, tt)
        draw_lift(ctx, cr, dict(kind='crate', drop=180, rot=0.15 * math.sin(tt * 3.6) * jerk), tt)
        b = P0(x=1450, gy=GY, f=-1, mood='talk'); b.update(SIG['hoist']); b['ra2'] = 0.3 * math.sin(tt * 8)
        s = P0(x=1700, gy=GY, f=-1, mood='talk'); s.update(SIG['lower'])
        a = P0(x=1950, gy=GY, f=-1, mood='worried'); wave(a, tt * 1.3); a['la1'] = -2.4 + 0.3 * math.sin(tt * 7)
        for nm, q in (('boss', b), ('sam', s), ('ali', a)): ch(ctx, nm, q, tt)
        # question marks over cab
        tx, ty = crane_xf(cr)(155, -470)
        for k in range(3):
            u = ((tt * 0.8) + k / 3) % 1
            otext(ctx, '?', tx - 60 + k * 60, ty - 80 * u, 70 * (0.6 + 0.5 * u), YEL, a=1 - u * 0.6)
        ctx.restore()
        tagchip(ctx, False, t, 0.2)
        if 1.0 < tt < 8: cap(ctx, 'Up!  —  Down!  —  Over here!', tt, 1.2, WHT, 205, 50)
        if t >= TF: freeze_fx(ctx, t, TF); mark(ctx, t, TF + 0.1, False, 330, 420); cap(ctx, 'Many voices = confusion', t, TF + 0.4)
        return
    t -= 11.6
    seq = [('hoist', 'HOIST'), ('lower', 'LOWER'), ('stop', 'STOP'), ('estop', 'EMERGENCY STOP')]
    i = min(3, int(max(0, t - 1.0) / 2.2)); sname, slab = seq[i]
    ctx.save(); cam(ctx, 1250, 470, 0.85)
    site_bg(ctx, t)
    rope = 460 - 160 * eio(prog(t, 1.0, 3.2)) + 120 * eio(prog(t, 3.2, 5.4))
    cr = base_crane(rope=rope, op_mood='happy')
    draw_crane(ctx, cr, t)
    draw_lift(ctx, cr, dict(kind='crate', drop=180), t)
    for nm, x in (('boss', 1500), ('sam', 1750)):
        q = P0(x=x, gy=GY, f=-1, mood='happy'); ch(ctx, nm, q, t)
    a = P0(x=1980, gy=GY, f=-1, mood='calm')
    if t > 1.0 and t < 10.2:
        a.update(SIG[sname])
        if sname == 'hoist': a['ra2'] = 0.25 * math.sin(t * 10)
        if sname == 'lower': a['ra2'] = 0.25 * math.sin(t * 10)
        if sname == 'estop': a['ra1'] = PI / 2 + 0.35 * math.sin(t * 9); a['la1'] = -PI / 2 - 0.35 * math.sin(t * 9)
    else: thumbs(a)
    ch(ctx, 'ali', a, t)
    hx_, hy_ = to_world(a, -48, -80); ctx.new_path(); rrect(ctx, hx_ - 14, hy_ - 30, 28, 50, 6); ostroke(ctx, '#2D3748', 4)
    ctx.restore()
    tagchip(ctx, True, t, 0.2)
    if 1.0 < t < 10.2:
        k = eob(prog(t, 1.0 + i * 2.2, 1.4 + i * 2.2), 1.6)
        ctx.save(); ctx.translate(1500, 240); ctx.scale(max(k, 1e-3), max(k, 1e-3)); ctx.new_path(); w = text_w(ctx, slab, 56, 'black') + 90
        rrect(ctx, -w / 2, -52, w, 104, 52); ostroke(ctx, YEL if i < 3 else RED, 9); text(ctx, slab, 0, 0, 56, OUT if i < 3 else WHT, 'black'); ctx.restore()
    if t > 11.0:
        dim(ctx, eio(prog(t, 11.0, 11.4)))
        chips(ctx, ['Only ONE appointed signaller', 'Standard hand signals or radio', 'Unclear signal? Operator STOPS'], t, 11.3, 380)

# ---------- RULE 7: wind & power lines ----------
def r7(ctx, t, D):
    if t < 3.2: return rule_card(ctx, t, 7, 'Watch the wind & power lines', 'bolt')
    t -= 3.2; TF = 10.4
    if t < 12.4:
        tt = min(t, TF)
        ctx.save(); cam(ctx, 1250, 300, 0.7)
        site_bg(ctx, tt, wind=1.0, dark=True)
        wind_lines(ctx, tt, 1.0)
        power_lines(ctx, tt, 1700, 2600)
        tree(ctx, 2300, GY, 1.0, tt); tree(ctx, -200, GY, 1.0, tt)
        drift = eio(prog(tt, 4.0, 8.4))
        cr = base_crane(a=math.radians(lerp(52, 30, drift)), L=lerp(620, 1060, drift), rope=360, sw=0.25 + 0.12 * math.sin(tt * 2.6), anemo=10,
                        warn=tt > 6, op_mood='shock' if tt > 8.4 else 'worried')
        draw_crane(ctx, cr, tt)
        draw_lift(ctx, cr, dict(kind='beam', drop=170, rot=0.3 * math.sin(tt * 2)), tt)
        if tt > 8.4:
            tx, ty = crane_tip(cr)
            random.seed(int(tt * 30))
            for k in range(8):
                pts = [(tx, ty)]
                for j in range(5): pts.append((pts[-1][0] + random.uniform(-40, 60), pts[-1][1] - random.uniform(20, 50)))
                col(ctx, '#FFF27A'); ctx.set_line_width(9); ctx.move_to(*pts[0]); [ctx.line_to(*q) for q in pts[1:]]; ctx.stroke()
            burst(ctx, tx, ty - 60, tt, 8.4, '#FFF27A', 14, 220)
        b = P0(x=900, gy=GY, f=1, mood='worried' if tt < 8.4 else 'shock'); b['tilt'] = -0.05; b.update(la1=-2.5, ra1=2.5) if tt > 8.4 else None
        ch(ctx, 'boss', b, tt)
        ctx.restore()
        if tt > 8.4: col(ctx, WHT, 0.5 * (1 - prog(tt, 8.4, 8.7)) + 0.12 * (int(tt * 20) % 2)); ctx.paint()
        gauge(ctx, 1660, 300, lerp(25, 58, eio(prog(tt, 0.5, 4.0))), tt, 'WIND km/h', unit='', vmax=70, red=38, sz=0.9 * eob(prog(tt, 0.6, 1.1)))
        tagchip(ctx, False, t, 0.2)
        if 1.5 < tt < 8: cap(ctx, 'Strong wind… and live power lines nearby', tt, 1.6, WHT, 205, 48)
        if t >= TF: freeze_fx(ctx, t, TF); mark(ctx, t, TF + 0.1, False, 330, 420); cap(ctx, 'Wind and power lines can kill', t, TF + 0.4)
        return
    t -= 12.4
    calm = t > 4.6
    ctx.save(); cam(ctx, 1250, 300, 0.7)
    site_bg(ctx, t, wind=0.0 if calm else 1.0, dark=not calm)
    if not calm: wind_lines(ctx, t, 1.0)
    power_lines(ctx, t, 1700, 2600)
    tree(ctx, 2300, GY, 0.0 if calm else 1.0, t); tree(ctx, -200, GY, 0.0 if calm else 1.0, t)
    # safe distance marker
    if calm:
        k = eio(prog(t, 5.0, 6.0))
        tx, ty = 1180, -150
        thick(ctx, tx + 40, ty, lerp(tx + 40, 1640, k), ty, 8, RED)
        if k > 0.95: otext(ctx, 'SAFE DISTANCE', 1410, ty - 50, 44, WHT)
        barrier(ctx, 1550, 2000, k=prog(t, 6.0, 7.0))
        sign(ctx, 2050, k=eob(prog(t, 6.6, 7.1)), kind='bolt')
    cr = base_crane(rope=lerp(620, 400, eio(prog(t, 7.0, 10.0))) if calm else 620, anemo=10 if not calm else 2)
    draw_crane(ctx, cr, t)
    draw_lift(ctx, cr, dict(kind='beam', drop=170), t)
    n = P0(x=900, gy=GY, f=1)
    if not calm: n.update(ra1=1.2, ra2=1.6, mood='worried', la1=-1.6, la2=-1.2)
    else: thumbs(n)
    ch(ctx, 'nika', n, t)
    ctx.restore()
    if not calm:
        gauge(ctx, 1660, 300, 52, t, 'WIND km/h', unit='', vmax=70, red=38, sz=0.9)
        k = eob(prog(t, 1.2, 1.7))
        ctx.save(); ctx.translate(960, 420); ctx.scale(max(k, 1e-3), max(k, 1e-3)); ctx.new_path()
        for j in range(8):
            a = PI / 8 + j * PI / 4; (ctx.move_to if j == 0 else ctx.line_to)(150 * math.cos(a), 150 * math.sin(a))
        ctx.close_path(); ostroke(ctx, RED, 12); text(ctx, 'STOP', 0, 0, 80, WHT, 'black'); ctx.restore()
        cap(ctx, 'Too windy: stop and wait', t, 2.0, WHT, 950, 54)
    else:
        gauge(ctx, 1660, 300, lerp(52, 14, eio(prog(t, 4.6, 5.4))), t, 'WIND km/h', unit='', vmax=70, red=38, sz=0.9 * (1 - eio(prog(t, 10.6, 11.0))))
    tagchip(ctx, True, t, 0.2)
    if t > 11.0:
        dim(ctx, eio(prog(t, 11.0, 11.4)))
        chips(ctx, ['Check wind speed limits', 'Keep a safe distance from power lines', 'In doubt? STOP the lift'], t, 11.3, 380)

# ---------- RULE 8: land safely ----------
def r8(ctx, t, D):
    if t < 3.2: return rule_card(ctx, t, 8, 'Land it safely', 'check')
    t -= 3.2; TF = 9.4
    if t < 11.4:
        tt = min(t, TF)
        ctx.save(); cam(ctx, ramp(tt, [(0, 1150), (5, 1150)]), ramp(tt, [(0, 450), (5, 650)]), ramp(tt, [(0, 0.82), (5, 1.25)]))
        site_bg(ctx, tt)
        drop = eio(prog(tt, 1.0, 6.6)) ** 0.6
        cr = base_crane(L=800, rope=lerp(470, 770, drop), sw=0.04 * math.sin(tt * 3))
        draw_crane(ctx, cr, tt)
        ld = dict(kind='crate', drop=180)
        info = draw_lift(ctx, cr, ld, tt)
        s = P0(x=1270, gy=GY, f=-1)
        if tt < 6.6: s.update(ra1=1.5, ra2=0.4, la1=-0.2, mood='happy')
        else:
            k = eob(prog(tt, 6.6, 7.0)); s.update(x=1270 + 60 * k, ra1=2.6, ra2=-0.6, la1=-2.0, mood='shock', y=hip_y() - 60 * math.sin(PI * prog(tt, 6.6, 7.2)))
        ch(ctx, 'sam', s, tt)
        if tt > 6.6:
            hx_, hy_ = hand_world(s, 1); stars(ctx, hx_, hy_ - 40, tt); burst(ctx, 1180, GY - 30, tt, 6.6, WHT, 10, 120)
        ctx.restore()
        if 1.0 < tt < 6.4: cap(ctx, 'Fast landing, hands on the load, no bearers…', tt, 1.2, WHT, 205, 48)
        tagchip(ctx, False, t, 0.2)
        if t >= TF: freeze_fx(ctx, t, TF); mark(ctx, t, TF + 0.1, False, 330, 420); cap(ctx, 'Keep hands and feet clear!', t, TF + 0.4)
        return
    t -= 11.4
    ctx.save(); cam(ctx, 1200, 500, 0.9)
    site_bg(ctx, t)
    bk = eob(prog(t, 0.4, 1.0))
    for bx in (1056, 1176):
        if bk > 0.01: ctx.save(); ctx.translate(bx, GY); ctx.scale(max(bk, 1e-3), max(bk, 1e-3)); timber(ctx, 0, 0, 70, 40); ctx.restore()
    land = eio(prog(t, 1.5, 7.5))
    cr = base_crane(L=800, rope=lerp(470, 717, land))
    draw_crane(ctx, cr, t)
    ld = dict(kind='crate', drop=180)
    info = draw_lift(ctx, cr, ld, t)
    l = P0(x=880, gy=GY, f=1); s = P0(x=1480, gy=GY, f=-1)
    l.update(ra1=1.9, ra2=0.2, la1=-0.3); s.update(ra1=1.9, ra2=0.2, la1=-0.3)
    if t > 8.2: thumbs(l); thumbs(s)
    ch(ctx, 'leyla', l, t); ch(ctx, 'sam', s, t)
    if t <= 8.2: tagline(ctx, load_end(ld, info, -1), hand_world(l, 1)); tagline(ctx, load_end(ld, info, 1), hand_world(s, 1))
    a = P0(x=1800, gy=GY, f=-1); a.update(SIG['lower']); a['ra2'] = 0.2 * math.sin(t * 6)
    if t > 7.5: thumbs(a)
    ch(ctx, 'ali', a, t)
    ctx.restore()
    if 1.5 < t < 7.5:
        ctx.save(); ctx.translate(1500, 260); otext(ctx, 'SLOWLY', 0, 0, 60, YEL); ctx.restore()
    tagchip(ctx, True, t, 0.2)
    if t > 11.0:
        dim(ctx, eio(prog(t, 11.0, 11.4)))
        chips(ctx, ['Lower slowly and under control', 'Land on bearers, not on the ground', 'Tag lines — never hands'], t, 11.3, 380)

# ---------- summary & outro ----------
SUM = [('cert', 'Plan the lift'), ('building', 'Firm, level set-up'), ('warn', 'Inspect lifting gear'), ('hook', 'Rig it balanced'),
       ('x', 'Never under the load'), ('people', 'One signaller'), ('bolt', 'Wind & power lines'), ('check', 'Land it safely')]
def s_summary(ctx, t, D):
    sunburst(ctx, t, '#2EC4B6', '#3DD5C7')
    title(ctx, '8 golden rules of safe lifting', t, 0.2, 110, 70)
    cw, chh = 400, 330; gx, gy = 40, 50; x0 = (W - 4 * cw - 3 * gx) / 2; y0 = 220
    for i, (ic, s) in enumerate(SUM):
        k = eob(prog(t, 0.8 + i * 0.35, 1.3 + i * 0.35), 1.6)
        if k <= 0.01: continue
        r, c = divmod(i, 4); x = x0 + c * (cw + gx); y = y0 + r * (chh + gy)
        ctx.save(); ctx.translate(x + cw / 2, y + chh / 2); ctx.scale(max(k, 1e-3), max(k, 1e-3)); ctx.rotate(0.02 * math.sin(t * 2 + i)); ctx.translate(-cw / 2, -chh / 2)
        ctx.new_path(); rrect(ctx, 0, 0, cw, chh, 30); ostroke(ctx, WHT, 10)
        ctx.new_path(); ctx.arc(cw / 2, 120, 74, 0, 2 * PI); ostroke(ctx, '#FFC93C', 8)
        icon(ctx, ic, cw / 2, 120, 0.95, OUT)
        ctx.new_path(); ctx.arc(46, 46, 30, 0, 2 * PI); ostroke(ctx, RED, 6); text(ctx, str(i + 1), 46, 46, 34, WHT, 'black')
        text(ctx, s, cw / 2, 262, 31, OUT, 'black')
        tk = eob(prog(t, 5.0 + i * 0.45, 5.4 + i * 0.45), 2)
        if tk > 0.01:
            ctx.save(); ctx.translate(cw - 46, 46); ctx.scale(max(tk, 1e-3), max(tk, 1e-3)); ctx.new_path(); ctx.arc(0, 0, 34, 0, 2 * PI); ostroke(ctx, GRN, 6); icon(ctx, 'check', 0, 0, 0.45, WHT); ctx.restore()
        ctx.restore()
    cap(ctx, 'Plan it.  Check it.  Lift it safely.', t, 9.5, YEL, 1000, 56)

def s_outro(ctx, t, D):
    sunburst(ctx, t, '#FFC93C', '#FFD866')
    k = eob(prog(t, 0.2, 0.7), 1.8)
    if k > 0.01:
        ctx.save(); ctx.translate(W / 2, 170); ctx.scale(max(k, 1e-3), max(k, 1e-3))
        fam, wt = FONTS['black']; ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL, wt); ctx.set_font_size(150)
        w1 = ctx.text_extents('Safe').x_advance; w2 = ctx.text_extents('Toon').x_advance; x0 = -(w1 + w2) / 2
        otext(ctx, 'Safe', x0, 0, 150, '#FF5A36', align='l', ol=14); otext(ctx, 'Toon', x0 + w1, 0, 150, WHT, align='l', ol=14); ctx.restore()
    title(ctx, 'Everyone goes home safe.', t, 0.8, 330, 70)
    b = eob(prog(t, 1.4, 1.9), 1.6)
    if b > 0.01:
        pul = 1 + 0.05 * math.sin(t * 7); ctx.save(); ctx.translate(W / 2, 490); ctx.scale(b * pul, b * pul)
        ctx.new_path(); rrect(ctx, -300, -62, 600, 124, 62); ostroke(ctx, RED, 12)
        ctx.save(); ctx.translate(-210, -4); ctx.rotate(0.35 * math.sin(t * 14)); icon(ctx, 'bell', 0, 0, 0.75, WHT); ctx.restore()
        text(ctx, 'Subscribe', 40, 0, 60, WHT, 'black'); ctx.restore()
    g = 1010
    for i, nm in enumerate(('boss', 'nika', 'leyla', 'ali', 'sam', 'rauf')):
        x = [220, 500, 780, 1140, 1420, 1700][i]
        q = P0(x=x, gy=g, s=0.8, y=hip_y(g) - 40 * abs(math.sin(t * 4 + i)), f=1 if i < 3 else -1, mood='laugh')
        wave(q, t + i) if i % 2 == 0 else thumbs(q)
        ch(ctx, nm, q, t)

SC = [(s_title, 7.0), (s_team, 18.5), (s_why, 12.0), (r1, 30.0), (r2, 30.0), (r3, 30.0), (r4, 30.0), (r5, 29.5), (r6, 30.0),
      (r7, 30.0), (r8, 29.5), (s_summary, 16.0), (s_outro, 8.5)]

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

def render(idx, part=None, nparts=1):
    fn, D = SC[idx]; n = int(round(D * FPS))
    out = f'lf{idx:02d}.mp4'; tmp = out + '.part.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-crf', '19', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for f in range(n): p.stdin.write(bytes(frame(idx, f / FPS).get_data()))
    p.stdin.close()
    if p.wait() == 0: os.replace(tmp, out)

if __name__ == '__main__':
    if sys.argv[1] == 'still':
        frame(int(sys.argv[2]), float(sys.argv[3])).write_to_png(sys.argv[4])
    else:
        for i in map(int, sys.argv[2:]): render(i)
