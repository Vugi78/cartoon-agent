"""Backgrounds, props and on-screen graphics for SafeToon (sticker style)."""
import math
import random
import cairo
from rig import OUT, PI, col, hx, shade, blob, rrect, limb, clamp, prog, lerp, smooth

W, H, FPS = 1920, 1080, 30
GY = 900
FONT_BLACK = 'Segoe UI'
FONT_BOLD = 'Segoe UI Semibold'
YEL, ORA, GRN, RED, WHT = '#FFC93C', '#FF7A1A', '#2ED47A', '#FF4D5A', '#F5F7FA'


def eob(k, s=1.7):
    k = clamp(k)
    k -= 1
    return k * k * ((s + 1) * k + s) + 1


# ---------------------------------------------------------------- text
def otext(ctx, s, x, y, size, fill=WHT, font=FONT_BLACK, ol=None, a=1.0, align='c'):
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if font == FONT_BLACK else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    ol = size * 0.15 if ol is None else ol
    lines = s.split('\n')
    lh = size * 1.18
    y0 = y - (len(lines) - 1) * lh / 2
    for i, ln in enumerate(lines):
        e = ctx.text_extents(ln)
        xx = x - e.x_advance / 2 if align == 'c' else x
        ctx.new_path()
        ctx.move_to(xx, y0 + i * lh + size * 0.36)
        ctx.text_path(ln)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        col(ctx, OUT, a)
        ctx.set_line_width(ol * 2)
        ctx.stroke_preserve()
        col(ctx, fill, a)
        ctx.fill()


def text_w(ctx, s, size, font=FONT_BLACK):
    ctx.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if font == FONT_BLACK else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    return ctx.text_extents(s).x_advance


def chip(ctx, label, color, t, t0, x=W / 2, y=110, icon=None):
    k = eob(prog(t, t0, t0 + 0.45))
    if k <= 0.01:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(k, k)
    ctx.rotate(-0.03)
    w = text_w(ctx, label, 64) + 150
    ctx.new_path()
    rrect(ctx, -w / 2, -52, w, 104, 52)
    blob(ctx, color, 7)
    ix = -w / 2 + 62
    ctx.new_path()
    ctx.arc(ix, 0, 32, 0, 2 * PI)
    col(ctx, WHT)
    ctx.fill()
    col(ctx, color)
    ctx.set_line_width(10)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.new_path()
    if icon == 'x':
        ctx.move_to(ix - 13, -13); ctx.line_to(ix + 13, 13)
        ctx.move_to(ix + 13, -13); ctx.line_to(ix - 13, 13)
    else:
        ctx.move_to(ix - 15, 1); ctx.line_to(ix - 4, 12); ctx.line_to(ix + 15, -11)
    ctx.stroke()
    otext(ctx, label, 34, 0, 64, WHT, ol=0.01)
    ctx.restore()


def caption(ctx, s, t, t0, t1=None, y=1000, size=58, fill=WHT):
    k = eob(prog(t, t0, t0 + 0.4))
    if t1 is not None:
        k *= 1 - smooth(prog(t, t1, t1 + 0.25))
    if k <= 0.01:
        return
    ctx.save()
    ctx.translate(W / 2, y)
    ctx.scale(k, k)
    w = text_w(ctx, s, size) + 90
    ctx.new_path()
    rrect(ctx, -w / 2, -size * 0.85, w, size * 1.7, size * 0.85)
    col(ctx, OUT, 0.82)
    ctx.fill()
    otext(ctx, s, 0, 0, size, fill, ol=0.01)
    ctx.restore()


def checklist(ctx, items, t, x=110, y=190, size=50):
    for i, (txt, t0) in enumerate(items):
        k = eob(prog(t, t0, t0 + 0.4))
        if k <= 0.01:
            continue
        yy = y + i * 98
        ctx.save()
        ctx.translate(x + 44, yy)
        ctx.scale(k, k)
        w = text_w(ctx, txt, size) + 140
        ctx.new_path()
        rrect(ctx, -44, -42, w, 84, 42)
        blob(ctx, WHT, 6)
        ctx.new_path()
        ctx.arc(0, 0, 28, 0, 2 * PI)
        col(ctx, GRN)
        ctx.fill()
        col(ctx, WHT)
        ctx.set_line_width(8)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.new_path()
        ctx.move_to(-12, 1); ctx.line_to(-3, 10); ctx.line_to(13, -9)
        ctx.stroke()
        otext(ctx, txt, 48, 0, size, OUT, ol=0.01, align='l')
        ctx.restore()


def big_x(ctx, t, t0, x=W / 2, y=470):
    k = eob(prog(t, t0, t0 + 0.35), 2.2)
    if k <= 0.01:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(k, k)
    ctx.rotate(0.05 * math.sin(t * 3))
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for lw, c in ((86, OUT), (60, RED)):
        ctx.set_line_width(lw)
        col(ctx, c)
        ctx.new_path()
        ctx.move_to(-150, -150); ctx.line_to(150, 150)
        ctx.move_to(150, -150); ctx.line_to(-150, 150)
        ctx.stroke()
    ctx.restore()


def red_tint(ctx, k):
    if k <= 0:
        return
    col(ctx, '#FF2A3A', 0.28 * k)
    ctx.paint()
    g = cairo.RadialGradient(W / 2, H / 2, 300, W / 2, H / 2, 1200)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0.3, 0, 0, 0.45 * k)
    ctx.set_source(g)
    ctx.paint()


def logo(ctx, x, y, size, t, k=1.0):
    if k <= 0.01:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(k, k)
    ctx.rotate(-0.04 + 0.02 * math.sin(t * 2.4))
    w1 = text_w(ctx, 'Safe', size)
    w2 = text_w(ctx, 'Toon', size)
    x0 = -(w1 + w2) / 2
    otext(ctx, 'Safe', x0, 0, size, '#FF5A36', align='l', ol=size * 0.085)
    otext(ctx, 'Toon', x0 + w1, 0, size, WHT, align='l', ol=size * 0.085)
    ctx.save()
    ctx.translate(x0 + size * 0.36, -size * 0.78)
    ctx.rotate(-0.25 + 0.06 * math.sin(t * 4))
    sc = size / 190
    ctx.scale(sc, sc)
    ctx.new_path()
    ctx.arc(0, 10, 52, PI, 2 * PI)
    ctx.close_path()
    rrect(ctx, -66, 4, 132, 18, 9)
    blob(ctx, YEL, 6)
    ctx.restore()
    ctx.restore()


def sunburst(ctx, t, c1, c2, cx=W / 2, cy=H / 2, n=18):
    col(ctx, c1)
    ctx.paint()
    col(ctx, c2)
    for i in range(n):
        a0 = t * 0.15 + i * 2 * PI / n
        a1 = a0 + PI / n
        ctx.new_path()
        ctx.move_to(cx, cy)
        ctx.line_to(cx + 3000 * math.cos(a0), cy + 3000 * math.sin(a0))
        ctx.line_to(cx + 3000 * math.cos(a1), cy + 3000 * math.sin(a1))
        ctx.close_path()
        ctx.fill()
    g = cairo.RadialGradient(cx, cy, 200, cx, cy, 1300)
    g.add_color_stop_rgba(0, 1, 1, 1, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.18)
    ctx.set_source(g)
    ctx.paint()


def wipe(ctx, k):
    """Hazard-stripe wipe; k 0..1 covers then uncovers the frame."""
    if k <= 0 or k >= 1:
        return
    cover = 1 - abs(2 * k - 1)
    x = lerp(-W * 0.2, W * 1.2, k)
    w = W * 1.4 * cover
    ctx.save()
    ctx.new_path()
    ctx.move_to(x - w / 2 - 200, 0)
    ctx.line_to(x + w / 2, 0)
    ctx.line_to(x + w / 2 + 200, H)
    ctx.line_to(x - w / 2, H)
    ctx.close_path()
    ctx.clip()
    col(ctx, YEL)
    ctx.paint()
    col(ctx, OUT)
    for i in range(-10, 40):
        xx = i * 120
        ctx.new_path()
        ctx.move_to(xx, 0); ctx.line_to(xx + 60, 0); ctx.line_to(xx + 60 - 400, H); ctx.line_to(xx - 400, H)
        ctx.close_path()
        ctx.fill()
    ctx.restore()


# ---------------------------------------------------------------- background
random.seed(7)
CLOUDS = [(random.uniform(0, W), random.uniform(70, 280), random.uniform(0.8, 1.3), random.uniform(8, 18)) for _ in range(6)]
CITY = []
x = -40
while x < W + 100:
    w = random.uniform(90, 170)
    CITY.append((x, random.uniform(140, 330), w))
    x += w + random.uniform(10, 40)
GRAVEL = [(random.uniform(0, W), random.uniform(GY + 20, H), random.uniform(10, 24)) for _ in range(40)]


def cloud(ctx, x, y, sc):
    ctx.new_path()
    for dx, dy, r in ((0, 0, 40), (45, -22, 54), (98, 0, 42), (48, 14, 42)):
        ctx.new_sub_path()
        ctx.arc(x + dx * sc, y + dy * sc, r * sc, 0, 2 * PI)
    col(ctx, OUT)
    ctx.set_line_width(9)
    ctx.stroke_preserve()
    col(ctx, WHT)
    ctx.fill()


def crane(ctx, t, x=1520, base=GY - 40):
    """Tower crane in the distance; hook load swings gently in the wind."""
    c = '#F2B33D'
    mast_top = 150
    ctx.save()
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.new_path()
    ctx.rectangle(x - 22, mast_top, 44, base - mast_top)
    blob(ctx, c, 5)
    col(ctx, shade(c, 0.75))
    ctx.set_line_width(4)
    for y in range(int(mast_top) + 10, int(base), 44):
        ctx.new_path(); ctx.move_to(x - 20, y); ctx.line_to(x + 20, y + 44); ctx.stroke()
        ctx.new_path(); ctx.move_to(x + 20, y); ctx.line_to(x - 20, y + 44); ctx.stroke()
    ctx.new_path()
    ctx.rectangle(x - 520, mast_top - 30, 760, 30)
    blob(ctx, c, 5)
    ctx.new_path()
    ctx.rectangle(x + 150, mast_top - 10, 90, 60)
    blob(ctx, '#8A97A8', 5)
    ctx.new_path()
    rrect(ctx, x - 40, mast_top + 2, 60, 50, 8)
    blob(ctx, '#6FC3F0', 5)
    hx_ = x - 380
    sw = 0.035 * math.sin(t * 1.3)
    L = 380
    lx, ly = hx_ + L * math.sin(sw), mast_top + L * math.cos(sw)
    limb(ctx, [(hx_, mast_top), (lx, ly)], 3, '#3A3F4A', 1.5)
    ctx.translate(lx, ly)
    ctx.rotate(-sw)
    ctx.new_path()
    ctx.rectangle(-70, 30, 140, 40)
    blob(ctx, '#9C6B3F', 5)
    limb(ctx, [(0, 0), (-60, 30)], 3, '#3A3F4A', 1.5)
    limb(ctx, [(0, 0), (60, 30)], 3, '#3A3F4A', 1.5)
    ctx.restore()


def cone(ctx, x, y=GY, s=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.new_path()
    ctx.move_to(-26, 0); ctx.line_to(-8, -74); ctx.line_to(8, -74); ctx.line_to(26, 0)
    ctx.close_path()
    blob(ctx, ORA, 5)
    col(ctx, WHT)
    ctx.rectangle(-17, -46, 34, 11)
    ctx.fill()
    ctx.new_path()
    rrect(ctx, -38, -8, 76, 13, 5)
    blob(ctx, ORA, 5)
    ctx.restore()


def site(ctx, t, ground='#E9C27E'):
    g = cairo.LinearGradient(0, 0, 0, GY)
    g.add_color_stop_rgba(0, *hx('#5EBDF2'))
    g.add_color_stop_rgba(1, *hx('#CDEFFF'))
    ctx.set_source(g)
    ctx.paint()
    for k in range(10):
        a = t * 0.25 + k * PI / 5
        col(ctx, '#FFE066', 0.45)
        ctx.new_path()
        ctx.move_to(260, 160)
        ctx.arc(260, 160, 160, a, a + PI / 10)
        ctx.close_path()
        ctx.fill()
    ctx.new_path()
    ctx.arc(260, 160, 70, 0, 2 * PI)
    blob(ctx, '#FFD43B', 5)
    for (x, y, sc, sp) in CLOUDS:
        cloud(ctx, (x + t * sp) % (W + 400) - 200, y, sc)
    for (x, h, w) in CITY:
        col(ctx, '#A8C8DE')
        ctx.rectangle(x, 780 - h, w, h + 40)
        ctx.fill()
        col(ctx, '#C6DDEC')
        for wy in range(int(780 - h + 20), 770, 38):
            for wx in range(int(x + 14), int(x + w - 14), 30):
                ctx.rectangle(wx, wy, 13, 17)
                ctx.fill()
    crane(ctx, t)
    # fence
    ctx.new_path()
    ctx.rectangle(-10, 760, W + 20, 100)
    col(ctx, '#7FB069')
    ctx.fill()
    col(ctx, '#5E8F4C')
    for i in range(0, W, 46):
        ctx.rectangle(i, 760, 6, 100)
        ctx.fill()
    ctx.new_path()
    ctx.rectangle(-10, GY - 40, W + 20, H)
    blob(ctx, ground, 5)
    col(ctx, shade(ground, 0.88))
    for (x, y, r) in GRAVEL:
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(1, 0.32)
        ctx.new_path()
        ctx.arc(0, 0, r, 0, 2 * PI)
        ctx.restore()
        ctx.fill()


# ---------------------------------------------------------------- props
BOX_W, BOX_H = 86, 80


def box(ctx, cx, bottom, w=BOX_W, h=BOX_H, rot=0.0, c='#D19A5E', handle=True):
    ctx.save()
    ctx.translate(cx, bottom)
    ctx.rotate(rot)
    ctx.new_path()
    rrect(ctx, -w / 2, -h, w, h, 8)
    blob(ctx, c, 5)
    col(ctx, shade(c, 0.86))
    ctx.rectangle(-w / 2 + 4, -h * 0.55, w - 8, 6)
    ctx.fill()
    col(ctx, '#E8C99A')
    ctx.rectangle(-9, -h + 3, 18, h * 0.42)
    ctx.fill()
    if handle:
        col(ctx, '#5A3A1E')
        ctx.new_path()
        rrect(ctx, -18, -h * 0.5 - 6, 36, 13, 6)
        ctx.fill()
    ctx.restore()


def box_handle(cx, bottom, h=BOX_H):
    return (cx, bottom - h * 0.5)


def box_from_handle(hxp, hyp, h=BOX_H):
    return hxp, hyp + h * 0.5


def bench(ctx, x0, x1, top=GY - 100):
    c = '#8C5A35'
    for lx in (x0 + 16, x1 - 34):
        ctx.new_path()
        ctx.rectangle(lx, top, 18, GY - top)
        blob(ctx, shade(c, 0.85), 5)
    ctx.new_path()
    ctx.rectangle(x0 + 20, top + 50, x1 - x0 - 40, 12)
    blob(ctx, shade(c, 0.85), 4)
    ctx.new_path()
    rrect(ctx, x0, top - 18, x1 - x0, 22, 6)
    blob(ctx, c, 5)


TROLLEY_LEN = 250
GRIP_H = 192


def trolley(ctx, gx, f, dist, loads=3):
    """Platform trolley. gx = x of the handle grip; deck extends forward (f)."""
    deck_y = GY - 34
    x_back = gx + f * 4
    x_front = x_back + f * TROLLEY_LEN
    xa, xb = min(x_back, x_front), max(x_back, x_front)
    r = 15
    for wx in (xa + 34, xb - 34):
        ctx.new_path()
        ctx.arc(wx, GY - r, r, 0, 2 * PI)
        blob(ctx, '#3A3F4A', 4)
        a = dist / r
        col(ctx, '#C9D3DE')
        ctx.set_line_width(4)
        ctx.new_path()
        ctx.move_to(wx, GY - r)
        ctx.line_to(wx + 10 * math.cos(a), GY - r + 10 * math.sin(a))
        ctx.stroke()
    # loads
    cx = (xa + xb) / 2 + f * 20
    if loads >= 1:
        box(ctx, cx - 50, deck_y - 6, handle=False)
        box(ctx, cx + 48, deck_y - 6, c='#C98E52', handle=False)
    if loads >= 3:
        box(ctx, cx, deck_y - 6 - BOX_H, c='#DBA568', handle=False)
    ctx.new_path()
    rrect(ctx, xa, deck_y - 8, xb - xa, 16, 5)
    blob(ctx, '#2F7DD1', 5)
    # handle: vertical tube at the back with grip on top
    limb(ctx, [(x_back, deck_y), (x_back - f * 6, GY - GRIP_H)], 10, '#2F7DD1', 4)
    limb(ctx, [(x_back - f * 6, GY - GRIP_H), (x_back - f * 26, GY - GRIP_H)], 12, '#222831', 4)


def grip_point(gx, f):
    return (gx - f * 20, GY - GRIP_H)


# ---------------------------------------------------------------- effects
def stars(ctx, x, y, t, n=4, r=60):
    for i in range(n):
        a = t * 4 + i * 2 * PI / n
        sx, sy = x + r * math.cos(a), y + r * 0.35 * math.sin(a)
        ctx.save()
        ctx.translate(sx, sy)
        ctx.rotate(t * 3 + i)
        ctx.new_path()
        for k in range(10):
            rr = 16 if k % 2 == 0 else 7
            aa = k * PI / 5
            ctx.line_to(rr * math.cos(aa), rr * math.sin(aa))
        ctx.close_path()
        blob(ctx, YEL, 3)
        ctx.restore()


def pain_bolt(ctx, x, y, t, k=1.0):
    if k <= 0.01:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(k, k)
    for i in range(6):
        a = i * PI / 3 + 0.2 * math.sin(t * 20)
        r0, r1 = 26, 70 + 8 * math.sin(t * 25 + i)
        mx, my = (r0 + r1) / 2 * math.cos(a + 0.25), (r0 + r1) / 2 * math.sin(a + 0.25)
        limb(ctx, [(r0 * math.cos(a), r0 * math.sin(a)), (mx, my), (r1 * math.cos(a), r1 * math.sin(a))], 8, RED, 4)
    ctx.restore()


def sweat(ctx, x, y, t):
    ctx.save()
    ctx.translate(x, y + 6 * math.sin(t * 6))
    ctx.new_path()
    ctx.move_to(0, -16)
    ctx.curve_to(-10, 0, -9, 10, 0, 10)
    ctx.curve_to(9, 10, 10, 0, 0, -16)
    blob(ctx, '#7CC7FF', 3)
    ctx.restore()


def dust(ctx, x, y, t, t0, n=6):
    u = prog(t, t0, t0 + 0.6)
    if u <= 0 or u >= 1:
        return
    for i in range(n):
        a = PI + i * PI / (n - 1)
        rr = 30 + 70 * u
        col(ctx, '#FFFFFF', 0.8 * (1 - u))
        ctx.new_path()
        ctx.arc(x + rr * math.cos(a) * 1.4, y + rr * math.sin(a) * 0.4, 14 * (1 - u * 0.5), 0, 2 * PI)
        ctx.fill()


# ---------------------------------------------------------------- PPE props
def helmet_item(ctx, x, y, c=YEL, s=1.0):
    """Hard hat; (x, y) = middle of the brim."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.new_path()
    ctx.arc(0, 0, 44, PI, 2 * PI)
    ctx.close_path()
    blob(ctx, c, 5)
    ctx.new_path()
    rrect(ctx, -54, -6, 108, 12, 6)
    blob(ctx, c, 4)
    col(ctx, '#FFFFFF', 0.45)
    ctx.new_path()
    ctx.arc(-16, -26, 7, 0, 2 * PI)
    ctx.fill()
    ctx.restore()


def gloves_item(ctx, x, y, c='#56677C', s=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    for dx in (-13, 13):
        ctx.new_path()
        rrect(ctx, dx - 12, -22, 24, 44, 11)
        blob(ctx, c, 4)
        ctx.new_path()
        rrect(ctx, dx - 13, 12, 26, 12, 4)
        blob(ctx, shade(c, 0.75), 3)
    ctx.restore()


def glasses_item(ctx, x, y, s=1.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.new_path()
    rrect(ctx, -34, -12, 68, 24, 10)
    col(ctx, '#BFE9FF', 0.8)
    ctx.fill_preserve()
    col(ctx, OUT)
    ctx.set_line_width(5)
    ctx.stroke()
    ctx.restore()


def rack(ctx, x0, x1, label='PPE'):
    top = GY - 300
    for px in (x0, x1 - 16):
        ctx.new_path()
        ctx.rectangle(px, top, 16, GY - top)
        blob(ctx, '#7D8DA3', 4)
    ctx.new_path()
    rrect(ctx, x0 - 10, top - 10, x1 - x0 + 20, 150, 10)
    blob(ctx, '#2F7DD1', 5)
    otext(ctx, label, (x0 + x1) / 2, top + 22, 30, WHT, ol=3)
    for hx_ in range(int(x0 + 40), int(x1 - 20), 70):
        limb(ctx, [(hx_, top + 48), (hx_, top + 62)], 5, '#C9D3DE', 2)


RACK_HOOK_Y = GY - 300 + 95


def scaffold(ctx, x0, x1, plank=GY - 330):
    c = '#9AA7B8'
    for px in range(int(x0), int(x1) + 1, int((x1 - x0) / 2)):
        ctx.new_path()
        ctx.rectangle(px - 7, plank - 120, 14, GY - 40 - plank + 120)
        blob(ctx, c, 4)
    ctx.new_path()
    rrect(ctx, x0 - 30, plank - 6, x1 - x0 + 60, 20, 4)
    blob(ctx, '#C98E52', 4)
    ctx.new_path()
    rrect(ctx, x0 - 30, plank - 120, x1 - x0 + 60, 12, 4)
    blob(ctx, YEL, 4)
    # bucket of bolts on the plank
    bx = x0 + (x1 - x0) * 0.62
    ctx.new_path()
    ctx.move_to(bx - 24, plank - 6); ctx.line_to(bx - 30, plank - 50); ctx.line_to(bx + 30, plank - 50); ctx.line_to(bx + 24, plank - 6)
    ctx.close_path()
    blob(ctx, '#5E6E80', 4)


def bolt(ctx, x, y, rot=0.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.new_path()
    rrect(ctx, -6, -18, 12, 36, 4)
    blob(ctx, '#9AA7B8', 3)
    ctx.new_path()
    rrect(ctx, -12, -22, 24, 10, 3)
    blob(ctx, '#7D8DA3', 3)
    ctx.restore()


def spark(ctx, x, y, t, t0):
    u = prog(t, t0, t0 + 0.35)
    if u <= 0 or u >= 1:
        return
    for i in range(8):
        a = i * PI / 4 + 0.3
        r0, r1 = 20 + 40 * u, 40 + 70 * u
        limb(ctx, [(x + r0 * math.cos(a), y + r0 * math.sin(a)), (x + r1 * math.cos(a), y + r1 * math.sin(a))],
             7 * (1 - u) + 1, YEL, 3)
