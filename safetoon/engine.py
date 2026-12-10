"""SafeToon episode engine: YAML scenario -> checked frames -> MP4 (EN/RU/AZ).

  python safetoon/engine.py EPISODE.yaml qa
  python safetoon/engine.py EPISODE.yaml sheet [out.png]
  python safetoon/engine.py EPISODE.yaml render [en,ru,az]

Scenario syntax: see docs/SAFETOON-SCENARIO.md.
Every frame is checked (planted feet do not slide, hands reach their handles,
legs never overstretch, knees bend forward, feet stay out of props). Any error
stops the render; the video is written only when all frames pass.
"""
import math
import os
import subprocess
import sys
import tempfile
from multiprocessing import Pool

import cairo
import numpy as np
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rig  # noqa: E402
from rig import Pose, Walk, solve, clamp, prog, lerp, smooth, PI, ANK  # noqa: E402
import world as Wd  # noqa: E402
from world import W, H, FPS, GY, YEL, GRN, RED, WHT  # noqa: E402

ROOT = os.path.dirname(HERE)
SND = os.path.join(ROOT, 'agent', 'assets', 'sounds')
OUTDIR = os.path.join(ROOT, 'out')

LOOKS = {
    'ali': dict(shirt='#2E5C8A', vest='#FF7A1A', pants='#1F3A5F', skin='#F4C29B', hair='#3B2A20',
                helmet='#FFC93C', glove='#56677C', shoe='#3A2E26', hair_style='short'),
    'sam': dict(shirt='#B8327A', vest='#F7E04B', pants='#3A4560', skin='#E2AE86', hair='#262626',
                helmet='#FF8A1F', glove='#56677C', shoe='#2A2A2A', hair_style='short'),
    'leyla': dict(shirt='#7C4DCC', vest='#C6E82A', pants='#2B3550', skin='#F7CDA9', hair='#6B3A1E',
                  helmet='#FFC93C', glove='#56677C', shoe='#3A2E26', hair_style='ponytail'),
    'boss': dict(shirt='#E9EEF3', vest='#3B82F6', pants='#2E3B4E', skin='#E2A87F', hair='#4A4A4A',
                 helmet='#F5F7FA', glove='#56677C', shoe='#2A2A2A', hair_style='mustache'),
    'rauf': dict(shirt='#3C6E47', vest='#FF5A1F', pants='#3B3328', skin='#C98E64', hair='#2A2A2A',
                 helmet='#FFC93C', glove='#56677C', shoe='#2A2A2A', hair_style='beard'),
}

def _seed(name):
    return sum(map(ord, name)) % 7


CHIPS = {'wrong': (RED, 'x'), 'right': (GRN, 'check'), 'info': ('#2F7DD1', 'check')}


# ================================================================ text
class Text:
    def __init__(self, ep, lang):
        with open(os.path.join(HERE, 'text.yaml'), encoding='utf-8') as fh:
            self.tab = yaml.safe_load(fh)
        self.tab.update(ep.get('text', {}))
        self.lang = lang

    def __call__(self, key):
        v = self.tab.get(key, key)
        if isinstance(v, dict):
            return v.get(self.lang) or v.get('en') or key
        return v


# ================================================================ QA
class QA:
    def __init__(self):
        self.prev, self.errors, self.events = {}, [], []
        self.T, self.scene, self.obstacles = 0.0, '', []

    def err(self, msg):
        self.errors.append('%6.2fs %-10s %s' % (self.T, self.scene, msg))

    def body(self, name, b):
        p = b.p
        for iss in b.issues:
            self.err('%s: %s' % (name, iss))
        for i in (0, 1):
            ax, ay = b.j['ank%d' % i]
            planted = p.feet[i][2]
            key = (name, i)
            pv = self.prev.get(key)
            if planted:
                if abs(ay - (p.gy - ANK * p.s)) > 0.5:
                    self.err('%s: planted foot %d not on ground' % (name, i))
                if pv and pv[2] and math.hypot(ax - pv[0], ay - pv[1]) > 0.6:
                    self.err('%s: foot %d slides %.1fpx' % (name, i, math.hypot(ax - pv[0], ay - pv[1])))
                if pv and not pv[2]:
                    self.events.append(('step', self.T))
            heel, toe = sorted((ax - p.f * 20 * p.s, ax + p.f * 36 * p.s))
            for (x0, x1, what) in self.obstacles:
                if toe > x0 and heel < x1 and p.feet[i][1] < 60:
                    self.err('%s: foot %d inside %s' % (name, i, what))
            self.prev[key] = (ax, ay, planted)


# ================================================================ actor state & helpers
class St:
    def __init__(self, x, f):
        self.hipx, self.f = float(x), f
        self.feet = [x - f * 3.0, x + f * 3.0]
        self.lean, self.drop, self.head = 0.06, 0.0, 0.0
        self.mood = 'happy'
        self.hands = [None, None]   # None | ('fix',(x,y)) | ('carry',) | ('chest',) | ('grip',)
        self.held = None            # item id carried in the hands
        self.trolley = None         # trolley id being pushed
        self.gesture = None         # 'thumbs' | 'point' | None
        self.helmet, self.gloves, self.glasses = True, True, False

    def copy(self):
        c = St.__new__(St)
        c.__dict__.update(self.__dict__)
        c.feet = list(self.feet)
        c.hands = list(self.hands)
        return c


def base_pose(a, st):
    p = Pose(st.hipx, a.gy, st.f, a.s)
    p.feet = [[st.feet[0], 0.0, True], [st.feet[1], 0.0, True]]
    p.lean, p.drop, p.head, p.mood = st.lean, st.drop, st.head, st.mood
    p.helmet, p.gloves, p.glasses = st.helmet, st.gloves, st.glasses
    return p


def shoulder(p):
    return solve(p).j['sho']


def carry_handle(p):
    sx, sy = shoulder(p)
    return (sx + p.f * 42 * p.s, sy + 56 * p.s)


def chest_point(p):
    sx, sy = shoulder(p)
    return (sx + p.f * 40 * p.s, sy + 44 * p.s)


GRIP_OFF = 100


def grip_of(p):
    gx = p.hipx + p.f * GRIP_OFF
    return Wd.grip_point(gx, p.f), gx


def free_hand(p, i):
    keep = p.hands[i]
    p.hands[i] = None
    h = solve(p).j['hand%d' % i]
    p.hands[i] = keep
    return h


def reach(p, i, tgt, k):
    """Blend hand i from its free position to tgt; while approaching never beyond arm length."""
    if k <= 0 or tgt is None:
        p.hands[i] = None
        return
    fh = free_hand(p, i)
    x, y = lerp(fh[0], tgt[0], k), lerp(fh[1], tgt[1], k)
    if k < 1:
        sx, sy = solve(p).j['sho%d' % i]
        d = math.hypot(x - sx, y - sy)
        r = (rig.UARM + rig.FARM) * p.s * 0.995
        if d > r:
            x, y = sx + (x - sx) * r / d, sy + (y - sy) * r / d
    p.hands[i] = (x, y)


def hand_targets(p, spec):
    """Resolve symbolic hand specs into world targets for both hands."""
    out = [None, None]
    for i in (0, 1):
        sp = spec[i]
        if sp is None:
            continue
        if sp[0] == 'fix':
            out[i] = sp[1]
        elif sp[0] == 'carry':
            out[i] = carry_handle(p)
        elif sp[0] == 'chest':
            out[i] = chest_point(p)
        elif sp[0] == 'grip':
            out[i] = grip_of(p)[0]
        if out[i] is not None and i == 0:
            out[i] = (out[i][0] - 3 * p.f, out[i][1] - 2)
    return out


def apply_hands(p, spec, k=1.0):
    tg = hand_targets(p, spec)
    for i in (0, 1):
        if tg[i] is not None:
            reach(p, i, tg[i], k)


def gesture(p, g, k=1.0, t=0.0):
    if not g or p.hands[1] is not None:
        return
    if g == 'thumbs':
        p.swing[1], p.elbow[1] = lerp(p.swing[1], 1.25, k), lerp(p.elbow[1], 1.55, k)
        if k > 0.5:
            p.hand_shape[1] = 'thumb'
    elif g == 'point':
        p.swing[1], p.elbow[1] = lerp(p.swing[1], 1.45, k), lerp(p.elbow[1], 0.05, k)
        if k > 0.5:
            p.hand_shape[1] = 'point'
    elif g == 'wave':
        p.swing[1] = lerp(p.swing[1], 2.45 + 0.15 * math.sin(t * 9), k)
        p.elbow[1] = lerp(p.elbow[1], 0.45 + 0.35 * math.sin(t * 9), k)
        p.hand_shape[1] = 'open'


def breathe(p, t, ph=0.0):
    p.lean += 0.012 * math.sin(t * 2.2 + ph)


# ================================================================ actions
class Act:
    """One timed action: pose(u) for local time u in [0, dur]; end state; events."""

    def __init__(self, dur, fn, end, events=(), mark=None, kind=''):
        self.dur, self.fn, self.end, self.events, self.mark, self.kind = dur, fn, end, list(events), mark, kind
        self.t0 = 0.0


def a_walk(a, S, sc, x1, speed=None):
    x1 = float(x1)
    L = abs(x1 - S.hipx)
    if L < 2:
        return None
    f = 1 if x1 >= S.hipx else -1
    pushing = S.trolley is not None
    spd = speed or (135 if pushing else (150 if S.held else 175))
    dur = L / spd + 0.6
    off = [(S.feet[i] - S.hipx) * f for i in (0, 1)]
    wk = Walk(S.hipx, x1, 0.0, dur, a.s, step=50 if pushing else 58, feet0=off)

    def fn(u, t):
        p = base_pose(a, S)
        p.f = f
        wk.apply(p, u, arms=S.hands == [None, None])
        if pushing:
            p.lean = 0.22
        elif S.held:
            p.lean = 0.08
        apply_hands(p, S.hands)
        return p
    E = S.copy()
    E.f, E.hipx = f, x1
    E.feet = [S.hipx + f * wk.pos[-1][0], S.hipx + f * wk.pos[-1][1]]
    E.gesture = None
    E.lean = 0.22 if pushing else (0.08 if S.held else 0.06)
    return Act(dur, fn, E, kind='walk')


def a_lift(a, S, sc, item, style='good'):
    it = sc.items[item]
    f, Sx, ix = S.f, S.hipx, it['x']
    if style == 'bad':
        def fn(u, t):
            p = base_pose(a, S)
            k1 = smooth(prog(u, 0.3, 1.5))
            kl = smooth(prog(u, 1.9, 2.5))
            p.lean = lerp(S.lean, 1.5, k1) - 0.08 * kl
            p.head = -0.45 * k1
            p.mood = 'happy' if u < 0.3 else ('focus' if u < 2.5 else 'pain')
            h = (ix, GY - 40 - 14 * kl)
            kh = smooth(prog(u, 0.9, 1.6))
            reach(p, 0, (h[0] - 3 * f, h[1] - 2), kh)
            reach(p, 1, h, kh)
            return p
        E = S.copy()
        h = (ix, GY - 54)
        E.lean, E.head, E.mood = 1.42, -0.45, 'pain'
        E.hands = [('fix', (h[0] - 3 * f, h[1] - 2)), ('fix', h)]
        E.held = item
        return Act(2.6, fn, E, [(1.6, 'hold', item), (2.5, 'sound', 'hit')], kind='lift_bad')

    def fn(u, t):
        p = base_pose(a, S)
        kd = smooth(prog(u, 0.0, 1.1))
        ku_lin = prog(u, 1.6, 2.9)
        ku = smooth(ku_lin)
        k = kd - ku
        p.hipx = lerp(Sx, Sx - f * 58 * a.s, k)
        p.drop = 56 * k
        p.lean = lerp(0.06, 0.82, k)
        p.head = -0.38 * k
        p.mood = 'focus'
        h0 = Wd.box_handle(ix, GY)
        if ku_lin > 0:
            kb = smooth(min(1.0, ku_lin * 1.25))
            c = carry_handle(p)
            h = (lerp(h0[0], c[0], kb), lerp(h0[1], c[1], kb))
        else:
            h = h0
        kh = smooth(prog(u, 0.8, 1.4))
        reach(p, 0, (h[0] - 3 * f, h[1] - 2), kh)
        reach(p, 1, h, kh)
        return p
    E = S.copy()
    E.hands = [('carry',), ('carry',)]
    E.held, E.mood, E.lean = item, 'happy', 0.06
    return Act(3.0, fn, E, [(1.4, 'hold', item)], kind='lift')


def a_put(a, S, sc, item, target, gx=None):
    f = S.f
    if target == 'ground':
        X = float(gx)
        Sx = S.hipx

        def fn(u, t):
            p = base_pose(a, S)
            kl = prog(u, 0.0, 1.3)
            k = smooth(kl)
            p.hipx = lerp(Sx, Sx - f * 58 * a.s, k)
            p.drop = 56 * k
            p.lean = lerp(S.lean, 0.82, k)
            p.head = -0.38 * k
            p.mood = 'focus'
            h0 = Wd.box_handle(X, GY)
            kr = smooth(prog(u, 1.4, 1.8))
            if u < 1.35:
                kb = smooth(min(1.0, (1 - kl) * 1.25))
                c = carry_handle(p)
                h = (lerp(h0[0], c[0], kb), lerp(h0[1], c[1], kb))
                p.hands = [(h[0] - 3 * f, h[1] - 2), h]
            else:
                reach(p, 0, (h0[0] - 3 * f, h0[1] - 2), 1 - kr)
                reach(p, 1, h0, 1 - kr)
            ku = smooth(prog(u, 1.9, 3.0))
            if ku > 0:
                p.hipx = lerp(Sx - f * 58 * a.s, Sx, ku)
                p.drop = 56 * (1 - ku)
                p.lean = lerp(0.82, 0.06, ku)
                p.head = -0.38 * (1 - ku)
            return p
        E = S.copy()
        E.hands, E.held, E.lean, E.mood = [None, None], None, 0.06, 'happy'
        return Act(3.0, fn, E, [(1.35, 'rest', item, X, GY), (1.35, 'sound', 'thud')], kind='put')
    bench = sc.items[target]
    top = bench['top']
    tx = S.hipx + f * 102 * a.s

    def fn(u, t):
        p = base_pose(a, S)
        k_put = smooth(prog(u, 0.0, 1.0))
        k_rel = smooth(prog(u, 1.1, 1.6))
        k_back = smooth(prog(u, 1.4, 1.9))
        p.lean = lerp(S.lean, 0.45, k_put) * (1 - k_back) + 0.06 * k_back
        bh = Wd.box_handle(tx, top)
        if u < 1.1:
            c = carry_handle(base_pose(a, S))
            h = (lerp(c[0], bh[0], k_put), lerp(c[1], bh[1], k_put) - 14 * math.sin(PI * k_put))
            p.hands = [(h[0] - 3 * f, h[1] - 2), h]
        else:
            reach(p, 0, (bh[0] - 3 * f, bh[1] - 2), 1 - k_rel)
            reach(p, 1, bh, 1 - k_rel)
        return p
    E = S.copy()
    E.hands, E.held, E.lean = [None, None], None, 0.06
    return Act(1.9, fn, E, [(1.05, 'rest', item, tx, top), (1.05, 'sound', 'thud')], kind='put')


def a_grab(a, S, sc, tid):
    def fn(u, t):
        p = base_pose(a, S)
        p.lean = lerp(S.lean, 0.22, smooth(prog(u, 0, 0.4)))
        apply_hands(p, [('grip',), ('grip',)], smooth(prog(u, 0, 0.45)))
        return p
    E = S.copy()
    E.hands, E.trolley, E.lean = [('grip',), ('grip',)], tid, 0.22
    return Act(0.5, fn, E, [(0.45, 'push', tid)], kind='grab')


def a_release(a, S, sc):
    tid = S.trolley

    def fn(u, t):
        p = base_pose(a, S)
        p.lean = lerp(0.22, 0.06, smooth(prog(u, 0.1, 0.5)))
        apply_hands(p, S.hands, 1 - smooth(prog(u, 0, 0.4)))
        return p
    E = S.copy()
    E.hands, E.trolley, E.lean = [None, None], None, 0.06
    gx = S.hipx + S.f * GRIP_OFF
    return Act(0.5, fn, E, [(0.0, 'park', tid, gx, S.f)], kind='release')


def a_take(a, S, sc, item):
    it = sc.items[item]
    hook = (it['x'], it['y'])

    def fn(u, t):
        p = base_pose(a, S)
        p.head = -0.25 * smooth(prog(u, 0, 0.4)) * (1 - smooth(prog(u, 0.7, 1.1)))
        k1 = smooth(prog(u, 0.0, 0.6))
        if u < 0.6:
            reach(p, 1, hook, k1)
        else:
            c = chest_point(p)
            k2 = smooth(prog(u, 0.6, 1.1))
            p.hands[1] = (lerp(hook[0], c[0], k2), lerp(hook[1], c[1], k2))
        return p
    E = S.copy()
    E.hands = [None, ('chest',)]
    E.held = item
    return Act(1.1, fn, E, [(0.6, 'hold', item)], kind='take')


def head_spot(p, kind):
    b = solve(p)
    hx_, hy_ = b.j['head'] if 'head' in b.j else _head_center(b)
    R = rig.HEADR * p.s
    if kind == 'helmet':
        return (hx_ - p.f * 6 * p.s, hy_ - R * 0.62)
    if kind == 'glasses':
        return (hx_ + p.f * R * 0.5, hy_ - 4 * p.s)
    return chest_point(p)


def _head_center(b):
    p = b.p
    nx, ny = b.j['neck']
    ux, uy = b.j['up']
    return (nx + ux * 0.9 * rig.HEADR * p.s, ny + uy * 0.9 * rig.HEADR * p.s)


def a_wear(a, S, sc, item):
    kind = sc.items[item]['kind']

    def fn(u, t):
        p = base_pose(a, S)
        k1 = smooth(prog(u, 0.0, 0.55))
        k2 = smooth(prog(u, 0.65, 1.1))
        if kind == 'gloves':
            c = chest_point(p)
            if u < 0.6:
                reach(p, 0, (c[0] - 4 * p.f, c[1] + 4), k1)
                p.hands[1] = c
            else:
                reach(p, 0, (c[0] - 4 * p.f, c[1] + 4), 1 - k2)
                reach(p, 1, c, 1 - k2)
        else:
            c = chest_point(p)
            spot = head_spot(p, kind)
            if u < 0.6:
                p.hands[1] = (lerp(c[0], spot[0], k1), lerp(c[1], spot[1], k1))
            else:
                reach(p, 1, spot, 1 - k2)
        if u >= 0.6:
            if kind == 'helmet':
                p.helmet = True
            elif kind == 'gloves':
                p.gloves = True
            elif kind == 'glasses':
                p.glasses = True
        return p
    E = S.copy()
    E.hands, E.held = [None, None], None
    if kind == 'helmet':
        E.helmet = True
    elif kind == 'gloves':
        E.gloves = True
    elif kind == 'glasses':
        E.glasses = True
    return Act(1.1, fn, E, [(0.6, 'gone', item), (0.6, 'sound', 'pop')], kind='wear')


def a_bonk(a, S, sc, kind='bolt'):
    """Something drops from above onto the head. Helmet -> clang, no helmet -> dizzy."""
    safe = S.helmet

    def fn(u, t):
        p = base_pose(a, S)
        if u > 0.5:
            if safe:
                p.mood = 'shock' if u < 1.1 else 'happy'
                p.head = -0.15 * math.sin(PI * prog(u, 0.5, 0.9))
            else:
                p.mood = 'dizzy'
                w = prog(u, 0.5, 2.0)
                p.lean = 0.06 + 0.10 * math.sin(u * 7) * (1 - 0.3 * w)
                p.head = 0.25 * math.sin(u * 5)
        return p
    E = S.copy()
    E.mood = 'happy' if safe else 'dizzy'
    ev = [(0.5, 'sound', 'clang' if safe else 'hit')]
    act = Act(2.0, fn, E, ev, kind='bonk')
    act.bonk = (kind, safe)
    return act


def a_still(a, S, sc, dur, g=None, mood=None, talk=False):
    dur = float(dur)

    def fn(u, t):
        p = base_pose(a, S)
        if mood:
            p.mood = mood
        breathe(p, t, _seed(a.name))
        apply_hands(p, S.hands)
        kg = smooth(prog(u, 0, 0.4))
        if g == 'wave':
            gesture(p, 'wave', kg * (1 - smooth(prog(u, dur - 0.4, dur))), t)
        elif g:
            gesture(p, g, kg, t)
        elif S.gesture:
            gesture(p, S.gesture, 1.0, t)
        if talk:
            p.mouth = 0.5 + 0.5 * math.sin(t * 13) * (0.6 + 0.4 * math.sin(t * 3.7))
        return p
    E = S.copy()
    if mood:
        E.mood = mood
    if g in ('thumbs', 'point'):
        E.gesture = g
    elif g == 'wave':
        E.gesture = None
    return Act(dur, fn, E, kind='still')


# ================================================================ compile scenario
def parse_time(ref, marks):
    if isinstance(ref, (int, float)):
        return float(ref)
    s = str(ref).strip()
    try:
        return float(s)
    except ValueError:
        pass
    delta = 0.0
    for sign in ('+', '-'):
        if sign in s[1:]:
            i = s.rindex(sign)
            delta = float(s[i:])
            s = s[:i]
            break
    return marks[s] + delta


class Actor:
    def __init__(self, name, cfg, sc):
        self.name = name
        self.look = dict(LOOKS[cfg.get('look', name)])
        self.look.update(cfg.get('colors', {}))
        self.s = float(cfg.get('scale', 1.0))
        self.gy = GY
        S = St(cfg.get('x', 200), cfg.get('f', 1))
        ppe = cfg.get('ppe', 'all')
        if ppe == 'none':
            S.helmet, S.gloves = False, False
        S.mood = cfg.get('mood', 'happy')
        self.start = S
        self.acts = []
        t = float(cfg.get('t', 0.4))
        for line in cfg.get('do', []):
            t = self._add(str(line), t, sc)
        self.end_t = t

    def _push(self, act, t, mark=None):
        if act is None:
            return t
        act.t0 = t
        if mark:
            act.mark = mark
        self.acts.append(act)
        return t + act.dur

    def state(self):
        return self.acts[-1].end if self.acts else self.start

    def _approach(self, x, t, sc):
        return self._push(a_walk(self, self.state(), sc, x), t)

    def _add(self, line, t, sc):
        tok = line.split()
        mark = None
        for w_ in list(tok):
            if w_.startswith('!'):
                mark = w_[1:]
                tok.remove(w_)
        if tok and tok[0].startswith('@'):
            t = max(t, parse_time(tok[0][1:], sc.marks))
            tok = tok[1:]
        cmd, args = tok[0], tok[1:]
        S = self.state()
        if mark:
            sc.marks[mark] = t
        t_start = t
        if cmd == 'walk':
            t = self._push(a_walk(self, S, sc, args[0]), t)
        elif cmd == 'lift':
            it = sc.items[args[0]]
            bad = len(args) > 1 and args[1] == 'bad'
            f = 1 if it['x'] >= S.hipx else -1
            stand = it['x'] - f * (84 if bad else 10) * self.s
            t = self._approach(stand, t, sc)
            t = self._push(a_lift(self, self.state(), sc, args[0], 'bad' if bad else 'good'), t)
        elif cmd == 'put':
            item, target = args[0], args[1]
            if target == 'ground':
                X = float(args[2])
                f = 1 if X >= S.hipx else -1
                t = self._approach(X - f * 10 * self.s, t, sc)
                t = self._push(a_put(self, self.state(), sc, item, 'ground', X), t)
            else:
                b = sc.items[target]
                f = 1 if b['x0'] >= S.hipx else -1
                stand = b['x0'] - 50 if f == 1 else b['x1'] + 50
                t = self._approach(stand, t, sc)
                t = self._push(a_put(self, self.state(), sc, item, target), t)
        elif cmd == 'push':
            tid, X = args[0], float(args[1])
            tr = sc.items[tid]
            t = self._approach(tr['gx'] - tr['f'] * GRIP_OFF, t, sc)
            S2 = self.state()
            if S2.f != tr['f']:
                S2 = S2.copy()
                S2.f = tr['f']
                t = self._push(Act(0.2, lambda u, tt, S2=S2: base_pose(self, S2), S2, kind='turn'), t)
            t = self._push(a_grab(self, self.state(), sc, tid), t)
            t = self._push(a_walk(self, self.state(), sc, X), t)
            t = self._push(a_release(self, self.state(), sc), t)
        elif cmd in ('take', 'put_on'):
            it = sc.items[args[0]]
            f = 1 if it['x'] >= S.hipx else -1
            t = self._approach(it['x'] - f * 62 * self.s, t, sc)
            S2 = self.state()
            if S2.f != f:
                S2 = S2.copy()
                S2.f = f
                t = self._push(Act(0.2, lambda u, tt, S2=S2: base_pose(self, S2), S2, kind='turn'), t)
            t = self._push(a_take(self, self.state(), sc, args[0]), t)
            if cmd == 'put_on':
                t = self._push(a_wear(self, self.state(), sc, args[0]), t)
        elif cmd == 'wear':
            t = self._push(a_wear(self, S, sc, args[0]), t)
        elif cmd == 'bonk':
            t = self._push(a_bonk(self, S, sc, args[0] if args else 'bolt'), t)
        elif cmd in ('wave', 'thumbs', 'point', 'wait', 'talk'):
            dur = float(args[0]) if args else {'wave': 1.6, 'thumbs': 0.8, 'point': 1.0, 'wait': 1.0, 'talk': 2.0}[cmd]
            g = None if cmd in ('wait', 'talk') else cmd
            t = self._push(a_still(self, S, sc, dur, g=g, talk=cmd == 'talk'), t)
        elif cmd == 'mood':
            E = S.copy()
            E.mood = args[0]
            t = self._push(Act(0.0, lambda u, tt, E=E: base_pose(self, E), E, kind='mood'), t)
        elif cmd == 'turn':
            E = S.copy()
            E.f = -S.f
            t = self._push(Act(0.25, lambda u, tt, E=E: base_pose(self, E), E, kind='turn'), t)
        else:
            raise ValueError('unknown action: ' + line)
        if mark:
            sc.marks[mark + '.end'] = t
        for act in self.acts:
            if not hasattr(act, '_abs'):
                act._abs = True
                for ev in act.events:
                    sc.events.append((act.t0 + ev[0], self.name) + tuple(ev[1:]))
        _ = t_start
        return t

    def pose(self, t):
        act = None
        for a_ in self.acts:
            if a_.t0 <= t < a_.t0 + a_.dur or (a_.dur == 0 and a_.t0 <= t):
                act = a_
        if act is not None and act.dur > 0:
            return act.fn(t - act.t0, t), act
        S = self.state() if (self.acts and t >= self.acts[-1].t0 + self.acts[-1].dur) else self._state_at(t)
        p = base_pose(self, S)
        breathe(p, t, _seed(self.name))
        apply_hands(p, S.hands)
        if S.gesture:
            gesture(p, S.gesture, 1.0, t)
        return p, None

    def _state_at(self, t):
        S = self.start
        for a_ in self.acts:
            if a_.t0 + a_.dur <= t:
                S = a_.end
        return S


class Scene:
    def __init__(self, cfg, ep):
        self.cfg = cfg
        self.type = cfg.get('type', 'site')
        self.name = cfg.get('name', self.type)
        self.items = {}
        for iid, it in (cfg.get('items') or {}).items():
            it = dict(it)
            k = it['kind']
            if k == 'bench':
                it.setdefault('x1', it['x0'] + 240)
                it['x'] = it['x0']
                it['top'] = GY - 118
            elif k == 'trolley':
                it.setdefault('f', 1)
                it.setdefault('loads', 3)
            elif k in ('helmet', 'gloves', 'glasses'):
                it.setdefault('y', Wd.RACK_HOOK_Y + {'helmet': 2, 'gloves': -15, 'glasses': -23}[k])
            self.items[iid] = it
        self.marks = {}
        self.events = []
        self.actors = []
        for name, acfg in (cfg.get('actors') or {}).items():
            self.actors.append(Actor(name, acfg, self))
        if self.type == 'mg':
            for e in cfg.get('els', []):
                if e.get('el') not in ('text', 'person'):
                    self.events.append((float(e.get('at', 0)), 'x', 'sound', 'pop'))
        if self.type == 'screen':
            for k in range(len(cfg.get('points', []))):
                self.events.append((SCREEN_P0 + k * SCREEN_DP, 'x', 'sound', 'pop'))
        self.events.sort(key=lambda e: e[0])
        end = max([a.end_t for a in self.actors] + [0.0])
        self.freeze = parse_time(cfg['freeze'], self.marks) if 'freeze' in cfg else None
        if 'dur' in cfg:
            self.dur = float(cfg['dur'])
            if self.type == 'outro':
                self.dur = max(self.dur, PROMO_MIN)
        elif self.freeze is not None:
            self.dur = self.freeze + 3.4
        else:
            self.dur = end + float(cfg.get('tail', 2.0))

    # ---- item state at time t
    def item_state(self, iid, t):
        it = self.items[iid]
        st = ('rest', it.get('x'), it.get('y', GY)) if it['kind'] != 'trolley' else ('park', it['gx'], it['f'])
        for ev in self.events:
            if ev[0] > t:
                break
            if len(ev) > 3 and ev[3] == iid:
                kind = ev[2]
                if kind == 'hold':
                    st = ('held', ev[1])
                elif kind == 'rest':
                    st = ('rest', ev[4], ev[5])
                elif kind == 'gone':
                    st = ('gone',)
                elif kind == 'push':
                    st = ('pushed', ev[1])
                elif kind == 'park':
                    st = ('park', ev[4], ev[5])
        return st


# ================================================================ drawing
CAM_Z = 1.3
NO_UI = False


def cam(ctx, cx, z=CAM_Z, cy=690.0):
    half = W / (2 * z)
    cx = clamp(cx, half, W - half)
    ctx.save()
    ctx.translate(W / 2, H * 0.6)
    ctx.scale(z, z)
    ctx.translate(-cx, -cy)


def draw_item(ctx, it, x, y, t=0.0):
    k = it['kind']
    if k == 'box':
        Wd.box(ctx, x, y, c=it.get('color', '#D19A5E'))
    elif k == 'helmet':
        Wd.helmet_item(ctx, x, y, it.get('color', YEL), 0.8)
    elif k == 'gloves':
        Wd.gloves_item(ctx, x, y, s=0.8)
    elif k == 'glasses':
        Wd.glasses_item(ctx, x, y, 0.8)


def held_draw(it, p, ctx):
    hx_, hy_ = p.hands[1] if p.hands[1] else solve(p).j['hand1']
    k = it['kind']
    if k == 'box':
        bx, by = Wd.box_from_handle(hx_, hy_)
        Wd.box(ctx, bx, by, c=it.get('color', '#D19A5E'))
    elif k == 'helmet':
        Wd.helmet_item(ctx, hx_ + p.f * 6, hy_ - 4, it.get('color', YEL), 0.95)
    elif k == 'gloves':
        Wd.gloves_item(ctx, hx_, hy_ + 10, s=0.8)
    elif k == 'glasses':
        Wd.glasses_item(ctx, hx_ + p.f * 10, hy_, 0.8)


def draw_scene(sc, ctx, t, T, Q, tx):
    tt = min(t, sc.freeze) if sc.freeze is not None else t
    if sc.type in ('title', 'outro'):
        return draw_card(sc, ctx, t, Q, tx)
    if sc.type == 'screen':
        return draw_screen(sc, ctx, t, Q, tx)
    if sc.type == 'mg':
        return draw_mg(sc, ctx, t, Q, tx)
    poses = []
    for a in sc.actors:
        p, act = a.pose(tt)
        poses.append((a, p, act))
    camcfg = sc.cfg.get('camera', {})
    if poses:
        fa = next((x for x in poses if x[0].name == camcfg.get('follow')), poses[0])
        cx = fa[1].hipx + fa[1].f * float(camcfg.get('lead', 160))
    else:
        cx = W / 2
    if 'x' in camcfg:
        cx = float(camcfg['x'])
    cam(ctx, cx, float(camcfg.get('zoom', CAM_Z)))
    Wd.site(ctx, tt + float(sc.cfg.get('sky_t', 0)))
    Q.obstacles = []
    held_by = {}
    # background props
    for iid, it in sc.items.items():
        k = it['kind']
        if k == 'rack':
            Wd.rack(ctx, it['x0'], it['x1'], tx(it.get('label', 'ppe_label')))
        elif k == 'scaffold':
            Wd.scaffold(ctx, it['x0'], it['x1'])
    for iid, it in sc.items.items():
        k = it['kind']
        st = sc.item_state(iid, tt)
        if k == 'bench':
            Wd.bench(ctx, it['x0'], it['x1'])
            Q.obstacles.append((it['x0'], it['x1'], iid))
        elif k == 'cone':
            Wd.cone(ctx, it['x'])
            Q.obstacles.append((it['x'] - 38, it['x'] + 38, iid))
        elif k == 'trolley':
            if st[0] == 'pushed':
                p = next(x[1] for x in poses if x[0].name == st[1])
                gx, f = p.hipx + p.f * GRIP_OFF, p.f
            else:
                gx, f = st[1], st[2]
            Wd.trolley(ctx, gx, f, gx - it['gx'], it.get('loads', 3))
            x0, x1 = sorted((gx + f * 4, gx + f * (4 + Wd.TROLLEY_LEN)))
            Q.obstacles.append((x0, x1, iid))
        elif k in ('box', 'helmet', 'gloves', 'glasses'):
            if st[0] == 'rest':
                on_floor_near = k == 'box' and any(abs(p.hipx - st[1]) < 140 for _, p, _ in poses)
                if not on_floor_near:
                    draw_item(ctx, it, st[1], st[2], tt)
                else:
                    held_by.setdefault('_floor', []).append((it, st[1], st[2]))
            elif st[0] == 'held':
                held_by.setdefault(st[0 + 1], []).append((it, None, None))
    floor = held_by.pop('_floor', [])
    for a, p, act in poses:
        mids, fronts = [], []
        for it, x, y in held_by.get(a.name, []):
            (mids if it['kind'] == 'box' else fronts).append(lambda c, it=it, p=p: held_draw(it, p, c))
        for it, x, y in floor:
            if abs(p.hipx - x) < 140:
                mids.append(lambda c, it=it, x=x, y=y: draw_item(c, it, x, y))
        floor = [f_ for f_ in floor if abs(p.hipx - f_[1]) >= 140]
        p.mid, p.front = mids, fronts
        p.blink = ((tt + _seed(a.name) * 0.37) % 3.4) < 0.11
        b = rig.draw(ctx, a.look, p, tt)
        Q.body(a.name, b)
        effects(ctx, sc, a, p, b, act, tt, t)
    for it, x, y in floor:
        draw_item(ctx, it, x, y)
    ctx.restore()
    if not NO_UI:
        ui(sc, ctx, t, tx)


def effects(ctx, sc, a, p, b, act, tt, t):
    hc = b.j.get('head') or _head_center(b)
    if p.mood == 'pain':
        hx_, hy_ = b.j['hip']
        ux, uy = b.j['up']
        bk = (-p.f * math.cos(p.lean), -math.sin(p.lean))
        Wd.pain_bolt(ctx, hx_ + ux * 22 + bk[0] * 46, hy_ + uy * 22 + bk[1] * 46, t, 1.0)
        Wd.sweat(ctx, hc[0] - p.f * 40, hc[1] - 60, t)
    if p.mood == 'dizzy':
        Wd.stars(ctx, hc[0], hc[1] - 80 * p.s, t)
    if act is not None and getattr(act, 'bonk', None):
        kind, safe = act.bonk
        u = tt - act.t0
        top = hc[1] - rig.HEADR * p.s * (1.25 if p.helmet else 1.0)
        if u < 0.5:
            y = lerp(GY - 340, top - 18, (u / 0.5) ** 2)
            Wd.bolt(ctx, hc[0], y, u * 6)
        else:
            v = u - 0.5
            dx = p.f * -160 * v
            y = top - 18 - 260 * v + 900 * v * v
            y = min(y, GY - 12)
            Wd.bolt(ctx, hc[0] + dx, y, 3 + v * 14 if y < GY - 12 else 1.57)
            if safe:
                Wd.spark(ctx, hc[0], top, tt, act.t0 + 0.5)


def ui(sc, ctx, t, tx):
    c = sc.cfg
    if c.get('chip'):
        ch = c['chip']
        col_, icon = CHIPS.get(ch, CHIPS['info']) if ch in CHIPS else CHIPS['info']
        Wd.chip(ctx, tx(c.get('chip_text', ch)), col_, t, 0.2, icon=icon)
    items = []
    for row in c.get('checks', []):
        items.append((tx(row[1]), parse_time(row[0], sc.marks)))
    if items:
        Wd.checklist(ctx, items, t)
    if sc.freeze is not None and t > sc.freeze:
        Wd.red_tint(ctx, smooth(prog(t, sc.freeze, sc.freeze + 0.3)))
        if c.get('chip') == 'wrong':
            Wd.big_x(ctx, t, sc.freeze + 0.2, x=c.get('x_at', 1480), y=470)
    for row in c.get('captions', []):
        t0 = parse_time(row[0], sc.marks)
        t1 = parse_time(row[2], sc.marks) if len(row) > 2 else None
        Wd.caption(ctx, tx(row[1]), t, t0, t1)


PROMO_MIN = 6.0
SITE = 'qhseexpert.com'
MAIL = 'info@qhseexpert.com'


def promo(ctx, t, tx):
    """Website ad on the last card (shown for the whole card, at least PROMO_MIN s)."""
    k = Wd.eob(prog(t, 0.9, 1.4))
    if k <= 0.01:
        return
    ctx.save()
    ctx.translate(W / 2, 655)
    ctx.scale(k, k)
    line = tx('promo_line')
    w = max(Wd.text_w(ctx, line, 44), Wd.text_w(ctx, SITE, 104)) + 170
    ctx.new_path()
    rig.rrect(ctx, -w / 2, -135, w, 270, 40)
    rig.blob(ctx, WHT, 8)
    Wd.otext(ctx, line, 0, -74, 44, rig.OUT, ol=0.01)
    pul = 1 + 0.03 * math.sin(t * 5)
    ctx.save()
    ctx.translate(0, 14)
    ctx.scale(pul, pul)
    Wd.otext(ctx, SITE, 0, 0, 104, '#FF5A36', ol=6)
    ctx.restore()
    Wd.otext(ctx, MAIL, 0, 94, 38, '#4A5568', ol=0.01)
    ctx.restore()


SCREEN_P0, SCREEN_DP = 0.9, 0.75
_IMG = {}


def page_img(name):
    """Website screenshot (safetoon/assets/site/<name>.png or any path) as a cairo surface, cached per process."""
    if name not in _IMG:
        path = name if os.path.isabs(name) or os.sep in name or '/' in name else \
            os.path.join(HERE, 'assets', 'site', name + '.png')
        if path.lower().endswith('.png'):
            _IMG[name] = cairo.ImageSurface.create_from_png(path)
        else:
            from PIL import Image
            im = Image.open(path).convert('RGBA')
            b = bytearray(im.tobytes('raw', 'BGRA'))
            _IMG[name] = cairo.ImageSurface.create_for_data(b, cairo.FORMAT_ARGB32, im.width, im.height, im.width * 4)
            _IMG[name + '#buf'] = b
    return _IMG[name]


def qhse_logo(ctx, x, y, size, k=1.0):
    if k <= 0.01:
        return
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(k, k)
    w1, w2 = Wd.text_w(ctx, 'QHSE ', size), Wd.text_w(ctx, 'Expert', size)
    x0 = -(w1 + w2) / 2
    Wd.otext(ctx, 'QHSE ', x0, 0, size, '#22B38F', align='l', ol=size * 0.085)
    Wd.otext(ctx, 'Expert', x0 + w1, 0, size, WHT, align='l', ol=size * 0.085)
    ctx.restore()


def laptop(ctx, t, img, url, x0=700, y0=150, sw=1140, sh=640, scroll=900):
    """Laptop with a website page inside; the page scrolls slowly."""
    bez = 26
    ctx.new_path()
    rig.rrect(ctx, x0 - bez, y0 - bez, sw + 2 * bez, sh + 2 * bez, 30)
    rig.blob(ctx, '#2B3242', 8)
    ctx.new_path()  # base
    ctx.move_to(x0 - bez - 60, y0 + sh + bez)
    ctx.line_to(x0 + sw + bez + 60, y0 + sh + bez)
    ctx.line_to(x0 + sw + bez + 20, y0 + sh + bez + 44)
    ctx.line_to(x0 - bez - 20, y0 + sh + bez + 44)
    ctx.close_path()
    rig.blob(ctx, '#C9D1DC', 8)
    ctx.save()
    ctx.rectangle(x0, y0, sw, sh)
    ctx.clip()
    rig.col(ctx, WHT)
    ctx.paint()
    bar = 54
    if img is not None:
        s = sw / img.get_width()
        vis = (sh - bar) / s
        travel = max(0.0, min(float(scroll), img.get_height() - vis))
        off = travel * smooth(prog(t, 1.0, 5.2))
        ctx.save()
        ctx.translate(x0, y0 + bar)
        ctx.scale(s, s)
        ctx.set_source_surface(img, 0, -off)
        ctx.get_source().set_filter(cairo.FILTER_GOOD)
        ctx.paint()
        ctx.restore()
    rig.col(ctx, '#EEF1F5')  # browser bar
    ctx.rectangle(x0, y0, sw, bar)
    ctx.fill()
    for i, c in enumerate(('#FF5F57', '#FEBC2E', '#28C840')):
        rig.col(ctx, c)
        ctx.new_path()
        ctx.arc(x0 + 30 + i * 28, y0 + bar / 2, 9, 0, 2 * math.pi)
        ctx.fill()
    ctx.new_path()
    rig.rrect(ctx, x0 + 130, y0 + 10, sw - 160, bar - 20, (bar - 20) / 2)
    rig.col(ctx, WHT)
    ctx.fill()
    ctx.select_font_face('Segoe UI', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(24)
    rig.col(ctx, '#3A4556')
    ctx.move_to(x0 + 156, y0 + bar / 2 + 8)
    ctx.show_text(url)
    ctx.restore()


def draw_mg(sc, ctx, t, Q, tx):
    """Motion-graphics scene (safetoon/mg.py): header + infographic elements + optional presenter."""
    import mg as M
    c = sc.cfg

    def T(v):
        return (v.get(tx.lang) or v.get('en')) if isinstance(v, dict) else tx(v)
    acc = c.get('accent', M.ORG)
    M.background(ctx, t, acc)
    M.header(ctx, t, c.get('num'), T(c['title']) if c.get('title') else '', T(c['sub']) if c.get('sub') else '', acc)
    for e in c.get('els', []):
        te = t - float(e.get('at', 0))
        if te < 0:
            continue
        if e['el'] == 'thumb':
            M.el_thumb(ctx, te, e, T, page_img(e['img']))
        elif e['el'] == 'person':
            x = e.get('x', 1700)
            f = e.get('f', -1)
            k = M.ease(M.prog(te, 0, 0.5))
            p = Pose(x, e.get('y', 1060), f, e.get('s', 1.15))  # fixed feet: fade in, no sliding
            breathe(p, t, 0)
            g = e.get('g', 'wave')
            if g in ('point', 'thumbs', 'wave'):
                gesture(p, g, smooth(prog(te, 0.4, 0.8)), t)
            p.mood = e.get('mood', 'happy')
            p.blink = (t % 3.4) < 0.11
            ctx.push_group()
            b = rig.draw(ctx, LOOKS[e.get('who', 'ali')], p, t)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(k)
            Q.body(e.get('who', 'ali'), b)
        else:
            M.ELS[e['el']](ctx, te, e, T)
    for lt in c.get('lower', []):
        M.lower_third(ctx, t, T(lt[1]), float(lt[0]), float(lt[2]) if len(lt) > 2 else None)


def draw_screen(sc, ctx, t, Q, tx):
    """Promo scene: headline, ticked points on the left, a laptop with a website page, a presenter pointing at it."""
    c = sc.cfg
    c1, c2 = c.get('bg', ['#2E86DE', '#4A9BE8'])
    Wd.sunburst(ctx, t, c1, c2, cx=1270, cy=470)
    page = c.get('page')
    if page:
        k = Wd.eob(prog(t, 0.1, 0.55))
        ctx.save()
        ctx.translate(1270, 470)
        ctx.scale(k, k)
        ctx.translate(-1270, -470)
        laptop(ctx, t, page_img(page), c.get('url', 'qhseexpert.com'), scroll=c.get('scroll', 900))
        ctx.restore()
    lab = tx(c['text'])
    cx = (Wd.text_w(ctx, lab, 64) + 150) / 2 + 40 if page else W / 2
    Wd.chip(ctx, lab, c.get('chip_color', '#FF5A36'), t, 0.15, x=c.get('chip_x', cx), y=96)
    pts = [(tx(p), SCREEN_P0 + i * SCREEN_DP) for i, p in enumerate(c.get('points', []))]
    if page:
        Wd.checklist(ctx, pts, t, x=40, y=250, size=36)
    else:
        Wd.checklist(ctx, pts, t, x=560, y=250, size=48)
    cast = c.get('cast', ['ali'])
    xs = c.get('cast_x', [330] if page else [260, 1660])
    for i, name in enumerate(cast):
        x = xs[i]
        f = 1 if x < W / 2 else -1
        p = Pose(x, 1030, f, 1.12)
        breathe(p, t, i)
        if page:
            gesture(p, 'point', smooth(prog(t, 0.5, 0.9)), t)
        else:
            gesture(p, 'thumbs', smooth(prog(t, 0.6, 1.0)), t)
        p.mood = 'happy' if t < 1.5 else 'joy'
        p.blink = ((t + i * 1.1) % 3.4) < 0.11
        b = rig.draw(ctx, LOOKS[name], p, t)
        Q.body(name, b)


def draw_card(sc, ctx, t, Q, tx):
    c = sc.cfg
    if sc.type == 'title':
        Wd.sunburst(ctx, t, '#FFC93C', '#FFD866')
        if c.get('logo') == 'qhse':
            qhse_logo(ctx, W / 2, 300, 170, Wd.eob(prog(t, 0.2, 0.8)))
        else:
            Wd.logo(ctx, W / 2, 300, 190, t, Wd.eob(prog(t, 0.2, 0.8)))
        k = Wd.eob(prog(t, 0.7, 1.2))
        if k > 0.01:
            ctx.save(); ctx.translate(W / 2, 480); ctx.scale(k, k)
            Wd.otext(ctx, tx(c.get('text', 'title')), 0, 0, 92, WHT)
            ctx.restore()
        if c.get('number'):
            Wd.chip(ctx, tx('episode') + ' ' + str(c['number']), '#FF5A36', t, 0.9, y=110)
    else:
        Wd.sunburst(ctx, t, '#2EC4B6', '#3DD5C7')
        if c.get('logo') == 'qhse':
            qhse_logo(ctx, W / 2, 250, 140, Wd.eob(prog(t, 0.1, 0.6)))
        else:
            Wd.logo(ctx, W / 2, 250, 150, t, Wd.eob(prog(t, 0.1, 0.6)))
        k = Wd.eob(prog(t, 0.5, 1.0))
        if k > 0.01:
            ctx.save(); ctx.translate(W / 2, 430); ctx.scale(k, k)
            Wd.otext(ctx, tx(c.get('text', 'outro')), 0, 0, 84, YEL)
            ctx.restore()
        promo(ctx, t, tx)
    cast = c.get('cast', ['ali', 'sam'])
    n = len(cast)
    spread = 520 if sc.type == 'title' else 1280
    for i, name in enumerate(cast):
        x = W / 2 + (i - (n - 1) / 2) * spread / max(1, n - 1) * (1 if n > 1 else 0)
        f = 1 if x < W / 2 else -1
        p = Pose(x, 1020, f, 1.25)
        breathe(p, t, i)
        if sc.type == 'title':
            if t > 1.0:
                gesture(p, 'wave', 1.0, t + i * 1.3)
        else:
            if t < 2.6:
                gesture(p, 'thumbs', smooth(prog(t, 0.6, 1.0)), t)
            else:
                gesture(p, 'point', smooth(prog(t, 2.6, 3.0)), t)
            p.mood = 'joy' if t > 0.8 else 'happy'
        p.blink = ((t + i * 1.1) % 3.4) < 0.11
        b = rig.draw(ctx, LOOKS[name], p, t)
        Q.body(name, b)


# ================================================================ episode
class Episode:
    def __init__(self, path):
        with open(path, encoding='utf-8') as fh:
            self.cfg = yaml.safe_load(fh)
        self.path = path
        self.id = self.cfg['id']
        self.scenes = [Scene(s, self.cfg) for s in self.cfg['scenes']]
        self.starts = []
        acc = 0.0
        for s in self.scenes:
            self.starts.append(acc)
            acc += s.dur
        self.total = acc


def render_frame(ep, i, t, Q, tx):
    sc = ep.scenes[i]
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    fo = cairo.FontOptions()
    fo.set_antialias(cairo.ANTIALIAS_GRAY)
    ctx.set_font_options(fo)
    T = ep.starts[i] + t
    Q.T, Q.scene = T, sc.name
    draw_scene(sc, ctx, t, T, Q, tx)
    if i > 0 and t < 0.25:
        Wd.wipe(ctx, (t + 0.25) / 0.5)
    if i < len(ep.scenes) - 1 and t > sc.dur - 0.25:
        Wd.wipe(ctx, (t - sc.dur + 0.25) / 0.5)
    if T < 0.3:
        rig.col(ctx, '#000000', 1 - T / 0.3); ctx.paint()
    if T > ep.total - 0.5:
        rig.col(ctx, '#000000', prog(T, ep.total - 0.5, ep.total)); ctx.paint()
    return surf


def scene_frames(ep, i):
    n = int(round(ep.scenes[i].dur * FPS))
    return [f / FPS for f in range(n)]


def job(args):
    """Worker: render (or only check) one scene. Returns errors, step events, file."""
    path, i, lang, out = args
    ep = Episode(path)
    tx = Text(ep.cfg, lang)
    Q = QA()
    p = None
    if out:
        p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', '%dx%d' % (W, H),
                              '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast',
                              '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for t in scene_frames(ep, i):
        s = render_frame(ep, i, t, Q, tx)
        if p:
            p.stdin.write(bytes(s.get_data()))
    if p:
        p.stdin.close()
        p.wait()
    return Q.errors, [e[1] for e in Q.events if e[0] == 'step']


def run_jobs(ep, lang, outs):
    args = [(ep.path, i, lang, outs[i] if outs else None) for i in range(len(ep.scenes))]
    with Pool(min(len(args), max(1, os.cpu_count() - 1))) as pool:
        res = pool.map(job, args)
    errors = [e for r in res for e in r[0]]
    steps = [s for r in res for s in r[1]]
    return errors, steps


# ================================================================ audio
SR = 48000


def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def one_hit(x, pre=0.02, post=0.25):
    env = np.convolve(np.abs(x), np.ones(240) / 240, mode='same')
    i = int(np.argmax(env))
    a, b = max(0, i - int(pre * SR)), min(len(x), i + int(post * SR))
    y = x[a:b].copy()
    y *= np.linspace(1, 0, len(y)) ** 2
    return y / (np.max(np.abs(y)) + 1e-9)


def synth(kind):
    n = int(0.6 * SR)
    tt = np.arange(n) / SR
    if kind == 'clang':
        y = sum(np.sin(2 * PI * f * tt) * a for f, a in ((880, 1), (1410, 0.6), (2290, 0.4), (3170, 0.25)))
        y *= np.exp(-tt * 7)
    elif kind == 'pop':
        y = np.sin(2 * PI * (500 + 900 * tt) * tt) * np.exp(-tt * 30)
    else:  # whoosh
        rng = np.random.default_rng(3)
        z = np.convolve(rng.standard_normal(int(0.45 * SR)), np.ones(60) / 60, mode='same')
        y = z * np.sin(np.linspace(0, PI, len(z))) ** 2
    return (y / (np.max(np.abs(y)) + 1e-9)).astype(np.float32)


def build_audio(ep, steps, path):
    n = int(ep.total * SR) + SR
    mix = np.zeros(n, dtype=np.float32)
    step = one_hit(load(os.path.join(SND, 'steps_0.wav')), 0.01, 0.18)
    thud = one_hit(load(os.path.join(SND, 'stone_0.wav')), 0.01, 0.35)
    snd = {'thud': (thud, 0.55), 'hit': (thud, 0.7), 'clang': (synth('clang'), 0.35), 'pop': (synth('pop'), 0.25)}
    wsh = synth('whoosh')

    def put(sig, t, g):
        i = int(t * SR)
        j = min(n, i + len(sig))
        if 0 <= i < n:
            mix[i:j] += sig[:j - i] * g

    rng = np.random.default_rng(1)
    for T in steps:
        put(step, T, 0.28 * rng.uniform(0.8, 1.1))
    for i, sc in enumerate(ep.scenes):
        T0 = ep.starts[i]
        if i > 0:
            put(wsh, T0 - 0.25, 0.18)
        for ev in sc.events:
            if ev[2] == 'sound' and ev[3] in snd and (sc.freeze is None or ev[0] <= sc.freeze + 0.01):
                sig, g = snd[ev[3]]
                put(sig, T0 + ev[0], g)
    beds = [(load(os.path.join(SND, 'wind_0.wav')), 0.05), (load(os.path.join(SND, 'birds_0.wav')), 0.06)]
    for i, sc in enumerate(ep.scenes):
        if sc.type != 'site':
            continue
        a, L = ep.starts[i], int(sc.dur * SR)
        for bed, g in beds:
            bed = bed / (np.max(np.abs(bed)) + 1e-9)
            reps = np.tile(bed, L // len(bed) + 1)[:L]
            fade = np.minimum(1, np.minimum(np.arange(L), L - np.arange(L)) / (0.3 * SR))
            j = int(a * SR)
            mix[j:j + L] += reps[:len(mix[j:j + L])] * fade[:len(mix[j:j + L])] * g
    mix = np.clip(mix, -1, 1)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', path],
                   input=mix.astype(np.float32).tobytes(), check=True)


# ================================================================ CLI
def out_name(ep, lang):
    return os.path.join(OUTDIR, 'SafeToon-%s-%s.mp4' % (ep.id, lang.upper()))


def render(ep, lang):
    os.makedirs(OUTDIR, exist_ok=True)
    tmpd = tempfile.mkdtemp(prefix='safetoon-')
    outs = [os.path.join(tmpd, 's%02d.mp4' % i) for i in range(len(ep.scenes))]
    errors, steps = run_jobs(ep, lang, outs)
    if errors:
        raise SystemExit('QA errors (%d):\n' % len(errors) + '\n'.join(errors[:40]))
    lst = os.path.join(tmpd, 'list.txt')
    with open(lst, 'w') as fh:
        for o in outs:
            fh.write("file '%s'\n" % o.replace('\\', '/'))
    vid = os.path.join(tmpd, 'video.mp4')
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', vid], check=True)
    wav = os.path.join(tmpd, 'audio.wav')
    build_audio(ep, steps, wav)
    out = out_name(ep, lang)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', vid, '-i', wav, '-c:v', 'copy',
                    '-af', 'loudnorm=I=-16:TP=-1.5', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
                    '-shortest', '-movflags', '+faststart', out], check=True)
    for fn in os.listdir(tmpd):
        os.remove(os.path.join(tmpd, fn))
    os.rmdir(tmpd)
    return out


def sheet(ep, path, lang='en'):
    from PIL import Image
    tx = Text(ep.cfg, lang)
    shots = []
    for i, sc in enumerate(ep.scenes):
        if sc.type != 'site':
            shots.append((i, sc.dur - 0.6 if sc.type == 'mg' else min(1.8, sc.dur - 0.3)))
            continue
        for a in sc.actors:
            for act in a.acts:
                if act.kind in ('lift', 'lift_bad', 'put', 'take', 'wear', 'bonk', 'walk') and act.dur > 0.4:
                    shots.append((i, act.t0 + act.dur * (0.55 if act.kind != 'bonk' else 0.35)))
        if sc.freeze is not None:
            shots.append((i, sc.freeze + 1.5))
    shots = shots[:16]
    tiles = []
    for i, t in shots:
        Q = QA()
        s = render_frame(ep, i, t, Q, tx)
        im = Image.frombuffer('RGBA', (W, H), bytes(s.get_data()), 'raw', 'BGRA', 0, 1).convert('RGB')
        tiles.append(im.resize((480, 270)))
    cols = 4
    rows = (len(tiles) + cols - 1) // cols
    sh = Image.new('RGB', (cols * 480, rows * 270), 'white')
    for k, im in enumerate(tiles):
        sh.paste(im, ((k % cols) * 480, (k // cols) * 270))
    sh.save(path)


def thumbnail(ep, lang='en', path=None):
    """1280x720 JPG: left = wrong-way freeze, right = right-way end, big title + logo."""
    from PIL import Image
    global NO_UI
    NO_UI = True
    tx = Text(ep.cfg, lang)
    wi = next((i for i, s in enumerate(ep.scenes) if s.cfg.get('chip') == 'wrong'), None)
    ri = next((i for i, s in enumerate(ep.scenes) if s.cfg.get('chip') == 'right'), None)
    path = path or os.path.join(OUTDIR, 'SafeToon-%s-%s-thumb.jpg' % (ep.id, lang.upper()))
    if wi is None or ri is None:  # promo etc.: one chosen frame (cfg thumb: {scene: -1, t: 5})
        NO_UI = False
        th = ep.cfg.get('thumb', {'scene': -1, 't': 5.0})
        i = th['scene'] % len(ep.scenes)
        fr = render_frame(ep, i, float(th['t']), QA(), tx)
        Image.frombuffer('RGBA', (W, H), bytes(fr.get_data()), 'raw', 'BGRA', 0, 1).convert('RGB') \
            .resize((1280, 720), Image.LANCZOS).save(path, quality=90)
        return path
    out = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(out)
    for k, (i, side) in enumerate(((wi, 0), (ri, 1))):
        if i is None:
            continue
        sc = ep.scenes[i]
        t = (sc.freeze + 0.8) if (side == 0 and sc.freeze is not None) else sc.dur - 1.2
        fr = render_frame(ep, i, t, QA(), tx)
        ctx.save()
        ctx.rectangle(side * W / 2, 0, W / 2, H)
        ctx.clip()
        ctx.set_source_surface(fr, side * W / 2 - W / 4, 0)
        ctx.paint()
        ctx.restore()
    rig.col(ctx, rig.OUT)
    ctx.rectangle(W / 2 - 8, 0, 16, H)
    ctx.fill()
    g = cairo.LinearGradient(0, H * 0.55, 0, H)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.6)
    ctx.set_source(g)
    ctx.paint()
    title = tx(ep.scenes[0].cfg.get('text', 'title'))
    size = 150
    while Wd.text_w(ctx, title, size) > W - 120 and size > 70:
        size -= 6
    Wd.otext(ctx, title, W / 2, H - 150, size, YEL, ol=size * 0.09)
    NO_UI = False
    Wd.chip(ctx, tx('wrong'), RED, 1.0, 0.0, x=W / 4, y=230, icon='x')
    Wd.chip(ctx, tx('right'), GRN, 1.0, 0.0, x=3 * W / 4, y=230)
    Wd.logo(ctx, W / 2, 110, 100, 0.0)
    path = path or os.path.join(OUTDIR, 'SafeToon-%s-%s-thumb.jpg' % (ep.id, lang.upper()))
    Image.frombuffer('RGBA', (W, H), bytes(out.get_data()), 'raw', 'BGRA', 0, 1).convert('RGB') \
        .resize((1280, 720), Image.LANCZOS).save(path, quality=90)
    return path


if __name__ == '__main__':
    ep = Episode(sys.argv[1])
    mode = sys.argv[2] if len(sys.argv) > 2 else 'qa'
    if mode == 'qa':
        errors, steps = run_jobs(ep, 'en', None)
        print('%s: %.1fs, %d scenes, errors: %d, steps: %d' % (ep.id, ep.total, len(ep.scenes), len(errors), len(steps)))
        for e in errors[:50]:
            print(e)
    elif mode == 'sheet':
        out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(OUTDIR, ep.id + '-sheet.png')
        sheet(ep, out)
        print(out)
    elif mode == 'thumb':
        print(thumbnail(ep, sys.argv[3] if len(sys.argv) > 3 else 'en'))
    elif mode == 'render':
        langs = (sys.argv[3] if len(sys.argv) > 3 else 'en').split(',')
        for lg in langs:
            print(render(ep, lg))
