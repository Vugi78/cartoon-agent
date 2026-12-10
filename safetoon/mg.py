"""Motion graphics for promo films: clean corporate infographics drawn in vector (no screenshots).

A scene `type: mg` has a header (num, title, sub) and a list of elements `els`, each with `el` (kind) and `at`
(start time, s). Text values are text keys or {en, ru, az} dicts. Boxes are [x, y, w, h] in 1920x1080.
"""
import math

import cairo

W, H = 1920, 1080
PI = math.pi

# palette (matches qhseexpert.com: charcoal + orange, cream panels)
BG0, BG1 = '#0D1420', '#16233A'
INK = '#F5F7FA'
MUTE = '#9AA8BC'
LINE = '#2A3A55'
CARD = '#1A2840'
CARD2 = '#21324F'
ORG = '#FF5B1F'
ORG2 = '#FF8A4C'
GRN = '#22B38F'
AMB = '#F5B83D'
BLU = '#3D8BFF'
VIO = '#8B6CF0'
CREAM = '#F4F1EA'
DARK = '#111821'
SERIES = [ORG, BLU, GRN, AMB, VIO, '#E0567A']
FONT = 'Segoe UI'


# ---------------------------------------------------------------- basics
def hexc(c, a=1.0):
    c = c.lstrip('#')
    return int(c[0:2], 16) / 255, int(c[2:4], 16) / 255, int(c[4:6], 16) / 255, a


def col(ctx, c, a=1.0):
    ctx.set_source_rgba(*hexc(c, a))


def clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def prog(t, a, b):
    return clamp((t - a) / (b - a)) if b > a else float(t >= a)


def ease(k):  # easeOutCubic
    k = clamp(k)
    return 1 - (1 - k) ** 3


def ease_io(k):
    k = clamp(k)
    return 4 * k ** 3 if k < 0.5 else 1 - (-2 * k + 2) ** 3 / 2


def back(k, s=1.5):
    k = clamp(k) - 1
    return 1 + (s + 1) * k ** 3 + s * k ** 2


def rrect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -PI / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, PI / 2)
    ctx.arc(x + r, y + h - r, r, PI / 2, PI)
    ctx.arc(x + r, y + r, r, PI, 1.5 * PI)
    ctx.close_path()


def font(ctx, size, bold=True):
    ctx.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)


def tw(ctx, s, size, bold=True):
    font(ctx, size, bold)
    return ctx.text_extents(s).x_advance


def text(ctx, s, x, y, size, c=INK, a=1.0, bold=True, align='l'):
    """y = baseline-ish center line (cap height centred on y)."""
    if a <= 0.01 or not s:
        return
    font(ctx, size, bold)
    w = ctx.text_extents(s).x_advance
    xx = x - w / 2 if align == 'c' else x - w if align == 'r' else x
    col(ctx, c, a)
    ctx.move_to(xx, y + size * 0.36)
    ctx.show_text(s)


def wrap(ctx, s, size, width, bold=False):
    font(ctx, size, bold)
    out, line = [], ''
    for word in s.split():
        cand = (line + ' ' + word).strip()
        if ctx.text_extents(cand).x_advance <= width or not line:
            line = cand
        else:
            out.append(line)
            line = word
    if line:
        out.append(line)
    return out


def para(ctx, s, x, y, size, width, c=MUTE, a=1.0, bold=False, align='l', lh=1.3):
    lines = wrap(ctx, s, size, width, bold)
    for i, ln in enumerate(lines):
        text(ctx, ln, x, y + i * size * lh, size, c, a, bold, align)
    return len(lines) * size * lh


def shadow(ctx, x, y, w, h, r, a=0.35):
    for i in range(6):
        rrect(ctx, x - i * 2, y + 6 - i * 2 + 8, w + i * 4, h + i * 4, r + i * 2)
        col(ctx, '#000000', a / 8)
        ctx.fill()


def card(ctx, x, y, w, h, r=22, c=CARD, a=1.0, border=LINE, sh=True):
    if sh:
        shadow(ctx, x, y, w, h, r, 0.4 * a)
    rrect(ctx, x, y, w, h, r)
    col(ctx, c, a)
    ctx.fill_preserve()
    ctx.set_line_width(2)
    col(ctx, border, a)
    ctx.stroke()


def pop_in(ctx, k, cx, cy):
    """scale-in transform around (cx, cy); returns alpha."""
    s = 0.85 + 0.15 * back(k)
    ctx.translate(cx, cy)
    ctx.scale(s, s)
    ctx.translate(-cx, -cy)
    return clamp(k * 1.6)


# ---------------------------------------------------------------- icons (line icons, 0..1 box scaled to size)
def icon(ctx, name, cx, cy, s, c=INK, lw=None):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(s / 100, s / 100)
    ctx.set_line_width(lw or 7)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    col(ctx, c)
    ctx.new_path()
    if name == 'doc':
        ctx.move_to(-28, -40); ctx.line_to(12, -40); ctx.line_to(30, -22); ctx.line_to(30, 40); ctx.line_to(-28, 40)
        ctx.close_path()
        ctx.move_to(12, -40); ctx.line_to(12, -22); ctx.line_to(30, -22)
        for yy in (-2, 14, 28):
            ctx.move_to(-14, yy); ctx.line_to(16, yy)
    elif name == 'search':
        ctx.arc(-8, -8, 26, 0, 2 * PI)
        ctx.move_to(12, 12); ctx.line_to(36, 36)
    elif name == 'gear':
        for i in range(8):
            a = i * PI / 4
            ctx.move_to(30 * math.cos(a), 30 * math.sin(a)); ctx.line_to(40 * math.cos(a), 40 * math.sin(a))
        ctx.new_sub_path(); ctx.arc(0, 0, 28, 0, 2 * PI)
        ctx.new_sub_path(); ctx.arc(0, 0, 11, 0, 2 * PI)
    elif name == 'cap':
        ctx.move_to(-42, -8); ctx.line_to(0, -28); ctx.line_to(42, -8); ctx.line_to(0, 12); ctx.close_path()
        ctx.move_to(-24, 2); ctx.line_to(-24, 24); ctx.curve_to(-10, 36, 10, 36, 24, 24); ctx.line_to(24, 2)
        ctx.move_to(42, -8); ctx.line_to(42, 18)
    elif name == 'people':
        ctx.arc(-16, -18, 14, 0, 2 * PI)
        ctx.new_sub_path(); ctx.arc(20, -14, 11, 0, 2 * PI)
        ctx.move_to(-42, 34); ctx.curve_to(-40, 4, 8, 4, 10, 34)
        ctx.move_to(14, 8); ctx.curve_to(30, 4, 42, 14, 42, 34)
    elif name == 'film':
        rrect(ctx, -40, -28, 80, 56, 10)
        ctx.move_to(-8, -14); ctx.line_to(16, 0); ctx.line_to(-8, 14); ctx.close_path()
    elif name == 'audit':
        rrect(ctx, -30, -36, 60, 78, 8)
        ctx.move_to(-12, -36); ctx.line_to(-12, -44); ctx.line_to(12, -44); ctx.line_to(12, -36)
        ctx.move_to(-16, 4); ctx.line_to(-4, 16); ctx.line_to(18, -8)
    elif name == 'check':
        ctx.move_to(-30, 2); ctx.line_to(-8, 24); ctx.line_to(32, -20)
    elif name == 'shield':
        ctx.move_to(0, -42); ctx.line_to(34, -28); ctx.curve_to(34, 10, 18, 32, 0, 42)
        ctx.curve_to(-18, 32, -34, 10, -34, -28); ctx.close_path()
        ctx.move_to(-14, 0); ctx.line_to(-3, 12); ctx.line_to(16, -10)
    elif name == 'globe':
        ctx.arc(0, 0, 38, 0, 2 * PI)
        ctx.move_to(-38, 0); ctx.line_to(38, 0)
        ctx.new_sub_path(); ctx.save(); ctx.scale(0.45, 1); ctx.arc(0, 0, 38, 0, 2 * PI); ctx.restore()
    elif name == 'clock':
        ctx.arc(0, 0, 38, 0, 2 * PI)
        ctx.move_to(0, -22); ctx.line_to(0, 0); ctx.line_to(16, 10)
    elif name == 'money':
        rrect(ctx, -42, -26, 84, 52, 8)
        ctx.new_sub_path(); ctx.arc(0, 0, 13, 0, 2 * PI)
    elif name == 'chart':
        ctx.move_to(-40, 38); ctx.line_to(40, 38)
        for i, hh in enumerate((24, 44, 64)):
            ctx.move_to(-22 + i * 22, 30); ctx.line_to(-22 + i * 22, 30 - hh)
    elif name == 'phone':
        rrect(ctx, -22, -40, 44, 80, 10)
        ctx.move_to(-6, 30); ctx.line_to(6, 30)
    elif name == 'mail':
        rrect(ctx, -40, -26, 80, 52, 8)
        ctx.move_to(-38, -22); ctx.line_to(0, 6); ctx.line_to(38, -22)
    elif name == 'portal':
        rrect(ctx, -42, -32, 84, 64, 8)
        ctx.move_to(-42, -14); ctx.line_to(42, -14)
        ctx.move_to(-28, 4); ctx.line_to(8, 4)
        ctx.move_to(-28, 18); ctx.line_to(20, 18)
    elif name == 'camera':
        rrect(ctx, -40, -22, 80, 54, 10)
        ctx.move_to(-14, -22); ctx.line_to(-8, -34); ctx.line_to(8, -34); ctx.line_to(14, -22)
        ctx.new_sub_path(); ctx.arc(0, 4, 15, 0, 2 * PI)
    elif name == 'pen':
        ctx.move_to(-30, 34); ctx.line_to(-24, 12); ctx.line_to(20, -32); ctx.line_to(32, -20)
        ctx.line_to(-12, 24); ctx.close_path()
    elif name == 'star':
        for i in range(10):
            r = 40 if i % 2 == 0 else 17
            a = -PI / 2 + i * PI / 5
            (ctx.move_to if i == 0 else ctx.line_to)(r * math.cos(a), r * math.sin(a))
        ctx.close_path()
    elif name == 'pin':
        ctx.move_to(0, 40); ctx.curve_to(-40, -4, -28, -40, 0, -40); ctx.curve_to(28, -40, 40, -4, 0, 40)
        ctx.new_sub_path(); ctx.arc(0, -12, 11, 0, 2 * PI)
    elif name == 'helmet':
        ctx.arc(0, 8, 34, PI, 2 * PI)
        ctx.move_to(-44, 8); ctx.line_to(44, 8)
        ctx.move_to(0, -26); ctx.line_to(0, -10)
    ctx.stroke()
    ctx.restore()


def badge_icon(ctx, name, cx, cy, r, c=ORG, a=1.0):
    ctx.new_path()
    ctx.arc(cx, cy, r, 0, 2 * PI)
    col(ctx, c, 0.16 * a)
    ctx.fill_preserve()
    ctx.set_line_width(2.5)
    col(ctx, c, 0.9 * a)
    ctx.stroke()
    if a > 0.3:
        icon(ctx, name, cx, cy, r * 1.05, c)


# ---------------------------------------------------------------- background + header
def background(ctx, t, accent=ORG):
    g = cairo.LinearGradient(0, 0, W, H)
    g.add_color_stop_rgba(0, *hexc(BG0))
    g.add_color_stop_rgba(1, *hexc(BG1))
    ctx.set_source(g)
    ctx.paint()
    # soft accent glows
    for (gx, gy, r, a) in ((1650 + 40 * math.sin(t * 0.4), 160, 620, 0.16), (220, 980 + 30 * math.cos(t * 0.3), 560, 0.10)):
        rg = cairo.RadialGradient(gx, gy, 0, gx, gy, r)
        rg.add_color_stop_rgba(0, *hexc(accent, a))
        rg.add_color_stop_rgba(1, *hexc(accent, 0))
        ctx.set_source(rg)
        ctx.paint()
    # dot grid, drifting
    off = (t * 6) % 48
    col(ctx, '#FFFFFF', 0.045)
    for gy in range(-48, H + 48, 48):
        for gx in range(-48, W + 48, 48):
            ctx.rectangle(gx + off, gy + off * 0.5, 2.4, 2.4)
    ctx.fill()


def header(ctx, t, num, title, sub, accent=ORG, x=110, y=120):
    k = ease(prog(t, 0.05, 0.6))
    if k <= 0:
        return
    a = clamp(k * 1.4)
    dx = (1 - k) * -40
    if num:
        text(ctx, num, x + dx, y - 52, 30, accent, a)
        col(ctx, accent, a)
        ctx.rectangle(x + dx + tw(ctx, num, 30) + 16, y - 54, 70 * k, 4)
        ctx.fill()
    text(ctx, title, x + dx, y + 6, 72, INK, a)
    if sub:
        k2 = ease(prog(t, 0.3, 0.9))
        para(ctx, sub, x + dx, y + 74, 32, 1500, MUTE, clamp(k2 * 1.4))


def lower_third(ctx, t, s, at=0.0, dur=None, y=1000):
    k = ease(prog(t, at, at + 0.4))
    if dur is not None:
        k *= 1 - ease(prog(t, at + dur, at + dur + 0.3))
    if k <= 0.01:
        return
    w = tw(ctx, s, 34) + 80
    x = W / 2 - w / 2
    rrect(ctx, x, y - 34, w, 68, 34)
    col(ctx, DARK, 0.85 * k)
    ctx.fill()
    col(ctx, ORG, k)
    ctx.rectangle(x + 28, y - 4, 8, 8)
    ctx.fill()
    text(ctx, s, W / 2 + 10, y, 34, INK, k, align='c')


# ---------------------------------------------------------------- brand
def brand(ctx, cx, cy, size, k=1.0, t=0.0):
    """QHSE Expert mark: orange round badge with a tick + wordmark."""
    if k <= 0.01:
        return
    ctx.save()
    a = pop_in(ctx, k, cx, cy)
    w = tw(ctx, 'QHSE Expert', size)
    r = size * 0.55
    total = 2 * r + size * 0.35 + w
    x0 = cx - total / 2
    ctx.new_path()
    ctx.arc(x0 + r, cy, r, 0, 2 * PI)
    col(ctx, ORG, a)
    ctx.fill()
    ctx.set_line_width(size * 0.11)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    col(ctx, '#FFFFFF', a)
    d = ease(prog(t, 0.35, 0.8)) if t else 1
    ctx.move_to(x0 + r - r * 0.42, cy + r * 0.02)
    ctx.line_to(x0 + r - r * 0.42 + r * 0.3 * min(1, d * 2), cy + r * 0.02 + r * 0.3 * min(1, d * 2))
    if d > 0.5:
        e = (d - 0.5) * 2
        ctx.line_to(x0 + r - r * 0.12 + r * 0.55 * e, cy + r * 0.32 - r * 0.62 * e)
    ctx.stroke()
    text(ctx, 'QHSE Expert', x0 + 2 * r + size * 0.35, cy, size, INK, a)
    ctx.restore()


# ---------------------------------------------------------------- elements
def count_str(v, k, suf='', pre=''):
    if isinstance(v, str):
        return v
    n = v * ease(k)
    s = ('%d' % round(n)) if float(v).is_integer() else ('%.1f' % n)
    return pre + s + suf


def el_kpis(ctx, t, e, T):
    items = e['items']
    x, y, w, h = e.get('box', [110, 300, 1700, 230])
    cols = e.get('cols', len(items))
    rows = math.ceil(len(items) / cols)
    gap = 26
    cw = (w - gap * (cols - 1)) / cols
    ch = (h - gap * (rows - 1)) / rows
    for i, it in enumerate(items):
        k = prog(t, i * 0.12, i * 0.12 + 0.5)
        if k <= 0:
            continue
        cx = x + (i % cols) * (cw + gap)
        cy = y + (i // cols) * (ch + gap)
        ctx.save()
        a = pop_in(ctx, k, cx + cw / 2, cy + ch / 2)
        c = it.get('c', SERIES[i % len(SERIES)])
        card(ctx, cx, cy, cw, ch, 22, CARD, a)
        col(ctx, c, a)
        rrect(ctx, cx, cy, 8, ch, 4)
        ctx.fill()
        if it.get('icon'):
            badge_icon(ctx, it['icon'], cx + cw - 54, cy + 54, 30, c, a)
        num = count_str(it['v'], prog(t, i * 0.12 + 0.1, i * 0.12 + 1.4), it.get('suf', ''), it.get('pre', ''))
        size = e.get('size', 84)
        text(ctx, num, cx + 36, cy + ch * 0.40, size, INK, a)
        para(ctx, T(it['label']), cx + 36, cy + ch * 0.40 + size * 0.78, e.get('lsize', 28), cw - 70, MUTE, a)
        ctx.restore()


def el_grid(ctx, t, e, T):
    """service cards: icon + title + short line."""
    items = e['items']
    x, y, w, h = e.get('box', [110, 300, 1700, 640])
    cols = e.get('cols', 4)
    rows = math.ceil(len(items) / cols)
    gap = 24
    cw = (w - gap * (cols - 1)) / cols
    ch = (h - gap * (rows - 1)) / rows
    for i, it in enumerate(items):
        st = i * e.get('stagger', 0.18)
        k = prog(t, st, st + 0.5)
        if k <= 0:
            continue
        r, cidx = i // cols, i % cols
        n_row = min(cols, len(items) - r * cols)
        xo = (w - (n_row * cw + (n_row - 1) * gap)) / 2 if e.get('center', True) else 0
        cx = x + xo + cidx * (cw + gap)
        cy = y + r * (ch + gap)
        c = it.get('c', SERIES[i % len(SERIES)])
        ctx.save()
        a = pop_in(ctx, k, cx + cw / 2, cy + ch / 2)
        card(ctx, cx, cy, cw, ch, 22, CARD, a)
        badge_icon(ctx, it['icon'], cx + 62, cy + 66, 36, c, a)
        if it.get('n'):
            text(ctx, it['n'], cx + cw - 28, cy + 52, 30, LINE if a < 1 else '#3B4F70', a, align='r')
        yy = cy + 140
        for ln in wrap(ctx, T(it['t']), 32, cw - 60, True):
            text(ctx, ln, cx + 30, yy, 32, INK, a)
            yy += 40
        if it.get('d'):
            para(ctx, T(it['d']), cx + 30, yy + 10, 27, cw - 60, MUTE, a)
        ctx.restore()


def el_donut(ctx, t, e, T):
    cx, cy = e.get('c', [560, 600])
    R = e.get('r', 190)
    thick = e.get('th', 48)
    items = e['items']
    total = float(sum(it['v'] for it in items))
    k = ease_io(prog(t, 0.0, 1.4))
    a0 = -PI / 2
    ctx.set_line_width(thick)
    ctx.new_path()
    ctx.arc(cx, cy, R, 0, 2 * PI)
    col(ctx, LINE)
    ctx.stroke()
    for i, it in enumerate(items):
        frac = it['v'] / total
        a1 = a0 + 2 * PI * frac
        end = min(a1, -PI / 2 + 2 * PI * k)
        if end > a0:
            ctx.new_path()
            ctx.arc(cx, cy, R, a0 + 0.012, end - 0.012)
            col(ctx, it.get('c', SERIES[i]))
            ctx.stroke()
        a0 = a1
    center = e.get('center', total)
    text(ctx, count_str(center, prog(t, 0.0, 1.4), e.get('suf', '')), cx, cy - 14, e.get('csize', 92), INK, align='c')
    if e.get('clabel'):
        text(ctx, T(e['clabel']), cx, cy + 58, 28, MUTE, bold=False, align='c')
    # legend
    lx, ly = e.get('legend', [cx + R + 110, cy - 90])
    for i, it in enumerate(items):
        kk = ease(prog(t, 0.5 + i * 0.15, 0.9 + i * 0.15))
        if kk <= 0:
            continue
        yy = ly + i * 76
        col(ctx, it.get('c', SERIES[i]), kk)
        rrect(ctx, lx, yy - 14, 28, 28, 8)
        ctx.fill()
        text(ctx, T(it['label']), lx + 48, yy, 34, INK, kk)
        text(ctx, str(it['v']), lx + e.get('vx', 430), yy, 34, it.get('c', SERIES[i]), kk, align='r')


def el_bars(ctx, t, e, T):
    x, y, w, h = e['box']
    items = e['items']
    vmax = float(e.get('max', max(it['v'] for it in items)))
    n = len(items)
    rowh = h / n
    lw = e.get('lw', 300)
    bh = min(30, rowh * 0.42)
    if e.get('title'):
        text(ctx, T(e['title']), x, y - 46, 30, MUTE, ease(prog(t, 0, 0.4)))
    for i, it in enumerate(items):
        k = ease(prog(t, 0.1 + i * 0.09, 0.9 + i * 0.09))
        if k <= 0:
            continue
        yy = y + i * rowh + rowh / 2
        c = it.get('c', e.get('color', ORG))
        text(ctx, T(it['label']), x, yy, e.get('fs', 30), INK, clamp(k * 1.5), bold=False)
        bx = x + lw
        bw = (w - lw - 90) * it['v'] / vmax * k
        rrect(ctx, bx, yy - bh / 2, w - lw - 90, bh, bh / 2)
        col(ctx, LINE, 0.6)
        ctx.fill()
        if bw > 2:
            g = cairo.LinearGradient(bx, 0, bx + bw, 0)
            g.add_color_stop_rgba(0, *hexc(c))
            g.add_color_stop_rgba(1, *hexc(it.get('c2', ORG2 if c == ORG else c)))
            rrect(ctx, bx, yy - bh / 2, bw, bh, bh / 2)
            ctx.set_source(g)
            ctx.fill()
        text(ctx, count_str(it['v'], k, it.get('suf', '')), x + w, yy, e.get('fs', 30) + 2, INK, clamp(k * 1.5), align='r')


def el_flow(ctx, t, e, T):
    """process: numbered nodes on a line that fills step by step; title + note under each."""
    x, y, w = e.get('x', 150), e.get('y', 470), e.get('w', 1620)
    items = e['items']
    n = len(items)
    step = w / (n - 1) if n > 1 else 0
    dt = e.get('dt', 0.55)
    R = e.get('r', 58)
    # base line + progress
    col(ctx, LINE)
    ctx.rectangle(x, y - 3, w, 6)
    ctx.fill()
    pk = clamp((t - 0.2) / (dt * (n - 1) + 0.01))
    col(ctx, e.get('c', ORG))
    ctx.rectangle(x, y - 3, w * ease_io(pk), 6)
    ctx.fill()
    for i, it in enumerate(items):
        st = 0.2 + i * dt
        k = prog(t, st, st + 0.45)
        if k <= 0:
            continue
        cx = x + i * step
        c = it.get('c', e.get('c', ORG))
        ctx.save()
        a = pop_in(ctx, k, cx, y)
        ctx.new_path()
        ctx.arc(cx, y, R + 10, 0, 2 * PI)
        col(ctx, BG0, a)
        ctx.fill()
        ctx.new_path()
        ctx.arc(cx, y, R, 0, 2 * PI)
        col(ctx, c, a)
        ctx.fill()
        icon(ctx, it.get('icon', 'check'), cx, y, R * 0.95, '#FFFFFF')
        ctx.new_path()
        ctx.arc(cx + R * 0.72, y - R * 0.72, 22, 0, 2 * PI)
        col(ctx, INK, a)
        ctx.fill()
        text(ctx, str(i + 1), cx + R * 0.72, y - R * 0.72, 24, DARK, a, align='c')
        ctx.restore()
        ka = clamp(ease(prog(t, st + 0.15, st + 0.6)) * 1.3)
        yy = y + R + 52
        cw = min(step - 30, e.get('tw', 300)) if n > 1 else 400
        for ln in wrap(ctx, T(it['t']), e.get('fs', 32), cw, True):
            text(ctx, ln, cx, yy, e.get('fs', 32), INK, ka, align='c')
            yy += e.get('fs', 32) * 1.2
        if it.get('d'):
            para(ctx, T(it['d']), cx, yy + 6, e.get('ds', 25), cw, MUTE, ka, align='c')


def el_road(ctx, t, e, T):
    """roadmap: chevrons left to right."""
    x, y, w, h = e.get('box', [110, 380, 1700, 170])
    items = e['items']
    n = len(items)
    gap = 14
    cw = (w - gap * (n - 1)) / n
    tip = 38
    for i, it in enumerate(items):
        st = i * e.get('dt', 0.4)
        k = ease(prog(t, st, st + 0.5))
        if k <= 0:
            continue
        cx = x + i * (cw + gap)
        c = it.get('c', SERIES[i % len(SERIES)])
        ctx.save()
        ctx.translate((1 - k) * -40, 0)
        ctx.new_path()
        ctx.move_to(cx, y)
        ctx.line_to(cx + cw - tip, y)
        ctx.line_to(cx + cw, y + h / 2)
        ctx.line_to(cx + cw - tip, y + h)
        ctx.line_to(cx, y + h)
        if i > 0:
            ctx.line_to(cx + tip, y + h / 2)
        ctx.close_path()
        g = cairo.LinearGradient(cx, y, cx + cw, y + h)
        g.add_color_stop_rgba(0, *hexc(c, k))
        g.add_color_stop_rgba(1, *hexc(c, 0.75 * k))
        ctx.set_source(g)
        ctx.fill()
        text(ctx, '%02d' % (i + 1), cx + (tip if i else 0) + 26, y + 40, 28, '#FFFFFF', 0.75 * k)
        yy = y + h / 2 + 18
        lines = wrap(ctx, T(it['t']), 31, cw - tip - 70, True)
        yy = y + h / 2 + 22 - (len(lines) - 1) * 18
        for ln in lines:
            text(ctx, ln, cx + (tip if i else 0) + 26, yy, 31, '#FFFFFF', k)
            yy += 37
        if it.get('d'):
            para(ctx, T(it['d']), cx + 10, y + h + 56, 26, cw - 20, MUTE, k)
        ctx.restore()


def el_prices(ctx, t, e, T):
    x, y, w, h = e.get('box', [110, 300, 1700, 620])
    items = e['items']
    n = len(items)
    gap = 26
    cw = (w - gap * (n - 1)) / n
    for i, it in enumerate(items):
        st = i * 0.2
        k = prog(t, st, st + 0.55)
        if k <= 0:
            continue
        cx = x + i * (cw + gap)
        hot = it.get('hot')
        ctx.save()
        a = pop_in(ctx, k, cx + cw / 2, y + h / 2)
        yy0 = y - (22 if hot else 0)
        hh = h + (22 if hot else 0)
        card(ctx, cx, yy0, cw, hh, 26, CREAM if hot else CARD, a, ORG if hot else LINE)
        ink = DARK if hot else INK
        mute = '#5A6475' if hot else MUTE
        if hot and it.get('tag'):
            tg = T(it['tag'])
            tws = tw(ctx, tg, 22) + 36
            rrect(ctx, cx + cw / 2 - tws / 2, yy0 - 18, tws, 36, 18)
            col(ctx, ORG, a)
            ctx.fill()
            text(ctx, tg, cx + cw / 2, yy0, 22, '#FFFFFF', a, align='c')
        text(ctx, T(it['name']).upper(), cx + 34, yy0 + 62, 24, ORG, a)
        py = yy0 + 150
        if it.get('old'):
            ow = tw(ctx, it['old'], 30, False)
            text(ctx, it['old'], cx + 34, py - 50, 30, mute, a, bold=False)
            col(ctx, mute, a)
            ctx.rectangle(cx + 30, py - 52, ow + 8, 3)
            ctx.fill()
        size = 76 if len(T(it['price'])) < 7 else 50
        text(ctx, T(it['price']), cx + 34, py + 6, size, ink, a)
        text(ctx, T(it['unit']), cx + 34, py + 70, 25, mute, a, bold=False)
        yy = py + 130
        for j, li in enumerate(it.get('items', [])):
            kk = clamp(prog(t, st + 0.5 + j * 0.12, st + 0.8 + j * 0.12) * 1.3) * a
            icon(ctx, 'check', cx + 48, yy + 2, 26, GRN, 9)
            hgt = para(ctx, T(li), cx + 76, yy, 26, cw - 106, ink if hot else '#D6DEE9', kk)
            yy += max(hgt, 34) + 16
        ctx.restore()


def el_checks(ctx, t, e, T):
    x, y = e.get('xy', [110, 320])
    w = e.get('w', 800)
    size = e.get('fs', 36)
    dy = e.get('dy', size * 2.0)
    for i, it in enumerate(e['items']):
        st = i * e.get('dt', 0.22)
        k = ease(prog(t, st, st + 0.45))
        if k <= 0:
            continue
        yy = y + i * dy
        ctx.save()
        ctx.translate((1 - k) * -30, 0)
        c = e.get('c', GRN)
        ctx.new_path()
        ctx.arc(x + 26, yy, 26, 0, 2 * PI)
        col(ctx, c, k)
        ctx.fill()
        icon(ctx, e.get('icon', 'check'), x + 26, yy, 32, '#FFFFFF', 12)
        text(ctx, T(it), x + 76, yy, size, INK, k, bold=e.get('bold', True))
        ctx.restore()


def el_chips(ctx, t, e, T):
    x, y = e.get('xy', [110, 700])
    w = e.get('w', 1700)
    size = e.get('fs', 30)
    xx, yy = x, y
    for i, it in enumerate(e['items']):
        s = T(it)
        cw = tw(ctx, s, size) + 64
        if xx + cw > x + w:
            xx, yy = x, yy + size * 2.4
        k = ease(prog(t, i * e.get('dt', 0.1), i * e.get('dt', 0.1) + 0.4))
        if k > 0:
            c = e.get('c', ORG)
            rrect(ctx, xx, yy - size * 0.9, cw, size * 1.8, size * 0.9)
            col(ctx, c, 0.15 * k)
            ctx.fill_preserve()
            ctx.set_line_width(2)
            col(ctx, c, 0.8 * k)
            ctx.stroke()
            text(ctx, s, xx + 32, yy, size, INK, k)
        xx += cw + 16


def el_ring(ctx, t, e, T):
    """single percentage ring (e.g. pass mark)."""
    cx, cy = e['c']
    R = e.get('r', 110)
    v = e['v']
    k = ease_io(prog(t, 0, 1.2))
    ctx.set_line_width(e.get('th', 26))
    ctx.new_path()
    ctx.arc(cx, cy, R, 0, 2 * PI)
    col(ctx, LINE)
    ctx.stroke()
    ctx.new_path()
    ctx.arc(cx, cy, R, -PI / 2, -PI / 2 + 2 * PI * v / 100 * k)
    col(ctx, e.get('color', GRN))
    ctx.stroke()
    text(ctx, count_str(v, k, '%'), cx, cy - 6, e.get('fs', 58), INK, align='c')
    if e.get('label'):
        para(ctx, T(e['label']), cx, cy + R + 56, 27, R * 2.6, MUTE, clamp(k * 2), align='c')


def el_text(ctx, t, e, T):
    k = ease(prog(t, 0, 0.5))
    x, y = e['xy']
    ctx.save()
    ctx.translate(0, (1 - k) * 20)
    if e.get('wrap'):
        para(ctx, T(e['s']), x, y, e.get('fs', 40), e['wrap'], e.get('c', INK), k, e.get('bold', True), e.get('align', 'l'))
    else:
        text(ctx, T(e['s']), x, y, e.get('fs', 40), e.get('c', INK), k, e.get('bold', True), e.get('align', 'l'))
    ctx.restore()


def el_brand(ctx, t, e, T):
    cx, cy = e.get('c', [W / 2, 430])
    brand(ctx, cx, cy, e.get('fs', 120), ease(prog(t, 0, 0.6)), max(t, 0.001))


def el_cta(ctx, t, e, T):
    """big call-to-action panel: url, contacts, button."""
    cx, cy = e.get('c', [W / 2, 640])
    k = prog(t, 0, 0.6)
    if k <= 0:
        return
    ctx.save()
    a = pop_in(ctx, k, cx, cy)
    w, h = 1240, 330
    card(ctx, cx - w / 2, cy - h / 2, w, h, 34, CREAM, a, CREAM)
    pul = 1 + 0.025 * math.sin(t * 4.2)
    ctx.save()
    ctx.translate(cx, cy - 72)
    ctx.scale(pul, pul)
    text(ctx, 'qhseexpert.com', 0, 0, 104, ORG, a, align='c')
    ctx.restore()
    items = [('mail', 'info@qhseexpert.com'), ('phone', 'WhatsApp +994 50 628 77 31')]
    xx = cx - (sum(tw(ctx, s, 32) + 90 for _, s in items) + 40) / 2
    for ic, s in items:
        icon(ctx, ic, xx + 22, cy + 40, 40, DARK, 8)
        text(ctx, s, xx + 56, cy + 40, 32, DARK, a)
        xx += tw(ctx, s, 32) + 130
    btn = T(e.get('btn', 'cta_btn'))
    bw = tw(ctx, btn, 30) + 80
    kk = ease(prog(t, 0.6, 1.0))
    rrect(ctx, cx - bw / 2, cy + 100, bw, 64, 32)
    col(ctx, ORG, a * kk)
    ctx.fill()
    text(ctx, btn, cx, cy + 132, 30, '#FFFFFF', a * kk, align='c')
    ctx.restore()


def el_thumb(ctx, t, e, T, img):
    """a framed picture (our own film frame), slow push-in."""
    x, y, w, h = e['box']
    k = prog(t, 0, 0.6)
    if k <= 0 or img is None:
        return
    ctx.save()
    a = pop_in(ctx, k, x + w / 2, y + h / 2)
    shadow(ctx, x, y, w, h, 24, 0.5)
    ctx.save()
    rrect(ctx, x, y, w, h, 24)
    ctx.clip()
    z = 1.0 + 0.06 * ease_io(prog(t, 0, 6))
    s = w / img.get_width() * z
    ctx.translate(x + w / 2, y + h / 2)
    ctx.scale(s, s)
    ctx.set_source_surface(img, -img.get_width() / 2, -img.get_height() / 2)
    ctx.paint_with_alpha(a)
    ctx.restore()
    ctx.new_path()
    ctx.arc(x + w / 2, y + h / 2, 52, 0, 2 * PI)
    col(ctx, ORG, 0.95 * a)
    ctx.fill()
    col(ctx, '#FFFFFF', a)
    ctx.move_to(x + w / 2 - 16, y + h / 2 - 26)
    ctx.line_to(x + w / 2 + 28, y + h / 2)
    ctx.line_to(x + w / 2 - 16, y + h / 2 + 26)
    ctx.close_path()
    ctx.fill()
    ctx.restore()


ELS = {'kpis': el_kpis, 'grid': el_grid, 'donut': el_donut, 'bars': el_bars, 'flow': el_flow, 'road': el_road,
       'prices': el_prices, 'checks': el_checks, 'chips': el_chips, 'ring': el_ring, 'text': el_text,
       'brand': el_brand, 'cta': el_cta}
