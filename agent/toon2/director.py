"""Режиссёр toon2: сценарий из простых команд → движение героев, предметы, глубина, проверки, видео.

Сценарий (dict / JSON):
{
  "scene": {"sky": "sunny", "houses": ["house_a_01", "mosque_02"], "trees": ["tree_a_02"], "seed": 2},   // или {"interior": "mosque_hall"}
  "cast": {"yusuf": {"x": 0.10, "face": 1, "lane": 0}, "maryam": {"x": 0.05, "lane": 1}},
  "props": {"stone": {"kind": "stone", "x": 0.55, "size": 0.62}, "basket": {"kind": "basket", "x": 0.3, "size": 0.18}},
  "beats": [
    {"who": "yusuf", "do": "walk_to", "x": 0.30},
    {"who": "yusuf", "do": "look_down", "dur": 1.2},
    {"who": "yusuf", "do": "push", "obj": "stone", "to": 0.80},
    {"who": "maryam", "do": "run_to", "x": 0.40, "with": 1},
    {"who": "maryam", "do": "take", "obj": "basket"},
    {"who": "maryam", "do": "give", "obj": "basket", "to": "yusuf"},
    {"who": "ahmad", "do": "namaz", "rakats": 2}
  ]
}
x — доля ширины кадра; size — доля роста того, кто действует с предметом (камень 0.62 = по живот ребёнку).
Каждая команда идёт после предыдущей команды того же героя; "with": i — одновременно с командой i; "at": секунды.
Команды: walk_to, run_to, skip_to, elderly_to, turn (face / view), wait, say (dur), mood (name), любое движение из
moves.ACTIONS ("do": "wave", "dur": 2), namaz (rakats), push, pull, take, put (x), give (to), pick_fruit (tree), hold_hands_to (with, x).
Правила, которые режиссёр выполняет сам: шаг с правой ноги, руки — в точки предмета, передача — только когда руки встретились
(если далеко — получатель сам подходит), ноги не скользят, кто ближе к зрителю — рисуется поверх, переходы между действиями плавные."""
import math, os, subprocess, sys
from dataclasses import dataclass, field
from PIL import Image

from . import bg as B
from .chars import CAST, HEIGHT
from . import actions as A, moves as M, features as F, qa as Q
from .props import KINDS, FruitTree
from .scene import sprite_opacity_ok, QA as SQA

W, H, FPS = B.W, B.H, 30
GROUND = 0.86 * H
LANE = 0.035 * H            # дорожки глубины: lane 0 — ближе к зрителю (ниже на экране)
BLEND = 0.35                # плавный переход между действиями, с
SPEED = {'walk_to': 0.85, 'run_to': 2.1, 'skip_to': 1.35, 'elderly_to': 0.40, 'hold_hands_to': 0.75}   # ростов в секунду


@dataclass
class Seg:
    who: str; t0: float; t1: float; kind: str; a: dict
    x0: float = 0.0; x1: float = 0.0; face: int = 1; view: str = 'side'; mood: str = 'neutral'
    def u(self, t): return 0.0 if self.t1 <= self.t0 else max(0.0, min(1.0, (t - self.t0) / (self.t1 - self.t0)))


class Actor:
    def __init__(self, name, cfg):
        self.name = name; self.lane = cfg.get('lane', 0)
        self.ground = GROUND + LANE * (1 - self.lane)          # lane 0 — ближний план
        self.ch = CAST[name](int(HEIGHT[name] * H))
        self.x = cfg.get('x', 0.5) * W; self.face = cfg.get('face', 1); self.view = cfg.get('view', 'side')
        self.mood = cfg.get('mood', 'neutral'); self.segs = []; self.free_t = 0.0
        self.slide = Q.SlideCheck(tol=1.6); self.seed = (hash(name) % 100) / 100; self.talk = []


class Director:
    def __init__(self, script):
        self.s = script; sc = script.get('scene', {})
        self.bg = B.room(sc['interior']) if sc.get('interior') else B.street(sc.get('sky', 'sunny'), sc.get('houses', []), sc.get('trees', []), sc.get('seed', 1))
        for o in self.bg['live']: sprite_opacity_ok(o['sp'], 'дерево', solid=False)
        self.actors = {n: Actor(n, c) for n, c in script.get('cast', {}).items()}
        for tk in script.get('talk', []):                      # реплики: жесты «говорит» поверх текущего действия, не прерывая его
            if tk['who'] in self.actors: self.actors[tk['who']].talk.append((tk['t0'], tk['t0'] + tk['dur']))
        self.props = {}
        for pid, c in script.get('props', {}).items():
            ref = self.actors[c['for']].ch.b.H if 'for' in c else HEIGHT['yusuf'] * H
            if c['kind'] == 'fruit_tree':
                sp = B.fit(Image.open(f"agent/assets/scenery/trees/{c['sprite']}.png").convert('RGBA'), H * c.get('h', 0.55))
                self.props[pid] = FruitTree(pid, c['x'] * W, GROUND - LANE * 0.6, 0, sp, [])     # деревья — позади героев, чтобы не закрывали их
            else:
                self.props[pid] = KINDS[c['kind']](pid, c['x'] * W, GROUND + LANE * (1 - c.get('lane', 0.5)), c.get('size', 0.3) * ref)   # дорожки как у героев: 0 — ближняя
        self.errs = []; self.timeline = []; self.events = []      # events: (t, функция изменения предметов)
        self.compile()
        self._init = {pid: (pr.x, set(getattr(pr, 'picked', set()))) for pid, pr in self.props.items()}

    def reset(self):
        """Вернуть предметы в начальное состояние (перед каждым прогоном/рендером) — иначе второй прогон видит камень уже сдвинутым."""
        for pid, (x, picked) in self._init.items():
            pr = self.props[pid]; pr.x = x; pr.holder = None
            if hasattr(pr, 'picked'): pr.picked = set(picked)
        for a in self.actors.values(): a.slide = Q.SlideCheck(tol=1.6); a.ch._px = None
        self.errs = []

    # ---------------- компиляция сценария в отрезки ----------------
    def compile(self):
        beats = self.s['beats']; starts = []; self.holding = {}
        for i, b in enumerate(beats):
            who = b['who']; act = self.actors[who]
            if 'with' in b and b['with'] >= i: raise ValueError(f"команда {i}: 'with' должен ссылаться на более раннюю команду")
            t0 = b['at'] if 'at' in b else (starts[b['with']] if 'with' in b else act.free_t)
            t0 = max(t0, act.free_t)                                 # герой не начинает новое, пока не закончил своё
            if b.get('do') == 'give':                                  # передача ждёт и получателя
                t0 = max(t0, self.actors[b['to']].free_t)
            starts.append(t0)
            for seg in self._beat(act, b, t0): act.segs.append(seg); act.free_t = seg.t1
        self.duration = max([a.free_t for a in self.actors.values()] + [1.0]) + 1.5

    def _beat(self, act, b, t0):
        do = b['do']; Hh = act.ch.b.H
        seg = lambda kind, dur, **kw: Seg(act.name, t0, t0 + dur, kind, dict(b, **kw), x0=act.x, x1=act.x, face=act.face, view=act.view, mood=act.mood)
        if do in SPEED:
            x1 = b['x'] * W; dist = abs(x1 - act.x)
            if dist < 2: return []
            face = 1 if x1 > act.x else -1
            dur = b.get('dur', max(0.8, dist / (SPEED[do] * Hh)))
            s = seg(do, dur); s.x1 = x1; s.face = face; act.x, act.face = x1, face
            if do == 'hold_hands_to':                                  # напарник идёт так же, рядом
                mate = self.actors[b['with_actor']]; off = mate.x - s.x0
                ms = Seg(mate.name, t0, t0 + dur, 'walk_to', dict(b, mate_of=act.name), x0=mate.x, x1=x1 + off, face=face, view=mate.view, mood=mate.mood)
                mate.segs.append(ms); mate.x, mate.face = x1 + off, face; mate.free_t = ms.t1
                s.a['mate'] = mate.name
            return [s]
        if do == 'turn':
            s = seg('turn', b.get('dur', 0.6)); s.a['to_face'] = b.get('face', -act.face); s.a['to_view'] = b.get('view', act.view)
            act.face, act.view = s.a['to_face'], s.a['to_view']; return [s]
        if do == 'mood':
            act.mood = b['name']; return [seg('wait', b.get('dur', 0.01))]
        if do in ('wait', 'say'):
            return [seg(do, b.get('dur', 1.5))]
        if do == 'namaz':
            steps = M.namaz_steps(b.get('rakats', 2), female=getattr(act.ch, 'female', False))
            out, t = [], t0
            held = self.holding.get(act.name)
            if held:                                                    # в намаз — с пустыми руками: сначала положить
                if held.startswith('fruit:'):
                    self.events.append((t0, None, 'stash', None, held)); self.holding[act.name] = None
                else:
                    pre = self._beat(act, {'who': act.name, 'do': 'put', 'obj': held}, t0); out += pre; t = pre[-1].t1
            act.x = act.x
            for n in steps:
                d = M.SEQ_DUR.get(n, 1.5); out.append(Seg(act.name, t, t + d, 'move', dict(b, name=n), x0=act.x, x1=act.x, face=act.face)); t += d
            return out
        if do in M.ACTIONS:
            return [seg('move', b.get('dur', 2.0), name=do)]
        if do in ('jump', 'crouch', 'kneel', 'sit'):                      # движения из actions.py
            return [seg(do, b.get('dur', {'jump': 1.2}.get(do, 1.6)))]
        pr = self.props.get(b.get('obj')) if b.get('obj') else None
        if do == 'push':
            side = -1 if act.x < pr.x else 1; dist = abs(b['to'] * W - pr.x)
            h = pr.handles(side); p0, _ = A.push_pose(act.ch, h['n'], h['f'], 0, act.ground, -side)
            pre = self._approach(act, p0.pelvis[0] + side * Hh * 0.10, t0)        # сначала подойти к камню шагами
            if pre: t0 = pre[-1].t1
            dur = b.get('dur', max(2.0, dist / (0.35 * Hh)))
            s = Seg(act.name, t0, t0 + dur + 0.6, 'push', dict(b), x0=act.x, x1=act.x, face=-side, mood=act.mood)
            s.a.update(side=side, p0=pr.x, p1=b['to'] * W, lead=0.6); act.face = -side
            self.events.append((s.t0, s.t1, 'push', pr, s))
            act.x = b['to'] * W + side * (pr.r + Hh * 0.30); return pre + [s]
        if do == 'pull':
            dist = abs(b['to'] * W - pr.x); side = 1 if act.x > pr.x else -1           # тянущий стоит со стороны side
            dur = b.get('dur', max(2.0, dist / (0.30 * Hh))); rope = b.get('rope', 0.55) * Hh
            ring = pr.handles(side)['ring']; rp = (ring[0] + side * rope, act.ground - Hh * 0.42)
            p0, _ = A.pull_pose(act.ch, rp, 0, act.ground, -side)
            pre = self._approach(act, p0.pelvis[0], t0)                           # сначала встать к верёвке шагами
            if pre: t0 = pre[-1].t1
            s = Seg(act.name, t0, t0 + dur + 0.6, 'pull', dict(b), x0=act.x, x1=act.x, face=-side, mood=act.mood)
            s.a.update(side=side, p0=pr.x, p1=b['to'] * W, rope=rope, lead=0.6); act.face = -side
            self.events.append((s.t0, s.t1, 'pull', pr, s))
            act.x = b['to'] * W + side * (rope + pr.size / 2); return pre + [s]
        if do == 'take':
            face = 1 if pr.x > act.x else -1
            grip = list(pr.handles().values())[0]
            dx = A.best_reach_distance(act.ch, act.ground, face, act.ground - grip[1])   # где встать, чтобы взять без шага и перегиба
            tx = pr.x - face * dx
            walk = self._beat(act, {'who': act.name, 'do': 'walk_to', 'x': tx / W}, t0) if abs(tx - act.x) > 3 else []
            t0 = walk[-1].t1 if walk else t0
            s = Seg(act.name, t0, t0 + b.get('dur', 1.8), 'take', dict(b), x0=act.x, x1=act.x, face=face, mood=act.mood); act.face = face
            self.events.append((s.t0 + (s.t1 - s.t0) * 0.6, None, 'pickup', pr, s)); self.holding[act.name] = pr.id; return walk + [s]
        if do == 'put':
            pre = []
            if b.get('x') is not None:                                 # положить в указанное место — сначала встать на удобном расстоянии
                face = 1 if b['x'] * W > act.x else -1
                dx = A.best_reach_distance(act.ch, act.ground, face, 6)
                tx = b['x'] * W - face * dx
                if abs(tx - act.x) > 3: pre = self._beat(act, {'who': act.name, 'do': 'walk_to', 'x': tx / W}, t0)
                if pre: t0 = pre[-1].t1
                act.face = face
            s = Seg(act.name, t0, t0 + b.get('dur', 1.6), 'put', dict(b), x0=act.x, x1=act.x, face=act.face, mood=act.mood); s.a['px'] = b.get('x', None)
            self.events.append((s.t0 + (s.t1 - s.t0) * 0.6, None, 'putdown', pr, s)); self.holding[act.name] = None; return pre + [s]
        if False:
            self.events.append((s.t0 + (s.t1 - s.t0) * 0.6, None, 'putdown', pr, s)); self.holding[act.name] = None; return [s]
        if do == 'give':
            rc = self.actors[b['to']]; face = 1 if rc.x > act.x else -1
            gap = abs(rc.x - act.x); ideal = (act.ch.b.H + rc.ch.b.H) * 0.33
            pre = []
            if gap > ideal * 1.25 or gap < ideal * 0.6:                 # получатель подходит сам на удобное расстояние
                tx = act.x + face * ideal
                pre = self._beat(rc, {'who': rc.name, 'do': 'walk_to', 'x': tx / W}, max(t0, rc.free_t))
                if pre: rc.segs.extend(pre); rc.free_t = pre[-1].t1; t0 = max(t0, rc.free_t)
            turn_rc = []
            if rc.face != -face:
                turn_rc = [Seg(rc.name, t0, t0 + 0.5, 'turn', {'to_face': -face, 'to_view': 'side'}, x0=rc.x, x1=rc.x, face=rc.face)]
                rc.face = -face; rc.segs.extend(turn_rc); t0 += 0.5
            dur = b.get('dur', 2.4)
            hmin = min(act.ch.b.H, rc.ch.b.H)
            meet = ((act.x + rc.x) / 2, max(act.ground, rc.ground) - hmin * 0.56)       # руки встречаются посередине, на высоте груди младшего
            s = Seg(act.name, t0, t0 + dur, 'give', dict(b, meet=meet), x0=act.x, x1=act.x, face=face, mood=act.mood); act.face = face
            r = Seg(rc.name, t0, t0 + dur, 'receive', dict(b, giver=act.name, meet=meet), x0=rc.x, x1=rc.x, face=-face, mood=rc.mood)
            rc.segs.append(r); rc.free_t = r.t1
            self.events.append((t0 + dur * 0.62, None, 'handover', pr, (act.name, rc.name)))
            self.holding[act.name] = None; self.holding[rc.name] = pr.id; return [s]
        if do == 'pick_fruit':
            tr = self.props[b['tree']]; face = 1 if tr.x > act.x else -1
            tx = tr.x - face * act.ch.b.H * 0.18
            walk = self._beat(act, {'who': act.name, 'do': 'walk_to', 'x': tx / W}, t0) if abs(tx - act.x) > 4 else []
            t1 = walk[-1].t1 if walk else t0
            reach = M.play(act.ch, 'reach_up', tx, act.ground, face, 1.0).hand_n            # фрукт висит там, куда достаёт рука
            tr.fruits.append(reach); idx = len(tr.fruits) - 1
            s = Seg(act.name, t1, t1 + b.get('dur', 2.4), 'pick', dict(b, idx=idx), x0=tx, x1=tx, face=face, mood=act.mood); act.face = face
            self.events.append((s.t0 + (s.t1 - s.t0) * 0.5, None, 'pick', tr, (act.name, idx)))
            self.holding[act.name] = f'fruit:{tr.id}:{idx}'; return walk + [s]
        raise ValueError(f'неизвестная команда: {do}')

    # ---------------- поза героя в момент t ----------------
    def seg_at(self, act, t):
        cur = None
        for s in act.segs:
            if s.t0 <= t: cur = s
        return cur

    def raw_pose(self, act, s, t):
        """Поза без перехода. Возвращает (поза, стопы_на_земле, флаги, контакты{сторона: точка})."""
        ch, g = act.ch, act.ground; fl, ct = {}, {}
        if s is None:
            p = F.idle(ch, A.stand_pose(ch, act_x0(act), g, act.face), t, seed=act.seed); return p, (True, True), fl, ct
        u = s.u(t); k = s.kind
        if k in SPEED or k == 'walk_to':
            spd = s.a.get('do', 'walk_to'); ease = A.smooth
            x = s.x0 + (s.x1 - s.x0) * _ramp(u, s.t1 - s.t0); dist = abs(x - s.x0)
            g = g - self.detour(act, s, x); fl['ground'] = g             # обходит предмет позади, а не сквозь него
            if spd == 'run_to': p, pl = A.run_pose(ch, x, dist, g, s.face); fl['airborne'] = not any(pl)
            elif spd == 'skip_to': p, pl = F.skip(ch, x, dist, g, s.face); fl['airborne'] = True
            elif spd == 'elderly_to': p, pl = F.elderly_walk(ch, x, dist, g, s.face); ct['n'] = p.cane[0]
            else: p, pl = F.walk(ch, x, dist, g, s.face)
            return p, pl, fl, ct
        if k == 'turn':
            if t >= s.t1:
                p = A.stand_pose(ch, s.x0, g, s.a['to_face']); p.view = s.a['to_view']
                if p.view == 'front': p = F.front_stand(ch, s.x0, g)
                return F.idle(ch, p, t, seed=act.seed), (True, True), fl, ct
            frm = A.stand_pose(ch, s.x0, g, s.face if u < 0.5 else s.a['to_face'])
            if (s.view if u < 0.5 else s.a['to_view']) == 'front': frm = F.front_stand(ch, s.x0, g)
            return F.turn(ch, frm, s.view, s.a['to_view'], u), (True, True), fl, ct
        if k in ('wait', 'say'):
            p = A.stand_pose(ch, s.x0, g, s.face); p.ground = g
            if s.mood != 'neutral': p = F.mood(ch, p, s.mood, t)
            if k == 'say':                                             # говорит: лёгкие жесты открытой ладонью (без мимики)
                w = math.sin(t * 3.1) * 0.5 + 0.5
                sk = ch.solve(p); s0 = sk['sh_n']
                p.hand_n = (s0[0] + s.face * ch.b.H * (0.12 + 0.06 * w), s0[1] + ch.b.H * (0.22 - 0.05 * w)); p.hand_n_shape = 'open'
            return F.idle(ch, p, t, seed=act.seed), (True, True), fl, ct
        if k == 'move':
            name = s.a['name']; act_def = M.ACTIONS[name]
            uu = (t - s.t0) / act_def.get('period', 1.2) if act_def.get('loop') else u
            p = M.play(ch, name, s.x0, g, s.face, uu); fl.update(act_def.get('flags', {}))
            if name in M.STATIC_IDLE: p = F.idle(ch, p, t, amp=0.5, seed=act.seed)
            return p, getattr(p, '_planted', (True, True)), fl, ct
        if k in ('jump', 'crouch', 'kneel', 'sit'):
            if k == 'jump':
                p, lift = A.jump_pose(ch, s.x0, g, s.face, u); fl['airborne'] = lift > 0
                return p, (lift == 0, lift == 0), fl, ct
            fn = {'crouch': A.crouch_pose, 'kneel': A.kneel_pose, 'sit': A.sit_pose}[k]
            return fn(ch, s.x0, g, s.face, u), (True, True), dict(fl, kneeling=(k == 'kneel')), ct
        if k == 'push':
            pr = self.props[s.a['obj']]; h = pr.handles(s.a['side'])
            moved = abs(pr.x - s.a['p0'])
            p, pl = A.push_pose(ch, h['n'], h['f'], moved, g, s.face)
            ct = {'n': h['n'], 'f': h['f']}; fl['lean_ok'] = True
            if t < s.t0 + s.a['lead']:                                # подход к камню — шагом
                base = A.stand_pose(ch, s.x0, g, s.face); p = A.blend(base, p, (t - s.t0) / s.a['lead']); pl = (False, False); ct = {}
            return p, pl, fl, ct
        if k == 'pull':
            pr = self.props[s.a['obj']]; ring = pr.handles(s.a['side'])['ring']
            moved = abs(pr.x - s.a['p0']); rope_pt = (ring[0] + s.a['side'] * s.a['rope'], g - ch.b.H * 0.42)   # руки на уровне пояса, верёвка идёт вниз к кольцу
            p, pl = A.pull_pose(ch, rope_pt, moved, g, s.face); ct = {'n': rope_pt}
            if t < s.t0 + s.a['lead']:
                base = A.stand_pose(ch, s.x0, g, s.face); p = A.blend(base, p, (t - s.t0) / s.a['lead']); pl = (False, False); ct = {}
            return p, pl, fl, ct
        if k == 'take':
            pr = self.props[s.a['obj']]; grip = list(pr.handles().values())[0]
            p, hp = A.take_pose(ch, s.x0, (grip[0], min(grip[1], g - 4)), g, s.face, u); fl['lean_ok'] = True
            return p, (True, True), fl, {'n': p.hand_n}
        if k == 'put':                                                 # положить: от груди к земле, отпустить, выпрямиться
            px = s.a.get('px'); tgt = ((px * W) if px else s.x0 + s.face * ch.b.H * 0.25, g - 6)
            tu = 1 - (u / 0.6) * 0.4 if u < 0.6 else 0.6 * (1 - (u - 0.6) / 0.4)
            p, hp = A.take_pose(ch, s.x0, tgt, g, s.face, tu); fl['lean_ok'] = True
            return p, (True, True), fl, {'n': p.hand_n}
        if k == 'give':
            meet = s.a['meet']
            p, hp = A.give_pose(ch, s.x0, meet, g, s.face, min(1, u / 0.62) if u < 0.62 else max(0, 1 - (u - 0.62) / 0.38))
            return p, (True, True), fl, {'n': p.hand_n}
        if k == 'receive':
            meet = s.a['meet']
            reach = A.smooth(min(1, max(0, (u - 0.3) / 0.32)))
            p, hp = A.hold_pose(ch, s.x0, g, s.face)
            tgt = A.lerp2(hp, meet, reach) if u < 0.62 else A.lerp2(meet, hp, A.smooth((u - 0.62) / 0.38))
            p.hand_n = (tgt[0] + s.face * ch.b.H * 0.02, tgt[1]); p.hand_f = (tgt[0] - s.face * ch.b.H * 0.02, tgt[1] + 3)
            p = A.ensure_reach(ch, p, g)
            return p, (True, True), fl, {'n': p.hand_n}
        if k == 'pick':
            tr = self.props[s.a['tree']]; fruit = tr.fruits[s.a['idx']]
            if u < 0.5: p = M.play(ch, 'reach_up', s.x0, g, s.face, u * 2)
            else: p = M.play(ch, 'reach_up', s.x0, g, s.face, 1 - (u - 0.5) * 2)
            if 0.45 < u < 0.55: return p, (True, True), {}, {'n': fruit}
            return p, (True, True), fl, {}
        raise ValueError(k)

    def pose(self, act, t):
        s = self.seg_at(act, t)
        if s is not None and t > s.t1 and s.kind in ('give', 'put', 'pick', 'say', 'receive', 'take', 'push', 'pull', 'walk_to', 'run_to', 'skip_to', 'elderly_to', 'hold_hands_to', 'jump'):
            # действие закончилось — герой возвращается в спокойную стойку (с дыханием), руки свободны или на предмете
            endp, _, _, _ = self.raw_pose(act, s, s.t1 - 1e-4)
            cx = endp.pelvis[0] if s.kind in ('push', 'pull') else (s.x1 if s.kind in SPEED or s.kind == 'walk_to' else s.x0)   # стоит там, где закончил
            calm = A.stand_pose(act.ch, cx, act.ground, s.face); calm.ground = act.ground
            calm = F.idle(act.ch, calm, t, seed=act.seed)
            p = A.blend(endp, calm, min(1.0, (t - s.t1) / BLEND)) if t - s.t1 < BLEND else calm
            pl, fl, ct = ((False, False) if t - s.t1 < BLEND else (True, True)), {}, {}
            for pr in self.props.values():
                if pr.holder == act.name:
                    p2, hp = A.hold_pose(act.ch, p.pelvis[0], act.ground, p.face)
                    p.hand_n, p.hand_f = p2.hand_n, p2.hand_f; p = A.ensure_reach(act.ch, p, act.ground)
            p.ground = act.ground
            return self.talk_overlay(act, None, p, t), pl, fl, ct
        if s is None:
            p, pl, fl, ct = self.raw_pose(act, s, t); p.ground = act.ground
            return self.talk_overlay(act, s, p, t), pl, fl, ct
        p, pl, fl, ct = self.raw_pose(act, s, t)
        if s is not None and t - s.t0 < BLEND and s.kind not in ('push', 'pull'):       # плавный переход из предыдущего действия
            prev = [q for q in act.segs if q.t1 <= s.t0 + 1e-6]
            if prev or s.t0 > 0:
                pq = self.pose_end(act, prev[-1], s.t0 - 1e-3) if prev else F.idle(act.ch, A.stand_pose(act.ch, s.x0, act.ground, s.face), s.t0, seed=act.seed)
                if getattr(pq, 'view', 'side') == getattr(p, 'view', 'side'):
                    keep = {k: getattr(p, k, None) for k in ('hand_n_shape', 'hand_f_shape', 'turn', 'elbow_up', 'cane', 'xscale', 'view', '_free')}
                    p = A.blend(pq, p, (t - s.t0) / BLEND)
                    for k_, v in keep.items():
                        if v is not None: setattr(p, k_, v)
                    pl = (False, False); ct = {}          # во время перехода руки ещё в пути — контакт не проверяем
        # несёт предмет — руки на нём (в любом движении)
        for pr in self.props.values():
            if pr.holder == act.name and (s is None or s.kind not in ('give', 'receive', 'put', 'take')):
                p2, hp = A.hold_pose(act.ch, p.pelvis[0], act.ground, p.face)
                p.hand_n, p.hand_f = p2.hand_n, p2.hand_f; p = A.ensure_reach(act.ch, p, act.ground); ct = {'n': p.hand_n}
        p.ground = fl.get('ground', act.ground)
        p = self.talk_overlay(act, s, p, t)
        return p, pl, fl, ct

    def _approach(self, act, tx, t0):
        """Подойти шагами к нужной точке (если далеко), чтобы действие начиналось без скольжения."""
        if abs(tx - act.x) < act.ch.b.H * 0.06: return []
        segs = self._beat(act, {'who': act.name, 'do': 'walk_to', 'x': tx / W}, t0)
        return segs

    def detour(self, act, s, x):
        """Подъём по экрану (уход на дальнюю дорожку) при проходе мимо крупного предмета на своей дорожке."""
        up = 0.0
        for pr in self.props.values():
            if pr.holder is not None or getattr(pr, 'size', 0) < act.ch.b.H * 0.3 or abs(pr.base() - act.ground) > LANE * 0.8: continue
            lo, hi = sorted((s.x0, s.x1))
            if not (lo < pr.x < hi): continue
            half = pr.size / 2 + act.ch.b.H * 0.25
            d = abs(x - pr.x); k = 1.0 if d < half else max(0.0, 1 - (d - half) / (act.ch.b.H * 0.6))
            ends = min(abs(x - s.x0), abs(x - s.x1)) / (act.ch.b.H * 0.35)       # у начала и конца пути — на своей дорожке
            up = max(up, LANE * 1.3 * A.smooth(k) * A.smooth(min(1.0, ends)))
        return up

    def pose_end(self, act, q, t):
        """Поза в конце предыдущего действия с учётом возврата в стойку (как её видел зритель)."""
        if t > q.t1 and q.kind in ('give', 'put', 'pick', 'say', 'receive', 'take', 'push', 'pull', 'walk_to', 'run_to', 'skip_to', 'elderly_to', 'hold_hands_to', 'jump'):
            saved = act.segs; act.segs = [x for x in saved if x.t0 <= q.t0]
            try: p = self.pose(act, t)[0]
            finally: act.segs = saved
            return p
        return self.raw_pose(act, q, min(t, q.t1 - 1e-4))[0]

    def talk_overlay(self, act, s, p, t):
        """Говорит: если герой стоит (ничего не делает руками) — лёгкий жест ближней ладонью."""
        if not any(a <= t <= b for a, b in act.talk): return p
        busy = s is not None and t <= s.t1 and s.kind not in ('wait', 'say')
        if busy or any(pr.holder == act.name for pr in self.props.values()) or getattr(p, 'view', 'side') != 'side': return p
        ch = act.ch; w = math.sin(t * 3.1) * 0.5 + 0.5; sk = ch.solve(p); s0 = sk['sh_n']
        p.hand_n = (s0[0] + p.face * ch.b.H * (0.12 + 0.06 * w), s0[1] + ch.b.H * (0.22 - 0.05 * w)); p.hand_n_shape = 'open'
        return p

    # ---------------- предметы в момент t ----------------
    def update_props(self, t, hands):
        for pr in self.props.values():
            if isinstance(pr, FruitTree): continue
        for (t0, t1, kind, pr, s) in self.events:
            if kind == 'push' and t >= t0:
                v = A.smooth(min(1, max(0, (t - t0 - s.a['lead']) / (t1 - t0 - s.a['lead']))))
                pr.x = s.a['p0'] + (s.a['p1'] - s.a['p0']) * v
            elif kind == 'pull' and t >= t0:
                v = A.smooth(min(1, max(0, (t - t0 - s.a['lead']) / (t1 - t0 - s.a['lead']))))
                pr.x = s.a['p0'] + (s.a['p1'] - s.a['p0']) * v
        holder = {}
        for (t0, t1, kind, pr, s) in sorted(self.events, key=lambda e: e[0]):
            if t < t0: continue
            if kind == 'pickup': holder[pr.id] = s.who
            elif kind == 'putdown':
                if holder.get(pr.id) is not None and abs(t - t0) < 1.0 / FPS: pr.x = hands[s.who]['n'][0]
                holder[pr.id] = None
            elif kind == 'handover': holder[pr.id] = s[1]
            elif kind == 'pick': pr.picked.add(s[1]); holder[f'fruit:{pr.id}:{s[1]}'] = s[0]
            elif kind == 'stash': holder[s] = None
        for pr in self.props.values():
            if isinstance(pr, FruitTree): continue
            pr.holder = holder.get(pr.id, None)
            if pr.holder and pr.holder in hands: pr.pos = hands[pr.holder]['n']
        self.fruit_holders = {k: v for k, v in holder.items() if k.startswith('fruit:') and v}

    # ---------------- кадр ----------------
    def frame(self, t, draw=True, check=True):
        poses = {n: self.pose(a, t) for n, a in self.actors.items()}
        hands = {}
        for n, (p, pl, fl, ct) in poses.items():
            sk = self.actors[n].ch.solve(p); hands[n] = {'n': sk['wrist_n'], 'f': sk['wrist_f'], 'sk': sk}
        self.update_props(t, hands)
        if check: self.check(t, poses, hands)
        if not draw: return None
        cv = B.draw_bg(self.bg, t)
        items = [(pr.base(), 'p', pr) for pr in self.props.values() if pr.holder is None]
        items += [(getattr(poses[n][0], 'ground', self.actors[n].ground), 'a', n) for n in poses]
        for _, typ, obj in sorted(items, key=lambda it: it[0]):
            if typ == 'p':
                obj.draw(cv, t) if isinstance(obj, FruitTree) else obj.draw(cv)
            else:
                p = poses[obj][0]; sg = self.seg_at(self.actors[obj], t)
                if sg is not None and sg.kind == 'pull' and sg.t0 + sg.a['lead'] <= t <= sg.t1:      # верёвка: от рук к кольцу ящика
                    from PIL import ImageDraw
                    pr = self.props[sg.a['obj']]; ring = pr.handles(sg.a['side'])['ring']; hw = hands[obj]['n']
                    ImageDraw.Draw(cv).line([hw, ring], fill=(120, 90, 50), width=max(3, int(H * 0.005)))
                self.actors[obj].ch.draw(cv, p)
                for pr in self.props.values():                        # предмет в руках — поверх ладоней
                    if pr.holder == obj: pr.draw(cv)
                for key, who in self.fruit_holders.items():
                    if who == obj:
                        x, y = hands[obj]['n']; from PIL import ImageDraw
                        ImageDraw.Draw(cv).ellipse([x - 8, y - 8, x + 8, y + 8], fill=(245, 150, 40), outline=(150, 80, 20))
        B.draw_grass(cv, self.bg, t)
        return cv

    def check(self, t, poses, hands):
        tag = f't={t:.2f}'
        for n, (p, pl, fl, ct) in poses.items():
            a = self.actors[n]; sk = hands[n]['sk']
            if getattr(p, 'view', 'side') != 'side': continue
            Q.body(sk, a.ch, max(getattr(p, 'ground', a.ground), a.ground), self.errs,     # при обходе стопы ступают с прежней линии f'{tag} {n}', airborne=fl.get('airborne', False), kneeling=fl.get('kneeling', False),
                   lean_ok=fl.get('lean_ok', False), head_ground=fl.get('head_ground', False), lying=fl.get('lying', False))
            for side, tgt in ct.items(): Q.contact(sk, side, tgt, self.errs, f'{tag} {n}', tol=4)
            a.slide(sk, pl, self.errs, f'{tag} {n}')
        for n, (p, pl, fl, ct) in poses.items():                      # видимость: перед героем не стоит большой предмет
            a = self.actors[n]; px = p.pelvis[0]
            sg_ = self.seg_at(a, t); moving_ = sg_ is not None and sg_.t0 <= t <= sg_.t1 and sg_.kind in SPEED
            for pr in self.props.values():
                if moving_: break                                         # мимоходом за предметом — допустимо
                if pr.holder is None and pr.base() > a.ground + 1 and not isinstance(pr, FruitTree):
                    w = getattr(pr, 'size', 0)
                    if abs(pr.x - px) < w * 0.25 and w > a.ch.b.H * 0.5: self.errs.append(f'{tag} {n} закрыт предметом {pr.id}')
            ag = getattr(p, 'ground', a.ground)
            for pr in self.props.values():                            # не проходит сквозь предмет на своей дорожке
                if pr.holder is None and abs(pr.base() - ag) < LANE * 0.8 and getattr(pr, 'size', 0) > a.ch.b.H * 0.3:
                    half = pr.size / 2
                    if abs(pr.x - px) < half * 0.85 and not (self.seg_at(a, t) and self.seg_at(a, t).kind in ('push', 'pull')):
                        self.errs.append(f'{tag} {n} проходит сквозь {pr.id}')
        names = [n for n in poses if -0.03 * W < poses[n][0].pelvis[0] < 1.03 * W]   # за кадром не проверяем
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a1, a2 = self.actors[names[i]], self.actors[names[j]]
                s1, s2 = self.seg_at(a1, t), self.seg_at(a2, t)
                if a1.lane != a2.lane:                                  # на разных дорожках: долго стоять «один в другом» нельзя
                    dx = abs(poses[names[i]][0].pelvis[0] - poses[names[j]][0].pelvis[0])
                    moving = any(q and q.t0 <= t <= q.t1 + BLEND and (q.kind in SPEED or q.kind in ('push', 'pull', 'walk_to')) for q in (s1, s2))
                    if dx < (a1.ch.b.H + a2.ch.b.H) * 0.05 and not moving: self.errs.append(f'{tag} {names[i]} и {names[j]} закрывают друг друга')
                    continue
                together = {'hold_hands_to', 'give', 'receive'}
                if (s1 and s1.kind in together) or (s2 and s2.kind in together): continue
                if s1 and s1.a.get('mate_of') or s2 and s2.a.get('mate_of'): continue
                dx = abs(poses[names[i]][0].pelvis[0] - poses[names[j]][0].pelvis[0])
                if dx < (a1.ch.b.H + a2.ch.b.H) * 0.14: self.errs.append(f'{tag} {names[i]} и {names[j]} стоят друг в друге (одна дорожка)')
        for (t0, t1, kind, pr, s) in self.events:                     # передача: руки должны встретиться
            if kind == 'handover' and abs(t - t0) < 0.5 / FPS:
                g_, r_ = s; d = math.dist(hands[g_]['n'], hands[r_]['n'])
                if d > 0.12 * H: self.errs.append(f'{tag} передача: руки {g_} и {r_} не встретились ({d:.0f}px)')

    # ---------------- запуск ----------------
    def run_qa(self, step=1):
        self.reset()
        for i in range(0, int(self.duration * FPS), step): self.frame(i / FPS, draw=False)
        return self.errs + list(SQA)

    def render(self, out):
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                              '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
        self.reset()
        n = int(self.duration * FPS)
        for i in range(n):
            t = i / FPS; fr = self.frame(t).convert('RGB')
            k = min(1, t / 0.5, (self.duration - t) / 0.5)
            if k < 1: fr = Image.blend(Image.new('RGB', fr.size), fr, max(0, k))
            p.stdin.write(fr.tobytes())
        p.stdin.close(); p.wait()
        return self.errs


def act_x0(act): return act.segs[0].x0 if act.segs else act.x


def _ramp(u, dur, r=0.35):
    """Путь с разгоном и торможением (трапеция скорости): r секунд на разгон и на остановку."""
    k = min(0.45, r / max(dur, 1e-6)); v = 1 / (1 - k)
    if u < k: return v * u * u / (2 * k)
    if u > 1 - k: return 1 - v * (1 - u) ** 2 / (2 * k)
    return v * (u - k / 2)
