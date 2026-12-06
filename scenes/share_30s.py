"""Тест 30 с «Делиться — это хорошо»: рынок (панорама за героями) → двор (угощение финиками).
Запуск: python3 scenes/share_30s.py output/share"""
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'agent'))
from agent.engine.paint import rgb, shade, mix, ip, ink_poly, OUTLINE
from agent.engine.motion import keyframes, seg
from agent.engine.lighting import Light, _Q
from agent.engine.camera import Shot, compose_far
from agent.engine.rig import Character as PaintCharacter
from agent.engine.rig_toon import ToonCharacter as Character
from agent.engine import generators as gen
from agent.engine.qa import QA

OUT = sys.argv[1] if len(sys.argv) > 1 else 'output/share'
os.makedirs(OUT, exist_ok=True)
FPS, DUR, CUT = 24, 30.0, 12.5
W, H = 3840, 2160; OW, OH = 1920, 1080
SP = _Q['animation_principles']['springs']
light = Light('sunset')

# ---------- локации ----------
M = os.path.join(ROOT, 'cache/market'); C = os.path.join(ROOT, 'cache/courtyard')
m_far = Image.open(M + '/far.png').convert('RGB'); m_near = Image.open(M + '/near.png')
m_near_rgb, m_near_a = m_near.convert('RGB'), m_near.getchannel('A')
c_far = Image.open(C + '/far.png').convert('RGB'); c_near = Image.open(C + '/near.png')
c_near_rgb, c_near_a = c_near.convert('RGB'), c_near.getchannel('A')
CL = json.load(open(C + '/layout.json'))

# ---------- герои (библия мира) ----------
SKIN = [rgb('#E3B58C'), rgb('#D9A577'), rgb('#C98F63')]
father = Character('Отец', 820, SKIN[1], rgb('#F2EEE6'), 'kufi', sash=rgb('#8C6239'), springs=SP)
son = Character('Юсуф', 540, SKIN[0], rgb('#7FA7C9'), 'kufi', head_col=(250, 250, 248), child=True, springs=SP)
girl = Character('Марьям', 470, SKIN[0], rgb('#C77B8E'), 'hijab', head_col=rgb('#F1E3C6'), child=True, springs=SP)
EXTRAS = [Character(f'Прохожий {i}', 640, SKIN[i % 3], c, hd, head_col=hc, springs=SP)
          for i, (c, hd, hc) in enumerate([(rgb('#B9A27E'), 'kufi', (240, 236, 228)), (rgb('#6F8FA8'), 'hijab', rgb('#D9C9A8')),
                                           (rgb('#A8705A'), 'kufi', (235, 230, 220)), (rgb('#8E9A6B'), 'hijab', rgb('#E8DCC0'))])]

DIALOG = [(2.5, 'Марьям', 'Папа, давай угостим Юсуфа финиками!'),
          (6.6, 'Отец', 'Хорошая мысль. Делиться — это хорошо.'),
          (CUT + 8.4, 'Юсуф', 'Спасибо, Марьям!'),
          (CUT + 14.0, 'Отец', 'Пусть Аллах благословит вас, дети.')]
def line_dur(txt): return 0.6 + len(txt) * 0.07


class Walker:
    """Положение по ключам x(t); фаза шага — от пройденного пути (ноги не скользят)."""
    def __init__(self, ch, keys, stride):
        self.ch, self.keys, self.stride, self.phase, self.prev = ch, keys, stride, 0.0, None

    def step(self, t, dt):
        x = keyframes(t, self.keys, ease=lambda u: u)
        x_prev = keyframes(t - dt, self.keys, ease=lambda u: u)
        v = (x - x_prev) / dt
        moving = abs(v) > 5
        old = self.phase
        if moving:
            self.phase += abs(x - x_prev) / self.stride
        contact = moving and int(old / math.pi) != int(self.phase / math.pi)
        return x, (self.phase if moving else None), (1 if v > 0 else -1) if moving else None, contact


events = {'steps': [], 'rustle': [], 'dialog': [dict(t=t, who=w, text=s) for t, w, s in DIALOG], 'cut': CUT, 'dur': DUR}
qa = QA(1500, light.dir)

# ---------- пост-обработка ----------
yy, xx = np.mgrid[0:OH, 0:OW]
vig = np.clip(1 - (np.hypot((xx - OW / 2) / (OW / 2), (yy - OH / 2) / (OH / 2)) - .75) * .45, .72, 1)
paper = 1 + (np.asarray(Image.effect_noise((OW, OH), 40).filter(ImageFilter.GaussianBlur(.8)), float) / 255 - .5) * 2 * _Q['ink']['paper_texture']
mood = _Q['mood_grading']['warm_kindness']
POST = vig[..., None] * paper[..., None] * np.array(mood['mul']) * np.array(light.tint)
FONT = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 40)


def post(img, t):
    a = np.asarray(img, float) * POST
    a = (a - 128) * mood['contrast'] + 128
    fade = min(1.0, abs(t - CUT) / 0.5) if abs(t - CUT) < 0.5 else 1.0
    fade = min(fade, t / 0.6, (DUR - t) / 0.6)
    a = a * max(0.0, min(1.0, fade))
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    for t0, who, txt in DIALOG:                                          # субтитры
        if t0 <= t <= t0 + line_dur(txt):
            d = ImageDraw.Draw(im); s = f'{who}: {txt}'
            w = d.textlength(s, font=FONT)
            d.text(((OW - w) / 2, OH - 92), s, font=FONT, fill=(255, 250, 240), stroke_width=4, stroke_fill=(30, 20, 15))
    return im


def basket(d, hx, hy):
    """Корзинка с финиками; (hx, hy) — верх ручки, за неё держит рука."""
    d.arc([hx - 46, hy - 6, hx + 46, hy + 70], 180, 360, fill=rgb('#8C6239'), width=7)
    ink_poly(d, [(hx - 56, hy + 34), (hx + 56, hy + 34), (hx + 42, hy + 96), (hx - 42, hy + 96)], rgb('#C9A15A'), light.dir, w=4)
    for k in range(-2, 3):
        d.line(ip([(hx + k * 20, hy + 34), (hx + k * 15, hy + 96)]), fill=rgb('#9C7A3C'), width=3)
    for k in range(7):
        d.ellipse([hx - 44 + k * 13, hy + 18 + (k % 2) * 6, hx - 24 + k * 13, hy + 42 + (k % 2) * 6], fill=rgb('#8E3B12'), outline=OUTLINE)


def date_in_hand(d, p):
    d.ellipse([p[0] - 10, p[1] - 14, p[0] + 10, p[1] + 10], fill=rgb('#8E3B12'), outline=OUTLINE, width=2)


# ---------- сценарий движения ----------
# Рынок: отец и Марьям идут вправо, прохожие — навстречу
mA_girl = Walker(girl, [(0, 900), (0.5, 900), (12.0, 4300)], girl.h * 0.12)
mA_dad = Walker(father, [(0, 700), (0.5, 700), (12.0, 4050)], father.h * 0.12)
mA_ex = [Walker(EXTRAS[0], [(0, 5200), (12.5, 2400)], 640 * .12), Walker(EXTRAS[1], [(0, 6600), (12.5, 3600)], 640 * .12),
         Walker(EXTRAS[2], [(0, 2600), (12.5, 2600)], 640 * .12), Walker(EXTRAS[3], [(0, 7400), (3, 7400), (12.5, 5300)], 640 * .12)]
# Двор (время от склейки)
T = CUT
B_girl = Walker(girl, [(T, 3950), (T + .5, 3950), (T + 6.0, 1700), (T + 10.0, 1700), (T + 12.0, 2350), (T + 30, 2350)], girl.h * 0.12)
B_dad = Walker(father, [(T, 4400), (T + 1.5, 4400), (T + 6.5, 2700), (T + 30, 2700)], father.h * 0.12)
SON_X, SON_Y, GIRL_Y, DAD_Y = 1380, int(H * .965), 2010, 2020

ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{OW}x{OH}', '-r', str(FPS),
                       '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', os.path.join(OUT, 'clip.mp4')],
                      stdin=subprocess.PIPE)
dt = 1 / FPS; stills = {3.0: 'market', CUT + 7.8: 'offer_son', CUT + 13.0: 'offer_dad', CUT + 16.0: 'final'}
PREVIEW = os.environ.get('PREVIEW')
for fi in range(int(DUR * FPS)):
    t = fi * dt
    if PREVIEW and not any(abs(t - ts) < 0.6 for ts in stills):
        continue
    wind = 10 * math.sin(t * 1.7) + 6 * math.sin(t * 3.1)
    infos = []
    if t < CUT:
        # ---------- РЫНОК ----------
        gx, gph, gface, gc = mA_girl.step(t, dt); fx, fph, fface, fc = mA_dad.step(t, dt)
        cam = min(max(0, (gx + fx) / 2 - 1500), 7680 - W)
        far_x = cam * 0.4
        canvas = m_far.crop((int(far_x), 0, int(far_x) + W, H))
        d = ImageDraw.Draw(canvas)
        for i in range(3):
            gen.bird(d, W * (1.1 + .12 * i) - 300 * t, H * (.12 + .04 * i) + 25 * math.sin(t * 2 + i), t + i * .3, 1 - i * .15)
        canvas.paste(m_near_rgb.crop((int(cam), 0, int(cam) + W, H)), (0, 0), m_near_a.crop((int(cam), 0, int(cam) + W, H)))
        d = ImageDraw.Draw(canvas)
        for k, wk in enumerate(mA_ex):                                       # прохожие на дальнем плане
            ex, eph, eface, ec = wk.step(t, dt)
            sx = ex - cam
            if -200 < sx < W + 200:
                inf, d = wk.ch.draw(canvas, d, light, t, dt, sx, 1720, facing=eface or (-1 if k != 2 else 1), walk=eph, wind=wind,
                                    look=(0.3, 0.1))
                inf['background'] = True; infos.append(inf)
            if ec and -200 < sx < W + 200: events['steps'].append(dict(t=t, vol=.35))
        bob = 0
        handle = (fx - cam + 0, 0)
        def carry(cv, dd, gx=gx):
            hx = gx - cam + girl.h * .20; hy = GIRL_Y - girl.h * .40
            basket(dd, hx, hy)
        inf_f, d = father.draw(canvas, d, light, t, dt, fx - cam, 1960, facing=1, walk=fph, wind=wind * .3,
                               look=(0.8, 0.5) if t < 6 else (0.6, 0.9))
        inf_g, d = girl.draw(canvas, d, light, t, dt, gx - cam, GIRL_Y, facing=1, walk=gph, wind=wind,
                             arms={'front': ('ik', (gx - cam + girl.h * .20, GIRL_Y - girl.h * .40)), 'back': ('fk', 8, 10)},
                             look=(0.4, -0.6) if 2 < t < 6 else (0.8, 0), before_front=carry)
        infos += [inf_f, inf_g]
        for c_, w in ((gc, .6), (fc, .8)):
            if c_: events['steps'].append(dict(t=t, vol=w))
        gen.dust(d, t, W, H)
        shot = Shot(W / 2, H / 2, 1.0, W, H)
    else:
        # ---------- ДВОР ----------
        tb = t - CUT
        zoom = keyframes(tb, [(0, 1.0), (6.0, 1.0), (7.0, 1.4), (9.8, 1.4), (11.0, 1.0), (12.0, 1.0), (13.0, 1.32), (17.5, 1.42)])
        cx = keyframes(tb, [(0, W / 2), (6.0, W / 2), (7.0, 1560), (9.8, 1560), (11.0, W / 2), (12.0, W / 2), (13.0, 2480), (17.5, 2460)])
        cy = keyframes(tb, [(0, H / 2), (6.0, H / 2), (7.0, 1480), (9.8, 1480), (11.0, H / 2), (12.0, H / 2), (13.0, 1380), (17.5, 1400)])
        shot = Shot(cx, cy, zoom, W, H)
        canvas = compose_far(c_far, shot, _Q['camera']['parallax']['far'])
        gen.smoke(canvas, W * .83, CL['WALL_TOP'] - 10, t)
        d = ImageDraw.Draw(canvas)
        for i in range(2):
            gen.bird(d, W * (1.1 + .15 * i) - 260 * tb, H * (.14 + .05 * i), t + i * .4, .9 - i * .15)
        canvas.paste(c_near_rgb, (0, 0), c_near_a)
        d = ImageDraw.Draw(canvas)
        gen.palm(d, (CL['PX'], CL['PY']), H, t, seed=11)
        gx, gph, gface, gc = B_girl.step(t, dt); fx, fph, fface, fc = B_dad.step(t, dt)
        # корзинка: несёт → протягивает Юсуфу → несёт → поднимает отцу
        g_face = -1 if tb < 10.0 else 1
        if gface: g_face = gface
        offer_s = seg(tb, 6.3, 7.0) - seg(tb, 9.0, 9.6)
        offer_d = seg(tb, 12.0, 12.6) - seg(tb, 14.2, 14.8)
        hx = gx + g_face * girl.h * (.20 + .08 * offer_s + .06 * offer_d)
        hy = GIRL_Y - girl.h * (.40 + .17 * offer_s + .31 * offer_d)
        # Юсуф: тянется к корзинке, берёт финик, подносит к груди
        reach_s = seg(tb, 7.0, 7.6) - seg(tb, 7.6, 8.2)
        s_rest = (SON_X + son.h * .195, SON_Y - son.h * .37)   # рука свободно висит
        s_target = (s_rest[0] + (hx - 6 - s_rest[0]) * reach_s, s_rest[1] + (hy + 40 - s_rest[1]) * reach_s)
        has_date_s = tb >= 7.6
        # Отец: наклоняется (приседает), берёт финик
        reach_d = seg(tb, 12.6, 13.2) - seg(tb, 13.2, 13.8)
        bend = reach_d * 0.14
        d_rest = (fx - father.h * .195, DAD_Y - father.h * .37)   # кисть свободно у бедра
        d_target = (d_rest[0] + (hx + 6 - d_rest[0]) * reach_d, d_rest[1] + (hy + 40 - d_rest[1]) * reach_d)
        has_date_d = tb >= 13.2
        joy_s = seg(tb, 8.2, 8.6) - seg(tb, 9.6, 10.0) + seg(tb, 14.6, 15.0)
        joy_g = seg(tb, 14.6, 15.0)
        if abs(tb - 7.6) < dt / 2 or abs(tb - 13.2) < dt / 2: events['rustle'].append(dict(t=t))
        # порядок по глубине: Марьям и отец дальше, Юсуф ближе
        inf_d, d = father.draw(canvas, d, light, t, dt, fx, DAD_Y, facing=fface or -1, walk=fph, wind=wind * .3,
                               lean=bend * .9, crouch=bend,
                               arms={'front': ('ik', d_target), 'back': ('fk', 8, 10)} if tb > 6.5 else None,
                               look=(-0.8, 0.6) if tb > 11 else (-0.6, 0.2))
        if has_date_d and tb > 6.5: date_in_hand(d, inf_d['front'])
        inf_g, d = girl.draw(canvas, d, light, t, dt, gx, GIRL_Y, facing=g_face, walk=gph, wind=wind,
                             arms={'front': ('ik', (hx, hy)), 'back': ('fk', 8, 10)},
                             look=(-0.7, 0.3) if g_face < 0 else (0.7, -0.8),
                             emote='joy', emote_amt=joy_g, before_front=lambda cv, dd: basket(dd, hx, hy))
        inf_s, d = son.draw(canvas, d, light, t, dt, SON_X, SON_Y, facing=1, wind=wind,
                            arms={'front': ('ik', s_target), 'back': ('fk', 6, 12)},
                            look=(0.8, 0.0) if tb < 6 else (0.6, 0.6), emote='joy', emote_amt=joy_s)
        if has_date_s: date_in_hand(d, inf_s['front'])
        infos += [inf_d, inf_g, inf_s]
        for c_, w in ((gc, .6), (fc, .8)):
            if c_: events['steps'].append(dict(t=t, vol=w))
        gen.dust(d, t, W, H)
    qa.check(fi, infos, shot.crop_box(), light)
    frame = post(shot.render(canvas, (OW, OH)), t)
    if not PREVIEW: ff.stdin.write(frame.tobytes())
    for ts, name in stills.items():
        if abs(t - ts) < dt / 2: frame.save(os.path.join(OUT, f'{name}.png'))
    if fi % 120 == 0: print(f'кадр {fi}/{int(DUR * FPS)}', flush=True)
ff.stdin.close(); ff.wait()
json.dump(events, open(os.path.join(OUT, 'events.json'), 'w'), ensure_ascii=False)
print(qa.report())
if qa.errors:
    sys.exit('Проверка качества не пройдена')
