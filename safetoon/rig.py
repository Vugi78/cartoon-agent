"""SafeToon rig v3: side-view sticker characters driven by world-space targets.

Feet and hands are given as points in the frame; knees and elbows are solved with
two-bone IK, so a planted foot never slides and a hand lands exactly on a handle.
Every solve() records problems (unreachable hand, overstretched leg, foot under
ground) in `issues`, which the QA pass turns into hard errors.
"""
import math
import cairo

PI = math.pi
OUT = '#1B2233'

# body proportions at scale 1 (px)
THIGH, SHIN = 62.0, 58.0          # leg = 120
ANK = 12.0                         # ankle above sole
FOOTL = 50.0                       # shoe length
SHO = 84.0                         # hip -> shoulder along torso
NECK = 96.0                        # hip -> neck
UARM, FARM = 52.0, 50.0            # arm = 102
HEADR = 54.0
LEG = THIGH + SHIN
LEG_MAX = LEG * 0.992
STAND = ANK + math.sqrt(LEG_MAX ** 2 - 4.0 ** 2)   # hip height when standing


def hx(h, a=1.0):
    h = h.lstrip('#')
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)


def col(ctx, h, a=1.0):
    ctx.set_source_rgba(*hx(h, a))


def shade(h, k):
    r, g, b, _ = hx(h)
    return '#%02X%02X%02X' % (int(min(1, r * k) * 255), int(min(1, g * k) * 255), int(min(1, b * k) * 255))


def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def prog(t, a, b):
    return clamp((t - a) / (b - a)) if b > a else float(t >= b)


def lerp(a, b, k):
    return a + (b - a) * k


def smooth(k):
    k = clamp(k)
    return k * k * (3 - 2 * k)


def smoother(k):
    k = clamp(k)
    return k * k * k * (k * (k * 6 - 15) + 10)


def trap(k, acc=0.18):
    """0..1 with constant speed in the middle and smooth start/stop."""
    k = clamp(k)
    v = 1.0 / (1.0 - acc)
    if k < acc:
        return 0.5 * v * k * k / acc
    if k > 1 - acc:
        r = 1 - k
        return 1 - 0.5 * v * r * r / acc
    return 0.5 * v * acc + v * (k - acc)


def ik2(ax, ay, bx, by, l1, l2, bend):
    """Two-bone IK from root a to target b. Returns joint, end, reached."""
    dx, dy = bx - ax, by - ay
    d = math.hypot(dx, dy)
    reach = l1 + l2
    ok = d <= reach * 0.999
    d2 = clamp(d, abs(l1 - l2) + 1e-3, reach * 0.999)
    base = math.atan2(dy, dx) if d > 1e-6 else PI / 2
    ca = clamp((l1 * l1 + d2 * d2 - l2 * l2) / (2 * l1 * d2), -1, 1)
    ang = base + bend * math.acos(ca)
    jx, jy = ax + l1 * math.cos(ang), ay + l1 * math.sin(ang)
    ex, ey = ax + d2 * math.cos(base), ay + d2 * math.sin(base)
    return (jx, jy), (ex, ey), ok


class Pose:
    """Everything needed to draw a character in one frame (world space)."""

    def __init__(self, x, gy, f=1, s=1.0):
        self.f, self.s, self.gy = f, s, gy
        self.hipx = x
        self.drop = 0.0            # extra hip lowering (squat), px at scale 1
        self.lean = 0.06           # torso lean forward (rad)
        self.head = 0.0            # head tilt (rad, + = nod forward)
        # feet: [x of ankle, lift above ground, planted]; 0 = far, 1 = near
        self.feet = [[x - f * 3 * s, 0.0, True], [x + f * 3 * s, 0.0, True]]
        self.hands = [None, None]  # world targets or None (free arm)
        self.swing = [0.0, 0.0]    # free-arm swing (rad, + = forward)
        self.elbow = [0.25, 0.25]  # free-arm elbow flex
        self.hand_shape = ['fist', 'fist']
        self.mood = 'happy'
        self.look = 0.0
        self.mouth = 0.0           # 0..1 talking
        self.blink = False
        self.squash = 1.0
        self.helmet = True
        self.gloves = True
        self.glasses = False
        self.mid = []              # callables drawn after torso/head, before near leg
        self.front = []            # callables drawn between torso and near arm
        self.tag = ''


class Body:
    def __init__(self, p, j, issues):
        self.p, self.j, self.issues = p, j, issues


def solve(p):
    s, f, gy = p.s, p.f, p.gy
    issues = []
    want = gy - (STAND - p.drop) * s
    hipy = want
    ank = []
    for fx, lift, _ in p.feet:
        ay = gy - (ANK + lift) * s
        ank.append((fx, ay))
        dx = abs(fx - p.hipx)
        r = LEG_MAX * s
        if dx >= r:
            issues.append('leg cannot reach foot (dx=%.0f)' % dx)
            continue
        hipy = max(hipy, ay - math.sqrt(r * r - dx * dx))
    hip = (p.hipx, hipy)
    j = {'hip': hip}
    for i, (ax, ay) in enumerate(ank):
        knee, end, ok = ik2(hip[0], hip[1], ax, ay, THIGH * s, SHIN * s, -f)
        if not ok:
            issues.append('leg %d overstretched' % i)
        j['knee%d' % i], j['ank%d' % i] = knee, end
        # knee must point forward
        side = (knee[0] - (hip[0] + end[0]) / 2) * f
        if side < -1.0:
            issues.append('knee %d bends backwards' % i)
    ux, uy = math.sin(p.lean) * f, -math.cos(p.lean)
    sh = (hip[0] + ux * SHO * s, hip[1] + uy * SHO * s)
    neck = (hip[0] + ux * NECK * s, hip[1] + uy * NECK * s)
    j['sho'], j['neck'], j['up'] = sh, neck, (ux, uy)
    for i in (0, 1):
        sx, sy = sh[0] - f * (5 * s if i == 0 else 0), sh[1] - (3 * s if i == 0 else 0)
        tgt = p.hands[i]
        if tgt is None:
            a = p.lean * 0.3 + p.swing[i]
            ex, ey = sx + f * UARM * s * math.sin(a), sy + UARM * s * math.cos(a)
            b = a + p.elbow[i]
            hx_, hy_ = ex + f * FARM * s * math.sin(b), ey + FARM * s * math.cos(b)
            j['elb%d' % i], j['hand%d' % i] = (ex, ey), (hx_, hy_)
        else:
            elb, end, ok = ik2(sx, sy, tgt[0], tgt[1], UARM * s, FARM * s, f)
            if not ok:
                issues.append('hand %d cannot reach target' % i)
            j['elb%d' % i], j['hand%d' % i] = elb, end
        j['sho%d' % i] = (sx, sy)
    return Body(p, j, issues)


# ---------------------------------------------------------------- drawing
def limb(ctx, pts, w, c, ol=6.0):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for lw, cc in ((w + 2 * ol, OUT), (w, c)):
        ctx.new_path()
        ctx.move_to(*pts[0])
        for q in pts[1:]:
            ctx.line_to(*q)
        col(ctx, cc)
        ctx.set_line_width(lw)
        ctx.stroke()


def blob(ctx, c, ol=6.0):
    col(ctx, OUT)
    ctx.set_line_width(2 * ol)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke_preserve()
    col(ctx, c)
    ctx.fill()


def rrect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -PI / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, PI / 2)
    ctx.arc(x + r, y + h - r, r, PI / 2, PI)
    ctx.arc(x + r, y + r, r, PI, 3 * PI / 2)
    ctx.close_path()


def shoe(ctx, b, i, c):
    p = b.p
    s, f = p.s, p.f
    ax, ay = b.j['ank%d' % i]
    lift = p.feet[i][1]
    pitch = -0.25 * clamp(lift / 14.0) * f
    ctx.save()
    ctx.translate(ax, ay)
    ctx.rotate(pitch)
    ctx.scale(f * s, s)
    ctx.new_path()
    ctx.move_to(-16, -10)
    ctx.line_to(14, -10)
    ctx.curve_to(30, -10, 36, -2, 36, 6)
    ctx.line_to(36, ANK)
    ctx.line_to(-18, ANK)
    ctx.curve_to(-20, ANK, -20, -10, -16, -10)
    ctx.close_path()
    blob(ctx, c, 5)
    col(ctx, shade(c, 1.6))
    ctx.rectangle(-18, ANK - 4, 54, 4)
    ctx.fill()
    ctx.restore()


def hand(ctx, x, y, c, s, shape='fist', f=1, ang=0.0):
    ctx.new_path()
    ctx.arc(x, y, 14 * s, 0, 2 * PI)
    blob(ctx, c, 5 * s)
    if shape == 'thumb':
        limb(ctx, [(x, y - 6 * s), (x, y - 28 * s)], 10 * s, c, 4 * s)
        ctx.new_path()
        ctx.arc(x, y, 12 * s, 0, 2 * PI)
        col(ctx, c)
        ctx.fill()
    elif shape == 'point':
        a = ang
        limb(ctx, [(x, y), (x + math.sin(a) * 26 * s * f, y + math.cos(a) * 26 * s)], 9 * s, c, 4 * s)
        ctx.new_path()
        ctx.arc(x, y, 12 * s, 0, 2 * PI)
        col(ctx, c)
        ctx.fill()
    elif shape == 'open':
        for k in (-0.5, 0, 0.5):
            a = ang + k
            limb(ctx, [(x, y), (x + math.sin(a) * 20 * s * f, y + math.cos(a) * 20 * s)], 7 * s, c, 3 * s)
        ctx.new_path()
        ctx.arc(x, y, 12 * s, 0, 2 * PI)
        col(ctx, c)
        ctx.fill()


def draw_arm(ctx, b, i, look, dark):
    j, p, s = b.j, b.p, b.p.s
    sleeve = shade(look['shirt'], 0.78) if dark else look['shirt']
    gc = look['glove'] if p.gloves else look['skin']
    glove = shade(gc, 0.8) if dark else gc
    sx, sy = j['sho%d' % i]
    ex, ey = j['elb%d' % i]
    hx_, hy_ = j['hand%d' % i]
    limb(ctx, [(sx, sy), (ex, ey), (hx_, hy_)], 22 * s, sleeve, 5 * s)
    hand(ctx, hx_, hy_, glove, s, p.hand_shape[i], p.f, math.atan2(hx_ - ex, hy_ - ey) * p.f)


def draw_leg(ctx, b, i, look, dark):
    j, s = b.j, b.p.s
    c = shade(look['pants'], 0.78) if dark else look['pants']
    limb(ctx, [j['hip'], j['knee%d' % i], j['ank%d' % i]], 28 * s, c, 5 * s)
    shoe(ctx, b, i, shade(look['shoe'], 0.8) if dark else look['shoe'])


def draw_torso(ctx, b, look):
    p, j, s, f = b.p, b.j, b.p.s, b.p.f
    hx_, hy_ = j['hip']
    ctx.save()
    ctx.translate(hx_, hy_)
    ctx.rotate(p.lean * f)
    ctx.scale(f * s, s)
    w = 74
    ctx.new_path()
    rrect(ctx, -w / 2 - 2, -NECK - 8, w + 4, NECK + 22, 30)
    blob(ctx, look['shirt'], 6)
    if look.get('vest'):
        ctx.new_path()
        rrect(ctx, -w / 2 + 2, -NECK + 4, w - 4, NECK + 6, 22)
        col(ctx, look['vest'])
        ctx.fill()
        for yy in (-58, -30):
            col(ctx, '#F4F7FA')
            ctx.rectangle(-w / 2 + 2, yy, w - 4, 9)
            ctx.fill()
        col(ctx, look['shirt'])
        ctx.move_to(w / 2 - 22, -NECK + 4)
        ctx.line_to(w / 2 - 6, -NECK + 26)
        ctx.line_to(w / 2 - 2, -NECK + 4)
        ctx.close_path()
        ctx.fill()
    # belt
    col(ctx, shade(look['pants'], 0.7))
    rrect(ctx, -w / 2, -2, w, 12, 5)
    ctx.fill()
    ctx.restore()


def draw_head(ctx, b, look, t):
    p, j, s, f = b.p, b.j, b.p.s, b.p.f
    nx, ny = j['neck']
    ux, uy = j['up']
    a = p.lean * f + p.head * f
    cx = nx + (ux * 0.9 + 0.0) * HEADR * s
    cy = ny + uy * 0.9 * HEADR * s
    # neck
    limb(ctx, [(nx, ny + 6 * s), (lerp(nx, cx, 0.5), lerp(ny, cy, 0.5))], 22 * s, look['skin'], 5 * s)
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(a)
    ctx.scale(f * s, s)
    R = HEADR
    st = look.get('hair_style', 'short')
    if st == 'ponytail':
        ctx.new_path()
        ctx.save()
        ctx.translate(-R - 4, 6 + 3 * math.sin(t * 5))
        ctx.rotate(0.5)
        ctx.scale(0.55, 1)
        ctx.arc(0, 0, 26, 0, 2 * PI)
        ctx.restore()
        blob(ctx, look['hair'], 5)
    ctx.new_path()
    ctx.arc(0, 0, R, 0, 2 * PI)
    blob(ctx, look['skin'], 6)
    # hair at back of head
    ctx.save()
    ctx.new_path()
    ctx.arc(0, 0, R, 0, 2 * PI)
    ctx.clip()
    col(ctx, look['hair'])
    ctx.new_path()
    ctx.arc(-R * 0.95, -R * 0.05, R * 0.62, 0, 2 * PI)
    ctx.fill()
    ctx.restore()
    # ear
    ctx.new_path()
    ctx.arc(-R * 0.18, 4, 11, 0, 2 * PI)
    blob(ctx, shade(look['skin'], 0.95), 4)
    if st == 'beard':
        ctx.save()
        ctx.new_path()
        ctx.arc(0, 0, R, 0, 2 * PI)
        ctx.clip()
        col(ctx, look['hair'])
        ctx.new_path()
        ctx.arc(R * 0.25, R * 0.55, R * 0.62, 0, 2 * PI)
        ctx.fill()
        ctx.restore()
    lk = p.look
    e1, e2 = (R * 0.30 + lk, -6), (R * 0.70 + lk, -6)
    # cheek
    col(ctx, '#FF7F86', 0.5)
    ctx.new_path()
    ctx.arc(R * 0.42 + lk, 16, 10, 0, 2 * PI)
    ctx.fill()
    mood = p.mood
    col(ctx, '#1A1A1A')
    if mood in ('pain', 'dizzy'):
        ctx.set_line_width(4.5)
        for ex, ey in (e1, e2):
            ctx.new_path()
            ctx.move_to(ex - 7, ey - 6)
            ctx.line_to(ex + 4, ey)
            ctx.line_to(ex - 7, ey + 6)
            ctx.stroke()
    elif mood == 'shock':
        for ex, ey in (e1, e2):
            col(ctx, '#FFFFFF')
            ctx.new_path()
            ctx.arc(ex, ey, 10, 0, 2 * PI)
            ctx.fill()
            col(ctx, '#1A1A1A')
            ctx.set_line_width(3)
            ctx.arc(ex, ey, 10, 0, 2 * PI)
            ctx.stroke()
            ctx.new_path()
            ctx.arc(ex + 2, ey, 4.5, 0, 2 * PI)
            ctx.fill()
    elif p.blink or mood == 'joy':
        ctx.set_line_width(4.5)
        for ex, ey in (e1, e2):
            ctx.new_path()
            if mood == 'joy':
                ctx.arc_negative(ex, ey + 4, 7, -0.15 * PI, -0.85 * PI)
            else:
                ctx.move_to(ex - 6, ey)
                ctx.line_to(ex + 6, ey)
            ctx.stroke()
    else:
        for ex, ey in (e1, e2):
            ctx.new_path()
            ctx.save()
            ctx.translate(ex, ey)
            ctx.scale(1, 1.3)
            ctx.arc(0, 0, 6.5, 0, 2 * PI)
            ctx.restore()
            ctx.fill()
            col(ctx, '#FFFFFF')
            ctx.new_path()
            ctx.arc(ex + 2, ey - 4, 2.2, 0, 2 * PI)
            ctx.fill()
            col(ctx, '#1A1A1A')
    if mood in ('focus', 'pain', 'worried'):
        ctx.set_line_width(4)
        for ex, ey in (e1, e2):
            ctx.new_path()
            ctx.move_to(ex - 8, ey - 17)
            ctx.line_to(ex + 7, ey - 13 if mood == 'focus' else ey - 20)
            ctx.stroke()
    mx, my = R * 0.55 + lk, 24
    ctx.set_line_width(4.5)
    ctx.new_path()
    if mood in ('happy', 'joy'):
        if p.mouth > 0.05:
            col(ctx, '#6B1F2A')
            ctx.save()
            ctx.translate(mx, my)
            ctx.scale(1, 0.4 + p.mouth)
            ctx.arc(0, 0, 9, 0, PI)
            ctx.restore()
            ctx.fill()
        else:
            ctx.arc(mx, my - 8, 11, 0.2 * PI, 0.8 * PI)
            ctx.stroke()
    elif mood == 'pain':
        col(ctx, '#6B1F2A')
        ctx.save()
        ctx.translate(mx, my + 2)
        ctx.scale(1.3, 0.55)
        ctx.arc(0, 0, 9, 0, 2 * PI)
        ctx.restore()
        ctx.fill()
        col(ctx, '#FFFFFF')
        ctx.rectangle(mx - 9, my - 1, 18, 3)
        ctx.fill()
    elif mood == 'shock':
        col(ctx, '#6B1F2A')
        ctx.save()
        ctx.translate(mx, my + 2)
        ctx.scale(0.8, 1.1)
        ctx.arc(0, 0, 9, 0, 2 * PI)
        ctx.restore()
        ctx.fill()
    else:
        ctx.move_to(mx - 7, my)
        ctx.line_to(mx + 7, my)
        ctx.stroke()
    if p.glasses:
        ctx.new_path()
        rrect(ctx, e1[0] - 14, e1[1] - 13, e2[0] - e1[0] + 30, 26, 11)
        col(ctx, '#BFE9FF', 0.55)
        ctx.fill_preserve()
        col(ctx, '#1A1A1A')
        ctx.set_line_width(4)
        ctx.stroke()
        ctx.new_path()
        ctx.move_to(e1[0] - 14, e1[1] - 4)
        ctx.line_to(-R * 0.2, e1[1] - 8)
        ctx.stroke()
    if st == 'mustache':
        col(ctx, look['hair'])
        ctx.new_path()
        ctx.save()
        ctx.translate(mx + 2, my - 9)
        ctx.scale(1.5, 0.55)
        ctx.arc(0, 0, 11, PI, 2 * PI)
        ctx.restore()
        ctx.fill()
    if p.helmet:
        ctx.new_path()
        ctx.arc(-2, -R * 0.25, R * 1.02, PI * 1.02, PI * 1.98)
        ctx.close_path()
        blob(ctx, look['helmet'], 6)
        ctx.new_path()
        rrect(ctx, -R * 1.02, -R * 0.32, R * 2.2, 13, 6)
        blob(ctx, look['helmet'], 5)
        col(ctx, '#FFFFFF', 0.45)
        ctx.new_path()
        ctx.arc(-R * 0.35, -R * 0.75, 8, 0, 2 * PI)
        ctx.fill()
        col(ctx, '#000000', 0.12)
        rrect(ctx, -8, -R * 1.25, 16, R * 0.9, 7)
        ctx.fill()
    elif st != 'none':
        ctx.save()
        ctx.new_path()
        ctx.arc(0, 0, R, 0, 2 * PI)
        ctx.clip()
        col(ctx, look['hair'])
        ctx.new_path()
        ctx.arc(-4, -R * 0.55, R * 0.85, 0, 2 * PI)
        ctx.fill()
        ctx.restore()
        ctx.new_path()
        ctx.arc(-4, -6, R + 1, PI * 1.05, PI * 1.9)
        col(ctx, OUT)
        ctx.set_line_width(6)
        ctx.stroke()
    ctx.restore()
    b.j['head'] = (cx, cy)


def shadow(ctx, b):
    p = b.p
    x = (b.j['ank0'][0] + b.j['ank1'][0]) / 2
    lift = min(p.feet[0][1], p.feet[1][1])
    a = 0.22 * (1 - clamp(lift / 120))
    col(ctx, '#000000', a)
    ctx.save()
    ctx.translate(x, p.gy + 2)
    ctx.scale(1, 0.13)
    ctx.new_path()
    ctx.arc(0, 0, 70 * p.s, 0, 2 * PI)
    ctx.restore()
    ctx.fill()


def draw(ctx, look, p, t):
    b = solve(p)
    shadow(ctx, b)
    draw_arm(ctx, b, 0, look, True)
    draw_leg(ctx, b, 0, look, True)
    draw_torso(ctx, b, look)
    draw_head(ctx, b, look, t)
    for fn in p.mid:          # held load: in front of the torso, behind the near leg
        fn(ctx)
    draw_leg(ctx, b, 1, look, False)
    for fn in p.front:
        fn(ctx)
    draw_arm(ctx, b, 1, look, False)
    return b


# ---------------------------------------------------------------- motion
class Walk:
    """Footstep-planned walk from x0 to x1 during [t0, t1].

    Feet are planted between swings (exactly fixed in world space) and the hip
    follows the centre of support, so nothing slides.
    """

    def __init__(self, x0, x1, t0, t1, s=1.0, step=58.0, feet0=None, gap=3.0):
        self.x0, self.x1, self.t0, self.t1, self.s = x0, x1, t0, t1, s
        self.f = 1 if x1 >= x0 else -1
        L = abs(x1 - x0)
        n = max(1, int(round(L / (step * s))))
        st = L / n
        g = gap * s
        start = feet0 if feet0 else [-g, g]          # along-path offsets of far/near foot
        pos = [list(start)]
        cur = list(start)
        mover = 1
        for j in range(1, n + 2):
            land = min(j * st + st / 2, L) + (-g if mover == 0 else g)
            if j == n + 1:
                land = L + (-g if mover == 0 else g)
            cur = list(cur)
            cur[mover] = land
            pos.append(cur)
            mover = 1 - mover
        self.pos, self.n = pos, n + 1
        self.cent = [(q[0] + q[1]) / 2 for q in pos]

    def at(self, t):
        u = self.n * trap(prog(t, self.t0, self.t1), 0.16)
        j = min(int(u), self.n - 1)
        fr = u - j
        a, b = self.pos[j], self.pos[j + 1]
        sw = clamp((fr - 0.12) / 0.78)
        e = smoother(sw)
        feet = []
        for i in (0, 1):
            moving = abs(b[i] - a[i]) > 1e-6
            x = lerp(a[i], b[i], e) if moving else a[i]
            lift = 13 * math.sin(PI * sw) if moving else 0.0
            planted = (not moving) or sw <= 0 or sw >= 1
            feet.append((x, lift, planted))
        c = lerp(self.cent[j], self.cent[j + 1], smooth(fr) * 0.5 + fr * 0.5)
        stride = max(1.0, abs(self.pos[min(2, self.n)][1] - self.pos[0][1]))
        return c, feet, stride

    def apply(self, p, t, arms=True):
        c, feet, stride = self.at(t)
        f = self.f
        p.f = f
        p.hipx = self.x0 + f * c
        for i in (0, 1):
            p.feet[i] = [self.x0 + f * feet[i][0], feet[i][1], feet[i][2]]
        moving = self.t0 < t < self.t1
        if arms and moving:
            for i in (0, 1):
                other = 1 - i
                off = (feet[other][0] - c) / max(stride, 1)
                p.swing[i] = clamp(off * 1.1, -0.6, 0.6)
                p.elbow[i] = 0.35 + 0.25 * max(0, off)
        if moving:
            p.lean = 0.10
        return p

    def done(self, t):
        return t >= self.t1

    def end_feet(self):
        return [self.x1 - self.f * 3 * self.s, self.x1 + self.f * 3 * self.s]
