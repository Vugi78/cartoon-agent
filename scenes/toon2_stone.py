"""Образец toon2: Юсуф идёт к камню, присматривается, толкает его — руки всё время на камне.
python3 scenes/toon2_stone.py out.mp4   (PREVIEW=1 — контрольные кадры)"""
import math, os, subprocess, sys
sys.path.insert(0, 'agent')
from PIL import Image, ImageDraw, ImageFilter
from toon2 import bg as B
from toon2.chars import yusuf
from toon2.scene import Scene, sprite_opacity_ok, QA as SQA
from toon2.actions import gait_pose, free_arms, stand_pose, push_pose, blend, smooth

W, H, FPS = B.W, B.H, 30
G = int(0.86 * H)
kid = yusuf(int(0.40 * H))
R = kid.b.H * 0.30                                   # камень: радиус от роста героя (контакт на уровне живота)
QA = []
scene = B.street('sunny', ['house_a_01', 'mosque_02', 'house_b_03'], ['tree_a_02', 'tree_b_04'], 2)

X_START, X_STOP = -0.08 * W, 0.30 * W
T_WALK, T_LOOK, T_APP, T_PUSH, T_END, DUR = 4.0, 5.6, 6.8, 15.5, 16.3, 19.0
S0, S1 = 0.50 * W, 0.80 * W


def stone_x(t):
    if t < T_APP: return S0
    return S0 + (S1 - S0) * smooth((t - T_APP) / (T_PUSH - T_APP))


def contacts(t):
    cx, cy = stone_x(t), G - R
    a_n, a_f = math.radians(150), math.radians(165)              # левый верхний бок камня
    return (cx + R * math.cos(a_n), cy - R * math.sin(a_n)), (cx + R * math.cos(a_f), cy - R * math.sin(a_f))


def pose_at(t):
    if t < T_WALK:
        u = t / T_WALK; x = X_START + (X_STOP - X_START) * (u if u < 0.85 else 0.85 + (u - 0.85) * (1 - (u - 0.85) / 0.3))
        p, planted = gait_pose(kid, x, x - X_START, G, 1); return free_arms(kid, p, p._arm_swing), planted, 'walk'
    xw = X_STOP - 0.0
    pw, _ = gait_pose(kid, X_START + (X_STOP - X_START) * (0.85 + 0.15 * 0.5), (X_STOP - X_START) * 0.9, G, 1)
    st = stand_pose(kid, xw, G, 1, look_down=0.0)
    look = stand_pose(kid, xw, G, 1, look_down=0.35)
    cn, cf = contacts(t)
    pp, planted = push_pose(kid, cn, cf, stone_x(t) - S0, G, 1)
    if t < T_WALK + 0.5: return blend(free_arms(kid, pw, pw._arm_swing), st, (t - T_WALK) / 0.5), (True, True), 'stop'
    if t < T_LOOK: return blend(st, look, (t - T_WALK - 0.5) / 0.6), (True, True), 'look'
    if t < T_APP: return blend(look, push_pose(kid, *contacts(T_APP), 0, G, 1)[0], (t - T_LOOK) / (T_APP - T_LOOK)), (False, False), 'approach'
    if t < T_PUSH: return pp, planted, 'push'
    pe, _ = push_pose(kid, *contacts(T_PUSH), S1 - S0, G, 1)
    sx = pe.pelvis[0]; end = stand_pose(kid, sx, G, 1)
    if t < T_END: return blend(pe, end, (t - T_PUSH) / (T_END - T_PUSH)), (False, False), 'release'
    return stand_pose(kid, sx, G, 1), (True, True), 'stand'


def stone(cv, t):
    cx = stone_x(t); r = int(R)
    s = Image.new('RGBA', (2 * r + 8, 2 * r + 8)); d = ImageDraw.Draw(s)
    d.ellipse([4, 4, 2 * r + 2, 2 * r + 2], fill=(142, 132, 120), outline=(70, 62, 55), width=4)
    d.arc([r // 3, r // 3, 2 * r - r // 4, 2 * r - r // 5], 200, 330, fill=(178, 168, 152), width=6)
    d.ellipse([r - 12, r + 14, r + 8, r + 28], fill=(112, 102, 92)); d.ellipse([r + 22, r - 30, r + 36, r - 18], fill=(118, 108, 98))
    s = s.rotate(-math.degrees((cx - S0) / R), resample=Image.BICUBIC)
    sh = Image.new('RGBA', cv.size); ImageDraw.Draw(sh).ellipse([cx - R * 1.1, G - 9, cx + R * 1.1, G + 9], fill=(60, 40, 20, 80))
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)))
    cv.alpha_composite(s, (int(cx - s.width / 2), int(G - s.height / 2 - R + 4)))


def shadow(cv, x):
    sh = Image.new('RGBA', cv.size); w = kid.b.H * 0.28
    ImageDraw.Draw(sh).ellipse([x - w / 2, G - 7, x + w / 2, G + 7], fill=(60, 40, 20, 70)); cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(4)))


prev = {}


WELL = B.fit(Image.open('agent/assets/scenery/props/prop_01.png').convert('RGBA'), H * 0.30)
sprite_opacity_ok(WELL, 'колодец')
WX, WB = 0.20 * W, G + 0.07 * H                                     # колодец ближе к зрителю: мальчик проходит ЗА ним
_sk = {}


def draw_kid(cv, t):
    p, planted, phase = pose_at(t); shadow(cv, p.pelvis[0]); _sk['v'] = (kid.draw(cv, p), planted, phase)


def draw_well(cv, t):
    sh = Image.new('RGBA', cv.size); ImageDraw.Draw(sh).ellipse([WX - WELL.width * 0.5, WB - 10, WX + WELL.width * 0.5, WB + 10], fill=(60, 40, 20, 80))
    cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5))); cv.alpha_composite(WELL, (int(WX - WELL.width / 2), int(WB - WELL.height)))


SC = Scene(lambda t: B.draw_bg(scene, t)).add('камень', G, stone).add('Юсуф', G + 1, draw_kid).add('колодец', WB, draw_well)


def frame(t):
    cv, order = SC.render(t)
    if order.index('колодец') < order.index('Юсуф'): QA.append(f't={t:.2f} порядок глубины нарушен')
    sk, planted, phase = _sk['v']
    # ---- проверки кадра ----
    if phase == 'push':
        cn, cf = contacts(t)
        for side, c in (('n', cn), ('f', cf)):
            w = sk['wrist_' + side]; dd = math.dist(w, c)
            if dd > 3 or not sk['ok']['arm_' + side]: QA.append(f't={t:.2f} рука {side} не на камне ({dd:.1f}px)')
    for side, pl in (('n', planted[0]), ('f', planted[1])):
        a = sk['ankle_' + side]
        if a[1] > G - kid.b.H * 0.012 + 1.5: QA.append(f't={t:.2f} стопа {side} ушла под землю')
        if pl and side in prev and prev[side][2] and abs(prev.get('t', -9) - t) < 0.05 and abs(a[0] - prev[side][0]) > 1.5 and phase in ('walk', 'push'):
            QA.append(f't={t:.2f} стопа {side} скользит ({abs(a[0]-prev[side][0]):.1f}px)')
        prev[side] = (a[0], a[1], pl)
    prev['t'] = t
    if not all(sk['ok'][k] for k in ('leg_n', 'leg_f')): QA.append(f't={t:.2f} нога не достаёт до земли')
    B.draw_grass(cv, scene, t)
    return cv


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/toon2_stone.mp4'
    if os.environ.get('PREVIEW'):
        ts = [0.8, 1.4, 2.0, 5.0, 7.5, 9.5, 12, 15, 17.5]
        ims = [frame(t).convert('RGB').resize((427, 240)) for t in ts]
        sheet = Image.new('RGB', (427 * 3, 240 * 3))
        for i, im in enumerate(ims): sheet.paste(im, ((i % 3) * 427, (i // 3) * 240))
        sheet.save('/tmp/toon2_preview.jpg'); print('QA', len(QA) + len(SQA), (QA + SQA)[:6]); sys.exit()
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for i in range(int(DUR * FPS)):
        t = i / FPS; fr = frame(t).convert('RGB')
        k = min(1, t / 0.5, (DUR - t) / 0.5)
        if k < 1: fr = Image.blend(Image.new('RGB', fr.size), fr, max(0, k))
        p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait()
    QA.extend(SQA); print('QA ошибок:', len(QA)); print('\n'.join(QA[:20]))
    sys.exit(1 if QA else 0)
