"""Все движения из moves.py (включая намаз по ханбалитскому мазхабу) — по всему ходу, в обе стороны.
python3 tests/test_toon2_moves.py [--sheet путь]"""
import sys
sys.path.insert(0, 'agent')
from PIL import Image, ImageDraw
from toon2.chars import yusuf, ahmad, halima, maryam
from toon2 import moves as M, qa

G = 600; errs = []
for ch in (yusuf(320), maryam(300), ahmad(450), halima(420)):
  for face in (1, -1):
    for name, act in M.ACTIONS.items():
        fl = act.get('flags', {})
        for i in range(41):
            p = M.play(ch, name, 640, G, face, i / 40); sk = ch.solve(p)
            qa.body(sk, ch, G, errs, f'{ch.name} {name} f={face} u={i/40:.2f}', **fl)
            for side in ('n', 'f'):
                tgt = getattr(p, 'hand_' + side)
                if tgt is not None and side not in getattr(p, '_free', ()): qa.contact(sk, side, tgt, errs, f'{ch.name} {name} f={face} u={i/40:.2f}', tol=4)
print('движений:', len(M.ACTIONS), 'ошибок:', len(errs))
from collections import Counter
for k, v in Counter(e.split(' f=')[0] + ' |' + e.split(')')[-1] if ')' in e else e for e in errs).most_common(30): print(' ', v, k)
for e in errs[:12]: print('  ', e)

if '--sheet' in sys.argv:
    names = sys.argv[sys.argv.index('--sheet') + 2:] or list(M.ACTIONS); ch = ahmad(400)
    cw, chh = 200, 230
    im = Image.new('RGB', (cw * 4, chh * len(names)), (236, 216, 172))
    for r, n in enumerate(names):
        for c, u in enumerate((0.0, 0.4, 0.7, 1.0)):
            sub = Image.new('RGBA', (400, 460), (236, 216, 172, 255))
            p = M.play(ch, n, 170, 430, 1, u); ch.draw(sub, p)
            ImageDraw.Draw(sub).text((6, 6), f'{n} {u}', fill='black')
            im.paste(sub.resize((cw, chh)).convert('RGB'), (c * cw, r * chh))
    im.save(sys.argv[sys.argv.index('--sheet') + 1])
sys.exit(1 if errs else 0)
