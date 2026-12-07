import sys, os, math, subprocess, cairo
from anim import *
import anim as A

def logo2(ctx, x, y, s, t, a=1.0):
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s)
    w1 = text_w(ctx, 'Safe', 150, 'black'); w2 = text_w(ctx, 'Toon', 150, 'black')
    tot = 150 + w1 + w2; x0 = -tot / 2
    ctx.save(); ctx.translate(x0 + 62, -14); ctx.rotate(-0.12 + 0.05 * math.sin(t * 2)); icon(ctx, 'helmet', 0, 0, 1.25, YEL); ctx.restore()
    text(ctx, 'Safe', x0 + 150, 0, 150, YEL, 'black', 'l', a)
    text(ctx, 'Toon', x0 + 150 + w1, 0, 150, WHT, 'black', 'l', a)
    ctx.restore()

def heading(ctx, t, lab, title, lc=YEL, size=76):
    label(ctx, lab, W / 2, 130, 0.2, t, lc)
    a = eoc(prog(t, 0.4, 1.0))
    text(ctx, title, W / 2, 240 + 20 * (1 - a), size, WHT, 'black', alpha=a)

def cards3(ctx, t, items, t0, y=560, ch=330, cw=500, gap=60, title_size=42, bc=YEL):
    x0 = (W - 3 * cw - 2 * gap) / 2
    for i, (icn, h1, h2) in enumerate(items):
        p = eob(prog(t, t0 + i * 0.35, t0 + 0.6 + i * 0.35), 1.4)
        if p <= 0: continue
        x = x0 + i * (cw + gap); yy = y + 120 * (1 - p)
        card(ctx, x, yy, cw, ch, alpha=clamp(p), border='#24406A')
        col(ctx, bc, 0.14); ctx.arc(x + cw / 2, yy + 85, 62, 0, 2 * math.pi); ctx.fill()
        globals()['ic'](ctx, icn, x + cw / 2, yy + 85, 0.8, bc)
        text(ctx, h1, x + cw / 2, yy + 190, title_size, WHT, 'black')
        text(ctx, h2, x + cw / 2, yy + 265, 30, MUT, 'med')

# extra icons
def icon2(ctx, name, x, y, s=1.0, c=YEL):
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s); col(ctx, c)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.set_line_width(9)
    if name == 'speech':
        rrect(ctx, -46, -40, 92, 62, 18); ctx.fill(); ctx.move_to(-20, 18); ctx.line_to(-30, 44); ctx.line_to(2, 20); ctx.fill()
        col(ctx, NAVY)
        for xx in (-22, 0, 22): ctx.arc(xx, -9, 6, 0, 2 * math.pi); ctx.fill()
    elif name == 'share':
        for (px, py) in ((-30, 0), (30, -30), (30, 30)): ctx.arc(px, py, 14, 0, 2 * math.pi); ctx.fill()
        ctx.move_to(-30, 0); ctx.line_to(30, -30); ctx.stroke(); ctx.move_to(-30, 0); ctx.line_to(30, 30); ctx.stroke()
    elif name == 'run':
        ctx.arc(10, -38, 12, 0, 2 * math.pi); ctx.fill(); ctx.set_line_width(11)
        ctx.move_to(4, -20); ctx.line_to(-6, 10); ctx.line_to(14, 30); ctx.line_to(8, 50); ctx.stroke()
        ctx.move_to(-6, 10); ctx.line_to(-28, 26); ctx.line_to(-40, 20); ctx.stroke()
        ctx.move_to(-20, -12); ctx.line_to(4, -20); ctx.line_to(28, -6); ctx.stroke()
        for k, yy in enumerate((-20, 0, 20)):
            col(ctx, c, 0.5); ctx.set_line_width(6); ctx.move_to(-52 + k * 4, yy); ctx.line_to(-34 + k * 4, yy); ctx.stroke()
    elif name == 'shrug':
        ctx.arc(0, -26, 20, 0, 2 * math.pi); ctx.fill(); ctx.arc(0, 40, 34, math.pi, 2 * math.pi); ctx.fill()
        text(ctx, '?', 40, -40, 50, c, 'black')
    elif name == 'sleep':
        rrect(ctx, -44, -30, 88, 60, 10); ctx.stroke()
        text(ctx, 'z', 26, -46, 34, c, 'black'); text(ctx, 'Z', 46, -70, 44, c, 'black')
        ctx.move_to(-26, 0); ctx.line_to(26, 0); ctx.stroke()
    elif name == 'newbie':
        ctx.arc(0, -24, 20, 0, 2 * math.pi); ctx.fill(); ctx.arc(0, 40, 34, math.pi, 2 * math.pi); ctx.fill()
        col(ctx, GRN); ctx.arc(30, -40, 16, 0, 2 * math.pi); ctx.fill(); col(ctx, NAVY); ctx.set_line_width(5)
        ctx.move_to(30, -48); ctx.line_to(30, -32); ctx.stroke(); ctx.move_to(22, -40); ctx.line_to(38, -40); ctx.stroke()
    ctx.restore()

def ic(ctx, name, x, y, s, c):
    if name in ('speech', 'share', 'run', 'shrug', 'sleep', 'newbie'): icon2(ctx, name, x, y, s, c)
    else: icon(ctx, name, x, y, s, c)

# ================= SCENES =================
def s_intro(ctx, t, D):
    background(ctx, t)
    p = eoc(prog(t, 0.1, 0.8))
    stripes(ctx, lerp(-W, 0, p), 70, W, 34, offset=t * 120)
    stripes(ctx, lerp(W, 0, p), H - 104, W, 34, offset=-t * 120)
    sc = pop(t, 0.5, 0.6)
    if sc > 0: logo2(ctx, W / 2, H / 2 - 50, sc, t)
    a = eoc(prog(t, 1.4, 2.0))
    text(ctx, 'Workplace safety — in cartoons', W / 2, H / 2 + 100 + 20 * (1 - a), 60, WHT, 'semi', alpha=a)
    a2 = eoc(prog(t, 2.3, 2.9))
    text(ctx, 'Short stories  ·  Real mistakes  ·  Safe solutions', W / 2, H / 2 + 185, 34, MUT, 'med', alpha=a2, spacing=1)

def s_problem(ctx, t, D):
    background(ctx, t, glow=RED, glow2=BLUE)
    top = 470
    A.scaffold(ctx, 1060, top, 520, t)
    sway = 0.09 * math.sin(t * 3.2) * eoc(prog(t, 1.2, 2.0))
    worker(ctx, 1500, top, 0.95, helmet=False, sway=sway, mood='worried' if t > 2.0 else 'happy', t=t)
    wa = pop(t, 2.2)
    if wa > 0: icon(ctx, 'warn', 1660, 250, 1.3 * wa * (1 + 0.08 * math.sin(t * 8)), YEL)
    a1 = eoc(prog(t, 0.3, 0.9))
    text(ctx, 'One "small" mistake\nat work…', 120 - 40 * (1 - a1), 380, 88, WHT, 'black', 'l', a1)
    a2 = eoc(prog(t, 2.6, 3.2))
    text(ctx, '…can cost someone\ntheir health or life', 120 - 40 * (1 - a2), 640, 70, RED, 'black', 'l', a2)
    chips = ['no helmet', 'no harness', 'right at the edge']; xx = 120
    for i, s in enumerate(chips):
        ai = eoc(prog(t, 4.3 + i * 0.3, 4.8 + i * 0.3)); w = text_w(ctx, s, 34, 'bold') + 50
        if ai > 0:
            col(ctx, RED, 0.18 * ai); rrect(ctx, xx, 840 + 20 * (1 - ai), w, 60, 30); ctx.fill()
            text(ctx, s, xx + w / 2, 870 + 20 * (1 - ai), 34, '#FFB3B9', 'bold', alpha=ai)
        xx += w + 20

def s_why(ctx, t, D):
    background(ctx, t, glow=ORA)
    heading(ctx, t, 'WHY IT HAPPENS', 'Most accidents start with a habit')
    cards3(ctx, t, [('run', 'Rushing', 'skipping steps\nto finish faster'),
                    ('shrug', '"Not me"', '"it won\'t happen\nto me" thinking'),
                    ('sleep', 'Boring briefings', 'long talks nobody\nremembers next day')], 1.4, y=430, bc=ORA)
    a = eoc(prog(t, 4.2, 4.8))
    text(ctx, 'Rules alone don\'t change habits. Stories do.', W / 2, 990, 44, YEL, 'bold', alpha=a)

def s_idea(ctx, t, D):
    background(ctx, t)
    label(ctx, 'OUR PROJECT', W / 2, 150, 0.2, t)
    a = eoc(prog(t, 0.5, 1.1))
    text(ctx, 'Short cartoons\nabout workplace safety', W / 2, 330 + 30 * (1 - a), 96, WHT, 'black', alpha=a)
    cards3(ctx, t, [('clock', '1–3 minutes', 'easy to watch\nfrom start to finish'),
                    ('warn', 'Real situations', 'construction sites,\nplants, oil & gas'),
                    ('check', 'Clear lessons', 'what went wrong\nand how to do it right')], 1.6)

def s_structure(ctx, t, D):
    background(ctx, t, glow=BLUE)
    heading(ctx, t, 'EVERY EPISODE', 'Four simple steps', GRN)
    steps = [('building', 'Situation', 'a normal day\nat work', '#5BB8FF'), ('warn', 'Mistake', 'one wrong\ndecision', RED),
             ('flame', 'Consequences', 'what it\nleads to', ORA), ('check', 'Safe way', 'how to do\nit right', GRN)]
    cw, ch, gap = 380, 400, 50; x0 = (W - 4 * cw - 3 * gap) / 2; y = 420
    # progress line
    lp = eio(prog(t, 1.2, 1.2 + 4 * 0.9))
    col(ctx, '#24406A'); rrect(ctx, x0 + cw / 2, y + ch + 70, (3 * (cw + gap)), 10, 5); ctx.fill()
    col(ctx, YEL); rrect(ctx, x0 + cw / 2, y + ch + 70, (3 * (cw + gap)) * lp, 10, 5); ctx.fill()
    for i, (icn, h1, h2, c) in enumerate(steps):
        p = eob(prog(t, 1.2 + i * 0.9, 1.8 + i * 0.9), 1.4)
        if p <= 0: continue
        x = x0 + i * (cw + gap)
        ctx.save(); ctx.translate(x + cw / 2, y + ch / 2); ctx.scale(p, p); ctx.translate(-cw / 2, -ch / 2)
        card(ctx, 0, 0, cw, ch, border=c)
        col(ctx, c, 0.15); ctx.arc(cw / 2, 115, 72, 0, 2 * math.pi); ctx.fill()
        ic(ctx, icn, cw / 2, 115, 0.9, c)
        text(ctx, h1, cw / 2, 245, 42, WHT, 'black')
        text(ctx, h2, cw / 2, 325, 31, MUT, 'med')
        ctx.restore()
        col(ctx, c); ctx.arc(x + cw / 2, y + ch + 75, 22 * p, 0, 2 * math.pi); ctx.fill()
        text(ctx, str(i + 1), x + cw / 2, y + ch + 75, 26 * p + 0.1, NAVY, 'black')

def s_format(ctx, t, D):
    background(ctx, t)
    pw = 860; ph = 690; y = 150
    for i, (c, ttl) in enumerate(((RED, 'WRONG'), (GRN, 'RIGHT'))):
        pi_ = eoc(prog(t, 0.1 + i * 0.9, 0.7 + i * 0.9))
        if pi_ <= 0: continue
        x = 80 + i * (pw + 40)
        ctx.save(); ctx.translate(0, 60 * (1 - pi_))
        g = cairo.LinearGradient(0, y, 0, y + ph)
        g.add_color_stop_rgba(0, *hx(c, 0.22 * pi_)); g.add_color_stop_rgba(1, *hx(c, 0.04 * pi_))
        rrect(ctx, x, y, pw, ph, 36); ctx.set_source(g); ctx.fill()
        col(ctx, c, 0.6 * pi_); ctx.set_line_width(4); rrect(ctx, x, y, pw, ph, 36); ctx.stroke()
        text(ctx, ttl, x + pw / 2, y + 70, 52, c, 'black', alpha=pi_, spacing=6)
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
            cap = ['no helmet', 'no harness'] if i == 0 else ['helmet & gloves', 'safety harness']
            for k, s in enumerate(cap):
                ak = eoc(prog(t, 1.2 + i * 1.1 + k * 0.2, 1.6 + i * 1.1 + k * 0.2))
                text(ctx, ('×  ' if i == 0 else '✓  ') + s, cx - 10, cy + 140 + k * 56, 32, WHT, 'semi', alpha=ak)
    a = eoc(prog(t, 3.6, 4.2))
    if a > 0:
        text(ctx, 'Viewers see the difference — and remember it', W / 2, 950, 44, YEL, 'bold', alpha=a)

def s_topics(ctx, t, D):
    background(ctx, t, glow=ORA)
    heading(ctx, t, 'TOPICS', 'What we will talk about')
    tiles = [('ladder', 'Working at height', YEL), ('bolt', 'Electrical safety', '#FFE14D'), ('helmet', 'PPE', ORA),
             ('flame', 'Fire safety', RED), ('hook', 'Lifting operations', '#5BB8FF'), ('tank', 'Confined spaces', GRN)]
    tw, th, gx, gy = 520, 270, 50, 44
    x0 = (W - 3 * tw - 2 * gx) / 2; y0 = 360
    for i, (icn, s, c) in enumerate(tiles):
        p = pop(t, 1.0 + i * 0.25, 0.5)
        if p <= 0: continue
        r, k = divmod(i, 3); x = x0 + k * (tw + gx); y = y0 + r * (th + gy)
        ctx.save(); ctx.translate(x + tw / 2, y + th / 2); ctx.scale(p, p); ctx.translate(-tw / 2, -th / 2)
        card(ctx, 0, 0, tw, th, border='#24406A')
        col(ctx, c, 0.15); ctx.arc(tw / 2, 100, 66, 0, 2 * math.pi); ctx.fill()
        icon(ctx, icn, tw / 2, 100 + 6 * math.sin(t * 3 + i), 0.85, c)
        text(ctx, s, tw / 2, 212, 40, WHT, 'bold')
        ctx.restore()
    a2 = eoc(prog(t, 3.2, 3.8))
    text(ctx, '…plus hand & tool safety, driving, excavations, chemicals and real accident reviews', W / 2, 990, 32, MUT, 'med', alpha=a2)

def s_example(ctx, t, D):
    background(ctx, t, glow=GRN, glow2=BLUE)
    label(ctx, 'EXAMPLE EPISODE', 560, 150, 0.2, t, GRN)
    a = eoc(prog(t, 0.4, 1.0))
    text(ctx, '"The Last Step"', 560, 250 + 20 * (1 - a), 74, WHT, 'black', alpha=a)
    a = eoc(prog(t, 0.8, 1.4))
    text(ctx, 'Working at height', 560, 330, 38, YEL, 'semi', alpha=a)
    # scene: platform + worker with harness
    A.scaffold(ctx, 1180, 560, 440, t)
    hp = prog(t, 5.0, 5.6)
    harness = t > 5.3
    worker(ctx, 1520, 560, 0.85, helmet=t > 5.3, harness=harness, mood='happy' if harness else 'worried', t=t,
           anchor=(-150, -330) if harness else None, sway=0 if harness else 0.07 * math.sin(t * 3))
    if harness:
        col(ctx, '#9AA7B8'); ctx.set_line_width(10); ctx.move_to(1180, 560 - 330 * 0.85); ctx.line_to(1520 - 150 * 0.85 + 10, 560 - 330 * 0.85); ctx.stroke()
    fl = 1 - prog(t, 5.2, 5.7)
    if 5.0 < t < 5.7:
        col(ctx, WHT, 0.5 * fl); ctx.paint()
    # story beats
    beats = [(1.4, RED, '×', 'Ali is in a hurry: "Just one minute up there"'),
             (2.4, RED, '×', 'No harness, no helmet, no barrier'),
             (3.4, ORA, '!', 'One slip — and a 4-metre fall'),
             (5.6, GRN, '✓', 'Inspect harness before use'),
             (6.4, GRN, '✓', 'Clip on to a proper anchor point'),
             (7.2, GRN, '✓', 'Stay attached 100% of the time'),
             (8.0, GRN, '✓', 'No minute is worth a life')]
    for i, (tb, c, sym, s) in enumerate(beats):
        ai = eoc(prog(t, tb, tb + 0.45))
        if ai <= 0: continue
        y = 430 + i * 82; x = 140 + 40 * (1 - ai)
        if i >= 3 and t > 5.0:
            pass
        col(ctx, c, 0.9 * ai); ctx.arc(x, y, 24, 0, 2 * math.pi); ctx.fill()
        text(ctx, sym, x, y - 1, 30, NAVY if c != RED else WHT, 'black', alpha=ai)
        text(ctx, s, x + 46, y, 34, WHT if i != 6 else YEL, 'semi' if i != 6 else 'black', 'l', ai)

def s_audience(ctx, t, D):
    background(ctx, t, glow=GRN)
    label(ctx, 'FOR WHOM', W / 2, 130, 0.2, t, GRN)
    a = eoc(prog(t, 0.4, 1.0))
    text(ctx, 'Three languages — one goal', W / 2, 240 + 20 * (1 - a), 80, WHT, 'black', alpha=a)
    for i, (code, nm) in enumerate([('EN', 'English'), ('AZ', 'Azərbaycan'), ('RU', 'Русский')]):
        p = pop(t, 0.9 + i * 0.2, 0.5)
        if p <= 0: continue
        ctx.save(); ctx.translate(W / 2 + (i - 1) * 330, 430); ctx.scale(p, p)
        col(ctx, [GRN, BLUE, RED][i], 0.9); rrect(ctx, -140, -70, 280, 140, 70); ctx.fill()
        text(ctx, code, 0, -14, 64, WHT, 'black'); text(ctx, nm, 0, 40, 26, WHT, 'semi', alpha=0.85)
        ctx.restore()
    aud = [('people', 'Workers', 'clear, simple,\nno heavy jargon'), ('helmet', 'Supervisors', 'ready material\nfor safety briefings'),
           ('building', 'Companies', 'staff training and\nsafety culture')]
    cw, ch, gap = 520, 300, 50; x0 = (W - 3 * cw - 2 * gap) / 2
    for i, (icn, h1, h2) in enumerate(aud):
        p = eob(prog(t, 2.0 + i * 0.3, 2.6 + i * 0.3), 1.3)
        if p <= 0: continue
        x = x0 + i * (cw + gap); y = 600 + 100 * (1 - p)
        card(ctx, x, y, cw, ch, alpha=clamp(p), border='#24406A')
        icon(ctx, icn, x + 100, y + 95, 0.75, YEL)
        text(ctx, h1, x + 175, y + 95, 40, WHT, 'black', 'l')
        text(ctx, h2, x + cw / 2, y + 205, 32, MUT, 'med')

def s_use(ctx, t, D):
    background(ctx, t, glow=BLUE, glow2=YEL)
    heading(ctx, t, 'HOW TO USE IT', 'Watch it. Discuss it. Work safer.')
    cards3(ctx, t, [('speech', 'Toolbox talks', 'play a 2-minute episode,\nthen discuss with the crew'),
                    ('newbie', 'Inductions', 'a simple start\nfor new employees'),
                    ('share', 'Share', 'send to your team\nin one click')], 1.4, y=430, title_size=44)
    a = eoc(prog(t, 4.0, 4.6))
    text(ctx, 'Free to watch — made to be shared', W / 2, 990, 44, YEL, 'bold', alpha=a)

def s_author(ctx, t, D):
    background(ctx, t, glow=YEL, glow2=ORA)
    label(ctx, 'CREATED BY', 520, 200, 0.2, t)
    a = eoc(prog(t, 0.4, 1.0))
    text(ctx, 'Vugar Hasanov', 520 - 30 * (1 - a), 320, 88, WHT, 'black', alpha=a)
    a2 = eoc(prog(t, 0.8, 1.4))
    text(ctx, 'HSE / QHSE professional', 520, 410, 40, MUT, 'semi', alpha=a2)
    n = int(round(lerp(0, 20, eoc(prog(t, 1.0, 2.6))))); a3 = eoc(prog(t, 1.0, 1.4))
    if a3 > 0:
        text(ctx, f'{n}+', 1340, 360, 260, YEL, 'black', alpha=a3)
        text(ctx, 'years of experience', 1340, 520, 52, WHT, 'bold', alpha=a3)
    facts = ['Oil & gas: BP — Chirag, Sangachal', 'Construction & energy projects (EPC)', 'Lead Auditor ISO 9001 / 45001', 'Worked & trained in Scotland, Oman, Georgia, Ukraine']
    for i, s in enumerate(facts):
        ai = eoc(prog(t, 2.0 + i * 0.3, 2.5 + i * 0.3))
        if ai <= 0: continue
        y = 640 + i * 92; x = 200 + 40 * (1 - ai)
        col(ctx, YEL, ai); ctx.arc(x, y, 12, 0, 2 * math.pi); ctx.fill()
        text(ctx, s, x + 40, y, 42, WHT, 'semi', 'l', ai)

def s_grow(ctx, t, D):
    background(ctx, t, glow=BLUE, glow2=GRN)
    heading(ctx, t, 'MORE THAN A CHANNEL', 'For companies, we can do more', GRN)
    nodes = [('play', 'Free episodes', 'every week\non YouTube', RED), ('film', 'Custom videos', 'about your site,\nyour risks, your rules', YEL),
             ('cert', 'ISO consulting', '9001 · 14001 · 45001\nmanagement systems', GRN)]
    cw, ch = 470, 440; gap = 150; x0 = (W - 3 * cw - 2 * gap) / 2; y = 400
    for i, (icn, h1, h2, c) in enumerate(nodes):
        p = eob(prog(t, 1.0 + i * 1.0, 1.6 + i * 1.0), 1.3)
        if p <= 0: continue
        x = x0 + i * (cw + gap)
        ctx.save(); ctx.translate(x + cw / 2, y + ch / 2); ctx.scale(p, p); ctx.translate(-cw / 2, -ch / 2)
        card(ctx, 0, 0, cw, ch, border=c)
        col(ctx, c, 0.15); ctx.arc(cw / 2, 120, 80, 0, 2 * math.pi); ctx.fill()
        icon(ctx, icn, cw / 2, 120, 1.0, c)
        text(ctx, h1, cw / 2, 260, 42, WHT, 'black'); text(ctx, h2, cw / 2, 350, 31, MUT, 'med')
        ctx.restore()
        if i < 2:
            ap = eoc(prog(t, 1.6 + i * 1.0, 2.1 + i * 1.0))
            if ap > 0:
                ax = x + cw + 25; ay = y + ch / 2; L = (gap - 50) * ap
                ctx.set_line_width(10); ctx.set_line_cap(cairo.LINE_CAP_ROUND); col(ctx, YEL)
                ctx.move_to(ax, ay); ctx.line_to(ax + L, ay); ctx.stroke()
                if ap > 0.6: ctx.move_to(ax + L - 26, ay - 24); ctx.line_to(ax + L, ay); ctx.line_to(ax + L - 26, ay + 24); ctx.stroke()
    a2 = eoc(prog(t, 4.2, 4.8))
    text(ctx, 'Contact: Vhasannov@hotmail.com', W / 2, 950, 40, YEL, 'bold', alpha=a2)

def s_outro(ctx, t, D):
    background(ctx, t)
    p = eoc(prog(t, 0.3, 0.9))
    stripes(ctx, lerp(-W, 0, p), 70, W, 34, offset=t * 120)
    stripes(ctx, lerp(W, 0, p), H - 104, W, 34, offset=-t * 120)
    worker(ctx, 330, 900, 1.25, helmet=True, wave=(0.9 + 0.5 * math.sin(t * 6)) * eoc(prog(t, 0.8, 1.2)), t=t)
    sc = pop(t, 0.4, 0.6)
    if sc > 0: logo2(ctx, 1110, 330, 0.85 * sc, t)
    a = eoc(prog(t, 1.1, 1.7))
    text(ctx, 'Safety is simple —\nwhen it\'s clear.', 1110, 520 + 20 * (1 - a), 62, WHT, 'black', alpha=a)
    b = pop(t, 2.0, 0.5)
    if b > 0:
        pul = 1 + 0.04 * math.sin(t * 6)
        ctx.save(); ctx.translate(1110, 760); ctx.scale(b * pul, b * pul)
        col(ctx, RED); rrect(ctx, -280, -55, 560, 110, 55); ctx.fill()
        icon(ctx, 'bell', -190, -4, 0.7, WHT); text(ctx, 'Subscribe', 40, 0, 54, WHT, 'black')
        ctx.restore()
    a2 = eoc(prog(t, 2.8, 3.4))
    text(ctx, 'New episode every week', 1110, 880, 40, YEL, 'bold', alpha=a2)

SC = [(s_intro, 6.0), (s_problem, 8.0), (s_why, 8.0), (s_idea, 7.5), (s_structure, 8.5), (s_format, 8.0),
      (s_topics, 8.0), (s_example, 11.5), (s_audience, 7.5), (s_use, 7.5), (s_author, 7.5), (s_grow, 8.0), (s_outro, 6.5)]
A.SCENES[:] = SC

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'still':
        idx, t, out = int(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
        A.frame(idx, t).write_to_png(out)
    else:
        for idx in map(int, sys.argv[2:]):
            A.render_scene(idx, f'en{idx}.mp4')
