"""Прогон всех действий toon2 по всему ходу движения, в обе стороны. Ошибок быть не должно.
python3 tests/test_toon2_actions.py [--sheet /tmp/actions.png]"""
import sys, math
sys.path.insert(0, 'agent')
from PIL import Image, ImageDraw
from toon2.chars import yusuf, ahmad, halima, maryam
from toon2 import actions as A, qa

G = 600; ch = yusuf(320); errs = []
CAST_T = [yusuf(320), maryam(300), ahmad(450), halima(420)]
STEPS = 60


def check_all():
  global ch
  for ch in CAST_T:
    for face in (1, -1):
        x = 640
        sl = qa.SlideCheck()
        for i in range(STEPS):                                   # ходьба и бег по пути (шаг 3 px за кадр)
            p, pl = A.gait_pose(ch, x + face * i * 3, i * 3, G, face); A.free_arms(ch, p, p._arm_swing)
            sk = ch.solve(p); qa.body(sk, ch, G, errs, f'walk f={face} i={i}'); sl(sk, pl, errs, f'walk f={face} i={i}')
        sl = qa.SlideCheck()
        for i in range(STEPS):
            p, pl = A.run_pose(ch, x + face * i * 6, i * 6, G, face); sk = ch.solve(p)
            qa.body(sk, ch, G, errs, f'run f={face} i={i}', airborne=not any(pl)); sl(sk, pl, errs, f'run f={face} i={i}')
        for i in range(STEPS + 1):
            u = i / STEPS
            for name, fn in (('crouch', lambda: A.crouch_pose(ch, x, G, face, u)), ('kneel', lambda: A.kneel_pose(ch, x, G, face, u)),
                             ('sit', lambda: A.sit_pose(ch, x, G, face, u)), ('dua', lambda: A.dua_pose(ch, x, G, face, u))):
                sk = ch.solve(fn()); qa.body(sk, ch, G, errs, f'{name} f={face} u={u:.2f}', kneeling=(name == 'kneel'))
            obj = (x + face * 70, G - 12)
            p, hp = A.take_pose(ch, x, obj, G, face, u); sk = ch.solve(p); qa.body(sk, ch, G, errs, f'take u={u:.2f}')
            qa.contact(sk, 'n', p.hand_n, errs, f'take u={u:.2f}')
            if i == int(0.6 * STEPS) and math.dist(hp, obj) > 2: errs.append('take: руки не дошли до предмета')
            tgt = (x + face * 150, G - 150)
            p, hp = A.give_pose(ch, x, tgt, G, face, u); sk = ch.solve(p); qa.body(sk, ch, G, errs, f'give u={u:.2f}'); qa.contact(sk, 'n', p.hand_n, errs, f'give u={u:.2f}')
            p, lift = A.jump_pose(ch, x, G, face, u); sk = ch.solve(p); qa.body(sk, ch, G, errs, f'jump u={u:.2f}', airborne=lift > 0)
        sl = qa.SlideCheck()
        for i in range(STEPS):
            rope = (x + face * 260 - face * i * 2, G - 150)
            p, pl = A.pull_pose(ch, rope, i * 2, G, face); sk = ch.solve(p)
            qa.body(sk, ch, G, errs, f'pull i={i}'); qa.contact(sk, 'n', rope, errs, f'pull i={i}'); sl(sk, pl, errs, f'pull i={i}')


def sheet(path):
    acts = [('стоит', lambda u: A.stand_pose(ch, 0, G, 1)), ('идёт', lambda u: A.free_arms(ch, *A.gait_pose(ch, 0, u * 80, G, 1)[:1], 0.8) if False else (lambda p: A.free_arms(ch, p, p._arm_swing))(A.gait_pose(ch, 0, u * 80, G, 1)[0])),
            ('бежит', lambda u: A.run_pose(ch, 0, u * 120, G, 1)[0]), ('присед', lambda u: A.crouch_pose(ch, 0, G, 1, u)),
            ('колени', lambda u: A.kneel_pose(ch, 0, G, 1, u)), ('садится', lambda u: A.sit_pose(ch, 0, G, 1, u)),
            ('берёт', lambda u: A.take_pose(ch, 0, (70, G - 12), G, 1, u)[0]), ('отдаёт', lambda u: A.give_pose(ch, 0, (150, G - 150), G, 1, u)[0]),
            ('тянет', lambda u: A.pull_pose(ch, (260, G - 150), u * 40, G, 1)[0]), ('прыжок', lambda u: A.jump_pose(ch, 0, G, 1, u)[0]),
            ('дуа', lambda u: A.dua_pose(ch, 0, G, 1, u))]
    us = [0.0, 0.35, 0.65, 1.0]; cw = 230
    im = Image.new('RGBA', (cw * len(us), 330 * len(acts) // 2 + 330), (236, 216, 172, 255))
    for r, (nm, fn) in enumerate(acts):
        for c, u in enumerate(us):
            ox, oy = c * cw + 90 + (r % 2) * 0, (r) * 165
            sub = Image.new('RGBA', (cw, 420), (236, 216, 172, 255))
            p = fn(u); dx = 70 - p.pelvis[0]
            # сдвиг позы в кадр
            def sh(q): return None if q is None else (q[0] + dx, q[1] - 220)
            for k in ('pelvis', 'foot_n', 'foot_f', 'hand_n', 'hand_f'): setattr(p, k, sh(getattr(p, k)))
            ch.draw(sub, p); ImageDraw.Draw(sub).text((6, 4), f'{nm} {u:.2f}', fill='black')
            sub = sub.resize((cw // 2 * 2 // 2 * 1, 210)) if False else sub.resize((cw, 210))
            im.alpha_composite(sub, (c * cw, r * 210)) if r * 210 + 210 <= im.height else None
    im = im.crop((0, 0, im.width, 210 * len(acts)))
    im.save(path)


if __name__ == '__main__':
    check_all()
    print('ошибок:', len(errs)); [print(' ', e) for e in errs[:25]]
    if '--sheet' in sys.argv: sheet(sys.argv[sys.argv.index('--sheet') + 1])
    sys.exit(1 if errs else 0)
