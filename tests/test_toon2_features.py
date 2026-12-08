"""Оживление и взаимодействия: idle, настроения, разворот, походки (сунна, вприпрыжку, пожилой с тростью),
за руки, ребёнок на руках, помощь пожилому, кисти; Юсуф и Марьям. python3 tests/test_toon2_features.py [--sheet путь]"""
import sys, math
sys.path.insert(0, 'agent')
from PIL import Image, ImageDraw
from toon2.chars import yusuf, maryam
from toon2 import features as F, actions as A, qa, moves as M

G = 600; errs = []
Y, Mr = yusuf(320), maryam(300)
for ch in (Y, Mr):
    for face in (1, -1):
        for i in range(60):
            t = i / 30
            p = F.idle(ch, A.stand_pose(ch, 500, G, face), t); sk = ch.solve(p); qa.body(sk, ch, G, errs, f'{ch.name} idle t={t:.2f}')
            for m in F.MOODS:
                p = A.stand_pose(ch, 500, G, face); p.ground = G; p = F.mood(ch, p, m, t); sk = ch.solve(p); qa.body(sk, ch, G, errs, f'{ch.name} mood {m}')
        sl = qa.SlideCheck()
        for i in range(80):
            p, pl = F.walk(ch, 300 + face * i * 3, i * 3, G, face); sk = ch.solve(p); qa.body(sk, ch, G, errs, f'{ch.name} walk {i}'); sl(sk, pl, errs, f'{ch.name} walk {i}')
        sl = qa.SlideCheck()
        for i in range(80):
            p, pl = F.skip(ch, 300 + face * i * 4, i * 4, G, face); sk = ch.solve(p); qa.body(sk, ch, G, errs, f'{ch.name} skip {i}', airborne=True); sl(sk, pl, errs, f'{ch.name} skip {i}')
        sl = qa.SlideCheck()
        for i in range(80):
            p, pl = F.elderly_walk(ch, 300 + face * i * 2, i * 2, G, face); sk = ch.solve(p)
            qa.body(sk, ch, G, errs, f'{ch.name} elderly {i}'); sl(sk, pl, errs, f'{ch.name} elderly {i}'); qa.contact(sk, 'n', p.cane[0], errs, f'{ch.name} cane {i}')
    # разворот
    for i in range(31):
        p = F.turn(ch, F.front_stand(ch, 500, G), 'side', 'front', i / 30)
        if p.view == 'side': p = F.turn(ch, A.stand_pose(ch, 500, G, 1), 'side', 'front', i / 30)
        sk = ch.solve(p) if p.view == 'side' else None
# первый шаг — правой ногой (сунна): при взгляде вправо первой поднимается дальняя (правая) нога
for face, right in ((1, 'f'), (-1, 'n')):
    first = None
    for i in range(1, 40):
        p, pl = F.walk(Y, 300, i * 2, G, face)
        lifted = [s for s, v in zip(('n', 'f'), pl) if not v]
        if lifted: first = lifted[0]; break
    if first != right: errs.append(f'сунна: первой шагнула не правая нога (face={face}, {first})')
# двое
for i in range(40):
    pa, _ = F.walk(Y, 400 + i * 3, i * 3, G, 1); pb, _ = F.walk(Mr, 360 + i * 3, i * 3, G, 1)
    pa, pb, m = F.hold_hands(Y, pa, Mr, pb)
    qa.contact(Y.solve(pa), 'n', m, errs, f'за руки A {i}'); qa.contact(Mr.solve(pb), 'f', m, errs, f'за руки B {i}')
ad = A.stand_pose(Y, 500, G, 1); ad.ground = G; ad, child = F.carry_child(Y, ad, Mr)
for s in ('n', 'f'): qa.contact(Y.solve(ad), s, getattr(ad, 'hand_' + s), errs, 'ребёнок на руках', tol=4)
el, _ = F.elderly_walk(Mr, 560, 10, G, -1); esk = Mr.solve(el)
yp = A.stand_pose(Y, 470, G, 1); yp.ground = G; yp = F.help_elderly(Y, yp, esk)
qa.contact(Y.solve(yp), 'n', yp.hand_n, errs, 'помощь пожилому', tol=4)
# женский намаз
st = M.namaz_steps(4, female=True)
if 'sujud' in st or 'sujud_w' not in st: errs.append('женский намаз: не те позы')

print('ошибок:', len(errs)); [print(' ', e) for e in errs[:15]]
if '--sheet' in sys.argv:
    cv = Image.new('RGBA', (1600, 1300), (236, 216, 172, 255)); d = ImageDraw.Draw(cv)
    rows = [
        ('настроения', [(lambda ch, x, m=m: F.mood(ch, (lambda p: (setattr(p, 'ground', 400), p)[1])(A.stand_pose(ch, x, 400, 1)), m, 0.3)) for m in ('neutral', 'sad', 'happy', 'surprised', 'ashamed', 'tired')]),
        ('анфас/разворот/походки', [lambda ch, x: F.front_stand(ch, x, 400), lambda ch, x: F.turn(ch, F.front_stand(ch, x, 400), 'side', 'front', 0.7),
                                    lambda ch, x: F.walk(ch, x, 30, 400, 1)[0], lambda ch, x: F.skip(ch, x, 40, 400, 1)[0], lambda ch, x: F.elderly_walk(ch, x, 30, 400, 1)[0],
                                    lambda ch, x: M.play(ch, 'point', x, 400, 1, 1.0)]),
    ]
    for r, (nm, fns) in enumerate(rows):
        for ci, fn in enumerate(fns):
            for k, ch in enumerate((Y, Mr)):
                sub = Image.new('RGBA', (260, 430), (236, 216, 172, 255)); ch._px = None
                ch.draw(sub, fn(ch, 120)); cv.alpha_composite(sub, (ci * 265, r * 640 + k * 0 + (0 if k == 0 else 0)))  if k == 0 else None
                if k == 1:
                    cv.alpha_composite(sub.resize((200, 330)), (ci * 265 + 40, r * 640 + 300))
        d.text((10, r * 640 + 5), nm, fill='black')
    cv.convert('RGB').save(sys.argv[sys.argv.index('--sheet') + 1])
sys.exit(1 if errs else 0)
