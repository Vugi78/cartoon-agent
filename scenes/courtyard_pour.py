"""Сцена «Отец наливает сыну воду из колодца» — проверка всех 10 улучшений движка.
Запуск: python3 scenes/courtyard_pour.py out_dir"""
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'agent'))
import realism
from agent.engine.paint import rgb, shade, mix, bezier, ip, ink_poly, thick_path, patch_blend, OUTLINE
from agent.engine.motion import keyframes, seg, ease_in_out
from agent.engine.lighting import Light, _Q
from agent.engine.camera import Shot, compose_far
from agent.engine.rig import Character
from agent.engine import generators as gen
from agent.engine.qa import QA

OUT = sys.argv[1] if len(sys.argv) > 1 else 'output/pour'
os.makedirs(OUT, exist_ok=True)
CACHE = os.path.join(ROOT, 'cache/courtyard')
L = json.load(open(CACHE + '/layout.json'))
W, H, FLOOR_Y = L['W'], L['H'], L['FLOOR_Y']
OW, OH = W // 2, H // 2
FPS, DUR = 24, 4.6
far = Image.open(CACHE + '/far.png').convert('RGB')
near = Image.open(CACHE + '/near.png')
near_rgb, near_a = near.convert('RGB'), near.getchannel('A')

light = Light('sunset')
SP = _Q['animation_principles']['springs']
qa = QA(FLOOR_Y, light.dir)

# ---------- герои (одежда фиксирована библией мира) ----------
SKIN = [rgb('#E3B58C'), rgb('#D9A577')]
father = Character('Отец', 820, SKIN[1], rgb('#F2EEE6'), 'kufi', sash=rgb('#8C6239'), springs=SP)
son = Character('Сын', 540, SKIN[0], rgb('#7FA7C9'), 'kufi', head_col=(250, 250, 248), child=True, springs=SP)
daughter = Character('Дочь', 470, SKIN[0], rgb('#C77B8E'), 'hijab', head_col=rgb('#F1E3C6'), child=True, springs=SP)

WX, WBASE, WW, WH_ = L['WX'], L['WBASE'], L['WW'], L['WH_']
FX, FFEET = int(WX + WW / 2 + 150), int(H * 0.935)
SFEET = int(H * 0.965)
DX, DFEET = int(L['DOOR_CX'] - 60), int(FLOOR_Y + 70)
CRANK = (WX - 20, WBASE - WH_ - 290)
TOWARD = -1
BHW, BHH = 70, 62
CUP_HW = 46

# ---------- ключи анимации (подготовка → действие → инерция) ----------
TILT = [(0, 0), (0.7, 0), (1.05, -7), (2.2, 52), (3.4, 52), (3.95, -5), (4.25, 1.5), (4.6, 0)]
LIFT = [(0, 0), (0.7, 0), (1.05, -16), (2.2, 0), (4.6, 0)]
LEAN = [(0, 0), (0.7, 0), (1.05, -0.05), (2.2, 0.07), (3.4, 0.07), (4.1, 0.0), (4.6, 0)]
ZOOM = [(0, 1.0), (4.6, 1.12)]

# Чашу сын держит неподвижно; место выбирается так, чтобы при наклоне 45° струя шла в центр
f_bucket_rest = (FX - father.h * 0.22, FFEET - father.h * 0.58)
ref_lip = realism.lip_point(f_bucket_rest, 45, BHW, BHH, TOWARD)
CUP_MOUTH_Y = ref_lip[1] + 175
ref = realism.physical_pour(ref_lip, CUP_MOUTH_Y, 45, TOWARD)
CUP = (ref[2], CUP_MOUTH_Y + 30)
SX = int(CUP[0] - son.h * 0.24)

# ---------- пост-обработка (один раз) ----------
yy, xx = np.mgrid[0:OH, 0:OW]
vig = np.clip(1 - (np.hypot((xx - OW / 2) / (OW / 2), (yy - OH / 2) / (OH / 2)) - 0.75) * 0.45, 0.72, 1)
paper = np.asarray(Image.effect_noise((OW, OH), 40).filter(ImageFilter.GaussianBlur(0.8)), float) / 255
paper = 1 + (paper - 0.5) * 2 * _Q['ink']['paper_texture']
mood = _Q['mood_grading']['warm_kindness']
POST = vig[..., None] * paper[..., None] * np.array(mood['mul']) * np.array(light.tint)
rays = Image.new('L', (OW, OH), 0); rd = ImageDraw.Draw(rays)
for k in range(6):
    x0 = OW * (0.05 + k * 0.09)
    rd.polygon([(x0, -25), (x0 + 60, -25), (x0 + 750, OH), (x0 + 575, OH)], fill=60 + k * 8)
rays = np.asarray(rays.filter(ImageFilter.GaussianBlur(30)), float)[..., None] / 255 * 0.35


def post(img, t):
    a = np.asarray(img, float)
    shimmer = 1 + 0.08 * math.sin(t * 1.3)
    a = a + (np.array([255, 236, 196]) - a) * rays * shimmer
    a = a * POST
    c = mood['contrast']; a = (a - 128) * c + 128
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


# ---------- рендер ----------
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{OW}x{OH}',
                       '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p',
                       '-movflags', '+faststart', os.path.join(OUT, 'clip.mp4')], stdin=subprocess.PIPE)
dt = 1 / FPS
pour_start = pour_stop = None
fill = 0.0
STILL_T = 3.0
n_frames = int(DUR * FPS)
for fi in range(n_frames):
    t = fi * dt
    tilt = keyframes(t, TILT); lift = keyframes(t, LIFT); lean = keyframes(t, LEAN)
    wind = 10 * math.sin(t * 1.7) + 6 * math.sin(t * 3.1)
    zoom = keyframes(t, ZOOM)
    shot = Shot(W * 0.5 + (CUP[0] - W * 0.5) * 0.35 * seg(t, 0, DUR), H * 0.5 + 60 * seg(t, 0, DUR), zoom, W, H)

    # слои: дальний (медленнее) → дым за стеной → ближний
    canvas = compose_far(far, shot, _Q['camera']['parallax']['far'])
    gen.smoke(canvas, W * 0.83, L['WALL_TOP'] - 10, t)
    d = ImageDraw.Draw(canvas)
    for i, (bx0, by, sp) in enumerate(((W * 1.05, H * 0.16, 260), (W * 1.15, H * 0.12, 240), (W * 1.25, H * 0.19, 280))):
        gen.bird(d, bx0 - sp * t * 1.6, by + 30 * math.sin(t * 2 + i), t + i * 0.3, 1.0 - i * 0.15)
    canvas.paste(near_rgb, (0, 0), near_a)
    d = ImageDraw.Draw(canvas)
    gen.palm(d, (L['PX'], L['PY']), H, t, seed=11)

    # дочь у двери: стоит, ветер колышет хиджаб, смотрит на происходящее
    inf_d, d = daughter.draw(canvas, d, light, t, dt, DX, DFEET, facing=-1, wind=wind,
                             arms={'front': ('fk', 12, 28), 'back': ('fk', 6, 10)}, look=(-0.6, 0.2))

    # отец: ведро в руках, IK — одна рука за дужку, другая под дно
    bc = (f_bucket_rest[0], f_bucket_rest[1] + lift)
    ang = math.radians(tilt) * TOWARD
    rot = lambda px, py: (bc[0] + px * math.cos(ang) - py * math.sin(ang), bc[1] + px * math.sin(ang) + py * math.cos(ang))
    bail_top = rot(0, -BHH - 43)
    side_grip = rot(BHW * 0.9, 0)   # дальняя рука поддерживает ведро сбоку, со стороны против струи
    under = rot(BHW * 0.75, BHH + 6)

    def draw_bucket(cv, dd):
        dd.line(ip(bezier(CRANK, (CRANK[0] + 80, CRANK[1] + 170), (bail_top[0] - 60, bail_top[1] - 140), bail_top, 24)), fill=rgb('#C9A76B'), width=6)
        body = [rot(-BHW, -BHH), rot(BHW, -BHH), rot(BHW * 0.8, BHH), rot(-BHW * 0.8, BHH)]
        ink_poly(dd, body, rgb('#6F4A2E'), light.dir, w=7)
        dd.polygon(ip([rot(BHW * 0.25, -BHH), rot(BHW, -BHH), rot(BHW * 0.8, BHH), rot(BHW * 0.2, BHH)]), fill=rgb('#5C3B24'))
        for k in range(-3, 4):
            dd.line(ip([rot(k * BHW * 0.25, -BHH + 4), rot(k * BHW * 0.21, BHH - 4)]), fill=rgb('#4E3220'), width=2)
        for k in (-22, 24):
            dd.line(ip([rot(-BHW * 0.97, k), rot(BHW * 0.97, k)]), fill=rgb('#A6A6A6'), width=7)
            dd.line(ip([rot(-BHW * 0.9, k - 3), rot(-BHW * 0.2, k - 3)]), fill=(225, 225, 225), width=2)   # блик на металле
        dd.line(ip(bezier(rot(-BHW + 8, -BHH), rot(-BHW * 0.6, -BHH - 58), rot(BHW * 0.6, -BHH - 58), rot(BHW - 8, -BHH), 16)), fill=rgb('#4A4A4A'), width=5)

    look_f = (-0.8, 0.9)
    inf_f, d = father.draw(canvas, d, light, t, dt, FX, FFEET, facing=-1, lean=lean, wind=wind * 0.3,
                           arms={'front': ('ik', bail_top), 'back': ('ik', side_grip)}, look=look_f,
                           before_front=draw_bucket)

    # физика струи
    lip = realism.lip_point(bc, tilt, BHW, BHH, TOWARD)
    pouring = tilt >= realism.RULES['liquids']['pour']['min_tilt_deg']
    if pouring and pour_start is None:
        pour_start = t
    if not pouring and pour_start is not None and pour_stop is None:
        pour_stop = t

    def draw_cup(cv, dd):
        cx, cy = CUP
        body = [(cx - CUP_HW, cy - 30), (cx + CUP_HW, cy - 30), (cx + 30, cy + 26), (cx - 30, cy + 26)]
        ink_poly(dd, body, rgb('#B5562F'), light.dir, w=6)
        dd.polygon(ip([(cx + 5, cy - 30), (cx + CUP_HW, cy - 30), (cx + 30, cy + 26), (cx + 4, cy + 26)]), fill=rgb('#9E4826'))
        dd.line(ip([(cx - CUP_HW * 0.7, cy - 18), (cx - 26, cy + 18)]), fill=rgb('#D27A4E'), width=6)
        dd.ellipse([cx - CUP_HW, cy - 40, cx + CUP_HW, cy - 20], fill=rgb('#3B2A22'), outline=OUTLINE, width=3)
        if fill > 0:
            wr = CUP_HW * (0.62 + 0.36 * fill)
            dd.ellipse([cx - wr, cy - 30 - 8 * fill - 7, cx + wr, cy - 30 - 8 * fill + 7], fill=rgb('#6FA6C6'))
            dd.arc([cx - wr * 0.6, cy - 30 - 8 * fill - 4, cx + wr * 0.2, cy - 30 - 8 * fill + 3], 190, 330, fill=(220, 240, 252), width=2)

    joy = seg(t, 3.5, 3.9) if fill > 0.6 else 0.0
    look_s = (0.6, -1.0) if t < 2.4 else (0.4, 0.8)
    inf_s, d = son.draw(canvas, d, light, t, dt, SX, SFEET, facing=1,
                        arms={'front': ('ik', (CUP[0] + CUP_HW * 0.62, CUP[1] - 4)), 'back': ('ik', (CUP[0] - CUP_HW * 0.62, CUP[1] - 4))},
                        look=look_s, emote='joy', emote_amt=joy, before_front=draw_cup)

    # струя: появляется от края и падает, в конце «хвост» отрывается и падает следом
    res = realism.physical_pour(lip, CUP_MOUTH_Y, max(tilt, 25.0), TOWARD) if pour_start is not None else None
    if res:
        pts, speeds, land_x = res
        Tf = math.sqrt(2 * (CUP_MOUTH_Y - lip[1]) / realism.G)
        s_front = min(1.0, (t - pour_start) / Tf)
        s_tail = 0.0 if pour_stop is None else min(1.0, (t - pour_stop) / Tf)
        n = len(pts) - 1
        i0, i1 = int(s_tail * n), int(s_front * n)
        if i1 - i0 >= 2:
            seg_pts = pts[i0:i1 + 1]
            w0 = 10 + 0.35 * (max(tilt, 25) - 25)
            widths = [w0 * math.sqrt(speeds[0] / speeds[i0 + k]) for k in range(len(seg_pts))]
            patch_blend(canvas, thick_path(seg_pts, widths), rgb('#86BEDC'), 0.9)
            d = ImageDraw.Draw(canvas)
            d.line(ip(seg_pts[:-1]), fill=(235, 248, 255), width=3)
            if s_front >= 1.0 and pour_stop is None:
                realism.check_lands_inside((land_x, CUP_MOUTH_Y), (CUP[0], CUP_MOUTH_Y), CUP_HW)
                fill = min(0.92, fill + dt * 0.30 * (0.5 + (tilt - 25) / 30))
                for r_ in (14, 24):
                    rr = r_ * (1 + 0.15 * math.sin(t * 20))
                    d.ellipse([land_x - rr, CUP_MOUTH_Y - 4 - rr * 0.25, land_x + rr, CUP_MOUTH_Y - 4 + rr * 0.25], outline=(225, 242, 252), width=2)
                for k in range(5):
                    a = math.pi * (0.15 + 0.7 * ((k + t * 7) % 5) / 4)
                    sx, sy = land_x + math.cos(a) * 22, CUP_MOUTH_Y - 8 - math.sin(a) * 18 * (0.5 + 0.5 * math.sin(t * 15 + k))
                    d.ellipse([sx - 4, sy - 4, sx + 4, sy + 4], fill=(215, 238, 250))
        d.arc([CUP[0] - CUP_HW, CUP[1] - 40, CUP[0] + CUP_HW, CUP[1] - 20], 0, 180, fill=OUTLINE, width=4)

    # пылинки в лучах
    gen.dust(d, t, W, H)

    # проверка качества кадра
    qa.check(fi, [inf_f, inf_s, inf_d], shot.crop_box(), light)

    frame = post(shot.render(canvas, (OW, OH)), t)
    ff.stdin.write(frame.tobytes())
    if abs(t - STILL_T) < dt / 2:
        # стоп-кадры: общий план и крупный план рук с чашей
        post(Shot(W / 2, H / 2, 1.0, W, H).render(canvas, (OW, OH)), t).save(os.path.join(OUT, 'wide.png'))
        cu = Shot((CUP[0] + bc[0]) / 2, CUP[1] - 130, 2.0, W, H)
        post(cu.render(canvas, (OW, OH)), t).save(os.path.join(OUT, 'closeup.png'))
    if fi % 24 == 0:
        print(f'кадр {fi}/{n_frames}', flush=True)

ff.stdin.close(); ff.wait()
print(qa.report())

if qa.errors:
    sys.exit("Проверка качества не пройдена — серия не публикуется")
