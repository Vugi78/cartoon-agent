"""Серия на toon2: episodes/<ep>/toon2.json → output/<ep>/final.mp4.
Сначала проверка ВСЕХ кадров всех сцен (Director.run_qa); если есть ошибки — видео не собирается, печатается отчёт.
Формат toon2.json:
{"title": "...", "subtitle": "...", "source": "...",
 "shots": [
   {"id": "title", "card": "title", "dur": 5},
   {"id": "street1", "amb": "birds", "script": {<сценарий режиссёра: scene, cast, props, beats>},
    "lines": [{"key": "street1_0", "who": "yusuf", "role": "Юсуф", "text": "…"}], "line_start": 0.8},
   {"id": "hadith", "card": "quote", "text": "…", "lines": [{"key": "hadith_0", "role": "Рассказчик", "text": "…"}]}
 ]}
Реплики: голос берётся из episodes/<ep>/voice/<key>.ogg|wav (запись семьи из Telegram), иначе tts/<key>.wav.
Во время реплики герой «говорит» (жесты ладонью), остальные действия идут параллельно.
python3 scenes/toon2_episode.py <ep> [--qa-only]"""
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.io import wavfile
sys.path.insert(0, 'agent')
from toon2.director import Director, W, H, FPS

EP = sys.argv[1]; D = f'episodes/{EP}'; A = 'agent/assets'; SR = 24000
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'; FONT_R = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
S = json.load(open(f'{D}/toon2.json', encoding='utf-8'))
DUR = json.load(open(f'{D}/tts/durations.json')) if os.path.exists(f'{D}/tts/durations.json') else {}
os.makedirs(f'output/{EP}', exist_ok=True)


def voice_path(key):
    for ext in ('wav', 'ogg', 'mp3'):
        p = f'{D}/voice/{key}.{ext}'
        if os.path.exists(p): return p
    p = f'{D}/tts/{key}.wav'
    return p if os.path.exists(p) else None


def load_voice(key):
    p = voice_path(key)
    if p is None: return None
    if not p.endswith('.wav'):
        tmp = f'output/{EP}/_v_{key}.wav'
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', p, '-ac', '1', '-ar', str(SR), tmp], check=True); p = tmp
    sr, w = wavfile.read(p); w = w.astype(float)
    if w.ndim > 1: w = w.mean(1)
    if sr != SR: w = np.interp(np.linspace(0, len(w) - 1, int(len(w) * SR / sr)), np.arange(len(w)), w)
    return w / (np.abs(w).max() + 1e-9)


def build_shots():
    out = []
    for sh in S['shots']:
        lines, t = [], sh.get('line_start', 0.8)
        for ln in sh.get('lines', []):
            w = load_voice(ln['key']); d = len(w) / SR if w is not None else DUR.get(ln['key'], max(1.5, len(ln['text']) * 0.07))
            lines.append(dict(ln, t0=t, dur=d, wav=w)); t += d + 0.45
        if 'card' in sh:
            out.append(dict(sh, lines=lines, dur=max(sh.get('dur', 4), t + 1.0), director=None)); continue
        sc = json.loads(json.dumps(sh['script']))
        sc['talk'] = [{'who': ln['who'], 't0': ln['t0'], 'dur': ln['dur']} for ln in lines if ln.get('who')]   # жесты речи поверх действий
        d = Director(sc)
        out.append(dict(sh, lines=lines, director=d, dur=max(d.duration, t + 1.0)))
    return out


def card(sh, t):
    im = Image.open(f'{A}/scenery/sky/sunset.jpg').convert('RGB'); s = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1)).crop((0, 0, W, H)).convert('RGBA'); d = ImageDraw.Draw(im)
    d.rounded_rectangle([60, 60, W - 60, H - 60], radius=28, outline=(255, 245, 220), width=5)
    def ct(y, txt, f, fill='white'):
        for line in wrap(txt, f, W - 220):
            bb = d.textbbox((0, 0), line, font=f); x = (W - bb[2] + bb[0]) / 2
            d.text((x + 3, y + 3), line, font=f, fill=(60, 40, 30)); d.text((x, y), line, font=f, fill=fill); y += bb[3] - bb[1] + 14
    if sh['card'] == 'title':
        ct(H * 0.33, S['title'], ImageFont.truetype(FONT, 66)); ct(H * 0.50, S.get('subtitle', ''), ImageFont.truetype(FONT_R, 32))
        ct(H * 0.62, S.get('source', ''), ImageFont.truetype(FONT_R, 26), (255, 240, 210))
    else:
        ct(H * 0.30, sh.get('text', ''), ImageFont.truetype(FONT, 40))
    return im


def wrap(txt, f, maxw):
    words, lines, cur = txt.split(), [], ''
    for w in words:
        test = (cur + ' ' + w).strip()
        if ImageFont.FreeTypeFont.getlength(f, test) > maxw and cur: lines.append(cur); cur = w
        else: cur = test
    return lines + ([cur] if cur else [])


def subtitle(fr, ln):
    d = ImageDraw.Draw(fr); f = ImageFont.truetype(FONT, 26); txt = f"{ln.get('role', '')}: {ln['text']}"
    lines = wrap(txt, f, W - 160); hh = 34 * len(lines) + 16; y0 = H - hh - 10
    d.rounded_rectangle([60, y0, W - 60, H - 10], radius=14, fill=(0, 0, 0, 150))
    for i, l in enumerate(lines):
        bb = d.textbbox((0, 0), l, font=f); d.text(((W - bb[2] + bb[0]) / 2, y0 + 8 + i * 34), l, font=f, fill='white')


def qa(shots):
    report = {}
    for sh in shots:
        if sh['director'] is not None:
            errs = sh['director'].run_qa()
            if errs: report[sh['id']] = errs[:30] + ([f'… ещё {len(errs) - 30}'] if len(errs) > 30 else [])
        for ln in sh['lines']:
            if ln['wav'] is None and not DUR.get(ln['key']): report.setdefault(sh['id'], []).append(f"нет голоса для {ln['key']}")
    return report


def sounds():
    import glob
    out = {}
    for k in ('birds', 'crickets', 'wind', 'fire', 'stone', 'steps'):
        out[k] = []
        for f in sorted(glob.glob(f'{A}/sounds/{k}_*.wav')):
            sr, w = wavfile.read(f); w = w.astype(float)
            if w.ndim > 1: w = w.mean(1)
            if sr != SR: w = np.interp(np.linspace(0, len(w) - 1, int(len(w) * SR / sr)), np.arange(len(w)), w)
            out[k].append(w / (np.abs(w).max() + 1e-9))
    return out


def audio(shots, total):
    rng = np.random.default_rng(3); snd = sounds(); n = int(total * SR) + SR
    amb, speech = np.zeros(n), np.zeros(n)
    loop = lambda w, m: np.tile(w, m // len(w) + 1)[:m] if len(w) else np.zeros(m)
    def place(dst, w, i0, g):
        m = min(len(w), len(dst) - i0)
        if m > 0 and i0 >= 0: dst[i0:i0 + m] += w[:m] * g
    t = 0.0
    for sh in shots:
        i0, m = int(t * SR), int(sh['dur'] * SR); seg = np.zeros(m)
        if snd['wind']: seg += loop(snd['wind'][0], m) * 0.05
        kind = sh.get('amb', 'wind')
        if kind == 'crickets' and snd['crickets']: seg += loop(snd['crickets'][0], m) * 0.05
        if kind == 'birds' and snd['birds']:                          # птицы — редко и коротко
            tb = rng.uniform(1, 5)
            while tb < sh['dur'] - 3:
                w = snd['birds'][int(rng.integers(len(snd['birds'])))]; L = int(rng.uniform(2, 3.5) * SR); st = int(rng.uniform(0, max(1, len(w) - L)))
                piece = w[st:st + L]; place(seg, piece * np.hanning(len(piece)), int(tb * SR), 0.06); tb += rng.uniform(12, 20)
        d = sh['director']
        if d is not None:
            for a in d.actors.values():                                # шаги — по каждому отрезку ходьбы
                for s in a.segs:
                    if s.kind in ('walk_to', 'run_to', 'skip_to', 'elderly_to', 'hold_hands_to') and snd['steps']:
                        step = {'run_to': 0.26, 'skip_to': 0.3, 'elderly_to': 0.6}.get(s.kind, 0.42); k = s.t0
                        while k < s.t1:
                            w = snd['steps'][0]; st = int(rng.uniform(0, max(1, len(w) - SR // 3))); place(seg, w[st:st + SR // 4] * np.hanning(SR // 4), int(k * SR), 0.05); k += step
            for ev in d.events:                                          # скрежет камня / ящика, пока двигают
                if ev[2] in ('push', 'pull') and snd['stone']:
                    t0_, t1_ = ev[0] + ev[4].a['lead'], ev[1]; w = loop(snd['stone'][0], int((t1_ - t0_) * SR)); place(seg, w * np.hanning(len(w)) ** 0.3, int(t0_ * SR), 0.11)
        tt = np.arange(m) / SR; seg *= np.minimum(1, np.minimum(tt / 0.4, (sh['dur'] - tt) / 0.4))
        amb[i0:i0 + m] += seg[:n - i0]
        for ln in sh['lines']:
            if ln['wav'] is not None: place(speech, ln['wav'] * 0.85, int((t + ln['t0']) * SR), 1.0)
        t += sh['dur']
    duck = np.convolve((np.abs(speech) > 0.02).astype(float), np.ones(int(0.3 * SR)) / int(0.3 * SR), 'same')
    out = amb * (1 - 0.55 * np.clip(duck, 0, 1)) + speech; out /= max(1.0, np.abs(out).max() / 0.95)
    wavfile.write(f'output/{EP}/audio.wav', SR, (out * 32767).astype(np.int16))


def main():
    shots = build_shots()
    rep = qa(shots)
    json.dump(rep, open(f'output/{EP}/qa.json', 'w'), ensure_ascii=False, indent=1)
    if rep:
        print('ПРОВЕРКА НЕ ПРОЙДЕНА — видео не собираю. Ошибки:')
        for k, v in rep.items(): print(' ', k, len(v), v[:3])
        sys.exit(1)
    print('проверка: 0 ошибок')
    if '--qa-only' in sys.argv: return
    total = sum(sh['dur'] for sh in shots)
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', f'output/{EP}/clip.mp4'], stdin=subprocess.PIPE)
    for sh in shots:
        d = sh['director']
        if d is not None: d.reset()                                   # предметы — в начальное положение после проверки
        for i in range(int(sh['dur'] * FPS)):
            t = i / FPS
            fr = card(sh, t) if d is None else d.frame(min(t, d.duration - 0.01), check=False)
            for ln in sh['lines']:
                if ln['t0'] <= t <= ln['t0'] + ln['dur']: subtitle(fr, ln)
            fr = fr.convert('RGB'); k = min(1, t / 0.4, (sh['dur'] - t) / 0.4)
            if k < 1: fr = Image.blend(Image.new('RGB', fr.size), fr, max(0, k))
            p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait()
    audio(shots, total)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', f'output/{EP}/clip.mp4', '-i', f'output/{EP}/audio.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                    '-shortest', f'output/{EP}/final.mp4'], check=True)
    print('готово', f'output/{EP}/final.mp4', round(total, 1), 'с')


if __name__ == '__main__':
    main()
