import cairo, math, sys, os, subprocess, random
from anim import (W, H, FPS, TR, hx, col, rrect, text, text_w, clamp, prog, eoc, eio, eob, lerp, icon, pop, wipe,
                  YEL, ORA, GRN, RED, WHT, BLUE, DARK, FONTS)
import story as SY
from story import (P0, walk, move, to_world, seg, hand_world, thick, climb, flail, thumbs, wave, stars, burst, PI, S, FOOT)

OUT = '#1B2233'
GY = 900
def hip_y(gy=GY, s=S): return gy - s * FOOT

SY.APP['kid'] = dict(vest='#FF6FA8', shirt='#FF6FA8', pants='#3355AA', skin='#F4C29B', hair='#3B2A20', style='kid', hc=YEL, plain=True)
SY.APP['wife'] = dict(vest='#2EC4B6', shirt='#2EC4B6', pants='#6A4C93', skin='#F2C6A0', hair='#5A3220', style='long', hc=YEL, plain=True)

# ---------------- character (cartoon version) ----------------
def draw_char(ctx, name, p, t):
    ap = SY.APP[name]
    ctx.save(); ctx.translate(p['x'], p['y']); ctx.rotate(p['rot'])
    sq = p.get('sq', 1.0)
    ctx.scale(p['s'] * p['f'] / math.sqrt(sq), p['s'] * sq)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for side, a1, k in ((-1, p['ll1'], p['ll2']), (1, p['rl1'], p['rl2'])):
        x0 = side * 20; kx, ky = seg(x0, 0, a1, 58); fx, fy = seg(kx, ky, a1 - k, 56)
        thick(ctx, x0, 0, kx, ky, 32, ap['pants']); thick(ctx, kx, ky, fx, fy, 30, ap['pants'])
        ctx.save(); ctx.translate(fx, fy); ctx.rotate(-(a1 - k)); col(ctx, '#2A2A2A'); rrect(ctx, -16, -6, 46, 22, 10); ctx.fill(); ctx.restore()
    ctx.save(); ctx.rotate(p['tilt'])
    SY.draw_arm(ctx, p, ap, -1)
    col(ctx, ap['shirt']); rrect(ctx, -54, -130, 108, 128, 34); ctx.fill()
    if not ap.get('plain'):
        col(ctx, ap['vest']); rrect(ctx, -54, -126, 108, 122, 30); ctx.fill()
        col(ctx, ap['shirt']); ctx.move_to(-16, -130); ctx.line_to(0, -96); ctx.line_to(16, -130); ctx.close_path(); ctx.fill()
        for sy in (-78, -46): col(ctx, '#F2F6FA'); ctx.rectangle(-54, sy, 108, 10); ctx.fill()
    if p['harness']:
        col(ctx, '#1B1B1B'); ctx.set_line_width(10)
        ctx.move_to(-38, -126); ctx.line_to(30, -14); ctx.stroke(); ctx.move_to(38, -126); ctx.line_to(-30, -14); ctx.stroke()
        rrect(ctx, -56, -22, 112, 16, 6); ctx.fill()
    draw_head(ctx, p, ap, t)
    SY.draw_arm(ctx, p, ap, 1)
    ctx.restore(); ctx.restore()

def draw_head(ctx, p, ap, t):
    ctx.save(); ctx.translate(0, -126); ctx.rotate(p['head']); ctx.scale(1.18, 1.18)
    col(ctx, ap['skin']); ctx.rectangle(-11, -18, 22, 22); ctx.fill()
    hy = -58; lk = 6 + p.get('look', 0); st = ap['style']; helmet = p['helmet']
    if st == 'ponytail':
        col(ctx, ap['hair']); ctx.save(); ctx.translate(-52, hy + 4 + 4 * math.sin(t * 6)); ctx.rotate(0.5); ctx.scale(0.6, 1); ctx.arc(0, 0, 28, 0, 2 * PI); ctx.restore(); ctx.fill()
    if st == 'long':
        col(ctx, ap['hair']); rrect(ctx, -54, hy - 40, 108, 100, 40); ctx.fill()
    col(ctx, ap['skin']); ctx.arc(0, hy, 48, 0, 2 * PI); ctx.fill()
    if not helmet:
        col(ctx, ap['hair']); ctx.arc(0, hy - 6, 49, PI, 2 * PI); ctx.fill()
        ctx.arc(-26, hy - 20, 22, 0, 2 * PI); ctx.fill(); ctx.arc(24, hy - 24, 20, 0, 2 * PI); ctx.fill()
        if st == 'kid': ctx.arc(4, hy - 46, 12, 0, 2 * PI); ctx.fill()
    if st == 'beard':
        col(ctx, ap['hair']); ctx.arc(lk * 0.5, hy + 8, 46, 0.05 * PI, 0.95 * PI); ctx.fill()
        col(ctx, ap['skin']); ctx.save(); ctx.translate(lk, hy + 16); ctx.scale(1.2, 0.7); ctx.arc(0, 0, 16, 0, 2 * PI); ctx.restore(); ctx.fill()
    # cheeks
    col(ctx, '#FF8A8A', 0.45); ctx.arc(-24 + lk, hy + 10, 9, 0, 2 * PI); ctx.fill(); ctx.arc(30 + lk, hy + 10, 9, 0, 2 * PI); ctx.fill()
    mood = p['mood']; blink = (t % 3.3) < 0.12 and mood in ('happy', 'calm', 'talk')
    ex = (-14 + lk, 18 + lk)
    col(ctx, '#1A1A1A')
    if mood == 'dizzy':
        ctx.set_line_width(4)
        for e in ex:
            ctx.move_to(e - 7, hy - 9); ctx.line_to(e + 7, hy + 5); ctx.stroke(); ctx.move_to(e + 7, hy - 9); ctx.line_to(e - 7, hy + 5); ctx.stroke()
    elif mood in ('sleep', 'laugh', 'love'):
        ctx.set_line_width(4.5)
        for e in ex:
            if mood == 'sleep': ctx.arc(e, hy - 4, 7, 0.1 * PI, 0.9 * PI)
            else: ctx.arc_negative(e, hy, 7, -0.1 * PI, -0.9 * PI)
            ctx.stroke()
    elif mood in ('shock', 'yawn'):
        for e in ex:
            if mood == 'yawn':
                ctx.set_line_width(4.5); ctx.move_to(e - 7, hy - 2); ctx.line_to(e + 7, hy - 2); ctx.stroke()
            else:
                col(ctx, WHT); ctx.arc(e, hy - 2, 11, 0, 2 * PI); ctx.fill(); col(ctx, '#1A1A1A'); ctx.arc(e + 1, hy - 2, 5, 0, 2 * PI); ctx.fill()
    else:
        for e in ex:
            if blink:
                ctx.set_line_width(4); ctx.move_to(e - 6, hy - 2); ctx.line_to(e + 6, hy - 2); ctx.stroke()
            else:
                ctx.save(); ctx.translate(e, hy - 2); ctx.scale(1, 1.3); ctx.arc(0, 0, 7, 0, 2 * PI); ctx.restore(); ctx.fill()
                col(ctx, WHT); ctx.arc(e + 2, hy - 6, 2.4, 0, 2 * PI); ctx.fill(); col(ctx, '#1A1A1A')
    mx = 2 + lk; ctx.set_line_width(5)
    if mood == 'happy' or mood == 'love':
        ctx.arc(mx, hy + 14, 14, 0.15 * PI, 0.85 * PI); ctx.stroke()
    elif mood == 'calm':
        ctx.move_to(mx - 8, hy + 22); ctx.line_to(mx + 8, hy + 22); ctx.stroke()
    elif mood == 'talk':
        o = 3 + 9 * abs(math.sin(t * 13)) * (0.6 + 0.4 * abs(math.sin(t * 3.7)))
        col(ctx, '#6B1F2A'); ctx.save(); ctx.translate(mx, hy + 22); ctx.scale(1, o / 10); ctx.arc(0, 0, 11, 0, 2 * PI); ctx.restore(); ctx.fill()
    elif mood == 'laugh':
        col(ctx, '#6B1F2A'); ctx.move_to(mx - 18, hy + 12); ctx.line_to(mx + 18, hy + 12); ctx.arc(mx, hy + 12, 18, 0, PI); ctx.fill()
        col(ctx, '#FF7A8A'); ctx.arc(mx, hy + 24, 8, 0, PI); ctx.fill()
    elif mood in ('worried', 'dizzy'):
        ctx.save(); ctx.translate(mx, hy + 22); ctx.scale(1, 1.3); ctx.arc(0, 0, 6, 0, 2 * PI); ctx.restore(); ctx.fill()
    elif mood == 'shock':
        col(ctx, '#5A1A1A'); ctx.save(); ctx.translate(mx, hy + 24); ctx.scale(1, 1.3); ctx.arc(0, 0, 11, 0, 2 * PI); ctx.restore(); ctx.fill()
    elif mood == 'yawn':
        col(ctx, '#5A1A1A'); ctx.save(); ctx.translate(mx, hy + 24); ctx.scale(0.9, 1.4); ctx.arc(0, 0, 14, 0, 2 * PI); ctx.restore(); ctx.fill()
    elif mood == 'sleep':
        ctx.arc(mx, hy + 22, 5, 0, 2 * PI); ctx.stroke()
    if mood in ('worried', 'shock'):
        col(ctx, '#1A1A1A'); ctx.set_line_width(4)
        ctx.move_to(ex[0] - 9, hy - 20); ctx.line_to(ex[0] + 5, hy - 15); ctx.stroke(); ctx.move_to(ex[1] + 9, hy - 20); ctx.line_to(ex[1] - 5, hy - 15); ctx.stroke()
    if ap.get('glasses'):
        col(ctx, '#1A1A1A'); ctx.set_line_width(3.5)
        for e in ex: ctx.new_path(); ctx.arc(e, hy - 2, 13, 0, 2 * PI); ctx.stroke()
        ctx.move_to(ex[0] + 13, hy - 4); ctx.line_to(ex[1] - 13, hy - 4); ctx.stroke()
    if st == 'mustache':
        col(ctx, ap['hair']); ctx.save(); ctx.translate(mx, hy + 8); ctx.scale(1.6, 0.6); ctx.arc(0, 0, 12, PI, 2 * PI); ctx.restore(); ctx.fill()
    if helmet:
        ctx.save(); ctx.translate(0, p['hdy'])
        col(ctx, ap['hc']); ctx.arc(0, hy - 12, 54, PI, 2 * PI); ctx.fill(); rrect(ctx, -66, hy - 18, 132, 15, 7); ctx.fill()
        col(ctx, '#000000', 0.12); rrect(ctx, -8, hy - 66, 16, 52, 7); ctx.fill()
        col(ctx, WHT, 0.45); ctx.arc(-22, hy - 42, 9, 0, 2 * PI); ctx.fill()
        ctx.restore()
    ctx.restore()

# ---------------- outline (sticker) rendering ----------------
DIRS = [(math.cos(a), math.sin(a)) for a in [i * 2 * PI / 12 for i in range(12)]]
def outlined(ctx, fn, wx, wy, half, ol=7):
    m = ctx.get_matrix(); z = math.hypot(m.xx, m.yx)
    sx, sy = m.transform_point(wx, wy)
    side = int(2 * half * z) + 2 * int(ol * z + 4)
    ox, oy = int(sx - side / 2), int(sy - side / 2)
    if ox > W or oy > H or ox + side < 0 or oy + side < 0: return
    tmp = cairo.ImageSurface(cairo.FORMAT_ARGB32, side, side); c2 = cairo.Context(tmp)
    c2.set_matrix(cairo.Matrix(m.xx, m.yx, m.xy, m.yy, m.x0 - ox, m.y0 - oy))
    fn(c2)
    r = ol * z
    ctx.save(); ctx.identity_matrix()
    col(ctx, OUT)
    for dx, dy in DIRS: ctx.mask_surface(tmp, ox + dx * r, oy + dy * r)
    ctx.set_source_surface(tmp, ox, oy); ctx.paint(); ctx.restore()

def shadow(ctx, x, gy, s=S, a=0.2):
    col(ctx, '#000000', a); ctx.save(); ctx.translate(x, gy + 4); ctx.scale(1, 0.16); ctx.arc(0, 0, 64 * s / 0.8, 0, 2 * PI); ctx.restore(); ctx.fill()

def char(ctx, name, p, t):
    if p.get('gy') is not None and p['y'] > p['gy'] - 160 * p['s'] / 0.8: shadow(ctx, p['x'], p['gy'], p['s'])
    hx_, hy_ = to_world(p, 0, -110)
    outlined(ctx, lambda c: draw_char(c, name, p, t), hx_, hy_, 330 * p['s'] / 0.8 * max(1, p.get('sq', 1)))

# ---------------- text ----------------
def otext(ctx, s, x, y, size, fill=WHT, w='black', ol=None, a=1.0, align='c', olc=OUT):
    fam, wt = FONTS[w]; ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL, wt); ctx.set_font_size(size)
    ol = size * 0.16 if ol is None else ol
    lines = s.split('\n'); lh = size * 1.15; y0 = y - (len(lines) - 1) * lh / 2
    for i, ln in enumerate(lines):
        tw = ctx.text_extents(ln).x_advance
        xx = x - tw / 2 if align == 'c' else x
        ctx.new_path(); ctx.move_to(xx, y0 + i * lh + size * 0.36); ctx.text_path(ln)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND); col(ctx, olc, a); ctx.set_line_width(ol * 2); ctx.stroke_preserve()
        col(ctx, fill, a); ctx.fill()

def title(ctx, s, t, t0, y=130, size=72, fill=WHT, t1=None):
    k = eob(prog(t, t0, t0 + 0.5), 1.6)
    if t1 is not None: k *= 1 - eio(prog(t, t1, t1 + 0.3))
    if k <= 0.01: return
    ctx.save(); ctx.translate(W / 2, y); ctx.scale(k, k); ctx.rotate(0.02 * math.sin(t * 2)); otext(ctx, s, 0, 0, size, fill, a=min(1, k)); ctx.restore()

def sbubble(ctx, x, y, s, txt, size=46, tail='left'):
    if s <= 0.01: return
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s)
    lines = txt.split('\n'); fam, wt = FONTS['black']; ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL, wt); ctx.set_font_size(size)
    w = max(ctx.text_extents(l).x_advance for l in lines) + 90; h = len(lines) * size * 1.2 + 60
    ctx.new_path(); rrect(ctx, -w / 2, -h / 2, w, h, 40)
    tx = -w / 4 if tail == 'left' else w / 4
    ctx.move_to(tx - 25, h / 2 - 2); ctx.line_to(tx - (60 if tail == 'left' else -60), h / 2 + 55); ctx.line_to(tx + 25, h / 2 - 2)
    col(ctx, OUT); ctx.set_line_width(14); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke_preserve(); col(ctx, WHT); ctx.fill()
    text(ctx, txt, 0, 0, size, OUT, 'black')
    ctx.restore()

# ---------------- backgrounds ----------------
def sunburst(ctx, t, c1, c2, cx=W / 2, cy=H / 2, n=18):
    col(ctx, c1); ctx.paint(); col(ctx, c2)
    for i in range(n):
        a0 = t * 0.15 + i * 2 * PI / n; a1 = a0 + PI / n
        ctx.move_to(cx, cy); ctx.line_to(cx + 3000 * math.cos(a0), cy + 3000 * math.sin(a0)); ctx.line_to(cx + 3000 * math.cos(a1), cy + 3000 * math.sin(a1)); ctx.close_path(); ctx.fill()
    rg = cairo.RadialGradient(cx, cy, 200, cx, cy, 1300); rg.add_color_stop_rgba(0, 1, 1, 1, 0); rg.add_color_stop_rgba(1, 0, 0, 0, 0.18); ctx.set_source(rg); ctx.paint()

random.seed(11)
CL = [(random.uniform(0, W), random.uniform(70, 300), random.uniform(0.8, 1.3), random.uniform(10, 22)) for _ in range(5)]
def cloud(ctx, x, y, sc, c=WHT):
    ctx.new_path()
    for dx, dy, r in ((0, 0, 40), (45, -22, 54), (98, 0, 42), (48, 14, 42)): ctx.arc(x + dx * sc, y + dy * sc, r * sc, 0, 2 * PI); ctx.new_sub_path()
    col(ctx, OUT); ctx.set_line_width(10); ctx.stroke_preserve(); col(ctx, c); ctx.fill()

def hills(ctx, t, top='#4FC3F7', bot='#C8F0FF', h1='#8BE06A', h2='#5CC14A', ground='#F7D794', sun=True):
    g = cairo.LinearGradient(0, 0, 0, 800); g.add_color_stop_rgba(0, *hx(top)); g.add_color_stop_rgba(1, *hx(bot)); ctx.set_source(g); ctx.paint()
    if sun:
        for k in range(10):
            a = t * 0.3 + k * PI / 5; col(ctx, '#FFE066', 0.5)
            ctx.move_to(1700, 170); ctx.arc(1700, 170, 170, a, a + PI / 10); ctx.close_path(); ctx.fill()
        ctx.arc(1700, 170, 78, 0, 2 * PI); col(ctx, OUT); ctx.set_line_width(10); ctx.stroke_preserve(); col(ctx, '#FFD43B'); ctx.fill()
    for (x, y, sc, sp) in CL: cloud(ctx, (x + t * sp) % (W + 400) - 200, y, sc)
    for (c, yb, amp, ph) in ((h1, 700, 70, 0.0), (h2, 760, 55, 1.7)):
        ctx.move_to(0, H); ctx.line_to(0, yb)
        for x in range(0, W + 41, 40): ctx.line_to(x, yb - amp * (0.5 + 0.5 * math.sin(x / 260 + ph)))
        ctx.line_to(W, H); ctx.close_path(); col(ctx, OUT); ctx.set_line_width(10); ctx.stroke_preserve(); col(ctx, c); ctx.fill()
    ctx.rectangle(-10, 820, W + 20, H); col(ctx, OUT); ctx.set_line_width(10); ctx.stroke_preserve(); col(ctx, ground); ctx.fill()
    col(ctx, '#E9C47A')
    for i in range(16):
        x = (i * 151) % W; ctx.save(); ctx.translate(x, 950 + (i % 3) * 40); ctx.scale(1, 0.3); ctx.arc(0, 0, 26, 0, 2 * PI); ctx.restore(); ctx.fill()

def cone(ctx, x, y=GY):
    ctx.new_path(); ctx.move_to(x - 28, y); ctx.line_to(x - 8, y - 80); ctx.line_to(x + 8, y - 80); ctx.line_to(x + 28, y); ctx.close_path()
    col(ctx, OUT); ctx.set_line_width(8); ctx.stroke_preserve(); col(ctx, ORA); ctx.fill()
    col(ctx, WHT); ctx.rectangle(x - 18, y - 50, 36, 12); ctx.fill()
    rrect(ctx, x - 40, y - 8, 80, 14, 5); col(ctx, OUT); ctx.stroke_preserve(); col(ctx, ORA); ctx.fill()

def ostroke(ctx, fillc, lw=8):
    col(ctx, OUT); ctx.set_line_width(lw); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke_preserve(); col(ctx, fillc); ctx.fill()

def zzz(ctx, x, y, t, k=1.0):
    for i in range(3):
        u = ((t * 0.7) + i / 3) % 1
        ctx.save(); ctx.translate(x + 90 * u + 14 * math.sin(u * 6), y - 160 * u); s = (0.5 + 0.8 * u) * k
        otext(ctx, 'Z', 0, 0, 64 * s, '#B9E6FF', a=1 - u); ctx.restore()

# =============== SCENES ===============
def s_intro(ctx, t, D):
    sunburst(ctx, t, '#FFC93C', '#FFD866')
    g = 980
    names = [('boss', 470), ('leyla', 790), ('ali', 1130), ('rauf', 1450)]
    for i, (nm, x) in enumerate(names):
        t0 = 1.0 + i * 0.18; u = prog(t, t0, t0 + 0.55)
        if u <= 0: continue
        jump = math.sin(PI * min(1, u)) * 260 if u < 1 else 0
        q = P0(x=x, gy=g, y=hip_y(g) + (1 - min(1, u * 3)) * 500 - jump)
        land = prog(t, t0 + 0.55, t0 + 0.8); q['sq'] = 1 - 0.18 * math.sin(PI * land) if 0 < land < 1 else 1
        if u < 1: q.update(la1=-2.6, ra1=2.6, mood='laugh')
        elif t > 2.4: wave(q, t + i) if i % 2 == 0 else thumbs(q)
        char(ctx, nm, q, t)
    k = eob(prog(t, 0.3, 0.9), 1.8)
    if k > 0.01:
        ctx.save(); ctx.translate(W / 2, 290); ctx.scale(k, k); ctx.rotate(-0.04 + 0.03 * math.sin(t * 2.5))
        fam, wt = FONTS['black']; ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL, wt); ctx.set_font_size(190)
        w1 = ctx.text_extents('Safe').x_advance; w2 = ctx.text_extents('Toon').x_advance; x0 = -(w1 + w2) / 2
        otext(ctx, 'Safe', x0, 0, 190, '#FF5A36', align='l', ol=16); otext(ctx, 'Toon', x0 + w1, 0, 190, WHT, align='l', ol=16)
        ctx.save(); ctx.translate(x0 + 70, -150); ctx.rotate(-0.25 + 0.08 * math.sin(t * 4)); ctx.new_path(); ctx.arc(0, 10, 52, PI, 2 * PI); ctx.close_path(); rrect(ctx, -66, 4, 132, 18, 9)
        col(ctx, OUT); ctx.set_line_width(12); ctx.stroke_preserve(); col(ctx, YEL); ctx.fill(); ctx.restore()
        ctx.restore()
    title(ctx, 'Safety at work — in cartoons', t, 1.6, 470, 58)

def s_hello(ctx, t, D):
    hills(ctx, t)
    cone(ctx, 300); cone(ctx, 1650)
    a = P0(x=-150, gy=GY, s=1.1, y=hip_y(GY, 1.1))
    move(a, t, 0.1, 1.6, -150, 760, 60)
    if t >= 1.6:
        a['x'] = 760
        if t < 3.6: wave(a, t); a['mood'] = 'talk'
        else: a.update(mood='talk', ra1=1.2 + 0.3 * math.sin(t * 3), ra2=0.9, rh='open', la1=-0.7, la2=-0.6)
    char(ctx, 'ali', a, t)
    sbubble(ctx, 1260, 330, eob(prog(t, 1.8, 2.3)) * (1 - eio(prog(t, 3.4, 3.7))), 'Hi! I\'m Ali.\nWelcome to SafeToon!', 56)
    sbubble(ctx, 1260, 330, eob(prog(t, 3.7, 4.2)), 'We make cartoons\nabout safety at work.', 56)

def s_problem(ctx, t, D):
    hills(ctx, t, top='#5BC0EB', h1='#9BE564', h2='#6CC551')
    title(ctx, 'Every day, people get hurt at work…', t, 0.2, 120, 62, t1=5.6)
    title(ctx, '…often because of one small mistake.', t, 6.0, 120, 62, fill=YEL)
    # 1. rauf bumps head into a pipe
    px = 360
    ctx.new_path(); rrect(ctx, px - 40, 612, 300, 34, 17); ostroke(ctx, '#9AA7B8')
    r = P0(x=40, gy=GY)
    if t < 1.6: move(r, t, 0.3, 1.6, 40, px - 40, 46)
    else:
        u = t - 1.6; r.update(x=px - 40 - 90 * eoc(prog(t, 1.6, 2.0)), rot=-0.25 * math.sin(PI * prog(t, 1.6, 2.2)), mood='dizzy' if t < 5 else 'worried',
                              la1=-0.4, ra1=1.9, ra2=1.7, head=-0.15)
    char(ctx, 'rauf', r, t)
    if t > 1.6: hx_, hy_ = to_world(r, 0, -210); stars(ctx, hx_, hy_ - 10, t)
    burst(ctx, px - 30, 630, t, 1.6, WHT, 10, 80)
    # 2. leyla trips over a bucket
    bx = 990
    l = P0(x=640, gy=GY)
    if t < 2.9: move(l, t, 1.4, 2.9, 640, bx - 110, 46)
    else:
        k = eoc(prog(t, 2.9, 3.3))
        l.update(x=bx - 110 + 150 * k, y=lerp(hip_y(), GY - 42, k), rot=1.5 * k, mood='shock' if t < 3.4 else 'dizzy',
                 ll1=0.6 * k, rl1=0.4 * k, ll2=0, rl2=0, la1=lerp(-0.1, 2.6, k), ra1=lerp(0.1, 2.9, k), la2=0.1, ra2=0.1)
    char(ctx, 'leyla', l, t)
    bk = eoc(prog(t, 2.9, 3.4)); brot = 1.6 * bk
    ctx.save(); ctx.translate(bx + 60 * bk, GY - 30 * math.sin(PI * bk)); ctx.rotate(brot)
    ctx.new_path(); ctx.move_to(-34, -70); ctx.line_to(34, -70); ctx.line_to(26, 0); ctx.line_to(-26, 0); ctx.close_path(); ostroke(ctx, '#4D96FF')
    ctx.restore()
    if t > 3.4: hx_, hy_ = to_world(l, 0, -210); stars(ctx, hx_, hy_, t)
    # 3. boss drops hammer on foot
    b = P0(x=1500, gy=GY, f=-1)
    hb = 4.2
    if t < hb: b.update(ra1=1.0, ra2=0.8, mood='calm')
    else:
        u = t - hb - 0.35
        if u > 0:
            hop = abs(math.sin(u * 9)) * 50
            b.update(y=hip_y() - hop, ll1=-0.2, ll2=0.0, rl1=1.1, rl2=1.9, mood='shock', la1=-2.4 + 0.4 * math.sin(t * 15), ra1=0.9, ra2=1.6)
    char(ctx, 'boss', b, t)
    if t < hb: hxp, hyp = hand_world(b, 1); hr = 0.4
    else:
        k = prog(t, hb, hb + 0.35); hx0, hy0 = 1500 - 70, 640
        hxp, hyp = lerp(hx0, 1500 - 30, k), lerp(hy0, GY - 20, k * k); hr = 0.4 + 5 * k
    if t < hb + 0.35 or True:
        ctx.save(); ctx.translate(hxp, hyp); ctx.rotate(hr if t >= hb else 0.4)
        ctx.new_path(); rrect(ctx, -6, -10, 12, 70, 5); ostroke(ctx, '#B07A43', 6); ctx.new_path(); rrect(ctx, -28, -26, 56, 22, 6); ostroke(ctx, '#7D8DA3', 6)
        ctx.restore()
    burst(ctx, 1470, GY - 20, t, hb + 0.35, YEL, 10, 70)

def s_rules(ctx, t, D):
    col(ctx, '#7B6CF6'); ctx.paint()
    for x in range(0, W, 120): col(ctx, '#8A7CF8'); ctx.rectangle(x, 0, 60, 820); ctx.fill()
    ctx.new_path(); rrect(ctx, 1150, 160, 600, 360, 20); ostroke(ctx, WHT, 12)
    for i in range(6):
        thick(ctx, 1210, 220 + i * 50, 1210 + 380 + 80 * math.sin(i * 1.7), 220 + i * 50, 8, '#B9C3D3')
    ctx.new_path(); ctx.rectangle(-10, 820, W + 20, 300); ostroke(ctx, '#F4B860', 10)
    for x in range(0, W, 160): thick(ctx, x, 830, x, H, 4, '#D99A40')
    title(ctx, 'Long rules are hard to remember…', t, 0.3, 110, 64)
    # boss with long scroll
    b = P0(x=1530, gy=GY, f=-1, mood='talk')
    b.update(ra1=1.1, ra2=0.5, la1=-1.1, la2=-0.5)
    char(ctx, 'boss', b, t)
    sl = 60 + 460 * eio(prog(t, 0.6, 4.0))
    ctx.new_path(); rrect(ctx, 1260, 560, 160, sl, 10); ostroke(ctx, '#FFF3D1', 7)
    for i in range(int(sl / 30)): thick(ctx, 1280, 590 + i * 30, 1400 - 30 * (i % 3), 590 + i * 30, 4, '#C9B98A')
    ctx.new_path(); rrect(ctx, 1250, 548, 180, 26, 13); ostroke(ctx, '#E8D6A0', 6)
    ctx.new_path(); rrect(ctx, 1250, 548 + sl, 180, 26, 13); ostroke(ctx, '#E8D6A0', 6)
    # sleepy crew
    for i, (nm, x, ts) in enumerate((('rauf', 320, 2.2), ('leyla', 620, 3.0), ('ali', 920, 3.8))):
        q = P0(x=x, gy=GY, mood='calm')
        if t > ts - 0.8: q['mood'] = 'yawn'; q.update(la1=-2.2, la2=-1.4) if i == 1 else None
        if t > ts:
            k = eio(prog(t, ts, ts + 0.6)); q.update(mood='sleep', head=0.35 * k, tilt=0.08 * k, la1=-0.1, ra1=0.1)
            q['y'] += 6 * math.sin(t * 2)
        char(ctx, nm, q, t)
        if t > ts + 0.3: zzz(ctx, x + 40, 520, t + i)

def s_idea(ctx, t, D):
    col(ctx, '#7B6CF6'); ctx.paint()
    for x in range(0, W, 120): col(ctx, '#8A7CF8'); ctx.rectangle(x, 0, 60, 820); ctx.fill()
    ctx.new_path(); ctx.rectangle(-10, 820, W + 20, 300); ostroke(ctx, '#F4B860', 10)
    for x in range(0, W, 160): thick(ctx, x, 830, x, H, 4, '#D99A40')
    title(ctx, '…but stories are easy to remember!', t, 2.0, 110, 64, fill=YEL)
    # TV
    k = eob(prog(t, 1.2, 1.8), 1.5)
    if k > 0.01:
        ctx.save(); ctx.translate(1350, 470); ctx.scale(k, k)
        thick(ctx, -60, 260, -100, 330, 14, OUT); thick(ctx, 60, 260, 100, 330, 14, OUT)
        ctx.new_path(); rrect(ctx, -330, -230, 660, 480, 50); ostroke(ctx, '#FF5A36', 12)
        ctx.new_path(); rrect(ctx, -290, -190, 580, 380, 28); ostroke(ctx, '#5BC0EB', 8)
        ctx.save(); rrect(ctx, -290, -190, 580, 380, 28); ctx.clip()
        col(ctx, '#9BE564'); ctx.rectangle(-290, 110, 580, 90); ctx.fill()
        ts = (t - 1.8) % 3.0
        mini = P0(x=-120 + 80 * min(ts, 1.5), y=110 - 0.5 * FOOT, s=0.5, gy=None, helmet=ts > 1.6)
        if ts < 1.5: walk(mini, ts * 8)
        else: thumbs(mini); mini['mood'] = 'happy'
        if ts > 1.6: mini['hdy'] = -200 * (1 - eob(prog(ts, 1.6, 2.0)))
        draw_char(ctx, 'ali', mini, t)
        if ts > 2.0:
            ctx.save(); ctx.translate(170, -80); s = eob(prog(ts, 2.0, 2.3)); ctx.scale(s, s); col(ctx, GRN); ctx.arc(0, 0, 50, 0, 2 * PI); ctx.fill(); icon(ctx, 'check', 0, 0, 0.75, WHT); ctx.restore()
        ctx.restore()
        ctx.restore()
    for i, (nm, x) in enumerate((('rauf', 250), ('leyla', 520), ('ali', 800))):
        q = P0(x=x, gy=GY, mood='sleep', head=0.35)
        if t > 0.9 + i * 0.15:
            k = prog(t, 0.9 + i * 0.15, 1.3 + i * 0.15)
            q.update(head=0.35 * (1 - k), mood='shock' if t < 1.8 else 'laugh', look=5)
            if t > 1.8:
                q['y'] -= 26 * abs(math.sin((t - 1.8) * 7 + i)); q.update(la1=-2.0 - 0.3 * math.sin(t * 7), ra1=2.0 + 0.3 * math.sin(t * 7 + i), la2=-0.4, ra2=0.4)
        else: zzz(ctx, x + 40, 520, t + i)
        char(ctx, nm, q, t)
    # lightbulb over ali
    lk = eob(prog(t, 0.5, 0.9), 2.0)
    if lk > 0.01 and t < 2.6:
        ctx.save(); ctx.translate(800, 380); ctx.scale(lk, lk)
        for j in range(8):
            a = j * PI / 4; thick(ctx, 70 * math.cos(a), 70 * math.sin(a) - 10, 100 * math.cos(a), 100 * math.sin(a) - 10, 9, '#FFE066')
        ctx.new_path(); ctx.arc(0, -10, 46, 0, 2 * PI); ostroke(ctx, '#FFE066', 9)
        ctx.new_path(); rrect(ctx, -20, 30, 40, 30, 6); ostroke(ctx, '#9AA7B8', 7)
        ctx.restore()

def panel(ctx, x, y, w, h, t, t0, fn, lab, c):
    k = eob(prog(t, t0, t0 + 0.5), 1.5)
    if k <= 0.01: return
    ctx.save(); ctx.translate(x + w / 2, y + h / 2); ctx.scale(k, k); ctx.rotate(0.03 * (1 if c == GRN else -1)); ctx.translate(-w / 2, -h / 2)
    ctx.new_path(); rrect(ctx, 0, 0, w, h, 30); col(ctx, OUT); ctx.set_line_width(22); ctx.stroke()
    ctx.save(); rrect(ctx, 0, 0, w, h, 30); ctx.clip()
    col(ctx, '#BDEBFF'); ctx.paint(); col(ctx, '#9BE564'); ctx.rectangle(0, h - 120, w, 120); ctx.fill()
    fn(ctx, t - t0, w, h)
    ctx.restore()
    ctx.new_path(); rrect(ctx, 0, 0, w, h, 30); col(ctx, OUT); ctx.set_line_width(12); ctx.stroke()
    ctx.new_path(); lw = text_w(ctx, lab, 44, 'black') + 70; rrect(ctx, w / 2 - lw / 2, h - 40, lw, 80, 40); ostroke(ctx, c, 10)
    text(ctx, lab, w / 2, h, 44, WHT, 'black')
    ctx.restore()

def brick(ctx, x, y, r=0):
    ctx.save(); ctx.translate(x, y); ctx.rotate(r); ctx.new_path(); rrect(ctx, -36, -20, 72, 40, 6); ostroke(ctx, '#E4572E', 6)
    thick(ctx, -36, 0, 36, 0, 3, '#B33A1A'); ctx.restore()

def mini_scene(ctx, lt, w, h, kind):
    gy = h - 110; s = 0.62
    a = P0(x=w / 2 - 20, y=gy - s * FOOT, s=s, gy=gy, helmet=(kind == 'safe'))
    by = lerp(-60, gy - s * FOOT - 0.62 * 240, prog(lt, 0.6, 1.1) ** 2)
    if kind == 'mistake':
        walk(a, lt * 7) if lt < 2.5 else None; a['x'] = 120 + 45 * min(lt, 2.5); a['mood'] = 'happy'
        thick(ctx, w - 120, 0, w - 120, 90, 6, '#555555'); brick(ctx, w - 120, 110, 0.1 * math.sin(lt * 3))
        cone(ctx, w - 60, gy)
    elif kind == 'oops':
        a.update(mood='dizzy' if lt > 1.1 else 'happy', x=w / 2 - 20)
        if lt > 1.1: a.update(la1=-2.0, la2=-1.6, head=0.2 * math.sin(lt * 6)); a['y'] += 0
        if lt < 1.1: brick(ctx, w / 2 - 20, by, lt * 3)
        else: brick(ctx, w / 2 + 120, gy - 20, 0.5)
    else:
        a.update(x=w / 2 - 20, mood='happy')
        if lt < 1.1: brick(ctx, w / 2 - 20, by, lt * 3)
        else:
            u = lt - 1.1; brick(ctx, w / 2 - 20 + 200 * u, by - 260 * u + 500 * u * u, 1 + 6 * u); thumbs(a)
    if kind != 'mistake': a['x'] = w / 2 - 20
    outlined(ctx, lambda c: draw_char(c, 'ali', a, lt + 1), *to_world(a, 0, -110), 330 * s / 0.8, 6)
    if kind == 'oops' and lt > 1.1: hx_, hy_ = to_world(a, 0, -230); stars(ctx, hx_, hy_, lt)
    if kind != 'mistake': burst(ctx, w / 2 - 20, gy - s * FOOT - 0.62 * 250, lt, 1.1, YEL if kind == 'safe' else WHT, 10, 70)

def s_how(ctx, t, D):
    sunburst(ctx, t, '#2EC4B6', '#3DD5C7')
    title(ctx, 'Every episode shows:', t, 0.2, 110, 64)
    pw, ph = 520, 620; gap = 70; x0 = (W - 3 * pw - 2 * gap) / 2; y = 250
    panel(ctx, x0, y, pw, ph, t, 0.8, lambda c, lt, w, h: mini_scene(c, lt, w, h, 'mistake'), '1. Mistake', RED)
    panel(ctx, x0 + pw + gap, y, pw, ph, t, 3.4, lambda c, lt, w, h: mini_scene(c, lt, w, h, 'oops'), '2. Result', ORA)
    panel(ctx, x0 + 2 * (pw + gap), y, pw, ph, t, 6.4, lambda c, lt, w, h: mini_scene(c, lt, w, h, 'safe'), '3. Safe way', GRN)

def house(ctx, x, gy, w, h, c, roof, lit=1.0):
    ctx.new_path(); ctx.rectangle(x - w / 2, gy - h, w, h); ostroke(ctx, c, 9)
    ctx.new_path(); ctx.move_to(x - w / 2 - 30, gy - h); ctx.line_to(x, gy - h - h * 0.6); ctx.line_to(x + w / 2 + 30, gy - h); ctx.close_path(); ostroke(ctx, roof, 9)
    for dx in (-w / 4, w / 4):
        ctx.new_path(); rrect(ctx, x + dx - 30, gy - h * 0.75, 60, 60, 8); ostroke(ctx, '#FFE38A' if lit > 0.5 else '#5E6E80', 7)
    ctx.new_path(); rrect(ctx, x - 34, gy - 120, 68, 120, 10); ostroke(ctx, '#8A5A3C', 7)

def heart(ctx, x, y, s, a=1.0):
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s); ctx.new_path()
    ctx.move_to(0, 30); ctx.curve_to(-60, -10, -30, -60, 0, -28); ctx.curve_to(30, -60, 60, -10, 0, 30); ctx.close_path()
    col(ctx, OUT, a); ctx.set_line_width(8); ctx.stroke_preserve(); col(ctx, '#FF4D6D', a); ctx.fill(); ctx.restore()

def s_goal(ctx, t, D):
    g = cairo.LinearGradient(0, 0, 0, 800)
    for st, c in ((0, '#FF7E5F'), (0.55, '#FEB47B'), (1, '#FFE3A3')): g.add_color_stop_rgba(st, *hx(c))
    ctx.set_source(g); ctx.paint()
    ctx.new_path(); ctx.arc(W / 2, 720, 190, PI, 2 * PI); ostroke(ctx, '#FFD43B', 10)
    for (c, yb, amp, ph) in (('#E0779B', 720, 60, 0.4), ('#B85C8A', 780, 45, 2.0)):
        ctx.new_path(); ctx.move_to(0, H); ctx.line_to(0, yb)
        for x in range(0, W + 41, 40): ctx.line_to(x, yb - amp * (0.5 + 0.5 * math.sin(x / 240 + ph)))
        ctx.line_to(W, H); ctx.close_path(); ostroke(ctx, c, 10)
    ctx.new_path(); ctx.rectangle(-10, 830, W + 20, 300); ostroke(ctx, '#8E5A9E', 10)
    house(ctx, 1560, GY + 10, 300, 230, '#FFF1D6', '#E4572E')
    # family at door
    kid = P0(x=1470, gy=GY, s=0.48, y=hip_y(GY, 0.48), helmet=False, mood='happy')
    wife = P0(x=1660, gy=GY, s=0.75, y=hip_y(GY, 0.75), helmet=False, mood='happy', f=-1)
    arrive = 6.2
    if t > arrive:
        kid['x'] = lerp(1470, 1220, eio(prog(t, arrive, arrive + 1.0)))
        if t < arrive + 1.0: walk(kid, t * 14); kid['f'] = -1
        kid['y'] -= 60 * abs(math.sin((t - arrive) * 6)) if t > arrive + 1.0 else 0
        kid.update(la1=-2.6, ra1=2.6, mood='laugh') if t > arrive + 1.0 else None
        wave(wife, t)
    # workers walk home
    for i, nm in enumerate(('rauf', 'leyla', 'ali')):
        q = P0(gy=GY)
        x1 = 1120 - i * 230
        move(q, t, 0.3 + i * 0.25, 6.6 + i * 0.25, -200 - i * 220, x1, 52)
        if t > 6.9 + i * 0.25:
            wave(q, t + i) if i != 1 else thumbs(q); q['mood'] = 'laugh'
        char(ctx, nm, q, t)
    char(ctx, 'wife', wife, t)
    char(ctx, 'kid', kid, t)
    if t > arrive + 1.2:
        for j in range(5):
            u = ((t - arrive - 1.2) * 0.5 + j / 5) % 1
            heart(ctx, 1000 + j * 90 + 30 * math.sin(u * 8 + j), 600 - 300 * u, 0.6 + 0.3 * u, 1 - u)
    title(ctx, 'Our goal:', t, 0.4, 120, 70, fill=YEL)
    title(ctx, 'everyone goes home safe — every day.', t, 1.0, 215, 66)

def s_who(ctx, t, D):
    sunburst(ctx, t, '#4D96FF', '#5BA4FF')
    title(ctx, 'For workers, supervisors and companies', t, 0.2, 110, 62)
    g = 840
    for i, (nm, lab) in enumerate((('ali', 'Workers'), ('boss', 'Supervisors'), ('leyla', 'Companies'))):
        x = 420 + i * 540; k = eob(prog(t, 0.6 + i * 0.3, 1.1 + i * 0.3), 1.6)
        if k <= 0.01: continue
        q = P0(x=x, gy=g, s=1.0, y=hip_y(g, 1.0) - 300 * (1 - k))
        if t > 1.8: (wave(q, t + i) if i == 0 else thumbs(q)); q['mood'] = 'happy'
        if i == 2:
            ctx.save(); ctx.translate(x + 150, g); ctx.new_path(); ctx.rectangle(-60, -320, 120, 320); ostroke(ctx, '#FFD43B', 9)
            for wy in range(-290, -30, 60):
                for wx in (-30, 10): col(ctx, '#4D96FF'); ctx.rectangle(wx, wy, 22, 30); ctx.fill()
            ctx.restore()
        char(ctx, nm, q, t)
        otext(ctx, lab, x, g + 80, 50, YEL)
    for i, code in enumerate(('EN', 'AZ', 'RU')):
        s = eob(prog(t, 2.4 + i * 0.2, 2.9 + i * 0.2), 1.8)
        if s <= 0.01: continue
        ctx.save(); ctx.translate(W / 2 + (i - 1) * 240, 260); ctx.scale(s, s); ctx.rotate(0.05 * math.sin(t * 3 + i))
        ctx.new_path(); rrect(ctx, -95, -50, 190, 100, 50); ostroke(ctx, (GRN, '#FF5A36', RED)[i], 10)
        otext(ctx, code, 0, 0, 58, WHT, ol=0.01); ctx.restore()

def s_cta(ctx, t, D):
    sunburst(ctx, t, '#FFC93C', '#FFD866')
    k = eob(prog(t, 0.2, 0.7), 1.8)
    if k > 0.01:
        ctx.save(); ctx.translate(W / 2, 200); ctx.scale(k, k)
        fam, wt = FONTS['black']; ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL, wt); ctx.set_font_size(150)
        w1 = ctx.text_extents('Safe').x_advance; w2 = ctx.text_extents('Toon').x_advance; x0 = -(w1 + w2) / 2
        otext(ctx, 'Safe', x0, 0, 150, '#FF5A36', align='l', ol=14); otext(ctx, 'Toon', x0 + w1, 0, 150, WHT, align='l', ol=14); ctx.restore()
    title(ctx, 'Watch.  Share.  Stay safe.', t, 0.8, 350, 70)
    b = eob(prog(t, 1.4, 1.9), 1.6)
    if b > 0.01:
        pul = 1 + 0.05 * math.sin(t * 7); ctx.save(); ctx.translate(W / 2, 520); ctx.scale(b * pul, b * pul)
        ctx.new_path(); rrect(ctx, -300, -62, 600, 124, 62); ostroke(ctx, RED, 12)
        ctx.save(); ctx.translate(-210, -4); ctx.rotate(0.35 * math.sin(t * 14)); icon(ctx, 'bell', 0, 0, 0.75, WHT); ctx.restore()
        text(ctx, 'Subscribe', 40, 0, 60, WHT, 'black'); ctx.restore()
    g = 1000
    for i, nm in enumerate(('boss', 'leyla', 'ali', 'rauf')):
        x = [300, 620, 1300, 1620][i]
        q = P0(x=x, gy=g, s=0.85, y=hip_y(g, 0.85) - 40 * abs(math.sin(t * 4 + i)), f=1 if i < 2 else -1, mood='laugh')
        wave(q, t + i) if i % 2 == 0 else thumbs(q)
        char(ctx, nm, q, t)

SC = [(s_intro, 5.0), (s_hello, 6.5), (s_problem, 10.5), (s_rules, 7.5), (s_idea, 8.0), (s_how, 10.0),
      (s_goal, 11.0), (s_who, 7.0), (s_cta, 6.5)]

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
    fn, D = SC[idx]; n = int(round(D * FPS)); out = f'ex{idx}.mp4'; tmp = out + '.part.mp4'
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
