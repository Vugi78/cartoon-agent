"""Мультфильм из готовых 3D-кадров (Leonardo): плавный наезд/панорама камеры, мягкая смена кадров, субтитры, озвучка.
python3 scenes/still_episode.py <EP>   →  output/<EP>/<EP>.mp4"""
import sys, os, json, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont
EP = sys.argv[1]; D = f'episodes/{EP}'; S = json.load(open(f'{D}/script.json'))
W, H, FPS, XF = 1920, 1080, 24, 0.5                       # XF — длительность перехода, с
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
dur = json.load(open(f'{D}/tts/durations.json')) if os.path.exists(f'{D}/tts/durations.json') else {}
# ---- таймлайн: длина кадра = голос + паузы, не меньше min_sec
T, t = [], 0.0
for k, sh in enumerate(S['shots']):
    lines, lt = [], t + 0.35
    for i, (who, text) in enumerate(sh.get('lines', [])):
        dd = dur.get(f'{sh["id"]}_{i}', max(1.5, len(text) / 14))
        lines.append((lt, dd, who, text, f'{D}/tts/{sh["id"]}_{i}.wav')); lt += dd + 0.3
    L = max(sh.get('min_sec', 3), lt - t + 0.25)
    T.append(dict(sh=sh, t=t, dur=L, lines=lines, mv=k % 4)); t += L
N = int(t * FPS)
def load(p):
    im = Image.open(p).convert('RGB'); s = max(W * 1.12 / im.width, H * 1.12 / im.height)
    return im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
IMG = {it['sh']['id']: load(it['sh']['image']) for it in T}
def cam(it, q):                                           # q 0..1 внутри кадра; 4 вида плавного движения камеры
    im = IMG[it['sh']['id']]; e = q * q * (3 - 2 * q); m = it['mv']
    z = {0: 1 + .08 * e, 1: 1.08 - .08 * e, 2: 1.04, 3: 1.04}[m]
    cw, ch = im.width / 1.12 / z, im.height / 1.12 / z
    fx = {0: .5, 1: .5, 2: .3 + .4 * e, 3: .7 - .4 * e}[m]
    x = (im.width - cw) * fx; y = (im.height - ch) * .45
    return np.asarray(im.transform((W, H), Image.EXTENT, (x, y, x + cw, y + ch), Image.BILINEAR))
FB = ImageFont.truetype(FONT, 46)
def sub(fr, who, text):
    d = ImageDraw.Draw(fr); words = (text if who == 'Рассказчик' else who + ': ' + text).split(); rows, cur = [], ''
    for w in words:
        if d.textlength(cur + ' ' + w, font=FB) > W * .78 and cur: rows.append(cur); cur = w
        else: cur = (cur + ' ' + w).strip()
    rows.append(cur); rows = rows[:3]; y = H - 50 - 62 * len(rows)
    ov = Image.new('RGBA', fr.size); ImageDraw.Draw(ov).rounded_rectangle([W * .08, y - 18, W * .92, H - 32], 26, fill=(20, 20, 30, 150))
    fr.paste(ov, (0, 0), ov); d = ImageDraw.Draw(fr)
    for r in rows: d.text(((W - d.textlength(r, font=FB)) / 2, y), r, font=FB, fill='white'); y += 62
os.makedirs(f'output/{EP}', exist_ok=True)
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                       '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', f'output/{EP}/clip.mp4'], stdin=subprocess.PIPE)
for n in range(N):
    tt = n / FPS; k = max(i for i, it in enumerate(T) if it['t'] <= tt); it = T[k]
    a = cam(it, (tt - it['t']) / it['dur'])
    if k + 1 < len(T) and T[k + 1]['t'] - tt < XF:         # мягкий переход в следующий кадр
        b = cam(T[k + 1], 0); w = 1 - (T[k + 1]['t'] - tt) / XF; a = (a * (1 - w) + b * w).astype(np.uint8)
    if tt < .6: a = (a * (tt / .6)).astype(np.uint8)        # из темноты
    if t - tt < .8: a = (a * max(0, (t - tt) / .8)).astype(np.uint8)
    fr = Image.fromarray(a)
    for (lt, dd, who, text, _) in it['lines']:
        if lt - .1 <= tt <= lt + dd + .2: sub(fr, who, text)
    ff.stdin.write(fr.tobytes())
ff.stdin.close(); ff.wait()
# ---- звук: реплики на свои места
parts = [(lt, wav) for it in T for (lt, dd, who, text, wav) in it['lines'] if os.path.exists(wav)]
out = f'output/{EP}/{EP}.mp4'
if parts:
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-i', f'output/{EP}/clip.mp4'] + sum([['-i', w] for _, w in parts], [])
    fl = ''.join(f'[{i+1}:a]adelay={int(lt*1000)}|{int(lt*1000)}[a{i}];' for i, (lt, _) in enumerate(parts))
    fl += ''.join(f'[a{i}]' for i in range(len(parts))) + f'amix=inputs={len(parts)}:normalize=0,apad[a]'
    subprocess.run(cmd + ['-filter_complex', fl, '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', out], check=True)
else: os.replace(f'output/{EP}/clip.mp4', out)
print(out, round(t, 1), 's')
